#!/usr/bin/env bash
#
# Builds the Gemini provider's image locally, tagged :local, for trying with
# OfficeBootstrap without publishing anything.
#
#   ./build-image.sh
#
# Uses Docker, or Podman when Docker is not installed. Set CONTAINER_ENGINE to choose.

set -euo pipefail
cd "$(dirname "$0")"

IMAGE="ghcr.io/officefloor/officeai-gemini:local"

ENGINE="${CONTAINER_ENGINE:-}"
if [[ -z "$ENGINE" ]]; then
	if command -v docker > /dev/null; then
		ENGINE=docker
	elif command -v podman > /dev/null; then
		ENGINE=podman
	else
		echo "Neither Docker nor Podman is installed." >&2
		exit 1
	fi
fi

"$ENGINE" build --tag "$IMAGE" .

echo
echo "Built $IMAGE"
echo "Start OfficeAssistant first, then: ./run-image.sh"
echo "Show the AI's window with: xpra attach tcp://127.0.0.1:14501"
