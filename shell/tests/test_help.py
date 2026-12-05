#!/usr/bin/env python3
"""帮助回归：危险子命令的 -h 不触发内核或系统设置。
修改时间：2026-12-06 02:30:00 +08:00
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
class HelpTest(unittest.TestCase):
    def test_subcommands_show_help_without_creating_runtime_files(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'shell/tests') as work:
            env = dict(os.environ, CLASH_DIR=work, CLASH_LOGS_DIR=work+'/logs')
            for cmd in ['init','on','shell','sys','tun','off','status','log','sync','tui','providers']:
                for flag in ['-h','--help']:
                    result = subprocess.run(['bash',str(ROOT/'shell/clash'),cmd,flag],env=env,capture_output=True,text=True)
                    self.assertEqual(result.returncode,0,result.stderr)
                    self.assertTrue(result.stdout.strip())
            self.assertEqual(list(Path(work).iterdir()),[])
if __name__=='__main__': unittest.main()
