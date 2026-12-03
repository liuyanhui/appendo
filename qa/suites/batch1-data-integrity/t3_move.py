# -*- coding: utf-8 -*-
"""T3：TC-050 主列表多选→移入主题。起点：主界面多选态、已选 0 条。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, guard_one, in_app, ensure_app, count_text, entries_ui, entry_boxes, center, mark, run)


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '已选 0 条', '退出多选', '移入')
    # 勾两条：首条 QA_S2_EDITED_X 与上面那条 QA_S1（核卡：按内容定位，QA_S1 取上面那条）
    guard_one(ns, 'QA_S2_EDITED_X')
    ns = tap('QA_S2_EDITED_X')
    guard_ui(ns, '已选 1 条')
    bs = sorted(entry_boxes(ns, 'QA_S1'), key=lambda n: n['box'][1])
    check(len(bs) == 2, 'QA_S1 应有两条')
    ns = snap()
    x, y = center(sorted(entry_boxes(ns, 'QA_S1'), key=lambda n: n['box'][1])[0]['box'])
    tap(xy=(x, y))
    ns = snap()
    guard_ui(ns, '已选 2 条')
    ev('多选态勾选「QA_S2_EDITED_X」与上面那条「QA_S1」（10:19:31）：顶栏「已选 2 条」')
    shot('tc050-selected')

    ns = tap('移入')
    show(ns)
    shot('tc050-dialog1')


run(main)
