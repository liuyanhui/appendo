# -*- coding: utf-8 -*-
"""离线看一份备份里的全部文件。用法: python -I peek_backup.py <tag> [--raw 文件键后缀]"""
import sys

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
import abk  # noqa
from drv import OUT, ZWSP  # noqa

tag = sys.argv[1]
fl = abk.external_files(abk.decode_ab(OUT + '/' + tag + '.ab'))
for k in sorted(fl):
    if 'profileInstalled' in k:
        continue
    v = fl[k]
    print('%-60s %7d' % (k, len(v)))
for arg in sys.argv[2:]:
    if arg.startswith('--raw'):
        suf = arg.split('=', 1)[1]
        for k in sorted(fl):
            if k.endswith(suf):
                print('--- %s' % k)
                print(repr(fl[k].decode('utf-8', 'replace').replace(ZWSP, '<ZWSP>')))
    if arg.startswith('--text'):
        suf = arg.split('=', 1)[1]
        for k in sorted(fl):
            if k.endswith(suf):
                print('--- %s' % k)
                print(fl[k].decode('utf-8', 'replace').replace(ZWSP, '<ZWSP>'))
