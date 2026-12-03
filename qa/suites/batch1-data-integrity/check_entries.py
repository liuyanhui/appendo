# -*- coding: utf-8 -*-
"""离线核对：解析已落盘的备份文件，打印条目块。用法: python -I check_entries.py <tag> [...]"""
import sys

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import entries_of, dump_entries, diff_entries  # noqa

for tag in sys.argv[1:]:
    data = open(OUT + '/' + tag + '.Appendo.md', 'rb').read()
    txt, es = dump_entries(tag, data)
    print(txt)
    for t, c, b in es:
        print('   %-29s %-18s 块 %4d 字节 sha=%s' % (t, c[:18], len(b), sha(b)))
if len(sys.argv) == 3:
    a = entries_of(open(OUT + '/' + sys.argv[1] + '.Appendo.md', 'rb').read())[1]
    b = entries_of(open(OUT + '/' + sys.argv[2] + '.Appendo.md', 'rb').read())[1]
    same, changed = diff_entries(a, b)
    print('未变 %d 条：%s' % (len(same), [(t, c) for t, c in same]))
    print('变化：%s' % changed)
