# -*- coding: utf-8 -*-
"""W3d：起点——工作区批量删除确认框开着（将删除所选 2 条条目）。确认 → 核对 → 更多 → 归档…（探索归档并清空）。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, entries_ui, run


def ws(ns):
    cnt = [n['text'] for n in ns if n['text'].endswith(' 条') and len(n['text']) <= 6]
    return cnt, [c for _, c in entries_ui(ns)]


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '删除条目', '将删除所选 2 条条目。', '取消', '删除')
    shot('tc093b-confirm')
    toasts(reset=True)
    ns = tap('删除')
    t = wait_toast('.*', timeout=6)
    ns = snap()
    cnt, cs = ws(ns)
    print('after batch delete:', t, cnt, cs, [n['text'] for n in ns if '已选' in n['text']])
    check(cs == ['QA_T1_E'] and not any('已选' in n['text'] for n in ns), '批量删除后不对：' + repr((t, cnt, cs)))
    ev('TC-093b ✅ 多选勾 2 条 →「删除」→ 确认框「删除条目／将删除所选 2 条条目。」（明示 N）→ 删除：toast「' + t + '」；'
       '工作区「' + str(cnt) + '」只剩 QA_T1_E；已自动退出多选；截图 out/tc093b-confirm.png')
    shot('tc093b-after')

    ns = tap('更多')
    guard_ui(ns, '归档…')
    ns = tap('归档…')
    ns = snap()
    show(ns)


run(main)
