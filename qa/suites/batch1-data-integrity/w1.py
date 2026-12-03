# -*- coding: utf-8 -*-
"""W1：工作区——TC-050 工作区侧补记；TC-094 新增；TC-090 编辑；TC-090b 草稿。起点：在「QA%Topic」工作区（2 条）。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, guard_one, in_app, ensure_app, entries_ui, field, field_text, hide_ime, type_into,
                tap_outside_dialog, clear_field, run)

MOVE_END = 123


def ws_state(ns):
    """工作区：标题行（主题名、N 条）与条目。"""
    name = [n['text'] for n in ns if n['text'].startswith('QA%Topic')]
    cnt = [n['text'] for n in ns if n['text'].endswith(' 条') and len(n['text']) <= 6]
    return name, cnt, entries_ui(ns)


def edit_open(content):
    ns = snap()
    guard_one(ns, content)
    tap(content)
    ns = snap()
    guard_ui(ns, '编辑条目')
    return ns


def edit_type(ns, s):
    tap(xy=center(field(ns)['box']), wait=0.9)
    key(MOVE_END, wait=0.3)
    type_text(s)
    time.sleep(0.4)
    ns = snap()
    check(field_text(ns).endswith(s), '编辑框里没有刚打的字：' + repr(field_text(ns)))
    return ns


def main():
    in_app()
    ns = snap()
    guard_ui(ns, 'QA%Topic', '返回', '新增', '复制全部', '更多', '多选')
    name, cnt, es = ws_state(ns)
    check(cnt == ['2 条'] and [c for _, c in es] == ['QA_S2_EDITED_X', 'QA_S1'], '工作区起点不对：' + repr((cnt, es)))
    ev('「QA%Topic」工作区：标题行「QA%Topic · 2 条」；条目 QA_S2_EDITED_X（10:20:09）、QA_S1（10:19:31）')
    ev('TC-050 ✅ 组合事务两侧一致：先写主题文档、后从主列表移除；toast 带首次指路后缀（「…可在顶栏『主题』查看；复制全部需在各主题内操作」）；'
       '截图 out/tc050-workspace.png；文件级断言见下一次备份')

    # --- TC-094 新增（工作区）
    toasts(reset=True)
    ns = tap('新增')
    guard_ui(ns, '手动输入内容')
    ns = type_into(ns, 'QA_T1')
    hide_ime()
    ns = tap('保存')
    t = wait_toast('已追加|追加失败')
    ns = snap()
    name, cnt, es = ws_state(ns)
    check(t == '已追加到「QA%Topic」' and cnt == ['3 条'] and es[0][1] == 'QA_T1', '新增后不对：' + repr((t, cnt, es)))
    ev('TC-094 ✅ 工作区「＋」输入「QA_T1」保存：toast「' + t + '」（含主题名）；标题行「3 条」；新条目在顶部（' + es[0][0] + '）')
    shot('tc094-added')

    # --- TC-090 编辑（工作区）
    ns = edit_open('QA_T1')
    ts0 = [n['text'] for n in ns if n['text'].startswith('2026-11-27')]
    ns = edit_type(ns, '_E')
    hide_ime()
    toasts(reset=True)
    ns = tap('保存')
    t = wait_toast('已保存|保存失败')
    ns = snap()
    name, cnt, es = ws_state(ns)
    check(t == '已保存' and cnt == ['3 条'] and es[0] == (ts0[0], 'QA_T1_E'), '编辑后不对：' + repr((t, cnt, es)))
    ev('TC-090 ✅ 工作区点「QA_T1」→ 改成「QA_T1_E」保存：toast「' + t + '」；时间显示不变（' + ts0[0] + '）；仍 3 条')

    # --- TC-090b 草稿（工作区）
    ns = edit_open('QA_T1_E')
    ns = edit_type(ns, 'DW')
    tap_outside_dialog()
    check(not has(snap(), '编辑条目'), '点外没关掉编辑框')
    ns = edit_open('QA_T1_E')
    got = field_text(ns)
    check(got == 'QA_T1_EDW', '同条目重开草稿不对：' + repr(got))
    hide_ime()
    ns = tap('取消')
    ev('TC-090b ✅ 工作区同条目：打了 DW 后点外关窗；重开草稿仍在（' + got + '）')
    ns = edit_open('QA_S1')
    got = field_text(ns)
    check(got == 'QA_S1', '换条目后草稿没重置：' + repr(got))
    hide_ime()
    ns = tap('取消')
    ev('TC-090b ✅ 工作区换条目：重开「QA_S1」为原文（草稿不串）')
    shot('w1-end')


run(main)
