# -*- coding: utf-8 -*-
"""A2b：TC-004 证据更正；默认数据文件字节级检查点（adb backup）。"""
import re
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, ensure_app, count_text, run
import abk  # noqa

ev('更正上一条 TC-004：当时 logcat 里只剩后一条，脚本把两条写颠了。两次 toast 的 logcat 原始行（10:14:47 手工取，设备时间）为 '
   '「11-27 10:13:38.341 已追加」与「11-27 10:14:22.554 已追加（已有相同内容 1 条）」——第 1 次无旁注、第 2 次带重复计数旁注，符合 TC-004。')

ensure_app()
ns = snap()
guard_ui(ns, '已收集 3 条')
ev('A2 备份检查点：界面「已收集 3 条」，条目自上而下 %s' % [n['text'] for n in ns if n['text'] in ('QA_M2', 'DRAFT1')])
fl = abk.external_files(abk.backup('a2-default-3'))
check('ext/Appendo.md' in fl, '备份里没有 ext/Appendo.md')
data = fl['ext/Appendo.md']
ev('默认数据文件（adb backup 取字节）：%d 字节 sha=%s' % (len(data), sha(data)))
text = data.decode('utf-8')
tss = re.findall(r'^## (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3})$', text, re.M)
ev('时间戳行（文件顺序）：%s' % tss)
check(len(tss) == 3 and all(re.match(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}$', t) for t in tss), '时间戳不是 3 条毫秒形态')
check(tss == sorted(tss) and len(set(tss)) == 3, '时间戳不是严格递增')
check(text.count('QA_M2') == 2 and text.count('DRAFT1') == 1, '内容条数不对')
ev('TC-002 ✅（文件级）新条目时间戳为毫秒形态 `## yyyy-MM-dd HH:mm:ss.SSS`，三条严格递增无重号；内容 QA_M2×2、DRAFT1×1；零宽字符 %d 个' % text.count(ZWSP))
print(vis(text))
ev('备份内其余文件：%s' % sorted(k for k in fl if k != 'ext/Appendo.md'))
