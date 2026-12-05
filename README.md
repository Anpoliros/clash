# clash

在终端中管理 [Mihomo](https://github.com/MetaCubeX/mihomo)：切换代理模式、管理机场订阅、编辑分流规则，并通过 TUI 选择节点。

支持 macOS 和 Linux。所有个人配置、内核和日志保存在项目内的 `.runtime/`，不会进入 Git。

## 初始化

需要 Git、Python 3.9+，以及可访问 GitHub 的网络。使用预编译 TUI 无需 Rust。

```sh
git clone https://github.com/Anpoliros/clash.git
cd clash
bash shell/clash init
```

初始化会创建运行目录，然后询问是否下载内核、TUI，以及注册 zsh/bash。已有配置会保留，不会自动启动代理。

```sh
bash shell/clash init -y    # 所有可选项选择 yes
source ~/.zshrc            # bash 用户执行 source ~/.bashrc
```

添加机场并启动：

```sh
clash providers add airport -u '你的订阅链接'
clash shell
clash tui
```

首次使用必须添加自己的机场。项目不提供代理服务；未配置机场时不会自动直连。

## 常用命令

| 命令 | 用途 |
| --- | --- |
| `clash shell` | 为当前 shell 设置代理环境变量 |
| `clash sys` | 设置系统代理，供遵循系统代理的应用使用 |
| `clash tun` | 使用虚拟网卡接管流量，需要管理员权限 |
| `clash off` | 停止内核并恢复本工具保存的系统代理设置 |
| `clash status` | 查看状态和路径 |
| `clash tui` | 打开终端界面 |
| `clash providers` | 管理机场订阅 |
| `clash sync` | 编译规则、热加载配置并同步当前 shell 环境 |
| `clash log` | 查看实时日志 |
| `clash log --error` | 查看错误历史 |

三种模式可以直接切换，无需先关闭。`clash on` 默认进入 shell 模式，也可通过 `CLASH_DEFAULT_MODE=shell/sys/tun` 指定。系统代理支持 macOS 与 Linux GNOME/Ubuntu；其他 Linux 桌面可使用 shell 或 TUN。

在子命令后加 `-h` 查看详细帮助，例如 `clash providers -h`、`clash sync -h`。

## 分流规则

在 `.runtime/rules/` 中创建普通文本文件，文件名就是分组名，例如 `my.rules`：

```text
# priority: 100
# enabled: true

chatgpt.com DOMAIN_SUFFIX PROXY
overleaf.com, DOMAIN_SUFFIX, DIRECT
192.168.0.0/16 IP_CIDR DIRECT
```

每行依次为地址、匹配类型和 DIRECT/PROXY，逗号与空白可混用。支持空行和整行 `#` 注释。

priority 越大越优先，0 最低；缺省时自动补 0。相同 priority 按组名字典序，组内从上到下首次匹配生效。未命中或没有规则时使用代理兜底。

```sh
clash sync rules
```

TUI 中也可以编辑规则、启停分组和修改 priority。导航为上 `i`、下 `k`、左 `j`、右 `l`，方向键保留；`?` 查看当前页帮助。

## 下载与更新

```sh
clash init tui                # 本项目最新稳定 Release 的 TUI
clash init mihomo             # 开发验证版本的 Mihomo
clash init mihomo --latest    # 显式改用最新稳定内核
clash --version               # 项目版本及开发验证内核
```

v0.2.0 的开发验证内核为 Mihomo v1.19.34。内核从 Mihomo 官方 Release 下载，TUI 从本项目 Release 下载，按操作系统与 CPU 自动选择；文件通过 SHA-256 校验后安装，原文件保留为 `.previous`。

固定版本不可用时不会静默换版本，可重试或显式选择 `--latest`。下载更新不重启正在运行的内核。

## 配置与日志

```text
.runtime/
  config.yaml       # Mihomo 配置和私有订阅
  rules/*.rules     # 分流规则
  providers/        # 订阅缓存
  bin/clash-tui     # TUI
  logs/             # 运行日志、错误历史、配置备份
```

内核、Geo 数据和可选 Web 面板也放在 `.runtime/`。不要公开该目录。可用 `CLASH_DIR` 指定其他运行目录。

## 从 v0.1.0 迁移

先备份旧配置，再将旧 `mihomo/` 的运行文件复制到新项目 `.runtime/`。重新执行初始化注册 shell；旧进程应在方便时手动关闭，再由新目录启动。

- `clash config` 改为 `clash providers`。
- `clash env` 改为 `clash sync env`。
- 原 YAML rule-provider 不会自动转换为文本规则；请将规则整理为 `.rules`，再执行 `clash sync rules`。同步会以文本规则重建分流规则，保留代理兜底。
- v0.1.0 是旧 Linux 稳定实现的脱敏归档，不含本次 macOS、初始化和文本规则改造。

## 开发

需要 Rust 1.85+。构建与测试：

```sh
bash shell/clash tui --build
python3 -m unittest discover -s shell/tests
cargo test --release --locked --manifest-path tui/Cargo.toml
```

支持绝对路径 `CARGO_TARGET_DIR`。测试使用隔离目录，不开关实际系统代理。

## 许可证

项目源码采用 [MIT](LICENSE)。Mihomo 是独立下载的第三方程序，遵循其自身许可证；内置 ruamel.yaml 的许可证见 `shell/vendor/ruamel.yaml.LICENSE`。
