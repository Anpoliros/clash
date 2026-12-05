# clash

<!-- 项目使用入口与目录说明。修改时间：2026-07-28 18:15:12 +08:00 -->

## Quick Start
```sh
./shell/setup.sh
```
```sh
clash config add {name} -u '{url}'
```
```sh
clash on
```
注意
- 如果你的系统中"clash"已经在PATH或alias中，你只需修改setup.sh中注入的函数名，即可避免冲突。


## shell支持
注册
```sh
./setup.sh
```

使用
```sh
clash                    # 简要运行状态
clash status             # 详细状态
clash on                 # normal 模式启动，并注入当前 shell 的代理环境变量
clash tun                # TUN 模式启动，保留交互式 sudo 验证
clash off                # 关闭 mihomo，并清理当前 shell 的代理环境变量
clash env                # 按当前运行状态同步当前 shell 的代理环境变量
clash log                # 使用 less +F 动态查看最近一次运行日志
clash config add kitty -u 'https://example.com/sub'
clash config add local -f ~/Downloads/local.yaml
clash config set-url kitty -u 'https://example.com/new-sub'
clash config rm kitty
clash config ls
clash config cache-update
clash config cache-clean
```

`clash on` 会把 `config.yaml` 中的 `tun.enable` 写为 `false`，`clash tun` 会写为 `true`，因此可以交叉使用 normal 和 TUN 模式。

`setshell.sh` 会为 zsh 和 bash 注册提示符同步钩子。`clash on` 导入代理环境变量后，`config.yaml` 或 PID 状态发生变化会在下一个提示符自动同步；配置未变化时不会重复解析 YAML。

配置读取和修改由项目内置的 Python 工具完成，不依赖系统中的 `yq` 或额外 Python 包。运行环境只需要 Python 3.7+；round-trip YAML 依赖已经固定版本并放在 `shell/vendor/` 中。更新会先写入同目录临时文件，通过结构校验和可用的 mihomo `-t` 校验后再备份、原子替换，因此失败不会留下半份配置。

`clash config add` 写入成功后，如果检测到本目录的 mihomo 正在运行，会通过 external-controller 热加载配置，不会停止或重启服务；该步骤需要 `curl`。

`config add` 使用位置参数作为 Provider 名称，`-u` 添加 HTTP 订阅，`-f` 将本地文件原子复制到托管路径；未指定 `-p` 时统一使用 `./providers/{name}.yaml`。`config set-url` 只修改已有 HTTP Provider 的订阅链接。

`config ls` 会在 mihomo 运行时读取 Provider API，订阅信息只显示余额和到期日期；内核未运行或订阅未提供相关信息时显示 `remain - expire -`。

`config cache-update [名称 ...]` 通过运行中 Mihomo 的 Provider API 更新全部或指定的 HTTP Provider。`config cache-clean` 不直接删除文件，而是把 HTTP 缓存及孤立文件移动到 `logs/providers/providers_时间戳/`；仍被 File Provider 引用的文件会保留。

每次启动都会在 `logs/mihomo/` 创建独立的运行日志，`current.log` 始终指向最近一次运行。配置变更前的备份保存在 `logs/backup/`，不会由缓存清理命令删除。

## webui
访问`localhost:9090/ui`


## 目录结构
```sh
clash
├── logs                     # 运行日志、配置备份和安全归档
├── cache.db
├── config.yaml               # 主配置文件
├── Country.mmdb
├── GeoIP.dat
├── geosite.dat
├── mihomo-linux-amd64-v1     # 内核
├── providers                 # 订阅文件缓存
│   ├── ikuuu.yaml
│   └── kitty.yaml
├── ui                        # 管理面板
└── shell
    ├── clash                 # 单入口：启停、状态、日志、订阅配置
    ├── config.py             # round-trip YAML 配置管理与原子更新
    ├── provider_file.py      # File Provider 原子导入与失败回滚
    ├── provider_cache.py     # HTTP Provider 更新和缓存安全归档
    ├── vendor                # 内置的固定版本 Python YAML 依赖
    ├── tests                 # 隔离配置 fixture 与回归测试
    └── setshell.sh           # 向 zshrc/bashrc 注入 clash 函数
```

## macOS 本地构建

<!-- macOS 适配说明，修改时间：2026-12-05 22:45:00 +08:00 -->

Apple Silicon 使用官方 `mihomo-darwin-arm64` 内核，Intel Mac 使用
`mihomo-darwin-amd64`，文件放在 mihomo 工作目录中；也可用 `CLASH_BIN`
指定路径。官方发布包的文件名包含版本号，解压后需改为上述名称并赋予执行权限。

```sh
cd ~/base/clash
cargo build --release --manifest-path tui/Cargo.toml
mkdir -p bin
cp tui/target/release/clash-tui bin/clash-tui
bash shell/setshell.sh install
```

使用内存盘 Rust 环境时，可设置：

```sh
export CARGO_HOME=/Volumes/midipnp-build/cargo
export RUSTUP_HOME=/Volumes/midipnp-build/rustup
export CARGO_TARGET_DIR=/Volumes/midipnp-build/target/clash
export PATH="$HOME/.cargo/bin:$PATH"
bash shell/clash tui --build
```

`clash tui --build` 支持绝对路径的 `CARGO_TARGET_DIR`。`tui --download`
仍是 Linux 发布包占位脚本，当前 macOS 使用源码构建。

Shell 注册兼容 BSD sed，日志时间和配置变更检测兼容 BSD stat。
TUI 使用 POSIX 信号 0 检查 PID，支持 Linux 和 macOS。

macOS TUN 设备名需以 `utun` 开头，`auto-redirect` 仅 Linux 支持；迁移前
检查自己的 `tun` 配置。现有配置中的 `exclude-uid: [996]` 属于 Linux 用户规则，
迁移到 macOS 时需要移除或重新设计排除方式。TUN 需要 sudo。项目内核验证使用
`shell/tests/` 隔离目录；不停止或重启已有服务。

参考：[官方发行包](https://github.com/MetaCubeX/mihomo/releases)、
[TUN 配置](https://wiki.metacubex.one/config/inbound/tun/)。

## 迁移订阅与 Shadowrocket 规则

<!-- 修改时间：2026-12-05 23:25:00 +08:00 -->

复制 Provider 的 YAML 缓存只会带上节点，流量和到期时间来自订阅服务器的
`subscription-userinfo` 响应头。迁移后如果 `remain/expire` 显示 `-`，在内核运行时
执行 `clash config cache-update`，让内核重新获取并保存订阅信息；更新失败的 Provider
可以单独重试。无需切换代理模式或重启服务。

Shadowrocket 当前配置文件名可从其共享容器偏好中的
`group.com.liguangming.CurrentRuleFileName` 读取；原始配置数据库位于应用容器的
`Data/Documents/Databases/`。使用只读导出工具：

```sh
python3 shell/import_shadowrocket.py /path/to/current.db --output logs/shadowrocket-export.yaml
```

工具按 `created` 降序保留规则优先级，将 `PROXY` 映射到 `节点选择`，
`FINAL` 转为 `MATCH`，并规范化 CIDR 网段。导出文件包括 `rules`、`hosts` 和
`unsupported`。User-Agent 匹配及 URL rewrite 保留在 `unsupported`，需要另行处理。
导出后先在 `shell/tests/` 的隔离目录中校验，再备份并写入本地配置、通过 controller
热加载。工具本身只导出，不修改 Shadowrocket 或启停代理。

导入后希望在 TUI 的 Rules 页管理时，导出为连续策略分组：

```sh
python3 shell/import_shadowrocket.py /path/to/current.db \
  --output logs/shadowrocket-export.yaml --tui-rules-dir shell/tests/.macos-import/rules
```

导出目录的父目录应先创建；最终规则文件需安装到 mihomo 工作目录的 `rules/`。
将导出的 `rule-providers` 合并到主配置、替换 `rules` 后，隔离校验并热加载。
分组使用 `sr-001-direct`、`sr-002-proxy` 等名称，只合并连续且目标相同的规则，
保留原匹配顺序及 `no-resolve`。末尾 `MATCH` 留在主配置。
TUI 当前只在打开时读取规则分组，外部更新配置后需退出并重新执行 `clash tui`。

## 系统代理

<!-- 修改时间：2026-12-05 23:50:00 +08:00 -->

```sh
clash sys                         # 启用系统 HTTP/HTTPS 及可用的 SOCKS 代理
clash sys on --service Wi-Fi       # macOS：只配置指定网络服务
clash sys status                   # 读取当前系统代理
clash sys off                      # 恢复首次启用前保存的设置
```

支持 macOS 的 `networksetup` 与 Linux GNOME/Ubuntu 的 `gsettings`。
macOS 默认配置所有已启用的网络服务，写入时由 `sudo` 验证权限；
Linux 写入当前用户的 GNOME 桌面设置，SSH 下可使用该用户已有的会话总线。
KDE 和没有桌面代理设置的 Linux 暂不支持。

`sys` 使用现有内核配置中的 `mixed-port` 或 HTTP/SOCKS 端口，启用前检查 HTTP
端口可连接；它不启动、停止内核，也不修改 TUN。内核未运行时先按需要启动内核。
设置系统代理只影响遵循桌面代理设置的应用，命令行程序仍可能需要 `clash env`
或 TUN。

原设置保存在 `logs/system-proxy/state.json`，重复启用不会覆盖首次快照；失败时
尝试回滚并保留快照供 `off` 重试。`off` 没有快照时不会关闭其他软件的代理。
macOS 会保存 HTTP/HTTPS/SOCKS、PAC 和自动发现状态；代理绕过列表保持原样。
已有认证代理会拒绝覆盖，避免丢失无法读取的原密码。

验证系统代理使用 `shell/tests/test_system_proxy.py` 的隔离执行器；实际桌面设置
仅做状态读取，不在回归测试中开关。Rules 滚动回归使用 ratatui TestBackend
验证焦点实际出现在列表内容区，包括展开预览和缩放窗口。

四组导出可加 `--four-groups`，以 `DOMAIN-SUFFIX,126.net` 为基础规则起点，
此前为个人规则。分组为 `my-proxy`、`my-direct`、`base-proxy`、`base-direct`，
按此顺序匹配。个人窄网段代理优先于较宽的个人直连网段；基础代理规则中显式
重叠的早期直连域名会转为 NOT 排除条件，继续交给 `base-direct` 处理。
末尾 `MATCH` 保持独立。生成的个人规则文件不提交。
