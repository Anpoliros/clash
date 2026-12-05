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
不再放入源码版本。当前下载和首次初始化流程尚待完善；现有用户可迁移完整的运行
目录，或通过 `CLASH_DIR` 指定已有目录。`mihomo` 兼容链接仅供本机迁移期间旧进程使用。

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

## 当前下载入口

`clash tui --download rustup` 只下载 rustup 安装脚本，不执行它、不安装 Rust。
TUI release 下载源仍为占位配置，目前请使用源码构建。

## 验证

Python：`python3 -m unittest discover -s shell/tests`。
Rust：`cargo test --release --manifest-path tui/Cargo.toml`。
测试使用隔离目录，不开关真实系统代理或内核。
