# -*- coding: utf-8 -*-
"""A4a：主界面条目回归——TC-005 编辑、TC-006 编辑草稿、TC-009 复制全部（粘贴核对）、TC-008 长按复制。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, guard_one, in_app, ensure_app, count_text, entry_boxes, ime_shown, hide_ime, field,
                field_text, type_into, tap_outside_dialog, mark, run)

MOVE_END = 123
PASTE = 279


def edit_open(content):
    ns = snap()
    in_app()
    guard_one(ns, content)
    tap(content)
    ns = snap()
    guard_ui(ns, '编辑条目')
    return ns


def edit_type(ns, s):
    """点输入框、光标移到末尾、追加打字。"""
    tap(xy=center(field(ns)['box']), wait=0.9)
    key(MOVE_END, wait=0.3)
    type_text(s)
    time.sleep(0.4)
    ns = snap()
    if not field_text(ns).endswith(s):
        raise Fail('编辑框里没有刚打的字：%r' % field_text(ns))
    return ns


def paste_read():
    """打开手动输入框 → 粘贴剪贴板 → 读出文本（随后取消，不保存）。"""
    ns = snap()
    guard_ui(ns, '手动输入')
    tap('手动输入')
    ns = snap()
    guard_ui(ns, '手动输入内容')
    if field_text(ns) != '':
        raise Fail('输入框不是空的：%r' % field_text(ns))
    tap(xy=center(field(ns)['box']), wait=1.0)
    key(PASTE, wait=1.0)
    ns = snap()
    text = field_text(ns)
    hide_ime()
    ns = tap('取消')
    check(not has(ns, '手动输入内容'), '取消没关掉输入框')
    return text


def main():
    ensure_app()
    ns = snap()
    in_app()
    # 先关掉探索时打开的编辑框（如果开着）
    if has(ns, '编辑条目'):
        hide_ime()
        ns = tap('取消')
    guard_ui(ns, '已收集 6 条')
    guard_one(ns, 'QA_S2')
    ev('A4a 起点：主列表 6 条')

    # --- TC-005 编辑
    ns = edit_open('QA_S2')
    ts0 = [n['text'] for n in ns if n['text'].startswith('2026-11-27')]
    f0 = field_text(ns)
    if f0 == 'QA_S2':
        ns = edit_type(ns, '_EDITED')
    else:
        # 上一轮已打过字、对话框被取消后草稿保留（TC-006 行为）——接着存即可
        ev('备注：重开「QA_S2」编辑框看到的是上一轮未保存的草稿 %r（取消后草稿保留，TC-006 行为的旁证）' % f0)
    check(field_text(ns) == 'QA_S2_EDITED', '编辑框内容不对：%r' % field_text(ns))
    hide_ime()
    mark()
    ns = tap('保存')
    t = wait_toast('已保存|保存失败|追加失败')
    check(t == '已保存', 'toast 不对：%r' % t)
    check(not has(ns, '编辑条目'), '保存后编辑框没关')
    ns = snap()
    check(count_text(ns) == 6 and len(entry_boxes(ns, 'QA_S2_EDITED')) == 1 and not entry_boxes(ns, 'QA_S2'),
          'TC-005 列表不对：count=%r' % count_text(ns))
    ev('TC-005 ✅ 点条目「QA_S2」（标题区时间 %s）→ 编辑框初值 QA_S2 → 末尾加「_EDITED」→ 保存：toast「%s」；列表该条变为 QA_S2_EDITED，仍 6 条（时间戳不变走文件级断言，见 A5 备份检查点）'
       % (ts0, t))

    # --- TC-006 编辑草稿保全
    ns = edit_open('QA_S2_EDITED')
    ns = edit_type(ns, 'DRAFTX')
    tap_outside_dialog()
    check(not has(snap(), '编辑条目'), '点外没关掉编辑框')
    ns = edit_open('QA_S2_EDITED')
    got = field_text(ns)
    check(got == 'QA_S2_EDITEDDRAFTX', '同条目重开草稿不对：%r' % got)
    hide_ime()
    ns = tap('取消')
    ev('TC-006 ✅ 同条目：打了 DRAFTX 后点外关窗、未保存；重开同一条草稿仍在（%r）' % got)
    ns = edit_open('DRAFT1')
    got = field_text(ns)
    check(got == 'DRAFT1', '换条目后草稿没重置：%r' % got)
    hide_ime()
    tap('取消')
    ev('TC-006 ✅ 换条目：重开「DRAFT1」编辑框为原文 %r（草稿不串）' % got)

    # --- TC-009 复制全部
    mark()
    ns = tap('复制全部')
    t = wait_toast('已复制全部内容|暂无内容可复制|复制失败')
    check(t == '已复制全部内容', 'TC-009 toast 不对：%r' % t)
    text = paste_read()
    ev('TC-009 toast「%s」；把剪贴板粘贴进手动输入框读回 %d 字符，零宽字符 %d 个：' % (t, len(text), text.count(ZWSP)))
    print('--- 剪贴板读回（⏎ 为换行）---')
    print(text.replace('\n', '⏎\n'))
    print('--- 结束 ---')
    open(OUT + '/copy-all-default.txt', 'w', encoding='utf-8').write(text)
    import re
    tss = re.findall(r'(?m)^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})$', text)
    contents = ['QA_S2_EDITED', 'QA_S1', 'QA_S1', 'QA_M2', 'QA_M2', 'DRAFT1']
    check(tss == ['2026-11-27 10:20:09', '2026-11-27 10:19:31', '2026-11-27 10:18:29',
                  '2026-11-27 10:14:22', '2026-11-27 10:13:38', '2026-11-27 10:12:28'], '复制全部的时间戳行不对：%r' % tss)
    check(text.count(ZWSP) == 0 and all(('\n\n%s\n\n' % c) in text for c in contents), '复制全部内容不对')
    check(not re.search(r'(?m)^## ', text) and '# Appendo' not in text, '复制全部含结构标记')
    ev('TC-009 ✅ 复制全部＝6 条「秒级时间戳＋空行＋用户原文」，条目间以 --- 分隔；无 ## 标题行、无 # Appendo、无零宽字符；原文存 out/copy-all-default.txt')

    # --- TC-008 长按复制
    ns = snap()
    guard_one(ns, 'QA_S2_EDITED')
    mark()
    x, y = center(entry_boxes(ns, 'QA_S2_EDITED')[0]['box'])
    sh('input swipe %d %d %d %d 900' % (x, y, x, y))
    time.sleep(1.0)
    t = wait_toast('已复制|复制失败|追加失败', timeout=3.0)
    ns = snap()
    check(not has(ns, '编辑条目') and not has(ns, '手动输入内容'), '长按后弹出了别的框')
    text = paste_read()
    check(text == 'QA_S2_EDITED' and ZWSP not in text, '长按复制读回不对：%r' % text)
    ev('TC-008 ✅ 长按「QA_S2_EDITED」：toast「%s」；粘贴读回恰为该条原文 %r（无时间戳、无零宽字符）' % (t, text))
    shot('a4a-after-edit')


run(main)
