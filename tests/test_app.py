"""Tests the agent interface OfficeAssistant uses."""

from __future__ import annotations

import asyncio

import pytest
from httpx import AsyncClient

from officeai_gemini.app import create_app
from officeai_gemini.auth import Auth
from officeai_gemini.session import Session
from officeai_gemini.settings import read_model, save_api_key
from support import BrokenAgent, FakeAgent, QuestionAgent, event_stream, fake_models, next_event


def client(url: str) -> AsyncClient:
    return AsyncClient(base_url=url)


def app_for(settings, agent_factory=None):
    return create_app(settings, agent_factory=agent_factory, model_lister=fake_models)


@pytest.mark.anyio
async def test_status_asks_for_sign_in(make_settings, live_server):
    settings = make_settings()
    app = app_for(settings)
    with live_server(app) as url:
        async with client(url) as http:
            answer = (await http.get("/api/status")).json()
            assert answer["interface"] == "1"
            assert answer["provider"] == "gemini"
            assert answer["name"] == "Gemini"
            assert answer["model"] == "gemini-3.8-flash"
            assert answer["modelName"] == "Gemini 3.8 Flash"
            assert answer["authMode"] == "api_key"
            assert "API key" in answer["signInHint"]
            assert answer["ready"] is False
            assert answer["image"].startswith("data:image/svg+xml;base64,")
            assert any(model["id"] == "gemini-3.5-flash-lite" for model in answer["models"])
            page = await http.get("/signin")
            assert "AI Studio" in page.text
            assert "aistudio.google.com" in page.text
            assert "free tier" in page.text


@pytest.mark.anyio
async def test_sign_in_opens_the_ai_window(make_settings, live_server):
    settings = make_settings()
    app = app_for(settings)
    calls: list[bool] = []

    async def fake_show() -> None:
        calls.append(True)

    app.state.office.show_sign_in = fake_show
    with live_server(app) as url:
        async with client(url) as http:
            response = await http.post("/api/signin")
            assert response.status_code == 202
    assert calls == [True]


@pytest.mark.anyio
async def test_changes_the_model(make_settings, live_server):
    settings = make_settings()
    app = app_for(settings)
    with live_server(app) as url:
        async with client(url) as http:
            response = await http.post("/api/model", json={"model": "gemini-3.6-flash"})
            assert response.status_code == 202
            status = (await http.get("/api/status")).json()
            assert status["model"] == "gemini-3.6-flash"
            assert status["modelName"] == "Gemini 3.6 Flash"
            invalid = await http.post("/api/model", json={"model": "not-a-model"})
            assert invalid.status_code == 400
    assert read_model(settings) == "gemini-3.6-flash"


@pytest.mark.anyio
async def test_changes_the_model_of_a_running_agent(make_settings, live_server):
    settings = make_settings()
    save_api_key(settings, "AIza-test-key")
    app = app_for(settings, agent_factory=FakeAgent)
    with live_server(app) as url:
        async with client(url) as http:
            created = await http.post("/api/sessions", json={"application": "default"})
            session_id = created.json()["id"]
            await http.post(f"/api/sessions/{session_id}/messages", json={"text": "hello"})
            stream = event_stream(http, f"/api/sessions/{session_id}/events")
            try:
                await next_event(stream, "done")
            finally:
                await stream.aclose()
            response = await http.post("/api/model", json={"model": "gemini-3.6-flash"})
            assert response.status_code == 202
            session = app.state.office.sessions[session_id]
            assert session._agent.model == "gemini-3.6-flash"


@pytest.mark.anyio
async def test_signs_in_with_an_api_key(make_settings, monkeypatch, live_server):
    settings = make_settings()
    app = app_for(settings)

    async def valid(key: str) -> str:
        assert key == "AIza-test-key"
        return "valid"

    monkeypatch.setattr("officeai_gemini.app.verify_api_key", valid)
    with live_server(app) as url:
        async with client(url) as http:
            response = await http.post(
                "/signin",
                content="apiKey=AIza-test-key",
                headers={
                    "content-type": "application/x-www-form-urlencoded",
                    "origin": "http://127.0.0.1:8080",
                },
                follow_redirects=False,
            )
            assert response.status_code == 303
            assert response.headers["location"] == "/signin?done=1"
            assert (await http.get("/api/status")).json()["ready"] is True
            page = await http.get("/signin?done=1")
            assert "is connected" in page.text


@pytest.mark.anyio
async def test_a_session_answers_with_events(make_settings, live_server):
    settings = make_settings()
    save_api_key(settings, "AIza-test-key")
    app = app_for(settings, agent_factory=FakeAgent)
    with live_server(app) as url:
        async with client(url) as http:
            created = await http.post("/api/sessions", json={"application": "default"})
            assert created.status_code == 201
            session_id = created.json()["id"]

            sent = await http.post(f"/api/sessions/{session_id}/messages", json={"text": "hello"})
            assert sent.status_code == 202

            stream = event_stream(http, f"/api/sessions/{session_id}/events")
            try:
                message = await next_event(stream, "message")
                done = await next_event(stream, "done")
            finally:
                await stream.aclose()
            assert message == {"text": "Echo: hello"}
            assert done == {"text": "Echo: hello"}


@pytest.mark.anyio
async def test_answers_a_question(make_settings, live_server):
    settings = make_settings()
    save_api_key(settings, "AIza-test-key")
    app = app_for(settings, agent_factory=QuestionAgent)
    with live_server(app) as url:
        async with client(url) as http:
            created = await http.post("/api/sessions", json={"application": "default"})
            session_id = created.json()["id"]
            await http.post(f"/api/sessions/{session_id}/messages", json={"text": "ask"})

            stream = event_stream(http, f"/api/sessions/{session_id}/events")
            try:
                question = await next_event(stream, "question")
                assert question["text"] == "Which colour?"
                answered = await http.post(
                    f"/api/sessions/{session_id}/answers",
                    json={"id": question["id"], "answer": "Blue"},
                )
                assert answered.status_code == 202
                message = await next_event(stream, "message")
                done = await next_event(stream, "done")
            finally:
                await stream.aclose()
            assert message == {"text": "You chose Blue."}
            assert done == {"text": "Finished"}


@pytest.mark.anyio
async def test_message_without_sign_in_is_refused(make_settings, live_server):
    settings = make_settings()
    app = app_for(settings, agent_factory=FakeAgent)
    with live_server(app) as url:
        async with client(url) as http:
            created = await http.post("/api/sessions", json={"application": "default"})
            assert created.status_code == 201
            session_id = created.json()["id"]
            sent = await http.post(f"/api/sessions/{session_id}/messages", json={"text": "hello"})
            assert sent.status_code == 409
            assert sent.content == b""
            deleted = await http.delete(f"/api/sessions/{session_id}")
            assert deleted.status_code == 204


@pytest.mark.anyio
async def test_signed_out_during_a_turn_is_a_reason(make_settings):
    settings = make_settings()
    session = Session("one", "default", settings, Auth(settings), FakeAgent)
    listener, _ = session.events.subscribe()
    await session.start()
    try:
        await session.send("hello")
        event = await asyncio.wait_for(listener.get(), timeout=3)
    finally:
        await session.delete()
    assert (event.name, event.data) == ("error", {"reason": "signed_out"})


@pytest.mark.anyio
async def test_an_agent_that_cannot_start_fails(make_settings, live_server):
    settings = make_settings()
    save_api_key(settings, "AIza-test-key")
    app = app_for(settings, agent_factory=BrokenAgent)
    with live_server(app) as url:
        async with client(url) as http:
            created = await http.post("/api/sessions", json={"application": "default"})
            session_id = created.json()["id"]
            await http.post(f"/api/sessions/{session_id}/messages", json={"text": "hello"})
            stream = event_stream(http, f"/api/sessions/{session_id}/events")
            try:
                error = await next_event(stream, "error")
            finally:
                await stream.aclose()
            assert error == {"reason": "failed"}


@pytest.mark.anyio
async def test_delete_ends_the_session(make_settings, live_server):
    settings = make_settings()
    save_api_key(settings, "AIza-test-key")
    app = app_for(settings, agent_factory=FakeAgent)
    with live_server(app) as url:
        async with client(url) as http:
            created = await http.post("/api/sessions", json={"application": "default"})
            session_id = created.json()["id"]
            deleted = await http.delete(f"/api/sessions/{session_id}")
            assert deleted.status_code == 204

            gone = await http.post(f"/api/sessions/{session_id}/messages", json={"text": "hello"})
            assert gone.status_code == 404
            events = await http.get(f"/api/sessions/{session_id}/events")
            assert events.status_code == 404


@pytest.mark.anyio
async def test_can_use_a_different_api_key(make_settings, live_server):
    settings = make_settings()
    save_api_key(settings, "AIza-old-key")
    app = app_for(settings)
    with live_server(app) as url:
        async with client(url) as http:
            page = await http.get("/signin")
            assert "Use a different API key" in page.text
            change = await http.get("/signin?change=1")
            assert 'name="apiKey"' in change.text
            assert "aistudio.google.com" in change.text


@pytest.mark.anyio
async def test_api_requires_json(make_settings, live_server):
    settings = make_settings()
    app = app_for(settings)
    with live_server(app) as url:
        async with client(url) as http:
            response = await http.post(
                "/api/sessions",
                content='{"application":"default"}',
                headers={"content-type": "text/plain"},
            )
            assert response.status_code == 415


@pytest.mark.anyio
async def test_sign_in_rejects_another_site(make_settings, live_server):
    settings = make_settings()
    app = app_for(settings)
    with live_server(app) as url:
        async with client(url) as http:
            response = await http.post(
                "/signin",
                content="apiKey=AIza-test-key",
                headers={
                    "content-type": "application/x-www-form-urlencoded",
                    "origin": "https://evil.example",
                },
                follow_redirects=False,
            )
            assert response.status_code == 403
            assert (await http.get("/api/status")).json()["ready"] is False


@pytest.mark.anyio
async def test_works_in_the_application_named(make_settings, live_server):
    settings = make_settings()
    app = app_for(settings)
    with live_server(app) as url:
        async with client(url) as http:
            created = await http.post("/api/sessions", json={"application": "cake-orders"})
            assert created.status_code == 201
            assert (settings.work / "cake-orders").is_dir()
            refused = await http.post("/api/sessions", json={"application": "../other"})
            assert refused.status_code == 400
            assert refused.content == b""


@pytest.mark.anyio
async def test_errors_have_no_body(make_settings, live_server):
    settings = make_settings()
    save_api_key(settings, "AIza-test-key")
    app = app_for(settings, agent_factory=FakeAgent)
    with live_server(app) as url:
        async with client(url) as http:
            session_id = (await http.post("/api/sessions", json={})).json()["id"]
            answers = [
                (await http.post("/api/sessions", json={"application": "../x"}), 400),
                (await http.post("/api/sessions", json={"application": 1}), 400),
                (await http.post(f"/api/sessions/{session_id}/messages", json={"text": " "}), 400),
                (await http.post(f"/api/sessions/{session_id}/answers", json={"id": "x"}), 400),
                (await http.post(f"/api/sessions/{session_id}/answers", json={"id": "x", "answer": "Blue"}), 404),
                (await http.post("/api/model", json={"model": "not-a-model"}), 400),
                (await http.post("/api/sessions/unknown/messages", json={"text": "hello"}), 404),
                (await http.post("/api/sessions/unknown/answers", json={"id": "x", "answer": "y"}), 404),
                (await http.get("/api/sessions/unknown/events"), 404),
                (await http.delete("/api/sessions/unknown"), 404),
                (await http.get("/api/unknown"), 404),
                (
                    await http.post(
                        f"/api/sessions/{session_id}/messages",
                        content='{"text":"hello"}',
                        headers={"content-type": "text/plain"},
                    ),
                    415,
                ),
                (
                    await http.post(
                        f"/api/sessions/{session_id}/messages",
                        content="{not json",
                        headers={"content-type": "application/json"},
                    ),
                    415,
                ),
            ]
            for response, status in answers:
                assert response.status_code == status, response.request.url
                assert response.content == b"", response.request.url


@pytest.mark.anyio
async def test_api_refuses_web_pages(make_settings, live_server):
    settings = make_settings()
    save_api_key(settings, "AIza-test-key")
    app = app_for(settings, agent_factory=FakeAgent)
    origin = {"origin": "http://127.0.0.1:8080"}
    with live_server(app) as url:
        async with client(url) as http:
            session_id = (await http.post("/api/sessions", json={})).json()["id"]
            answers = [
                await http.get("/api/status", headers=origin),
                await http.post("/api/signin", headers=origin),
                await http.post("/api/model", json={"model": "gemini-3.6-flash"}, headers=origin),
                await http.post("/api/sessions", json={}, headers=origin),
                await http.post(f"/api/sessions/{session_id}/messages", json={"text": "hi"}, headers=origin),
                await http.get(f"/api/sessions/{session_id}/events", headers=origin),
                await http.post(f"/api/sessions/{session_id}/answers", json={"id": "x", "answer": "y"}, headers=origin),
                await http.delete(f"/api/sessions/{session_id}", headers=origin),
            ]
            for response in answers:
                assert response.status_code == 403, response.request.url
                assert response.content == b"", response.request.url
            assert session_id in app.state.office.sessions
            assert app.state.office.model == "gemini-3.8-flash"
            assert (await http.get("/api/status")).status_code == 200
