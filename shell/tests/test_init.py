#!/usr/bin/env python3
"""初始化与 Release 安装回归：网络、平台和 shell 注册均隔离替换。
修改时间：2026-12-06 03:00:00 +08:00
"""
import gzip
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TEST_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TEST_DIR.parent))
import releases
spec = importlib.util.spec_from_file_location('clash_init', TEST_DIR.parent/'init.py')
init = importlib.util.module_from_spec(spec)
spec.loader.exec_module(init)


class InitTest(unittest.TestCase):
    def test_initialize_does_not_overwrite_and_has_no_fake_subscriptions(self):
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work:
            root = Path(work); config = root/'config.yaml'
            init.initialize(root, config)
            text = config.read_text()
            self.assertNotIn('CHANGE_ME', text)
            self.assertNotIn('example.invalid', text)
            self.assertIn('MATCH,节点选择', text)
            self.assertIn('enable: false', text)
            self.assertEqual(config.stat().st_mode & 0o777, 0o600)
            config.write_text('private user config')
            (root/'rules/my.rules').write_text('custom')
            init.initialize(root, config)
            self.assertEqual(config.read_text(), 'private user config')
            self.assertEqual((root/'rules/my.rules').read_text(), 'custom')

    def test_interactive_can_decline_all_optional_steps(self):
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work:
            args=['init.py','--runtime',work,'--config',work+'/config.yaml','--bin-dir',work+'/bin']
            with patch.object(sys,'argv',args), patch.object(sys.stdin,'isatty',return_value=True), patch('builtins.input',return_value='n'), patch.object(init,'install') as install, patch.object(init,'register') as register:
                self.assertEqual(init.main(),0)
                self.assertTrue((Path(work)/'config.yaml').exists())
                install.assert_not_called(); register.assert_not_called()

    def test_shell_registration_selects_only_requested_rc_and_preserves_content(self):
        import subprocess
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work:
            env=dict(os.environ,HOME=work,CLASH_DIR=work+'/private-runtime')
            bashrc=Path(work)/'.bashrc';bashrc.write_text('# keep bash untouched\n')
            zshrc=Path(work)/'.zshrc';zshrc.write_text('# keep zsh content\n')
            cmd=['bash',str(TEST_DIR.parent/'setshell.sh'),'install','--shell','zsh']
            subprocess.run(cmd,env=env,check=True,capture_output=True)
            subprocess.run(cmd,env=env,check=True,capture_output=True)
            self.assertEqual(bashrc.read_text(),'# keep bash untouched\n')
            text=zshrc.read_text();self.assertEqual(text.count('#====Clash===='),1)
            self.assertIn('# keep zsh content',text)
            self.assertIn(work+'/private-runtime',text)

    def test_project_and_cargo_versions_match(self):
        import re
        metadata=json.loads((TEST_DIR.parents[1]/'release.json').read_text())
        cargo=(TEST_DIR.parents[1]/'tui/Cargo.toml').read_text()
        self.assertEqual(re.search(r'^version = "([^"]+)"',cargo,re.M).group(1),metadata['version'])

    def test_kernel_defaults_to_tested_version_and_latest_is_explicit(self):
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work:
            root=Path(work)
            with patch('releases.latest',return_value={'tag_name':'v1','assets':[]}) as get:
                with self.assertRaises(ValueError): releases.install('mihomo',root,root/'bin')
                get.assert_called_once_with('mihomo',releases.METADATA['mihomo_version'])
            with patch('releases.latest',return_value={'tag_name':'v1','assets':[]}) as get:
                with self.assertRaises(ValueError): releases.install('mihomo',root,root/'bin',use_latest=True)
                get.assert_called_once_with('mihomo')

    def test_platform_asset_mapping(self):
        self.assertEqual(releases.asset_name('mihomo','v1','Linux','x86_64'), 'mihomo-linux-amd64-compatible-v1.gz')
        self.assertEqual(releases.asset_name('mihomo','v1','Darwin','arm64'), 'mihomo-darwin-arm64-v1.gz')
        self.assertEqual(releases.asset_name('tui','v1','Linux','aarch64'), 'clash-tui-linux-arm64-musl')
        self.assertEqual(releases.asset_name('tui','v1','Darwin','x86_64'), 'clash-tui-darwin-amd64')
        with self.assertRaises(ValueError): releases.platform_names('Windows','x86_64')

    def test_verified_install_and_bad_download_preserves_existing_binary(self):
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work, patch('releases.platform.system', return_value='Linux'), patch('releases.platform.machine', return_value='x86_64'):
            runtime = Path(work)
            raw = b'\x7fELF' + b'example binary'
            payload = gzip.compress(raw)
            asset = dict(name='mihomo-linux-amd64-compatible-v1.gz', digest='sha256:'+hashlib.sha256(payload).hexdigest(), browser_download_url='https://github.com/MetaCubeX/mihomo/releases/download/v1/kernel.gz')
            release = dict(tag_name='v1', assets=[asset])
            with patch('releases.latest', return_value=release), patch('releases.open_url', side_effect=lambda _: io.BytesIO(payload)):
                dest = releases.install('mihomo', runtime, runtime/'bin')
            self.assertEqual(dest.read_bytes(), raw)
            asset['digest'] = 'sha256:' + '0'*64
            with patch('releases.latest', return_value=release), patch('releases.open_url', side_effect=lambda _: io.BytesIO(payload)), self.assertRaises(ValueError):
                releases.install('mihomo', runtime, runtime/'bin')
            self.assertEqual(dest.read_bytes(), raw)
            self.assertFalse(list(runtime.glob('.download-*')))

    def test_yes_downloads_both_and_registers_both_even_if_release_missing(self):
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work:
            args = ['init.py','--runtime',work,'--config',work+'/config.yaml','--bin-dir',work+'/bin','-y']
            with patch.object(sys,'argv',args), patch.object(init,'initialize') as initialize, patch.object(init,'install',side_effect=[None,ValueError('no release')]) as install, patch.object(init,'register') as register:
                self.assertEqual(init.main(),1)
                self.assertEqual([c.args[0] for c in install.call_args_list],['mihomo','tui'])
                self.assertEqual([c.args[0] for c in register.call_args_list],['zsh','bash'])

    def test_component_does_not_prompt_or_register(self):
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work:
            args=['init.py','--runtime',work,'--config',work+'/config.yaml','--bin-dir',work+'/bin','tui']
            with patch.object(sys,'argv',args), patch.object(init,'initialize'), patch.object(init,'install') as install, patch.object(init,'register') as register, patch('builtins.input',side_effect=AssertionError('unexpected prompt')):
                self.assertEqual(init.main(),0)
                self.assertEqual(install.call_args.args[0],'tui')
                register.assert_not_called()

    def test_first_provider_removes_only_initializer_placeholder(self):
        import argparse
        from config import load_config, add_provider
        with tempfile.TemporaryDirectory(dir=TEST_DIR) as work:
            path=Path(work)/'config.yaml';init.initialize(Path(work),path)
            config=load_config(path)
            args=argparse.Namespace(name='airport',file=None,url='https://example.invalid/sub',provider_path='./providers/airport.yaml',group=None)
            add_provider(config,args)
            self.assertNotIn('clash-init-placeholder',config)
            for group in config['proxy-groups'][1:]:
                self.assertEqual(group['use'],['airport'])
                self.assertEqual(group['proxies'],[])


if __name__ == '__main__': unittest.main()
