#!/usr/bin/env bash
# Update an AEGIS unit to the latest version from GitHub, keeping operator data.
#
#   cd ~/aegis-os && ./scripts/update.sh
#
# Journal, inventory, comms, nav, and settings are operator files and are kept.
# Older versions tracked state/operator.json in git; it is preserved across the
# update that stops tracking it.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

STATE_FILE="state/operator.json"
SAVED=""
if [ -f "$STATE_FILE" ]; then
  SAVED="$(mktemp)"
  cp "$STATE_FILE" "$SAVED"
  if git ls-files --error-unmatch "$STATE_FILE" >/dev/null 2>&1; then
    git checkout -- "$STATE_FILE"
  fi
fi

echo "== Fetching updates"
if ! git pull --ff-only; then
  echo "Update stopped: local changes conflict with the new version." >&2
  echo "Run 'git status' to see them. Operator data was not touched." >&2
  [ -n "$SAVED" ] && cp "$SAVED" "$STATE_FILE"
  exit 1
fi

if [ -n "$SAVED" ]; then
  mkdir -p state
  cp "$SAVED" "$STATE_FILE"
  rm -f "$SAVED"
fi

echo "== Updating Python packages"
"$REPO_DIR/.venv/bin/pip" install -q -e "$REPO_DIR"

echo "== Now running $(cat VERSION)"
if systemctl is-enabled aegis-console.service >/dev/null 2>&1; then
  echo "Restart AEGIS with: sudo systemctl restart aegis-console"
fi
