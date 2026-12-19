# OfficeAI_Gemini

Gemini as OfficeAssistant's AI, in its own Docker image.

Public repository: https://github.com/officefloor/OfficeAI_Gemini. Licence: Apache 2.0.

## Why

AI is taking over much of the work junior developers once learned on, so fewer of them get the chance to gain experience.
AI also brings down what custom software costs to build.
OfficeAssistant aims to make custom software affordable for small businesses, a market that could rarely pay for it before.
A bigger market means more work where junior developers can help small businesses with their IT, and gain experience doing it.

## What it is

OfficeAssistant runs as two containers on the person's computer:

* `officeassistant`, from [OfficeAssistant](https://github.com/officefloor/OfficeAssistant), holding the web interface, OfficeBuild's MCP server and the tools that build the applications.
* `officeassistant-ai`, from this repository, holding Gemini.

This image implements OfficeAssistant's AI interface, [docs/ai-interface.md](https://github.com/officefloor/OfficeAssistant/blob/main/docs/ai-interface.md). It runs Gemini through Google's Gemini API, in Python. The agent loop, the file tools and the bridge to OfficeBuild's MCP tools and OfficeAssistant's web window are in this image.

The image is `ghcr.io/officefloor/officeai-gemini`.

## Free tier

Google AI Studio gives a free API key without billing. The free tier covers Flash and Flash-Lite models, which is enough to try OfficeAssistant.

Google may use free tier content to improve its products. For customer data, use a paid key. The sign in page says this plainly.

The image asks Gemini which models the key can use. It offers the configured free models first, and the other conversation models when Google renames them. The models are not shown on OfficeAssistant's main page. The person sees them only behind the AI Agent icon.

## What Gemini may do

* Read and change the application in `/work`, through the image's own file tools.
* Use OfficeBuild's MCP tools to build and check the application.
* Ask the person questions.
* Read the files the person gives, through OfficeAssistant's `examples.read`. Gemini is given a PDF or an image as the file itself, a text file as its text, and an `.xlsx` or `.ods` spreadsheet as the text of each sheet, its cells split by tabs, as Gemini reads no spreadsheet. The image turns a spreadsheet into text with Python's own library only. Any other kind, such as a Word document or an old `.xls`, is not read, and Gemini is told to ask the person for a PDF, an `.xlsx` or a `.csv`.

It may not deploy or remove an application, or add users. Those tools are never given to Gemini. Deploying is a button the person presses in OfficeAssistant. The container is the sandbox: it sees only its own home folder and `/work`.

Every file tool resolves the path first. A link inside the application cannot reach the AI's own home. Files that usually hold secrets, such as `.env`, keys and credentials, are refused. OfficeBuild gives the person its own page for those.

The application's guide, `AGENTS.md` at its root, is read once as each session starts, and given to Gemini with its instructions for the whole session. So it is never read again in it, and the instructions stay the same, which Gemini can cache. OfficeAssistant starts a new session for each stage of a change, whose guide differs.

The MCP server is OfficeBuild's, in OfficeAssistant's container. This image has no MCP server of its own.

## The person's folders

| Folder on the computer | In the container | Holds |
| --- | --- | --- |
| `~/.officefloor/ai/gemini/home` | `/home/assistant` | The API key, settings and browser profile. Kept when a new image replaces the container |
| `~/.officefloor/dev` | `/work` | The applications, shared with OfficeAssistant |

The AI's home is separate from OfficeAssistant's, so its sign in and settings do not mix with the person's.

## The browser

The image has Chromium and xpra, the same as OfficeAssistant. The person's own screen shows the AI's browser through an xpra client.

| Port | Holds |
| --- | --- |
| `8080` | The AI interface, on the Docker network only. Never published |
| `14500` | xpra inside the image. OfficeBootstrap publishes it as `127.0.0.1:14501` |

The browser profile is in the AI's home folder, so the Google sign in and any service sign ins survive a new image.

No AI window opens by itself.
OfficeAssistant shows whether Gemini is signed in, with its own AI Agent name and icon, "Powered by Gemini".
Its single sign in button calls `POST /api/signin`.
This image then opens its sign in browser.
OfficeAssistant never opens or proxies the sign in page, and never handles the credentials.

## Signing in

The sign in page opens in the AI's browser. It explains the free tier and links to Google AI Studio.
The person signs in to Google, creates an API key, and pastes it into the page.
The key is checked with Gemini, then kept in the AI's home folder with permissions `600`.
It is never shown to the model and never written to a log.
The person can replace it later with Use a different API key.

## The interface

The image implements interface version 1:

| Endpoint | Does |
| --- | --- |
| `GET /api/status` | Whether Gemini is ready, with its name, models and API key sign in |
| `POST /api/signin` | Opens the API key page in Gemini's own browser |
| `POST /api/model` | Changes the model, for new and running sessions |
| `POST /api/sessions` | Starts a session |
| `POST /api/sessions/{id}/messages` | Sends what the person said |
| `GET /api/sessions/{id}/events` | Server sent events: `message`, `tool`, `question`, `done`, `error` |
| `POST /api/sessions/{id}/answers` | Answers a question |
| `DELETE /api/sessions/{id}` | Ends the session |

It works in the application each session names, the project the person works on. OfficeAssistant starts OfficeBuild's MCP server again in that project whenever the person chooses another, and starts a new session.

The API takes JSON requests, and refuses any request with an `Origin` header with `403`. OfficeAssistant calls from its server, so sends none. This stops a web site the AI's browser visits from driving the AI. The sign in page is the only form post, and it refuses a post from another web site.

An error answers a bare status with no body: `400` for a missing or invalid value, `404` for an unknown session or question, `409` for a message while Gemini is not signed in, and `415` for a body that is not JSON.
A turn that fails sends the `error` event with only a `reason`, such as `busy` or `signed_out`. OfficeAssistant chooses every word the person sees.
Gemini's `429` is a rate or a free tier quota, worded alike, so both are `busy`.

## Settings

| Setting | Meaning |
| --- | --- |
| `OFFICEBUILD_MCP_URL` | OfficeBuild's MCP server, such as `http://officeassistant:7879/mcp` |
| `OFFICEASSISTANT_MCP_URL` | OfficeAssistant's own MCP server, with the web window, such as `http://officeassistant:7880/mcp`. Without it, the AI has no web window |
| `OFFICEASSISTANT_WORK` | The work folder, `/work` |
| `OFFICEASSISTANT_AI_NAME` | The name the person sees, `Gemini` |
| `OFFICEAI_MODEL` | The default model, `gemini-3.8-flash` until the person chooses another |
| `OFFICEAI_MODELS` | The free models offered first, comma separated |
| `OFFICEAI_BROWSER` | The browser program for the sign in page |
| `OFFICEAI_LOG_LEVEL` | `INFO` by default |
| `HOME` | The AI's home, `/home/assistant` |

There is no environment setting for the API key. It is only read from the AI's home folder, so a key on the machine running the container cannot be used by accident.

## Building and running locally

Build OfficeAssistant first, as it contains OfficeBuild's MCP server:

```bash
~/OfficeAssistant/build-image.sh
```

Then build this image:

```bash
./build-image.sh
```

OfficeBootstrap starts both from its configuration. For the local images:

```bash
~/OfficeBootstrap/try.sh --local
```

Or run this image directly, with OfficeAssistant already running:

```bash
./run-image.sh
xpra attach tcp://127.0.0.1:14501
```

## Testing

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The tests use a stand in model and a stand in MCP server, so they need no Google account and no model. They cover the interface, the events, the sign in page, the model list, the file tools and the agent's limits.

## What is in this repository

| Path | Holds |
| --- | --- |
| `src/officeai_gemini` | The Python server implementing the interface |
| `tests` | Tests, with stand in models |
| `docker/officeai-start` | Starts the server and the xpra server |
| `docker/officeai-browser` | Opens a page in the AI's browser on the xpra display |
| `docker/officeai-window` | Opens the sign in page when OfficeAssistant asks |
| `Dockerfile` | The image, with Chromium and xpra |
| `docs` | The interface is described in OfficeAssistant's repository |
| `.github/workflows/image.yml` | Builds and tests every push and pull request. A build of `main` keeps its image as an artifact, such as `officeai-gemini-0.1.1`, for OfficeBootstrap's end to end tests. Run it by hand on `main` to build the artifact again. To try a change on your computer, build the image locally with `./build-image.sh` |
| `.github/workflows/release.yml` | Run by hand. Publishes the version in `VERSION` as that version and `latest`, tags it, and moves `VERSION` to the next patch. Takes a version for a minor or major release |
| `VERSION` | The version in development, which the next release publishes |

## Status

The image implements interface version 1, with the Gemini API, OfficeBuild's MCP tools, a safe set of application file tools, its own browser and xpra display, and its own home folder. It offers the free tier models and keeps the person's chosen model.

OfficeAssistant's prompt area now uses this interface. Next is publishing the first image and adding it to OfficeBootstrap's published configuration.
