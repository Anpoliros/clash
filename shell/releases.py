#!/usr/bin/env python3
"""GitHub Release 下载器：选择平台资产、校验 SHA-256、原子安装。

install(component, runtime, bin_dir) 下载 tui 或 mihomo；不启动内核。
修改时间：2026-12-06 03:00:00 +08:00
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

METADATA = json.loads((Path(__file__).resolve().parents[1] / 'release.json').read_text())

REPOSITORIES = {'tui': 'Anpoliros/clash', 'mihomo': 'MetaCubeX/mihomo'}


def platform_names(system=None, machine=None):
    system = system or platform.system()
    machine = machine or platform.machine()
    os_name = {'Darwin': 'darwin', 'Linux': 'linux'}.get(system)
    arch = {'arm64': 'arm64', 'aarch64': 'arm64', 'x86_64': 'amd64', 'amd64': 'amd64'}.get(machine)
    if not os_name or not arch:
        raise ValueError(f'暂不支持平台：{system}/{machine}')
    return os_name, arch


def asset_name(component, tag, system=None, machine=None):
    os_name, arch = platform_names(system, machine)
    if component == 'tui':
        return f'clash-tui-{os_name}-{arch}' + ('-musl' if os_name == 'linux' else '')
    variant = '-compatible' if arch == 'amd64' else ''
    return f'mihomo-{os_name}-{arch}{variant}-{tag}.gz'


def kernel_name(system=None, machine=None):
    os_name, arch = platform_names(system, machine)
    # 保留现有 Linux x86 路径兼容，下载使用 compatible 构建。
    return 'mihomo-linux-amd64-v1' if (os_name, arch) == ('linux', 'amd64') else f'mihomo-{os_name}-{arch}'


def open_url(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'clash-init', 'Accept': 'application/vnd.github+json'})
    return urllib.request.urlopen(request, timeout=30)


def latest(component, version=None):
    repo = REPOSITORIES[component]
    try:
        endpoint = 'latest' if version is None else 'tags/' + version
        with open_url(f'https://api.github.com/repos/{repo}/releases/{endpoint}') as response:
            release = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise ValueError(f'{repo} 尚无正式 Release；TUI 可暂用 clash tui --build 从源码构建' if component == 'tui' else f'{repo} 未找到指定 Release {version or "latest"}；可显式使用 clash init mihomo --latest') from error
        raise
    if release.get('draft') or release.get('prerelease'):
        raise ValueError('下载源未返回稳定 Release')
    return release


def install(component: str, runtime: Path, bin_dir: Path, use_latest=False) -> Path:
    version = METADATA['mihomo_version'] if component == 'mihomo' and not use_latest else None
    release = latest(component, version) if version else latest(component)
    name = asset_name(component, release['tag_name'])
    asset = next((a for a in release['assets'] if a['name'] == name), None)
    if asset is None:
        raise ValueError(f"Release {release['tag_name']} 缺少平台资产 {name}")
    digest = asset.get('digest') or ''
    if not digest.startswith('sha256:') or len(digest) != 71:
        raise ValueError(f'{name} 缺少有效的 GitHub SHA-256，未安装')
    url = asset['browser_download_url']
    if not url.startswith(f'https://github.com/{REPOSITORIES[component]}/releases/download/'):
        raise ValueError('资产不属于预期的官方 Release 地址')
    destination = bin_dir / 'clash-tui' if component == 'tui' else runtime / kernel_name()
    destination.parent.mkdir(parents=True, exist_ok=True)
    print(f"下载 {REPOSITORIES[component]} {release['tag_name']} / {name}", flush=True)
    with tempfile.TemporaryDirectory(prefix='.download-', dir=destination.parent) as tmp:
        archive, staged = Path(tmp) / 'asset', Path(tmp) / 'binary'
        checksum = hashlib.sha256()
        with open_url(url) as response, archive.open('wb') as stream:
            total = 0
            while chunk := response.read(1024 * 1024):
                total += len(chunk)
                if total > 150 * 1024 * 1024:
                    raise ValueError('下载资产超过 150 MiB 限制')
                checksum.update(chunk)
                stream.write(chunk)
        if checksum.hexdigest() != digest[7:]:
            raise ValueError('SHA-256 不匹配，保留原安装')
        if component == 'mihomo':
            with gzip.open(archive, 'rb') as source, staged.open('wb') as target:
                # 限制解压产物，避免损坏资产填满磁盘。
                count = 0
                while chunk := source.read(1024 * 1024):
                    count += len(chunk)
                    if count > 200 * 1024 * 1024:
                        raise ValueError('内核解压文件超过限制')
                    target.write(chunk)
        else:
            shutil.copyfile(archive, staged)
        with staged.open('rb') as stream:
            magic = stream.read(4)
        expected = b'\x7fELF' if platform.system() == 'Linux' else b'\xcf\xfa\xed\xfe'
        if magic != expected or staged.stat().st_size > 200 * 1024 * 1024:
            raise ValueError('下载文件不是预期平台可执行文件')
        staged.chmod(0o755)
        if platform.system() == 'Darwin':
            # 本地 ad-hoc 签名，避免替换二进制后 macOS 缓存旧签名。
            subprocess.run(['codesign', '--force', '--sign', '-', str(staged)], check=True, capture_output=True)
        if destination.exists():
            backup = destination.with_name(destination.name + '.previous')
            shutil.copy2(destination, backup)
        os.replace(staged, destination)
    print(f'已安装：{destination}', flush=True)
    return destination
