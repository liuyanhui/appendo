# -*- coding: utf-8 -*-
"""W3b：工作区多选态——TC-044 移出 1 条（同时间戳那对里剩下的一条）、TC-093b 批量删除 2 条。起点：工作区多选态、已选 0 条。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, entries_ui, card_center, center, run)


def ws(ns):
    cnt = [n['text'] for n in ns if n['text'].endswith(' 条') and len(n['text']) <= 6]
    return cnt, [c for _, c in entries_ui(ns)]


def select(ns, content):
    x, y = card_center(ns, content, 0)
    tap(xy=(x, y))
    return snap()


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '已选 0 条', '移出到主列表', '移入其他主题', '删除')
    ev('工作区多选栏：「退出多选／已选 0 条／移出到主列表／移入其他主题／删除」（TC-043 三钮）')

    # --- TC-044 移出：只勾 QA_M2_X（同时间戳那对里被编辑过的那条）
    ns = select(ns, 'QA_M2_X')
    guard_ui(ns, '已选 1 条')
    ns = tap('移出到主列表')
    print('move-out confirm:', [n['text'] for n in ns if n['text']])
    shot('tc044-confirm')
    toasts(reset=True)
    ns = tap('移出')
    t = wait_toast('.*', timeout=6)
    ns = snap()
    cnt, cs = ws(ns)
    print('after move-out:', t, cnt, cs)
    check('移出到主列表 1 条' in t and cs == ['QA_T1_E', 'QA_S2_EDITED_X', 'QA_S1'], '移出后工作区不对：' + repr((t, cnt, cs)))
    ev('TC-044 勾「QA_M2_X」→「移出到主列表」→ 确认 → toast「' + t + '」；工作区「' + str(cnt) + '」' + str(cs))

    # --- TC-093b 批量删除 2 条
    if not has(ns, '已选'):
        ns = tap('多选')
    guard_ui(ns, '已选 0 条')
    ns = select(ns, 'QA_S1')
    guard_ui(ns, '已选 1 条')
    ns = select(ns, 'QA_S2_EDITED_X')
    guard_ui(ns, '已选 2 条')
    ev('重新进多选：勾「QA_S1」「QA_S2_EDITED_X」→「已选 2 条」')
    ns = tap('删除')
    print('batch delete confirm:', [n['text'] for n in ns if n['text']])
    shot('tc093b-confirm')
    body = [n['text'] for n in ns if n['text'].startswith('确定') or '删除' in n['text']]
    guard_ui(ns, '删除')
    toasts(reset=True)
    ns = tap('删除')
    t = wait_toast('.*', timeout=6)
    ns = snap()
    cnt, cs = ws(ns)
    print('after batch delete:', t, cnt, cs, [n['text'] for n in ns if '已选' in n['text']])
    check(cs == ['QA_T1_E'] and not any('已选' in n['text'] for n in ns), '批量删除后不对：' + repr((t, cnt, cs)))
    ev('TC-093b ✅ 「删除」→ 确认框（' + str(body) + '）→ 删除：toast「' + t + '」；工作区「' + str(cnt) + '」只剩 QA_T1_E；已自动退出多选')


run(main)
