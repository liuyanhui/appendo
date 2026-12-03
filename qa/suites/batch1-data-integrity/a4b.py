# -*- coding: utf-8 -*-
"""A4b：TC-009 判据更正后定论（复制全部）；TC-008 长按复制。"""
import re
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, guard_one, in_app, ensure_app, count_text, entry_boxes, hide_ime, field, field_text,
                run, mark)

PASTE = 279


def paste_read():
    ns = snap()
    guard_ui(ns, '手动输入')
    tap('手动输入')
    ns = snap()
    guard_ui(ns, '手动输入内容')
    check(field_text(ns) == '', '输入框不是空的：%r' % field_text(ns))
    tap(xy=center(field(ns)['box']), wait=1.0)
    key(PASTE, wait=1.0)
    ns = snap()
    text = field_text(ns)
    hide_ime()
    ns = tap('取消')
    check(not has(ns, '手动输入内容'), '取消没关掉输入框')
    return text


def main():
    text = open(OUT + '/copy-all-default.txt', encoding='utf-8').read()
    parts = text.split('\n\n')
    exp = ['2026-11-27 10:12:28', 'DRAFT1', '2026-11-27 10:13:38', 'QA_M2', '2026-11-27 10:14:22', 'QA_M2',
           '2026-11-27 10:18:29', 'QA_S1', '2026-11-27 10:19:31', 'QA_S1', '2026-11-27 10:20:09', 'QA_S2_EDITED']
    check(parts == exp, '复制全部读回与预期不符：%r' % parts)
    check(text.count(ZWSP) == 0 and not re.search(r'(?m)^(## |# |---)', text) and '\r' not in text, '复制全部含零宽/结构标记/CR')
    ev('TC-009 ✅ 更正上条的判据误判（是我按界面倒序和 --- 分隔写错了预期，不是应用的问题）：specs 68~69 规定每条＝'
       '秒级时间戳行＋空行＋内容、条目间空行分隔、顺序同文件（最旧在前）。读回逐段比对一致：6 条升序，'
       '无 ##／# Appendo／---／零宽字符／CR；原文存 out/copy-all-default.txt')

    ensure_app()
    ns = snap()
    guard_ui(ns, '已收集 6 条')
    guard_one(ns, 'QA_S2_EDITED')
    mark()
    x, y = center(entry_boxes(ns, 'QA_S2_EDITED')[0]['box'])
    sh('input swipe %d %d %d %d 900' % (x, y, x, y))
    time.sleep(1.0)
    t = wait_toast('已复制|复制失败|追加失败|已追加', timeout=3.0)
    ns = snap()
    check(not has(ns, '编辑条目') and not has(ns, '手动输入内容'), '长按后弹出了别的框')
    check(count_text(ns) == 6, '长按后计数变了')
    got = paste_read()
    check(got == 'QA_S2_EDITED' and ZWSP not in got, '长按复制读回不对：%r' % got)
    ev('TC-008 ✅ 长按「QA_S2_EDITED」：toast「%s」；粘贴读回恰为该条原文 %r（无时间戳行、无零宽字符）；列表仍 6 条' % (t, got))
    shot('a4b-after')


run(main)
