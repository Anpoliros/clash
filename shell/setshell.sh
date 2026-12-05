#!/usr/bin/env bash
# 注册 clash 单入口函数，让 on/off 能影响当前 shell 的代理环境变量。
# 修改时间：2026-12-05 22:45:00 +08:00

set -euo pipefail

# #----路径定位----
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REGISTER_SHELL="both"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
REGISTER_RUNTIME="${CLASH_DIR:-$PROJECT_DIR/.runtime}"
if [ "${2:-}" = --shell ]; then REGISTER_SHELL="${3:-}"; fi
case "$REGISTER_SHELL" in both|zsh|bash) ;; *) echo "未知 shell：$REGISTER_SHELL" >&2; exit 1 ;; esac
CLASH_ENTRY="$SCRIPT_DIR/clash"

# #----注入配置----
BLOCK_START="#====Clash===="
BLOCK_END="#====Clash End===="
FUNCTION_BLOCK="$BLOCK_START
clash() {
    CLASH_DIR=\"$REGISTER_RUNTIME\" source \"$CLASH_ENTRY\" \"\$@\"
}
CLASH_QUIET=1 clash sync env
unset CLASH_QUIET
$BLOCK_END"

# 通过临时文件兼容 BSD/GNU sed，写回时保留 rc 文件及符号链接。
clear_block() {
    local file="$1" tmp_file
    tmp_file="$(mktemp "${file}.clash.XXXXXX")"
    sed "/$BLOCK_START/,/$BLOCK_END/d" "$file" > "$tmp_file"
    cat "$tmp_file" > "$file"
    rm -f "$tmp_file"
}

inject() {
    local file="$1"
    [ -f "$file" ] || : > "$file"
    clear_block "$file"
    printf '\n%s\n' "$FUNCTION_BLOCK" >> "$file"
    echo "Updated $file"
}

remove_block() {
    local file="$1"
    [ -f "$file" ] || return 0
    clear_block "$file"
    echo "Updated $file"
}

# #----主入口----
case "${1:-install}" in
    install)
        chmod +x "$CLASH_ENTRY"
        if [ "$REGISTER_SHELL" != bash ]; then inject "$HOME/.zshrc"; fi
        if [ "$REGISTER_SHELL" != zsh ]; then inject "$HOME/.bashrc"; fi
        if ! command -v python3 >/dev/null 2>&1; then
            echo "Warning: python3 not found. Install Python 3 before using clash."
        fi
        echo "Done. Reload your shell or run: source ~/.zshrc"
        ;;
    uninstall)
        remove_block "$HOME/.zshrc"
        remove_block "$HOME/.bashrc"
        echo "Removed clash shell function"
        ;;
    *)
        echo "Usage: $0 [install|uninstall]" >&2
        exit 1
        ;;
esac
