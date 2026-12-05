#!/usr/bin/env python3
"""追加 CLI 失败记录；仅记录子命令和退出码，避免订阅参数进入日志。
用法：error_history.py 日志路径 子命令 退出码。修改时间：2026-12-06 01:00:00 +08:00
"""
import json
import os
import sys
import time
from pathlib import Path

if __name__ == '__main__':
    path = Path(sys.argv[1])
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_APPEND | os.O_WRONLY | os.O_CREAT, 0o600)
    with os.fdopen(fd, 'a') as stream:
        stream.write(json.dumps(dict(timestamp=int(time.time()), operation='clash '+sys.argv[2], error='exit status '+sys.argv[3]), ensure_ascii=False)+'\n')
