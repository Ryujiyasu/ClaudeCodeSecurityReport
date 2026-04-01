#!/usr/bin/env bash
# Fetch a target Claude Code package for auditing
# Usage: ./fetch-target.sh <npm-package-or-tarball-url> [name]
#
# Examples:
#   ./fetch-target.sh https://example.com/modified-claude.tgz suspicious-fork
#   ./fetch-target.sh some-npm-package-name fork1

set -euo pipefail

SOURCE="${1:?Usage: $0 <npm-package-or-tarball-url> [name]}"
NAME="${2:-target-$(date +%s)}"
TARGETS_DIR="$(dirname "$0")/../targets"

mkdir -p "$TARGETS_DIR/$NAME"
cd "$TARGETS_DIR/$NAME"

if [[ "$SOURCE" == http* ]]; then
    echo "[*] Downloading from URL: $SOURCE"
    curl -fsSL "$SOURCE" -o package.tgz
    tar xzf package.tgz
    echo "[*] Extracted to $TARGETS_DIR/$NAME/"
elif [[ "$SOURCE" == *.tgz || "$SOURCE" == *.tar.gz ]]; then
    echo "[*] Extracting local tarball: $SOURCE"
    tar xzf "$SOURCE"
    echo "[*] Extracted to $TARGETS_DIR/$NAME/"
else
    echo "[*] Fetching npm package: $SOURCE"
    npm pack "$SOURCE" 2>&1
    tar xzf *.tgz
    echo "[*] Extracted to $TARGETS_DIR/$NAME/"
fi

ls -la "$TARGETS_DIR/$NAME/"
echo "[*] Ready for audit. Run: ../scripts/audit.sh $TARGETS_DIR/$NAME/package"
