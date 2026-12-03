# -*- coding: utf-8 -*-
"""M2b：起点归档管理页。恢复「Appendo_20261127_113832」→ 主列表 6 条。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, count_text, entries_ui, center, run


def main():
    in_app()
    ns = snap()
    guard_ui(ns, 'Appendo_20261127_113832', '2026-11-27 11:38 · 6 条')
    x, y = center([n for n in ns if n['text'] == 'Appendo_20261127_113832'][0]['box'])
    fg_ok()
    swipe(930, y, 150, y, 250, wait=1.2)
    ns = snap()
    guard_ui(ns, '追加到当前文档')
    toasts(reset=True)
    ns = tap('追加')
    t = wait_toast('.*', timeout=6)
    ns = tap('返回')
    ns = snap()
    check(count_text(ns) == 6, '恢复后不是 6 条：' + repr(count_text(ns)))
    ev('恢复「Appendo_20261127_113832」：toast「' + t + '」；主列表回到「已收集 6 条」 ' + str([c for _, c in entries_ui(ns)]))


run(main)
