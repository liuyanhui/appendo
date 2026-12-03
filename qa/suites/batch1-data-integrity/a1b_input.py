# -*- coding: utf-8 -*-
"""A1b：接 A1——TC-006b 草稿三通道、TC-002 追加、TC-004 重复提示。起点：输入框已开且已打 DRAFT1。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, count_text, entry_boxes, ime_shown, hide_ime, field_text,
                type_into, tap_outside_dialog, tmsg, field, run)  # 收编时补：原脚本用到却没导入，走到这一步会 NameError


def toast_now(pattern):
    return tmsg(wait_toast(pattern))


def main():
    ensure_app()
    ns = snap()
    if not has(ns, '手动输入内容'):
        raise Fail('起点不对：输入框没开着')
    got = field_text(ns)
    check(got == 'DRAFT1', '起点输入框内容不是 DRAFT1：%r' % got)
    ev('A1b 起点：输入框开着，内容 %r' % got)

    # --- TC-006b 通道一：点外
    tap_outside_dialog()
    ns = snap()
    check(not has(ns, '手动输入内容'), '点外没有关掉输入框')
    check(count_text(ns) == 0, '点外关窗后列表应仍为 0 条：%r' % count_text(ns))
    ns = tap('手动输入')
    got = field_text(ns)
    check(got == 'DRAFT1', '点外重开后草稿不是 DRAFT1：%r' % got)
    ev('TC-006b ✅ 通道一（点外）：关窗、未保存（仍 0 条）；重开输入框草稿仍为 %r' % got)

    # --- TC-006b 通道二：取消
    hide_ime()
    ns = tap('取消')
    check(not has(ns, '手动输入内容'), '取消没有关掉输入框')
    ns = tap('手动输入')
    got = field_text(ns)
    check(got == 'DRAFT1', '取消重开后草稿不是 DRAFT1：%r' % got)
    ev('TC-006b ✅ 通道二（取消）：重开草稿仍为 %r' % got)

    # --- TC-006b 通道三：系统返回
    if not ime_shown():
        tap(xy=center(field(ns)['box']), wait=0.9)
    check(ime_shown(), '输入法没弹出来')
    key(4)
    time.sleep(0.8)
    ns = snap()
    guard_ui(ns, '手动输入内容')
    check(not ime_shown(), '第一次返回没收起输入法')
    key(4)
    time.sleep(0.8)
    ns = snap()
    check(not has(ns, '手动输入内容'), '第二次返回没有关掉输入框')
    ns = tap('手动输入')
    got = field_text(ns)
    check(got == 'DRAFT1', '返回重开后草稿不是 DRAFT1：%r' % got)
    ev('TC-006b ✅ 通道三（系统返回：第一次先收输入法、第二次关窗）：重开草稿仍为 %r' % got)

    # --- TC-002 保存＝追加
    hide_ime()
    toasts(reset=True)
    ns = tap('保存')
    t = toast_now('已追加|追加失败')
    check(t == '已追加', 'toast 不是「已追加」：%r' % t)
    check(not has(ns, '手动输入内容'), '保存后输入框没关')
    ns = snap()
    check(count_text(ns) == 1, '保存后计数不是 1：%r' % count_text(ns))
    check(len(entry_boxes(ns, 'DRAFT1')) == 1, '列表里没有 DRAFT1')
    ev('TC-002 ✅ 手动输入「DRAFT1」保存：toast「%s」；列表 +1 →「已收集 1 条」' % t)
    ns = tap('手动输入')
    got = field_text(ns)
    check(got == '', '保存成功后重开输入框应为空，实际 %r' % got)
    hide_ime()
    tap('取消')
    ev('TC-006b ✅ 保存成功才清空：重开输入框为空')

    # --- TC-004 重复内容非阻塞提示（5 秒节流内连打两次）
    for i in range(2):
        toasts(reset=True)
        ns = tap('手动输入')
        guard_ui(ns, '手动输入内容')
        ns = type_into(ns, 'QA_M2')
        hide_ime()
        ns = tap('保存')
        t = toast_now('已追加|追加失败')
        ns = snap()
        check(count_text(ns) == 2 + i, '计数不对：%r' % count_text(ns))
        ev('TC-004 第 %d 次「QA_M2」：%s；「已收集 %d 条」' % (i + 1, t, count_text(ns)))
    check(len(entry_boxes(ns, 'QA_M2')) == 2, '列表里应有两条 QA_M2')
    shot('a1-after-input')
    ev('A1 结束：列表 3 条（QA_M2、QA_M2、DRAFT1，新在上）；截图 out/a1-after-input.png')


run(main)
