#!/usr/bin/env python3
"""clash sys 的事务入口：启用本地系统代理，保存并恢复原设置。

用法：system_proxy.py --config CONFIG --state SNAPSHOT [on|off|status] [--service Wi-Fi]
只修改系统代理，不启停内核或切换 TUN。修改时间：2026-12-05 23:50:00 +08:00
"""
from __future__ import annotations

import argparse
import json
import os
import socket
from pathlib import Path

from config import ConfigError, load_config
from system_proxy_backends import backend


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(state, stream, ensure_ascii=False)
    os.replace(tmp, path)


def enable(proxy, state_path: Path, http: int, socks: int) -> None:
    # 先确认本地端口可用，避免将桌面流量导向未启动的代理。
    with socket.create_connection(("127.0.0.1", http), timeout=2):
        pass
    previous = proxy.read()
    proxy.validate(previous)
    if state_path.exists():
        state = json.loads(state_path.read_text())
        if state["backend"] != proxy.name or set(state["before"]) != set(previous):
            raise ValueError("已有其他范围的系统代理快照，请先 clash sys off 恢复")
    else:
        state = {"backend": proxy.name, "before": previous}
        save_state(state_path, state)
    try:
        proxy.enable(previous, http, socks)
    except Exception:
        # 保留快照；即使回滚也失败，用户仍可通过 off 重试恢复。
        proxy.apply(previous)
        raise


def restore(proxy, state_path: Path) -> None:
    if not state_path.exists():
        print("没有 clash sys 保存的设置，未修改系统代理")
        return
    state = json.loads(state_path.read_text())
    if state["backend"] != proxy.name:
        raise ValueError("系统代理快照与当前平台不一致")
    proxy.apply(state["before"])
    state_path.unlink()
    print("系统代理已恢复原设置")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--service")
    parser.add_argument("action", nargs="?", choices=["on", "off", "status"], default="on")
    args = parser.parse_args()
    try:
        proxy = backend(args.service)
        if args.action == "status":
            print(json.dumps(proxy.read(), ensure_ascii=False, indent=2))
        elif args.action == "off":
            restore(proxy, args.state)
        else:
            config = load_config(args.config)
            http = int(config.get("mixed-port") or config.get("port") or 0)
            socks = int(config.get("mixed-port") or config.get("socks-port") or 0)
            if not 1 <= http <= 65535 or not 0 <= socks <= 65535:
                raise ValueError("需要配置有效的 HTTP 或 mixed 端口")
            enable(proxy, args.state, http, socks)
            print(f"系统代理已启用：127.0.0.1:{http}（{proxy.name}）")
    except (OSError, RuntimeError, ValueError, ConfigError) as error:
        parser.exit(1, f"clash sys: {error}\n")


if __name__ == "__main__":
    main()
