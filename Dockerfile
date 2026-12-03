# OfficeAI_Gemini: Gemini as OfficeAssistant's AI, with its own browser for
# sign in and its own home folder for the sign in and settings it keeps.
#
# Build with ./build-image.sh, which tags it ghcr.io/officefloor/officeai-gemini:local.

FROM python:3.12-slim-bookworm

LABEL org.opencontainers.image.title="OfficeAI Gemini" \
      org.opencontainers.image.description="Gemini as OfficeAssistant's AI, with its own browser and home folder" \
      org.opencontainers.image.source="https://github.com/officefloor/OfficeAI_Gemini" \
      org.opencontainers.image.licenses="Apache-2.0"

# xpra.org's own packages, pinned so the server matches the xpra clients
# OfficeBootstrap installs. Debian's own xpra is too old.
RUN apt-get update \
 && apt-get install --yes --no-install-recommends ca-certificates curl \
 && curl --fail --silent --show-error --location https://xpra.org/xpra.asc \
      --output /usr/share/keyrings/xpra.asc \
 && echo "deb [signed-by=/usr/share/keyrings/xpra.asc] https://xpra.org/dists bookworm main" \
      > /etc/apt/sources.list.d/xpra.list

# The browser and its display. Chromium is the open source browser Chrome is
# built on, so it runs and updates from Debian.
RUN apt-get update \
 && apt-get install --yes --no-install-recommends \
      ca-certificates \
      chromium \
      curl \
      fonts-liberation \
      fonts-noto-color-emoji \
      xpra=7.0-r0-1 \
      xpra-x11=7.0-r0-1 \
      xvfb \
 && rm -rf /var/lib/apt/lists/*

# A person of its own, never root, with its home for the sign in, the browser
# profile and settings. The home is mounted from the person's folder, so all of
# this survives a new image. The applications are shared with OfficeAssistant.
RUN useradd --uid 1000 --user-group --create-home --home-dir /home/assistant --shell /bin/bash assistant \
 && mkdir -p /home/assistant/.config /home/assistant/.officeai /work \
 && chown -R assistant:assistant /home/assistant /work

ENV HOME=/home/assistant \
    OFFICEASSISTANT_WORK=/work \
    OFFICEBUILD_MCP_URL=http://officeassistant:7879/mcp \
    OFFICEASSISTANT_AI_NAME=Gemini \
    OFFICEAI_MODEL=gemini-3.5-flash-lite \
    OFFICEAI_MODELS=gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite \
    OFFICEAI_BROWSER=/usr/local/bin/officeai-browser \
    PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY docker/officeai-start /usr/local/bin/officeai-start
COPY docker/officeai-browser /usr/local/bin/officeai-browser
COPY docker/officeai-window /usr/local/bin/officeai-window
RUN chmod 755 /usr/local/bin/officeai-start /usr/local/bin/officeai-browser /usr/local/bin/officeai-window

USER assistant

# 8080 is the agent interface, reached by OfficeAssistant over the Docker
# network and never published. 14500 is xpra, published as 14501 on the
# computer's own 127.0.0.1 only.
EXPOSE 8080 14500

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
	CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/status', timeout=3)"

ENTRYPOINT ["/usr/local/bin/officeai-start"]
