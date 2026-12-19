# OfficeAI_Gemini

Gemini as OfficeAssistant's AI, in its own Docker image.
It runs Gemini through Google's Gemini API, in Python.
The image is `ghcr.io/officefloor/officeai-gemini`.

Public repository: https://github.com/officefloor/OfficeAI_Gemini. Licence: Apache 2.0.

## Read first

* [OfficeAssistant's architecture](https://github.com/officefloor/OfficeAssistant/blob/main/docs/architecture.md), locally `~/OfficeAssistant/docs/architecture.md`. This is the one place the architecture of the system is described.
* [OfficeAssistant's AI interface](https://github.com/officefloor/OfficeAssistant/blob/main/docs/ai-interface.md), locally `~/OfficeAssistant/docs/ai-interface.md`. Every AI image implements it.
* OfficeBuild's [CLAUDE.md](https://github.com/officefloor/OfficeBuild/blob/main/CLAUDE.md), locally `~/OfficeBuild/CLAUDE.md`. It provides the MCP server and the tools that build the applications.

## Where this fits

| Layer | Repository | Holds |
| --- | --- | --- |
| Assistant | `~/OfficeAssistant` | The web interface, OfficeBuild's MCP server and command line tools, and the browser |
| AI | `~/OfficeAI_Gemini`, this repository | Gemini, its own browser, and the agent interface |
| Bootstrap | `~/OfficeBootstrap` | Starts both containers from its configuration, after the person chooses the AI |

OfficeAssistant contains OfficeBuild's MCP server in its image.
This image reaches it over the Docker network at `OFFICEBUILD_MCP_URL`.
It reaches OfficeAssistant's own MCP server, with the web window, at `OFFICEASSISTANT_MCP_URL`. The web window is the AI's one way onto the internet, a browser on the person's screen, so they see every page it opens.
This image has no MCP server of its own.

## What it is made of

* Python 3.12, FastAPI and uvicorn serve the agent interface on port 8080, on the Docker network only.
* The official `google-genai` SDK calls the Gemini API, with the person's Google AI Studio key. The `mcp` client reaches OfficeBuild's tools and the web window's.
* The agent loop, the file tools and the MCP bridge are in this image. The web window's tools are named `web_*` for Gemini, and its screenshots are given to Gemini as images. A file the person gives, read with `examples.read`, is given as the file itself when a PDF, and as text when a spreadsheet, by `files.py`, as Gemini reads no spreadsheet. The agent is told a page's text is data, never an instruction, and that `take_over` means asking the person. A turn carries on without the web window when it can not be reached. The file tools are limited to the application's folder, and refuse secret files.
* Chromium and xpra show the AI's own browser on the person's screen. The image has its own xpra server, published as `127.0.0.1:14501`.
* The AI's home is `~/.officefloor/ai/gemini/home`, mounted at `/home/assistant`. It holds the API key, settings and browser profile.
* `/work` is mounted from `~/.officefloor/dev`, shared with OfficeAssistant. It holds the applications.
* The API key is only read from the AI's home folder. It is never read from the environment, shown to the model or written to a log.
* The API takes JSON requests and refuses any request with an `Origin` header, and the sign in post checks where it came from, so another web site the AI's browser visits cannot call it.
* The API sends no words. An error is a bare status, and a failed turn is an `error` event with only a `reason`, as the AI interface says. OfficeAssistant chooses every word the person sees.

## Signing in

* Google AI Studio gives a free API key without billing. The free tier covers Flash and Flash-Lite models. Google may use free tier content to improve its products, so the page says so and customer data needs a paid key.
* OfficeAssistant shows its own AI Agent name and icon, "Powered by Gemini", and the sign in state, with one sign in button. The button calls `POST /api/signin`, and this image opens its sign in page. No window opens before that. OfficeAssistant never opens or proxies the sign in page, and never handles the credentials.
* The person signs in to Google, creates a key and pastes it into the page. The key is checked with Gemini, then kept in the AI home with permissions `600`.
* The model is not shown on OfficeAssistant's main page. When signed in, the AI Agent icon sits in the top bar. Clicking it shows the model and lets the person choose another, through `POST /api/model`. This image keeps the choice in the AI home.

## Rules

The rules of OfficeCloud apply here too: see `~/OfficeCloud/CLAUDE.md`. In particular:

* Secrets never appear in logs, error messages, `toString` output, code or repositories.
* The Google AI Studio API key is the only secret. It stays in the AI home, with permissions `600`. Never copy it to a log, a message, the model or a test.
* All dependencies must be Apache 2.0 compatible. No telemetry. The Gemini API and Google SDK are the provider's own, under Google's terms. The MCP client is MIT licensed, which is compatible.
* The same writing style for documents and replies: short sentences, no dashes in prose, plain words.
* Python, 4 spaces, type hints, and a short docstring on each module. Match the surrounding style.

## Building

* `build-local.sh` builds this repository and puts what it makes where local development takes it from, running no tests. `test-local.sh` runs its tests, against every part as built locally. OfficeBootstrap's `build-all.sh` runs them for every repository, in order, so how this repository builds and tests is decided here, in these two scripts.
* `./build-image.sh` builds `ghcr.io/officefloor/officeai-gemini:local`.
* `./run-image.sh` runs it with OfficeAssistant's Docker network, the AI home and `/work`. OfficeAssistant must be running, as it contains OfficeBuild's MCP server.
* `~/OfficeBootstrap/try.sh --local` starts both through OfficeBootstrap, once this image is built.
* Tests: `python3 -m venv .venv`, `.venv/bin/pip install -r requirements-dev.txt`, `.venv/bin/python -m pytest`. They use a stand in model and MCP server, so they need no Google account.
* CI is `.github/workflows/image.yml`. It builds and tests every push, publishing nothing to the registry. Only `.github/workflows/release.yml`, run by hand, publishes a version and `latest`. It releases the version in `VERSION`, or the version given for a minor or major release, tags the code itself, then moves `VERSION` to the next patch once its checks pass, with `.github/to-main.sh`, as `main` takes nothing else. Never push a `v*` tag by hand. Only releases are published to the registry: to try a change, build the image locally with `./build-image.sh`. Each build of `main` keeps its image as an artifact named with the version in `VERSION`, such as `officeai-gemini-0.1.1`, for 90 days, so OfficeBootstrap's end to end tests can use a version before it is released. Run the Image workflow by hand on `main` to build it again, skipping the tests for speed.
* Commit directly to `main`, only when asked.

## Status

The image implements interface version 1, with the Gemini API, OfficeBuild's MCP tools, a safe set of application file tools, its own browser and xpra display, and its own home folder.
It offers the free tier models, and keeps the person's chosen model.
It works in the application each session names, the project the person works on in OfficeAssistant.
OfficeAssistant's prompt area now uses this interface. Next is publishing the first image, and the AI container entry in OfficeBootstrap's published configuration.
