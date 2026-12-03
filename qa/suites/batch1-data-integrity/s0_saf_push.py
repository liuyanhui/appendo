# -*- coding: utf-8 -*-
"""SAF 段准备：本地生成测试用数据文件并推到 /sdcard/Download/appendo-qa/。"""
import hashlib
import os
import subprocess
import sys

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev

LOCAL = SAF_DIR
REMOTE_DIR = '/sdcard/Download/appendo-qa'


def entry(ts, content):
    return '\n---\n\n## %s\n\n%s\n\n---\n' % (ts, content)


FILES = {
    'qa.md': '# Appendo\n' + entry('2026-01-01 10:00:00.000', 'QA_SAF_A') + entry('2026-01-01 10:00:01.000', 'QA_DUP')
             + entry('2026-01-01 10:00:02.000', 'QA_DUP') + entry('2026-01-01 10:00:03.000', 'QA_SAF_B'),
    'empty.md': '',
    'ro.md': '# Appendo\n' + entry('2026-01-02 09:00:00.000', 'QA_RO'),
}

os.makedirs(LOCAL, exist_ok=True)
sh('mkdir -p %s' % REMOTE_DIR)
for name, text in FILES.items():
    p = os.path.join(LOCAL, name).replace('\\', '/')
    with open(p, 'wb') as f:
        f.write(text.encode('utf-8'))
    r = run(['push', p, REMOTE_DIR + '/' + name], None, 60)
    out = r.stdout.decode('utf-8', 'replace').strip().replace('\r', '')
    data = execout('cat %s/%s' % (REMOTE_DIR, name))
    ev('推送 %s（%d 字节，sha256 前 16 位 %s）→ %s；设备端回读一致＝%s' % (
        name, len(text.encode('utf-8')), sha(text.encode('utf-8')), out[-60:], data == text.encode('utf-8')))
print(sh('ls -la %s' % REMOTE_DIR))
print('stat:', sh("stat -c '%%n %%a %%U %%G %%s' " + REMOTE_DIR + '/*'))
