#!/usr/bin/env bash
#
# Builds OfficeAI_Gemini on this computer, as its image in the local container cache,
# ghcr.io/officefloor/officeai-gemini:local.
# Runs no tests: test-local.sh does.
#
# OfficeBootstrap's build-all.sh runs this for every repository, in order,
# then each test-local.sh. So this repository decides how it is built.

set -euo pipefail
cd "$(dirname "$0")"

./build-image.sh
