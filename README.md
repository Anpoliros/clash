# clash

终端中的 Mihomo 管理工具：shell/sys/tun 模式切换、机场管理、文本规则和 TUI。

## 目录

源码位于 `shell/` 和 `tui/`。所有本地运行数据保存在源码目录下的 `.runtime/`，
已由 Git 忽略：

```text
.runtime/
  config.yaml             # 私有订阅、内核配置
  rules/*.rules           # 个人分组规则
  providers/              # 机场缓存
  mihomo-darwin-arm64      # 平台对应的内核
  bin/clash-tui           # TUI 可执行文件
  logs/                   # 日志、错误历史、备份与系统代理快照
  tui/config/ui.yaml      # TUI 偏好
  cache.db
```

公开配置示例在 `examples/config.yaml`。内核、Geo 数据和 Web 面板均属于运行数据，
不再放入源码版本。使用 `clash init` 初始化，或通过 `CLASH_DIR` 指定已有目录。`mihomo` 兼容链接仅供本机迁移期间旧进程使用。

## 使用

```sh
bash shell/setshell.sh install
source ~/.zshrc
clash -h
```

`clash shell/sys/tun` 启动或切换模式，`clash off` 关闭；`clash on` 使用
`CLASH_DEFAULT_MODE`（默认 shell）。`clash providers -h` 管理机场，
`clash sync env` 同步当前 shell，`clash sync rules` 编译规则并热加载。
`clash log --error` 查看错误历史。模式切换和同步详情见各子命令 `-h`。

## 文本规则

```text
# priority: 100
# enabled: true
chatgpt.com DOMAIN_SUFFIX PROXY
overleaf.com, DOMAIN_SUFFIX, DIRECT
```

文件名即分组名。priority 越大越优先，0 最低，缺失时自动补 0；同值按名字典序。
文件内从上到下匹配。规则类型中的下划线翻译为内核连字符。
未命中以及没有规则时均使用代理兜底。TUI 分组页 `e` 编辑 priority，
详情页编辑单条规则；导航上 i、下 k、左 j、右 l，方向键保留。

## 构建

Rust 1.85+，构建不需要下载或启动 Mihomo：

```sh
clash tui --build
```

支持绝对路径的 `CARGO_TARGET_DIR`，构建产物安装到 `.runtime/bin/`。

## 初始化与下载

```sh
bash shell/clash init            # 第一次尚未注册 clash 时使用
clash init                      # 创建目录，然后逐项询问
clash init -y                   # 可选项全部 yes
clash init tui                  # 仅下载最新正式 TUI
clash init mihomo               # 下载开发验证时使用的固定内核
clash init mihomo --latest      # 显式选择最新正式内核
```

默认流程保留已有配置与规则，然后询问是否下载内核、TUI、注册 zsh、注册 bash。
新配置为 controller 生成随机 secret，不包含示例订阅或机器专属 UID；未添加机场时
明确拒绝流量。`clash providers add` 会移除初始占位，绑定新机场到自动/手动组。
初始化不启动或热加载内核，不切换系统代理，不安装 Rust。

下载从 GitHub API 查询 latest stable Release，根据当前系统及 CPU 选择对应资产：

- TUI：`Anpoliros/clash` 的 `clash-tui-darwin-arm64`、`clash-tui-darwin-amd64`、
  `clash-tui-linux-amd64-musl` 或 `clash-tui-linux-arm64-musl`，安装到 `.runtime/bin/`。
- Mihomo：`MetaCubeX/mihomo` 官方 Release 的对应 `.gz`，解压到 `.runtime/`。
  x86 使用 compatible 构建；Linux x86 保留历史安装文件名 `mihomo-linux-amd64-v1`。

下载必须通过 GitHub 资产 SHA-256 校验，失败保留旧文件；安装前保留一份 `.previous`。
没有 Release、缺少对应平台产物或摘要时明确失败，继续其余初始化步骤，最终返回非零。
Mac 下载产物会做本地 ad-hoc 签名，不代表 Apple 公证。

仓库的 `.github/workflows/release-tui.yml` 在发布正式 GitHub Release 后构建并上传
四个平台的 TUI 与校验文件。构建结束前，初始化可能提示对应资产尚不存在；
等待流水线完成后重试 `clash init tui`。目前首个正式 TUI Release 尚待发布。

旧 `clash tui --download rustup` 仅下载 rustup 脚本，供开发者使用；不执行脚本，
普通用户使用预编译 Release 无需 Rust。旧 TUI 版本下载源是历史占位入口，
请使用 `clash init tui`，不再依赖它。

## 验证

Python：`python3 -m unittest discover -s shell/tests`。
Rust：`cargo test --release --manifest-path tui/Cargo.toml`。
测试使用隔离目录，不开关真实系统代理或内核。

## 发布版本与兼容基准

`release.json` 记录项目版本和开发验证内核版本。`clash --version` 展示这两项；
当前项目版本为 0.1.0，Mihomo 基准为 v1.19.34。`init mihomo` 使用该固定版本的
官方 Release；获取失败会提示重试或显式 `init mihomo --latest`，不静默更换内核。
TUI 继续下载本项目最新稳定 Release。版本和 Cargo.toml 应在发布前同步，版本号
最终由维护者决定；本次不打 tag、不创建 Release。

## 许可证

本项目源码使用 [MIT](LICENSE)。Mihomo 是独立下载的第三方程序，遵循其自身许可证；
内置 ruamel.yaml 的许可证保留在 `shell/vendor/ruamel.yaml.LICENSE`。
