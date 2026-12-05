#!/usr/bin/env bash
# CLI 帮助与同步入口；由 shell/clash 加载。修改时间：2026-12-06 02:30:00 +08:00
usage() {
    cat <<'EOF'
用法：
  clash init          初始化运行目录、下载组件并注册 shell
  clash on            启动到默认模式
  clash shell         启动/切换到环境变量模式
  clash sys           启动/切换到系统代理模式
  clash tun           启动/切换到虚拟网卡模式
  clash off           关闭
  clash status        显示状态

  clash log           展示实时日志
  clash sync          同步状态、配置和规则
  clash tui           启动 TUI
  clash providers     配置机场

模式说明：
  环境变量模式：为当前 shell 注入代理环境变量。
  系统代理模式：设置桌面系统代理，供遵循该设置的应用使用。
  虚拟网卡模式：通过 TUN 和路由接管本机流量，排除地址除外。

clash --version 显示项目版本及开发验证内核。
在子命令中使用 -h/--help 获取更多用法。
EOF
}
command_help() {
    case "$1" in
        on) echo '用法：clash on'; echo '进入默认模式，由 CLASH_DEFAULT_MODE 指定 shell/sys/tun，默认 shell。' ;;
        shell|tun) echo "用法：clash $1"; echo '启动或直接切换模式，无需先执行 off。' ;;
        sys) echo '用法：clash sys [--service 网络服务名]'; echo '进入系统代理模式；macOS 可指定网络服务，默认所有已启用服务。' ;;
        off) echo '用法：clash off'; echo '恢复本工具保存的系统代理设置，关闭内核并清理当前 shell 代理环境。' ;;
        status) echo '用法：clash status'; echo '显示内核状态、配置路径和当前 shell 代理环境。' ;;
        log) echo '用法：clash log [--error]'; echo '默认跟随最新运行日志；--error 输出错误历史。' ;;
        sync) cat <<'EOF'
用法：
  clash sync          编译规则、热加载运行配置并同步当前 shell 环境
  clash sync env      仅同步当前 shell 代理环境
  clash sync rules    编译 .rules，内核运行时热加载配置
  clash sync config   热加载现有 config.yaml

不会启动或停止内核；规则校验失败时保留原运行配置。
机场订阅更新使用 clash providers cache-update。
EOF
        ;;
    esac
}
sync_cmd() {
    local part="${1:-all}"
    case "$part" in
        -h|--help|help) command_help sync ;;
        env) sync_env; register_proxy_env_hook ;;
        rules) with_state_lock sync_rules ;;
        config) with_state_lock reload_running_config ;;
        all) with_state_lock sync_rules && sync_env && register_proxy_env_hook ;;
        *) command_help sync; return 1 ;;
    esac
}
sync_rules() {
    compile_text_rules && reload_running_config
}
