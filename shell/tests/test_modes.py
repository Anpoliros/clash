#!/usr/bin/env python3
"""模式切换隔离回归：替换内核和桌面操作验证无须先关闭。
修改时间：2026-12-06 01:00:00 +08:00
"""
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

class ModeTest(unittest.TestCase):
    def test_running_modes_reload_without_stop(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'shell/tests') as work:
            script = '''
source shell/modes.sh
LOGS_DIR="$1"
config_get() { echo true; }
set_tun_enabled() { echo "tun=$1"; }
is_running() { return 0; }
reload_running_config() { echo reload; }
system_proxy_cmd() { echo "system=$1"; }
export_proxy_env() { echo export; }
unset_proxy_env() { echo unset; }
proxy_env_signature() { echo signature; }
register_proxy_env_hook() { :; }
info() { echo "$*"; }
switch_mode "$2"
'''
            for mode in ['shell','sys','tun']:
                r=subprocess.run(['bash','-c',script,'test',work,mode],cwd=ROOT,text=True,capture_output=True,check=True)
                self.assertIn('reload',r.stdout)
                self.assertIn('tun='+('true' if mode=='tun' else 'false'),r.stdout)
                self.assertIn('system='+('on' if mode=='sys' else 'off'),r.stdout)
                self.assertEqual((Path(work)/'mode').read_text().strip(),mode)

if __name__=='__main__': unittest.main()
