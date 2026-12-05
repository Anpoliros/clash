#!/usr/bin/env python3
"""初始化 .runtime，可选下载平台内核、最新 TUI 和注册 zsh/bash。

用法：clash init [-y]；clash init tui；clash init mihomo。
不启动或停止代理，不覆盖已有配置。修改时间：2026-12-06 03:00:00 +08:00
"""
from __future__ import annotations

import argparse
import os
import secrets
import subprocess
import sys
from pathlib import Path
from urllib.error import URLError

from releases import install, platform_names, METADATA


def initialize(runtime: Path, config: Path) -> None:
    runtime.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ['bin', 'providers', 'rules', 'logs', 'tui/config']:
        (runtime / name).mkdir(parents=True, exist_ok=True, mode=0o700)
    if not config.exists():
        # 初始配置不含机场和机器专属规则；出口明确拒绝，添加订阅后由 providers 填入节点。
        text = (Path(__file__).resolve().parents[1] / 'examples/config.yaml').read_text()
        text = text.replace('CHANGE_ME', secrets.token_hex(24))
        config.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(config, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream:
            stream.write(text)
        print(f'已创建初始配置：{config}')
    else:
        print(f'保留已有配置：{config}')


def confirm(question, yes):
    if yes:
        return True
    try:
        answer = input(f'{question} [y/N] ').strip().lower()
    except EOFError:
        return False
    return answer in {'y', 'yes'}


def register(shell, root, runtime):
    # 在独立进程中加载注册脚本，只操作指定 shell 的 rc 文件。
    env = dict(os.environ, CLASH_DIR=str(runtime))
    subprocess.run(['bash', str(root / 'shell/setshell.sh'), 'install', '--shell', shell], env=env, check=True)


def main():
    parser = argparse.ArgumentParser(
        prog='clash init', usage='clash init [-y] [tui|mihomo]',
        description='创建运行目录，再可选下载当前平台组件并注册 zsh/bash。不会启动代理。',
        epilog='不带子命令时交互询问；tui/mihomo 直接下载指定组件，不修改 shell 注册。',
    )
    parser.add_argument('component', nargs='?', choices=['tui', 'mihomo'], help='下载最新正式 TUI 或开发验证版本的 Mihomo 内核')
    parser.add_argument('--latest', action='store_true', help='仅用于 init mihomo：显式下载最新内核，不使用开发验证版本')
    parser.add_argument('-y', '--yes', action='store_true', help='初始化后所有可选项自动选择 yes')
    parser.add_argument('--runtime', required=True, type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--config', required=True, type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--bin-dir', required=True, type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.component and not args.yes and not sys.stdin.isatty():
        parser.error('交互初始化需要终端；自动初始化请使用 clash init -y')
    if args.latest and args.component != "mihomo":
        parser.error("--latest 仅用于 clash init mihomo")
    platform_names()  # 不支持平台时，在任何写入前报错。
    initialize(args.runtime, args.config)
    failures = []
    for component in ([args.component] if args.component else ['mihomo', 'tui']):
        label = f'Mihomo {METADATA["mihomo_version"]}（开发验证版本）' if component == 'mihomo' and not args.latest else f'最新 {component}'
        if args.component or confirm(f'下载当前平台的 {label}？', args.yes):
            try:
                install(component, args.runtime, args.bin_dir, use_latest=True) if args.latest else install(component, args.runtime, args.bin_dir)
            except (OSError, ValueError, URLError, subprocess.CalledProcessError) as error:
                failures.append(component)
                print(f'{component} 安装失败：{error}', file=sys.stderr)
    if not args.component:
        root = Path(__file__).resolve().parents[1]
        for shell in ['zsh', 'bash']:
            if confirm(f'将 clash 注册到 ~/.{shell}rc？', args.yes):
                try:
                    register(shell, root, args.runtime)
                except (OSError, subprocess.CalledProcessError) as error:
                    failures.append(shell)
                    print(f'{shell} 注册失败：{error}', file=sys.stderr)
    print('初始化步骤结束，未启动代理。添加机场：clash providers add 名称 -u 订阅链接')
    return 1 if failures else 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(f'clash init: {error}', file=sys.stderr)
        raise SystemExit(1)
