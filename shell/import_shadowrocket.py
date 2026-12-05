#!/usr/bin/env python3
"""只读导出 Shadowrocket 配置数据库中的分流规则，保留 created 降序。

用法：python3 shell/import_shadowrocket.py 配置.db --output 导出.yaml
可用 --tui-rules-dir 导出适合 TUI 的连续策略分组。
PROXY 映射到 --proxy-group（默认“节点选择”）；无法转换的条目写入 unsupported。
修改时间：2026-12-05 23:10:00 +08:00
"""

from __future__ import annotations

import argparse
import ipaddress
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "vendor"))
from ruamel.yaml import YAML


def export_rules(database: Path, proxy_group: str = "节点选择") -> dict:
    rules: list[str] = []
    unsupported: list[dict] = []
    hosts: dict[str, str] = {}
    supported = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "IP-CIDR", "IP-CIDR6", "GEOIP"}
    # 使用只读 SQLite 连接，读取 WAL 中的已提交修改。
    connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        rows = connection.execute(
            "SELECT section,name,value,option,ext,remarks FROM config "
            "ORDER BY CAST(created AS REAL) DESC,rowid DESC"
        )
        for section, kind, value, policy, extra, remarks in rows:
            section = section.lower()
            if section == "host":
                hosts.setdefault(kind, value)
                continue
            if section not in {"rule", "urlrewrite"}:
                continue
            if kind == "COMMENT":
                continue
            if section == "urlrewrite" or kind not in supported | {"FINAL"}:
                unsupported.append(dict(section=section, type=kind, value=value, policy=policy))
                continue
            target = proxy_group if policy == "PROXY" else policy
            if target not in {proxy_group, "DIRECT", "REJECT", "REJECT-DROP"}:
                raise ValueError(f"未知规则策略：{policy}")
            if kind == "FINAL":
                rules.append(f"MATCH,{target}")
                continue
            if kind in {"IP-CIDR", "IP-CIDR6"}:
                # Shadowrocket 接受带主机位的 CIDR，转换成等价的规范网段。
                value = str(ipaddress.ip_network(value, strict=False))
            rule = f"{kind},{value},{target}"
            if extra:
                if extra != "no-resolve" or kind not in {"IP-CIDR", "IP-CIDR6", "GEOIP"}:
                    raise ValueError(f"不支持的规则选项：{kind}/{extra}")
                rule += ",no-resolve"
            rules.append(rule)
    finally:
        connection.close()
    if not rules or not rules[-1].startswith("MATCH,"):
        raise ValueError("源规则缺少末尾 FINAL，需检查规则顺序")
    return {"rules": rules, "hosts": hosts, "unsupported": unsupported}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--proxy-group", default="节点选择")
    parser.add_argument("--tui-rules-dir", type=Path, help="导出 TUI 分组文件；应指向工作目录下的 rules/")
    parser.add_argument("--four-groups", action="store_true", help="以 126.net 为边界整理为 base/my 四组")
    args = parser.parse_args()
    if args.four_groups and not args.tui_rules_dir:
        parser.error("--four-groups 需要同时指定 --tui-rules-dir")
    result = export_rules(args.database, args.proxy_group)
    rule_count = len(result["rules"])
    if args.tui_rules_dir:
        if args.four_groups:
            from shadowrocket_groups import four_groups
            grouped = four_groups(result["rules"])
        else:
            grouped = group_for_tui(result["rules"])
        args.tui_rules_dir.mkdir(parents=True, exist_ok=True)
        for name, contents in grouped.pop("files").items():
            with (args.tui_rules_dir / name).open("w", encoding="utf-8") as stream:
                YAML().dump(contents, stream)
        result.update(grouped)
    with args.output.open("w", encoding="utf-8") as stream:
        YAML().dump(result, stream)
    args.output.chmod(0o600)
    print(f"Converted {rule_count} rules; unsupported {len(result['unsupported'])}")


def group_for_tui(rules: list[str], prefix: str = "sr") -> dict:
    """仅合并连续且策略相同的规则，避免按策略全局归类改变匹配优先级。"""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", prefix):
        raise ValueError("分组前缀只能包含英文、数字、-、_")
    providers: dict = {}
    files: dict = {}
    references: list[str] = []
    previous_target = None
    payload: list[str] = []
    if not rules or not rules[-1].startswith("MATCH,"):
        raise ValueError("规则必须以 MATCH 结尾")
    for rule in rules[:-1]:
        parts = rule.split(",")
        if len(parts) not in (3, 4) or parts[0] == "MATCH":
            raise ValueError("只支持普通规则以及末尾 MATCH")
        target = parts[2]
        if target != previous_target:
            suffix = "direct" if target == "DIRECT" else "proxy"
            name = f"{prefix}-{len(providers) + 1:03d}-{suffix}"
            payload = []
            files[f"{name}.yaml"] = {"payload": payload}
            providers[name] = dict(type="file", path=f"./rules/{name}.yaml", behavior="classical", format="yaml")
            references.append(f"RULE-SET,{name},{target}")
            previous_target = target
        payload.append(",".join(parts[:2] + parts[3:]))
    references.append(rules[-1])
    return {"rules": references, "rule-providers": providers, "files": files}


if __name__ == "__main__":
    main()
