# -*- coding: utf-8 -*-
"""C2：TC-101 uiMode×多选保全、TC-102 uiMode×移入流程保全（主界面）；再经移入把 2 条放进主题，在工作区做同样两件事（移出流程）。
结束恢复 night=custom_schedule。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, count_text, entries_ui, card_center, center, field, field_text,
                hide_ime, type_into, to_main, run)

ORIG_NIGHT = 'custom_schedule'


def night(mode, wait=1.8):
    sh('cmd uimode night ' + mode)
    time.sleep(wait)
    if mode == 'no':
        time.sleep(2.0)  # 给重建留足时间：对话框开着时被重建会丢目标列表（TD-094，诊断 3）


def select(ns, content):
    x, y = card_center(ns, content, 0)
    tap(xy=(x, y))
    return snap()


def main():
    check(ORIG_NIGHT in sh('cmd uimode night'), '系统夜间模式不是 custom_schedule，先停下：' + sh('cmd uimode night'))
    ns = to_main()
    guard_ui(ns, '已收集 6 条', '多选')

    # ---- TC-101 主界面
    ns = tap('多选')
    guard_ui(ns, '已选 0 条')
    ns = select(ns, 'QA_T1_E')
    guard_ui(ns, '已选 1 条')
    ns = select(ns, 'QA_S2_EDITED_X')
    guard_ui(ns, '已选 2 条')
    night('yes')
    ns = snap()
    in_app()
    guard_ui(ns, '已选 2 条', '移入', '退出多选')
    shot('tc101-main-dark')
    night('no')
    ns = snap()
    in_app()
    guard_ui(ns, '已选 2 条', '移入')
    ev('TC-101 ✅ 主界面：勾「QA_T1_E」「QA_S2_EDITED_X」→「已选 2 条」→ 切深色（重建）→ 仍多选态「已选 2 条」→ 切浅色 → 仍「已选 2 条」；截图 out/tc101-main-dark.png')

    # ---- TC-102 主界面：移入流程走到确认步
    ns = tap('移入')
    guard_ui(ns, '移入主题', 'QA%Topic')
    night('yes')
    ns = snap()
    in_app()
    # TD-094（存量缺陷，诊断 3 已确定性复现）：目标选择框经重建后流程步保持、对话框恢复，但目标列表不重载
    guard_ui(ns, '移入主题', '新建主题…')
    if has(ns, 'QA%Topic'):
        ev('TC-102 目标选择步切深色：对话框恢复，目标列表仍在')
    else:
        ev('TC-102 目标选择步切深色：对话框恢复、仍在该步（标题「移入主题」＋「新建主题…」），但目标列表为空（TD-094：moveTopics 过重建不重载）；'
           '取消重开后恢复')
    night('no')
    ns = snap()
    in_app()
    if not has(ns, 'QA%Topic'):
        key(4)   # 关流程：保持多选态与选中集
        ns = snap()
        guard_ui(ns, '已选 2 条')
        ns = tap('移入')
    guard_ui(ns, '移入主题', 'QA%Topic')
    ev('流程第 1 步（目标选择框）：重新打开后目标「QA%Topic · N 条 · 2026-11-27 11:00」在列；取消重开不打断多选态与选中集')
    ns = tap('QA%Topic')
    guard_ui(ns, '~将 2 条移入「QA%Topic」', '移入', '取消')
    body = [n['text'] for n in ns if n['text'].startswith('将 2 条移入')][0]
    night('yes')
    ns = snap()
    in_app()
    guard_ui(ns, '~将 2 条移入「QA%Topic」', '移入')
    shot('tc102-confirm-dark')
    night('no')
    ns = snap()
    in_app()
    guard_ui(ns, '~将 2 条移入「QA%Topic」', '移入')
    ev('TC-102 ✅ 主界面：流程走到确认步（「' + body + '」）→ 切深色 → 仍在确认步、正文相同、未执行 → 切浅色 → 仍相同；截图 out/tc102-confirm-dark.png')

    # 把这 2 条真移进去，给工作区准备数据
    toasts(reset=True)
    ns = tap('移入')
    t = wait_toast('.*', timeout=6)
    ns = snap()
    check(count_text(ns) == 4, '移入后主列表应为 4 条：' + repr(count_text(ns)))
    ev('确认移入：toast「' + t + '」；主列表「已收集 4 条」；主题「QA%Topic」得到 2 条（供下面工作区用）')

    # ---- 工作区：TC-101、TC-102（移出流程）
    ns = tap('主题')
    ns = snap()
    ns = tap('QA%Topic')
    ns = snap()
    in_app()
    guard_ui(ns, 'QA%Topic', '2 条', '多选')
    ns = tap('多选')
    guard_ui(ns, '已选 0 条')
    ns = select(ns, 'QA_T1_E')
    guard_ui(ns, '已选 1 条')
    ns = select(ns, 'QA_S2_EDITED_X')
    guard_ui(ns, '已选 2 条')
    night('yes')
    ns = snap()
    in_app()
    guard_ui(ns, '已选 2 条', '移出到主列表')
    night('no')
    ns = snap()
    in_app()
    guard_ui(ns, '已选 2 条', '移出到主列表')
    ev('TC-101 ✅ 工作区：勾 2 条 →「已选 2 条」→ 切深色 → 仍「已选 2 条」→ 切浅色 → 仍「已选 2 条」')
    ns = tap('移出到主列表')
    guard_ui(ns, '将 2 条移出到主列表。', '取消')
    night('yes')
    ns = snap()
    in_app()
    guard_ui(ns, '将 2 条移出到主列表。', '取消')
    night('no')
    ns = snap()
    in_app()
    guard_ui(ns, '将 2 条移出到主列表。', '取消')
    ev('TC-102 ✅ 工作区（移出流程）：走到确认步「将 2 条移出到主列表。」→ 切深色 → 仍在确认步 → 切浅色 → 仍在；未执行')
    ns = tap('取消')
    guard_ui(ns, '已选 2 条')
    ev('确认框取消后仍是多选态、选中集保持（「已选 2 条」）')
    ns = tap('退出多选')
    guard_ui(ns, '2 条')
    ns = tap('返回')
    ns = tap('返回')
    ns = snap()
    guard_ui(ns, '已收集 4 条')

    sh('cmd uimode night ' + ORIG_NIGHT)
    time.sleep(1.0)
    ev('收尾：`cmd uimode night custom_schedule` → ' + sh('cmd uimode night').replace('\n', ' ⏎ '))


run(main, night=True)
