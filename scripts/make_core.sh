#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Lift and compile Yu-Gi-Oh! The Falsebound Kingdom (GYFEA4) with Nimbus Lifter 70c9e2c.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec python3 -IB "$REPO_ROOT/scripts/make_core.py" "$@"
