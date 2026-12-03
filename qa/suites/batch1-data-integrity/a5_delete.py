# -*- coding: utf-8 -*-
"""A5：TC-007 右滑删除（主界面）。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, count_text, entry_boxes, entries_ui, card_center, swipe_right_at,
                mark, run)


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '已收集 6 条')
    check(len(entries_ui(ns)) == 6, '起点应为 6 条：' + repr(entries_ui(ns)))
    # 若上一轮的确认框还开着，先取消
    if has(ns, '删除条目'):
        ns = tap('取消')

    x, y = card_center(ns, 'QA_M2', 0)
    swipe_right_at(x, y)
    ns = snap()
    guard_ui(ns, '删除条目', '确定要删除这条内容吗？此操作无法撤销。', '取消', '删除')
    shot('tc007-confirm')
    ev('TC-007 右滑上了一条「QA_M2」（`input swipe 150→930，250ms`）→ 直接弹确认框「删除条目」：正文「确定要删除这条内容吗？此操作无法撤销。」＋取消／删除；截图 out/tc007-confirm.png')

    # 取消不动
    ns = tap('取消')
    check(not has(ns, '删除条目'), '取消后确认框还在')
    es = entries_ui(ns)
    check(count_text(ns) == 6 and len(es) == 6, '取消后列表变了：' + repr((count_text(ns), es)))
    ev('TC-007 ✅ 取消：确认框关闭，列表 6 条不变（' + str([c for _, c in es]) + '）')

    # 再滑同一条 → 删除：删的是被滑的那条（上了一条，时间 10:14:22）
    x, y = card_center(ns, 'QA_M2', 0)
    swipe_right_at(x, y)
    ns = snap()
    guard_ui(ns, '删除条目')
    mark()
    ns = tap('删除')
    t = wait_toast('已删除|删除失败')
    check(t == '已删除', 'toast 不对：' + repr(t))
    ns = snap()
    es = entries_ui(ns)
    check(count_text(ns) == 5 and len(es) == 5, '删除后列表不对：' + repr((count_text(ns), es)))
    left = [ts for ts, c in es if c == 'QA_M2']
    check(left == ['2026-11-27 10:13:38'], '剩下的 QA_M2 应是 10:13:38 邦条：' + repr(left))
    ev('TC-007 ✅ 确认删除：toast「' + t + '」；列表 6→5；剩下的一条 QA_M2 时间是 ' + str(left) + '——删掉的是被滑的那条（10:14:22），另一条没动')
    shot('tc007-after')


run(main)
