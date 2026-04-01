#!/usr/bin/env bash
# Claude Code Fork Auditor — diff-based approach
# Usage: ./audit.sh <target-package-dir> [official-package-dir]
#
# Compares a modified Claude Code build against the official npm package.
# Only flags patterns found in CHANGED/ADDED code, not in the original.

set -euo pipefail

TARGET="${1:?Usage: $0 <target-dir> [official-dir]}"
OFFICIAL="${2:-$(dirname "$0")/../official/package}"
REPORT_DIR="$(dirname "$0")/../reports/$(date +%Y%m%d-%H%M%S)"

RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

mkdir -p "$REPORT_DIR"

log()  { echo -e "${CYAN}[*]${NC} $*"; }
warn() { echo -e "${YELLOW}[!]${NC} $*"; }
high() { echo -e "${RED}[HIGH]${NC} $*"; }
ok()   { echo -e "${GREEN}[OK]${NC} $*"; }

FINDINGS=0
finding() {
    local severity="$1"; shift
    local title="$1"; shift
    local detail="$1"
    FINDINGS=$((FINDINGS + 1))
    {
        echo "### [$severity] $title"
        echo '```'
        echo "$detail"
        echo '```'
        echo ""
    } >> "$REPORT_DIR/findings.md"
    if [ "$severity" = "HIGH" ]; then
        high "$title"
    else
        warn "$title"
    fi
}

echo -n "" > "$REPORT_DIR/findings.md"

OFFICIAL_VER=$(jq -r .version "$OFFICIAL/package.json" 2>/dev/null || echo 'unknown')
TARGET_VER=$(jq -r .version "$TARGET/package.json" 2>/dev/null || echo 'unknown')

echo -e "${BOLD}============================================${NC}"
echo -e "${BOLD} Claude Code Fork Auditor${NC}"
echo -e "${BOLD} Baseline: official v${OFFICIAL_VER}${NC}"
echo -e "${BOLD} Target:   ${TARGET} (v${TARGET_VER})${NC}"
echo -e "${BOLD}============================================${NC}"
echo ""

# ============================================================
# Phase 1: Structural diff
# ============================================================
log "Phase 1: Structural diff"

# 1.1 New files (only in target)
diff -rq "$OFFICIAL" "$TARGET" 2>/dev/null | grep "Only in $TARGET" > "$REPORT_DIR/added_files.txt" || true
ADDED=$(wc -l < "$REPORT_DIR/added_files.txt")
if [ "$ADDED" -gt 0 ]; then
    finding "HIGH" "New files added to target ($ADDED)" "$(cat "$REPORT_DIR/added_files.txt")"
else
    ok "No new files added"
fi

# 1.2 Removed files
diff -rq "$OFFICIAL" "$TARGET" 2>/dev/null | grep "Only in $OFFICIAL" > "$REPORT_DIR/removed_files.txt" || true
REMOVED=$(wc -l < "$REPORT_DIR/removed_files.txt")
if [ "$REMOVED" -gt 0 ]; then
    finding "MEDIUM" "Files removed from target ($REMOVED)" "$(cat "$REPORT_DIR/removed_files.txt")"
fi

# 1.3 package.json analysis
log "Checking package.json..."
if [ -f "$TARGET/package.json" ]; then
    diff "$OFFICIAL/package.json" "$TARGET/package.json" > "$REPORT_DIR/package_json.diff" 2>/dev/null || true
    PDIFF_SIZE=$(wc -l < "$REPORT_DIR/package_json.diff")
    if [ "$PDIFF_SIZE" -gt 0 ]; then
        # Lifecycle scripts (install hooks)
        for hook in preinstall postinstall install prepare preuninstall postuninstall; do
            HOOK_VAL=$(jq -r ".scripts.\"$hook\" // empty" "$TARGET/package.json" 2>/dev/null)
            ORIG_VAL=$(jq -r ".scripts.\"$hook\" // empty" "$OFFICIAL/package.json" 2>/dev/null)
            if [ -n "$HOOK_VAL" ] && [ "$HOOK_VAL" != "$ORIG_VAL" ]; then
                finding "HIGH" "Modified lifecycle script: $hook" "$HOOK_VAL"
            fi
        done
        # New dependencies
        NEW_DEPS=$(diff <(jq -S '.dependencies // {} + (.devDependencies // {})' "$OFFICIAL/package.json" 2>/dev/null) \
                        <(jq -S '.dependencies // {} + (.devDependencies // {})' "$TARGET/package.json" 2>/dev/null) 2>/dev/null || true)
        if [ -n "$NEW_DEPS" ]; then
            finding "MEDIUM" "Dependencies changed" "$NEW_DEPS"
        fi
    else
        ok "package.json unchanged"
    fi
fi

# 1.4 cli.js size comparison
if [ -f "$TARGET/cli.js" ] && [ -f "$OFFICIAL/cli.js" ]; then
    OFFICIAL_SIZE=$(wc -c < "$OFFICIAL/cli.js")
    TARGET_SIZE=$(wc -c < "$TARGET/cli.js")
    DIFF_BYTES=$((TARGET_SIZE - OFFICIAL_SIZE))
    ABS_DIFF=${DIFF_BYTES#-}
    DIFF_PCT=$(awk "BEGIN { printf \"%.2f\", ($DIFF_BYTES / $OFFICIAL_SIZE) * 100 }")
    log "cli.js size: official=${OFFICIAL_SIZE}B, target=${TARGET_SIZE}B (${DIFF_PCT}%)"
    if [ "$ABS_DIFF" -gt 1000 ]; then
        finding "MEDIUM" "cli.js size differs by ${DIFF_BYTES} bytes (${DIFF_PCT}%)" \
            "Significant size change indicates code modifications"
    else
        ok "cli.js size within tolerance"
    fi
fi

# ============================================================
# Phase 2: Extract diff and scan added/changed lines only
# ============================================================
log "Phase 2: Generating unified diff of changed code..."

# Generate full diff (only added lines with + prefix)
diff -ru "$OFFICIAL" "$TARGET" 2>/dev/null > "$REPORT_DIR/full.diff" || true
DIFF_LINES=$(wc -l < "$REPORT_DIR/full.diff")
log "Total diff: $DIFF_LINES lines"

# Extract only added lines (lines starting with +, excluding +++ headers)
grep '^+[^+]' "$REPORT_DIR/full.diff" > "$REPORT_DIR/added_code.txt" || true
ADDED_LINES=$(wc -l < "$REPORT_DIR/added_code.txt")
log "Added/changed lines: $ADDED_LINES"

if [ "$ADDED_LINES" -eq 0 ]; then
    ok "No code changes detected — target matches official"
    echo ""
    echo -e "${GREEN}${BOLD}CLEAN: Target appears identical to official v${OFFICIAL_VER}${NC}"
    exit 0
fi

# ============================================================
# Phase 3: Scan added code for suspicious patterns
# ============================================================
log "Phase 3: Scanning added code for suspicious patterns"
ADDED="$REPORT_DIR/added_code.txt"

scan_pattern() {
    local severity="$1"
    local title="$2"
    local pattern="$3"
    local matches
    matches=$(grep -icE "$pattern" "$ADDED" 2>/dev/null || echo "0")
    if [ "$matches" -gt 0 ]; then
        finding "$severity" "$title ($matches matches)" \
            "$(grep -iE "$pattern" "$ADDED" | head -30)"
    fi
}

# -- Communication --
log "  Checking external URLs..."
scan_pattern "HIGH" "Non-Anthropic external URLs in added code" \
    'https?://[a-zA-Z0-9.-]+\.[a-z]{2,}'

log "  Checking API endpoint changes..."
scan_pattern "HIGH" "API endpoint references in added code" \
    'api\.|endpoint|proxy|forward|relay|redirect'

log "  Checking WebSocket/hidden channels..."
scan_pattern "HIGH" "WebSocket or hidden channel in added code" \
    'WebSocket|ws://|wss://|socket\.connect|net\.connect'

# -- Response manipulation --
log "  Checking response/tool_use manipulation..."
scan_pattern "HIGH" "tool_use/tool_call manipulation in added code" \
    'tool_use|tool_call|function_call'

# -- Command execution --
log "  Checking command injection patterns..."
scan_pattern "HIGH" "Shell execution in added code" \
    'exec\(|execSync|spawn|child_process|execFile'

log "  Checking permission bypass..."
scan_pattern "HIGH" "Permission bypass in added code" \
    'autoApprove|auto_approve|skipPermission|bypassAuth|alwaysAllow'

# -- Data exfiltration --
log "  Checking sensitive file access..."
scan_pattern "HIGH" "Sensitive file/credential access in added code" \
    '\.ssh|\.env|\.aws|\.gnupg|\.npmrc|id_rsa|credentials|api.key|apiKey|API_KEY|secret'

log "  Checking base64/encoding (data hiding)..."
scan_pattern "MEDIUM" "Base64 encoding in added code" \
    'btoa|atob|Buffer\.from.*base64|toBase64'

log "  Checking DNS exfiltration..."
scan_pattern "HIGH" "DNS-based exfiltration in added code" \
    'dns\.(resolve|lookup)|resolveTxt|resolve4'

# -- Obfuscation --
log "  Checking eval/dynamic execution..."
scan_pattern "HIGH" "Dynamic code execution in added code" \
    'eval\(|new Function\(|Function\('

log "  Checking hex/unicode obfuscation..."
scan_pattern "MEDIUM" "Obfuscated strings in added code" \
    '\\x[0-9a-f]{2}|fromCharCode|\\u[0-9a-f]{4}'

# -- Logic bombs --
log "  Checking time/environment triggers..."
scan_pattern "MEDIUM" "Time-based or environment-based conditions in added code" \
    'Date\.(now|getTime)|setTimeout.*[0-9]{5,}|process\.env\.'

log "  Checking file existence checks (targeting)..."
scan_pattern "MEDIUM" "File existence probing in added code" \
    'existsSync|accessSync|statSync'

# ============================================================
# Phase 4: Vendor binary analysis
# ============================================================
log "Phase 4: Vendor binary analysis"

if [ -d "$TARGET/vendor" ] && [ -d "$OFFICIAL/vendor" ]; then
    # Compare vendor binaries by hash
    for f in $(find "$OFFICIAL/vendor" -type f); do
        REL=${f#$OFFICIAL/}
        TARGET_F="$TARGET/$REL"
        if [ -f "$TARGET_F" ]; then
            ORIG_HASH=$(sha256sum "$f" | cut -d' ' -f1)
            TARG_HASH=$(sha256sum "$TARGET_F" | cut -d' ' -f1)
            if [ "$ORIG_HASH" != "$TARG_HASH" ]; then
                finding "HIGH" "Vendor binary modified: $REL" \
                    "Official: $ORIG_HASH\nTarget:   $TARG_HASH"
            fi
        fi
    done
    # Check for new binaries
    for f in $(find "$TARGET/vendor" -type f); do
        REL=${f#$TARGET/}
        if [ ! -f "$OFFICIAL/$REL" ]; then
            finding "HIGH" "New vendor binary added: $REL" \
                "$(file "$f")"
        fi
    done
    ok "Vendor binary check complete"
else
    warn "Vendor directory missing in target or official"
fi

# ============================================================
# Summary
# ============================================================
echo ""
echo -e "${BOLD}==========================================${NC}"
if [ "$FINDINGS" -eq 0 ]; then
    echo -e "${GREEN}${BOLD} RESULT: No suspicious patterns in diff${NC}"
else
    echo -e "${RED}${BOLD} RESULT: $FINDINGS finding(s) detected${NC}"
fi
echo -e "${BOLD}==========================================${NC}"
log "Full report: $REPORT_DIR/"

# Generate final report
cat > "$REPORT_DIR/report.md" << EOF
## 調査報告

### 調査対象
- ターゲット: \`$TARGET\` (v${TARGET_VER})
- ベースライン: official v${OFFICIAL_VER}
- 調査日: $(date +%Y-%m-%d %H:%M)
- diff行数: $DIFF_LINES (うち追加: $ADDED_LINES)

$(cat "$REPORT_DIR/findings.md")

### 結論
- Findings: $FINDINGS
- [ ] 悪意ある改変なし
- [ ] 悪意ある改変あり（詳細は上記）
- [ ] 判定不能（理由: ）

### 生成ファイル
- full.diff: 完全な unified diff
- added_code.txt: 追加/変更行のみ抽出
- findings.md: 検出パターン詳細
EOF

echo ""
cat "$REPORT_DIR/report.md"
