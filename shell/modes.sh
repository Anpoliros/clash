#!/usr/bin/env bash
# shell/sys/tun 模式切换：运行中热加载，成功后记录接管模式。
# 修改时间：2026-12-06 01:00:00 +08:00
switch_mode() {
    local desired="$1" previous
    shift
    previous="$(config_get tun-enabled)"
    if [ "$desired" = tun ]; then
        set_tun_enabled true || return 1
    else
        set_tun_enabled false || return 1
    fi
    if is_running; then
        reload_running_config || {
            set_tun_enabled "$previous" >/dev/null
            reload_running_config >/dev/null 2>&1
            return 1
        }
    else
        if [ "$desired" = tun ]; then start_tun; else start_normal; fi || return 1
    fi
    if [ "$desired" = sys ]; then
        system_proxy_cmd on "$@" || {
            set_tun_enabled "$previous" >/dev/null
            reload_running_config >/dev/null 2>&1
            return 1
        }
    else
        system_proxy_cmd off || {
            set_tun_enabled "$previous" >/dev/null
            reload_running_config >/dev/null 2>&1
            return 1
        }
    fi
    mkdir -p "$LOGS_DIR"
    printf '%s\n' "$desired" > "$LOGS_DIR/mode"
    if [ "$desired" = shell ]; then export_proxy_env; else unset_proxy_env; fi
    CLASH_ENV_SIGNATURE="$(proxy_env_signature)"
    register_proxy_env_hook
    info "clash mode: $desired"
}
