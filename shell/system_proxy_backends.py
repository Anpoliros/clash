#!/usr/bin/env python3
"""系统代理后端：macOS networksetup 与 Linux GNOME GSettings。

MacProxy/GnomeProxy 提供 read()/apply()/enable()，执行器可替换以隔离测试。
修改时间：2026-12-05 23:50:00 +08:00
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path


def run(*args: str) -> str:
    env = dict(os.environ, LC_ALL="C")
    if platform.system() == "Linux":
        bus = Path(f"/run/user/{os.getuid()}/bus")
        if bus.exists():
            env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={bus}")
    result = subprocess.run(args, text=True, capture_output=True, env=env)
    if result.returncode or "Error:" in result.stdout or "failed to commit" in result.stderr.lower():
        raise RuntimeError(f"{args[0]} 执行失败：{result.stderr.strip() or result.stdout.strip()}")
    return result.stdout.strip()


def fields(text: str) -> dict[str, str]:
    return dict(line.split(": ", 1) for line in text.splitlines() if ": " in line)


class MacProxy:
    name = "macos"

    def __init__(self, service: str | None = None, runner=run):
        self.run = runner
        services = self.run("networksetup", "-listallnetworkservices").splitlines()[1:]
        self.services = [item for item in services if item and not item.startswith("*")]
        if service:
            if service not in self.services:
                raise ValueError(f"网络服务不存在或已禁用：{service}")
            self.services = [service]
        if not self.services:
            raise ValueError("没有可配置的网络服务")

    def read(self) -> dict:
        result = {}
        for service in self.services:
            result[service] = {
                kind: fields(self.run("networksetup", "-get" + kind, service))
                for kind in ["webproxy", "securewebproxy", "socksfirewallproxy", "autoproxyurl", "proxyautodiscovery"]
            }
        return result

    def write(self, *args: str) -> None:
        command = ["networksetup", *args]
        if os.geteuid() != 0:
            command.insert(0, "sudo")
        self.run(*command)

    def validate(self, before: dict) -> None:
        # networksetup 无法读取已有认证密码，拒绝覆盖这类设置。
        for settings in before.values():
            for kind in ["webproxy", "securewebproxy", "socksfirewallproxy"]:
                if settings[kind].get("Authenticated Proxy Enabled") == "1":
                    raise ValueError("现有系统代理使用认证；请先选择不使用认证的网络服务")

    def enable(self, before: dict, http: int, socks: int) -> None:
        for service in before:
            for kind in ["webproxy", "securewebproxy"]:
                self.write("-set" + kind, service, "127.0.0.1", str(http), "off")
                self.write("-set" + kind + "state", service, "on")
            if socks:
                self.write("-setsocksfirewallproxy", service, "127.0.0.1", str(socks), "off")
            self.write("-setsocksfirewallproxystate", service, "on" if socks else "off")
            self.write("-setautoproxystate", service, "off")
            self.write("-setproxyautodiscovery", service, "off")

    def apply(self, settings: dict) -> None:
        for service, values in settings.items():
            for kind in ["webproxy", "securewebproxy", "socksfirewallproxy"]:
                value = values[kind]
                self.write("-set" + kind, service, value.get("Server", ""), value.get("Port", "0"), "off")
                self.write("-set" + kind + "state", service, "on" if value.get("Enabled") == "Yes" else "off")
            pac = values["autoproxyurl"]
            if pac.get("URL") and pac["URL"] != "(null)":
                self.write("-setautoproxyurl", service, pac["URL"])
            self.write("-setautoproxystate", service, "on" if pac.get("Enabled") == "Yes" else "off")
            discovery = values["proxyautodiscovery"].get("Auto Proxy Discovery", "Off")
            self.write("-setproxyautodiscovery", service, "on" if discovery.lower() == "on" else "off")


class GnomeProxy:
    name = "gnome"
    schema = "org.gnome.system.proxy"
    keys = [("", "mode"), ("", "use-same-proxy"), (".http", "use-authentication")] + [
        ("." + kind, key) for kind in ["http", "https", "socks", "ftp"] for key in ["host", "port"]
    ]

    def __init__(self, service: str | None = None, runner=run):
        if service:
            raise ValueError("Linux GNOME 不支持按网络服务设置代理")
        self.run = runner
        if self.schema not in self.run("gsettings", "list-schemas").splitlines():
            raise ValueError("当前 Linux 未安装 GNOME 系统代理设置")

    def read(self) -> dict:
        return {suffix + "/" + key: self.run("gsettings", "get", self.schema + suffix, key) for suffix, key in self.keys}

    def set(self, suffix: str, key: str, value: str) -> None:
        self.run("gsettings", "set", self.schema + suffix, key, value)

    def validate(self, before: dict) -> None:
        for suffix, key in self.keys:
            if self.run("gsettings", "writable", self.schema + suffix, key) != "true":
                raise ValueError(f"桌面系统代理设置不可写：{key}")

    def enable(self, before: dict, http: int, socks: int) -> None:
        self.set("", "use-same-proxy", "false")
        self.set(".http", "use-authentication", "false")
        for kind, port in [("http", http), ("https", http), ("socks", socks), ("ftp", 0)]:
            self.set("." + kind, "host", "'127.0.0.1'" if port else "''")
            self.set("." + kind, "port", str(port))
        self.set("", "mode", "'manual'")

    def apply(self, settings: dict) -> None:
        # 最后恢复 mode，防止恢复到一半就启用尚未恢复完整的地址。
        for path, value in settings.items():
            if path == "/mode":
                continue
            suffix, key = path.split("/")
            self.set(suffix, key, value)
        self.set("", "mode", settings["/mode"])


def backend(service: str | None = None):
    system = platform.system()
    tool = "networksetup" if system == "Darwin" else "gsettings"
    if system not in {"Darwin", "Linux"} or not shutil.which(tool):
        raise ValueError("系统代理支持 macOS 与装有 gsettings 的 Linux GNOME/Ubuntu 桌面")
    if system == "Linux" and "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper():
        raise ValueError("当前仅支持 Linux GNOME/Ubuntu 系统代理，尚未支持 KDE")
    return (MacProxy if system == "Darwin" else GnomeProxy)(service)
