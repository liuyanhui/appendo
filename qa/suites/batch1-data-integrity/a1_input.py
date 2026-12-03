# -*- coding: utf-8 -*-
"""A1：主界面手动输入回归——TC-002 追加、TC-003 空校验、TC-006b 草稿三通道、TC-004 重复提示。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, count_text, entry_boxes, ime_shown, hide_ime, field_text,
                type_into, tap_outside_dialog, field, run)  # 收编时补：原脚本用到却没导入，走到这一步会 NameError


def main():
    ensure_app()
    ns = snap()
    guard_ui(ns, '已收集 0 条', '手动输入')
    ev('A1 起点：主列表「已收集 0 条」')

    # --- TC-003 空内容拦截
    ns = tap('手动输入')
    guard_ui(ns, '手动输入内容')
    toasts(reset=True)
    ns = tap('保存')
    t = wait_toast('内容不能为空|已追加|追加失败')
    guard_ui(ns, '手动输入内容')
    ev('TC-003 ✅ 空内容点保存：toast「%s」；对话框未关' % t.split('APPENDO_TOAST:')[-1].strip())

    # --- TC-006b 通道一：点外
    ns = type_into(ns, 'DRAFT1')
    tap_outside_dialog()
    ns = snap()
    if has(ns, '手动输入内容'):
        raise Fail('点外没有关掉输入框')
    ns = tap('手动输入')
    got = field_text(ns)
    check(got == 'DRAFT1', '点外重开后草稿不是 DRAFT1：%r' % got)
    ev('TC-006b ✅ 通道一（点外）：关窗不保存；重开输入框草稿仍为 %r' % got)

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
        ns = snap()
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
    ev('TC-006b ✅ 通道三（系统返回；第一次返回先收输入法、第二次关窗）：重开草稿仍为 %r' % got)

    # --- TC-002 保存草稿＝追加：毫秒时间戳走文件级断言（备份检查点见 A2）
    hide_ime()
    toasts(reset=True)
    ns = tap('保存')
    t = wait_toast('^.*APPENDO_TOAST: 已追加')
    check(not has(ns, '手动输入内容'), '保存后输入框没关')
    ns = snap()
    check(count_text(ns) == 1, '保存后计数不是 1：%r' % count_text(ns))
    check(len(entry_boxes(ns, 'DRAFT1')) == 1, '列表里没有 DRAFT1')
    ev('TC-002 ✅ 手动输入「DRAFT1」保存：toast「%s」；列表 +1 →「已收集 1 条」' % t.split('APPENDO_TOAST:')[-1].strip())
    ns = tap('手动输入')
    got = field_text(ns)
    check(got == '', '保存成功后重开输入框应为空，实际 %r' % got)
    hide_ime()
    tap('取消')
    ev('TC-006b ✅ 保存成功才清空：重开输入框为空')

    # --- TC-004 重复内容非阻塞提示（5 秒节流内连打两次）
    for i, text in enumerate(('QA_M2', 'QA_M2')):
        toasts(reset=True)
        ns = tap('手动输入')
        guard_ui(ns, '手动输入内容')
        ns = type_into(ns, text)
        hide_ime()
        ns = tap('保存')
        t = wait_toast('已追加|追加失败').split('APPENDO_TOAST:')[-1].strip()
        ns = snap()
        check(count_text(ns) == 2 + i, '计数不对：%r' % count_text(ns))
        ev('TC-004 第 %d 次「QA_M2」：%s；「已收集 %d 条」' % (i + 1, t, count_text(ns)))
    shot('a1-after-input')
    ev('A1 结束：列表 3 条（DRAFT1、QA_M2、QA_M2）；截图 out/a1-after-input.png')


run(main)
