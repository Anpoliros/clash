#!/usr/bin/env python3
"""系统代理隔离回归：验证跨平台设置、恢复、幂等和失败回滚。

所有快照均位于 shell/tests；不操作真实系统代理。修改时间：2026-12-05 23:50:00 +08:00
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TEST_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TEST_DIR.parent))
from system_proxy import enable, restore
from system_proxy_backends import GnomeProxy, MacProxy


class GSettings:
    def __init__(self):
        self.values = {suffix + '/' + key: ("'auto'" if key == 'mode' else "false" if key in ['use-same-proxy', 'use-authentication'] else "'previous.host'" if key == 'host' else '1082') for suffix, key in GnomeProxy.keys}
        self.calls = []
        self.fail_once = False

    def __call__(self, tool, action, *args):
        self.calls.append((tool, action, *args))
        if action == 'list-schemas':
            return GnomeProxy.schema
        if action == 'writable':
            return 'true'
        schema, key = args[:2]
        path = schema.removeprefix(GnomeProxy.schema) + '/' + key
        if action == 'get':
            return self.values[path]
        if action == 'set':
            if self.fail_once and key == 'port':
                self.fail_once = False
                raise RuntimeError('simulated write failure')
            self.values[path] = args[2]
            return ''
        raise AssertionError(action)


class MacSettings:
    def __init__(self):
        self.calls = []

    def __call__(self, *args):
        self.calls.append(args)
        action = args[1]
        if action == '-listallnetworkservices':
            return 'An asterisk (*) denotes that a network service is disabled.\nWi-Fi\nUSB LAN\n*Disabled'
        if action in ['-getwebproxy', '-getsecurewebproxy', '-getsocksfirewallproxy']:
            return 'Enabled: Yes\nServer: old.proxy\nPort: 1082\nAuthenticated Proxy Enabled: 0'
        if action == '-getautoproxyurl':
            return 'URL: https://example.invalid/proxy.pac\nEnabled: Yes'
        if action == '-getproxyautodiscovery':
            return 'Auto Proxy Discovery: On'
        return ''


class SystemProxyTest(unittest.TestCase):
    def test_gnome_restores_original_after_repeated_on(self):
        runner = GSettings()
        proxy = GnomeProxy(runner=runner)
        original = copy.deepcopy(runner.values)
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work:
            state = Path(work) / 'state.json'
            with patch('system_proxy.socket.create_connection'):
                enable(proxy, state, 7890, 7891)
                enable(proxy, state, 8890, 0)
            self.assertEqual(runner.values['/mode'], "'manual'")
            self.assertEqual(runner.values['.http/port'], '8890')
            self.assertEqual(runner.values['.https/port'], '8890')
            self.assertEqual(runner.values['.socks/host'], "''")
            self.assertEqual(json.loads(state.read_text())['before'], original)
            self.assertEqual(state.stat().st_mode & 0o777, 0o600)
            restore(proxy, state)
            self.assertEqual(runner.values, original)
            self.assertFalse(state.exists())

    def test_partial_failure_rolls_back_and_keeps_snapshot(self):
        runner = GSettings(); proxy = GnomeProxy(runner=runner)
        original = copy.deepcopy(runner.values); runner.fail_once = True
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work:
            state = Path(work) / 'state.json'
            with patch('system_proxy.socket.create_connection'), self.assertRaises(RuntimeError):
                enable(proxy, state, 7890, 7891)
            self.assertEqual(runner.values, original)
            self.assertTrue(state.exists())

    def test_closed_port_does_not_change_settings(self):
        runner = GSettings(); proxy = GnomeProxy(runner=runner)
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work:
            state = Path(work) / 'state.json'
            with patch('system_proxy.socket.create_connection', side_effect=OSError('closed')), self.assertRaises(OSError):
                enable(proxy, state, 7890, 7891)
            self.assertFalse(state.exists())
            self.assertFalse(any(call[1] == 'set' for call in runner.calls))

    def test_mac_targets_enabled_services_and_restores_pac(self):
        runner = MacSettings(); proxy = MacProxy('Wi-Fi', runner=runner)
        before = proxy.read()
        with patch('system_proxy_backends.os.geteuid', return_value=0):
            proxy.validate(before); proxy.enable(before, 7890, 7891)
            self.assertIn(('networksetup', '-setsecurewebproxy', 'Wi-Fi', '127.0.0.1', '7890', 'off'), runner.calls)
            self.assertIn(('networksetup', '-setautoproxystate', 'Wi-Fi', 'off'), runner.calls)
            proxy.apply(before)
            self.assertIn(('networksetup', '-setwebproxy', 'Wi-Fi', 'old.proxy', '1082', 'off'), runner.calls)
            self.assertIn(('networksetup', '-setautoproxystate', 'Wi-Fi', 'on'), runner.calls)
        self.assertEqual(MacProxy(runner=runner).services, ['Wi-Fi', 'USB LAN'])

    def test_authenticated_mac_proxy_rejected_before_writes(self):
        runner = MacSettings(); proxy = MacProxy('Wi-Fi', runner=runner)
        before = proxy.read(); before['Wi-Fi']['webproxy']['Authenticated Proxy Enabled'] = '1'
        with self.assertRaises(ValueError):
            proxy.validate(before)
        self.assertFalse(any('-set' in item[1] for item in runner.calls))


if __name__ == '__main__':
    unittest.main()
