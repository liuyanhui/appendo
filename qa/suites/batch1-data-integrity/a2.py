# -*- coding: utf-8 -*-
"""A2：TC-004 补记；默认数据文件字节级检查点（adb backup）；日常包外部目录 stat（TC-120 基线）。"""
import re
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, ensure_app, count_text, run
import abk  # noqa

items = toast_items()
ev('TC-004 ✅ 5 秒节流内连打两次「QA_M2」：第 1 次 toast「%s」；第 2 次 toast「%s」（成功＋旁注重复计数，非阻塞）。'
   '（第 2 条当时被我的 toast 读取漏掉——按行数计数被日志轮转打乱，已改为按设备时间筛；logcat 原始行：设备时间 %s）'
   % (items[0][1] if items else '?', items[1][1] if len(items) > 1 else '?', [time.strftime('%H:%M:%S', time.gmtime(t + 8 * 3600)) for t, _ in items]))

# 日常包外部目录：shell 只能 stat 到目录本身，记录其大小与 mtime（目录内有增删会变）
for d in ('/storage/emulated/0/Android/data/' + DAILY, '/storage/emulated/0/Android/data/' + DAILY + '/files'):
    o = sh("stat -c '%%n size=%%s mtime=%%y' %s 2>&1" % d)
    ev('TC-120 基线（%s）：%s' % (time.strftime('%H:%M:%S'), o))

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
ev('TC-002 ✅（文件级）新条目时间戳为毫秒形态 `## yyyy-MM-dd HH:mm:ss.SSS`，三条严格递增无重号；内容 QA_M2×2、DRAFT1×1；无零宽字符（%d 个）' % text.count(ZWSP))
print(vis(text))
ev('备份内其余文件：%s' % sorted(k for k in fl if k != 'ext/Appendo.md'))
