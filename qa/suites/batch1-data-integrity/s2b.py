# -*- coding: utf-8 -*-
"""S2b：解析 S2 取到的备份；「暂不设置」后进主列表；TC-001 冷启冒烟。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, ensure_app
import abk  # noqa

fl = abk.external_files(abk.decode_ab(OUT + '/s2-first-launch.ab'))
for k in sorted(fl):
    if 'profileInstalled' not in k:
        ev('备份探针（首启、无数据时）：%s  %d 字节  sha=%s  内容=%r' % (k, len(fl[k]), sha(fl[k]), fl[k][:120].decode('utf-8', 'replace')))
check(any(k == 'ext/Appendo.md' for k in fl), '备份里没有 ext/Appendo.md')

t0 = sh('date +%m-%d %H:%M:%S.000')
ensure_app()
time.sleep(1.0)
ns = snap()
in_app()
if has(ns, '选择存储位置'):
    guard_ui(ns, '打开已有文件', '新建文件', '暂不设置')
    ns = tap('暂不设置')
in_app()
guard_ui(ns, '已收集 0 条', '暂无收集内容', '手动输入', '复制全部', '分享全部', '归档')
shot('tc001-cold-start')
ev('TC-001 ✅（qa 包）冷启冒烟：首启引导点「暂不设置」后主列表「已收集 0 条」＋空态「暂无收集内容」＋四动作网格；截图 out/tc001-cold-start.png')
fat = sh("logcat -d -v time -T '%s' | grep -E 'FATAL EXCEPTION|AndroidRuntime.*%s'" % (t0, PKG))
ev('logcat 自冷启起 FATAL/AndroidRuntime 命中 %d 行：%r' % (len([l for l in fat.splitlines() if l.strip()]), fat[:300]))
sp = sh('run-as %s ls -la shared_prefs' % PKG).replace('\n', ' ⏎ ')
ev('SP 目录：%s' % sp)
