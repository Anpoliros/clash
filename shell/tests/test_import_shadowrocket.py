#!/usr/bin/env python3
"""验证 Shadowrocket 转换保留优先级、策略和 CIDR 语义。

修改时间：2026-12-05 23:10:00 +08:00
"""

import sqlite3
from contextlib import closing
import sys
import tempfile
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TEST_DIR.parent))
from import_shadowrocket import export_rules, group_for_tui


class ShadowrocketImportTest(unittest.TestCase):
    def test_tui_groups_round_trip_preserves_rule_order_and_no_resolve(self):
        original = [
            "DOMAIN,first.example,DIRECT",
            "IP-CIDR,10.0.0.0/8,DIRECT,no-resolve",
            "DOMAIN,second.example,节点选择",
            "DOMAIN,third.example,DIRECT",
            "MATCH,节点选择",
        ]
        grouped = group_for_tui(original)
        restored = []
        for rule in grouped["rules"]:
            if rule.startswith("MATCH,"):
                restored.append(rule)
                continue
            _, name, target = rule.split(",")
            for item in grouped["files"][f"{name}.yaml"]["payload"]:
                parts = item.split(",")
                restored.append(",".join(parts[:2] + [target] + parts[2:]))
        self.assertEqual(restored, original)
        self.assertEqual(len(grouped["rule-providers"]), 3)

    def test_four_groups_keep_specific_direct_exceptions(self):
        from shadowrocket_groups import four_groups
        result = four_groups([
            "IP-CIDR,192.0.2.7/32,节点选择,no-resolve",
            "IP-CIDR,192.0.2.0/24,DIRECT",
            "DOMAIN-SUFFIX,126.net,DIRECT",
            "DOMAIN-SUFFIX,akadns.net,DIRECT",
            "DOMAIN-KEYWORD,aka,节点选择",
            "GEOIP,CN,DIRECT",
            "MATCH,节点选择",
        ])
        self.assertEqual(list(result['rule-providers']), ['my-proxy', 'my-direct', 'base-proxy', 'base-direct'])
        self.assertIn('IP-CIDR,192.0.2.7/32,no-resolve', result['files']['my-proxy.yaml']['payload'])
        self.assertEqual(result['files']['base-proxy.yaml']['payload'], [
            'AND,((DOMAIN-KEYWORD,aka),(NOT,((DOMAIN-SUFFIX,akadns.net))))'
        ])
        self.assertEqual(result['rules'][-1], 'MATCH,节点选择')

    def test_priority_mapping_and_unsupported_rules(self):
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as workspace:
            database = Path(workspace) / "config.db"
            with closing(sqlite3.connect(database)) as connection, connection:
                connection.execute("CREATE TABLE config (section,name,value,option,ext,remarks,created)")
                connection.executemany(
                    "INSERT INTO config VALUES (?,?,?,?,?,?,?)",
                    [
                        ("rule", "FINAL", "", "PROXY", "", "", 1),
                        ("rule", "DOMAIN-SUFFIX", "example.com", "PROXY", "", "", 3.1),
                        ("rule", "DOMAIN", "local.example.com", "DIRECT", "", "", 3.2),
                        ("rule", "IP-CIDR", "202.120.224.58/24", "DIRECT", "no-resolve", "", 4),
                        ("rule", "USER-AGENT", "Line*", "PROXY", "", "", 2),
                        ("urlrewrite", "^http://example.com", "https://example.com", "302", "", "", 5),
                    ],
                )
            result = export_rules(database)
            self.assertEqual(result["rules"], [
                "IP-CIDR,202.120.224.0/24,DIRECT,no-resolve",
                "DOMAIN,local.example.com,DIRECT",
                "DOMAIN-SUFFIX,example.com,节点选择",
                "MATCH,节点选择",
            ])
            self.assertEqual(len(result["unsupported"]), 2)


if __name__ == "__main__":
    unittest.main()
