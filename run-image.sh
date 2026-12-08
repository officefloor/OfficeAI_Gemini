#!/usr/bin/env bash
#
# Runs the Gemini provider's image directly, as OfficeBootstrap does, without it.
#
#   ./run-image.sh           The image built locally by ./build-image.sh
#   ./run-image.sh 0.1.0     A published version
#
# OfficeAssistant must already be running, as it contains OfficeBuild's MCP
# server. Its container is named officeassistant.
#
# Then show the AI's browser: xpra attach tcp://127.0.0.1:14501
# Stop it with: docker stop officeassistant-ai

set -euo pipefail

TAG="${1:-local}"
IMAGE="ghcr.io/officefloor/officeai-gemini:$TAG"

ENGINE="${CONTAINER_ENGINE:-}"
if [[ -z "$ENGINE" ]]; then
	if command -v docker > /dev/null; then ENGINE=docker; else ENGINE=podman; fi
fi

NETWORK="officeassistant"
"$ENGINE" network create "$NETWORK" > /dev/null 2>&1 || true

# The AI keeps its sign in, settings and browser profile in its own home.
# The applications are shared with OfficeAssistant.
AI_HOME="$HOME/.officefloor/ai/gemini/home"
DEV="$HOME/.officefloor/dev"
mkdir -p "$AI_HOME" "$DEV"

# Replace any AI already running. Its home and work are kept.
"$ENGINE" rm --force officeassistant-ai > /dev/null 2>&1 || true

"$ENGINE" run --detach --name officeassistant-ai \
	--restart unless-stopped \
	--network "$NETWORK" \
	--publish 127.0.0.1:14501:14500 \
	--env "OFFICEBUILD_MCP_URL=http://officeassistant:7879/mcp" \
	--env "OFFICEASSISTANT_MCP_URL=http://officeassistant:7880/mcp" \
	--env "OFFICEASSISTANT_WORK=/work" \
	--env "OFFICEASSISTANT_AI_NAME=Gemini" \
	--volume "$AI_HOME:/home/assistant" \
	--volume "$DEV:/work" \
	"$IMAGE" > /dev/null

if ! "$ENGINE" container inspect officeassistant > /dev/null 2>&1; then
	echo "OfficeAssistant is not running. Start it with ~/OfficeAssistant/run-image.sh."
fi

echo "Gemini is starting. Show its window with: xpra attach tcp://127.0.0.1:14501"
echo "Stop it with: $ENGINE stop officeassistant-ai"
