#!/usr/bin/env bash
#
# Tests OfficeAI_Gemini on this computer: its code, in a virtual environment of its own.
# Every repository is built first, with its build-local.sh, as OfficeBootstrap's
# build-all.sh does, so this tests against what was built here.

set -euo pipefail
cd "$(dirname "$0")"

if [[ ! -x .venv/bin/python ]]; then
	python3 -m venv .venv
	.venv/bin/pip install --quiet -r requirements-dev.txt
fi
.venv/bin/python -m pytest -q
