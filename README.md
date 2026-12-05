# clash v0.1.0

旧 Linux 稳定版的脱敏源码归档，来自 clashdev 的稳定提交 6111605；不包含私人订阅、历史归档、内核、Geo 数据或 Web 面板。新用户请使用 v0.2.0。

## 初始化

此版本不提供 init。需要 Python 3、Linux x86_64，以及 Rust 工具链以构建 TUI。

1. 从 Mihomo 官方 Releases 下载 Linux x86_64 内核，解压到 mihomo/mihomo-linux-amd64-v1 并赋予执行权限。
2. 编辑 mihomo/config.yaml：填入自己的订阅、secret、规则和机器相关设置。示例包含占位订阅与本地规则集引用，需要替换或移除。
3. 构建 cargo build --release --manifest-path tui/Cargo.toml，将 TUI 安装到 bin/clash-tui。
4. bash shell/setshell.sh install，然后 source ~/.zshrc（bash 使用 ~/.bashrc）。

## 使用

clash on 设置当前 shell 代理；clash tun 启用 TUN；clash off 停止；clash tui 打开界面；clash config 管理机场。使用 clash -h 查看帮助。

## 版本边界

保留旧实现及旧命令语义，不回填 v0.2.0 的初始化、系统代理和文本规则功能。此归档仅发布源码，不提供现代平台预编译包。

## 许可证

项目源码使用 MIT；ruamel.yaml 保留原许可证；Mihomo 是独立第三方程序。
