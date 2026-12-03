# -*- coding: utf-8 -*-
"""A4c：清掉输入框里残留的粘贴草稿（TC-009 粘贴核对后取消，草稿按设计保留）；TC-008 长按复制定论。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, ensure_app, count_text, hide_ime, field, field_text, run

PASTE = 279
MOVE_END = 123


def clear_field(ns):
    tap(xy=center(field(ns)['box']), wait=1.0)
    rc, o, e = sh_full('input keycombination 113 29', timeout=20)  # CTRL_LEFT + A
    key(67, wait=0.5)  # DEL
    ns = snap()
    if field_text(ns) != '':
        # 退路：光标到末尾后逐个退格
        key(MOVE_END, wait=0.3)
        for _ in range(len(field_text(ns)) + 5):
            sh('input keyevent 67')
        time.sleep(0.5)
        ns = snap()
    check(field_text(ns) == '', '输入框没清空：%r' % field_text(ns)[:80])
    return ns


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '手动输入内容')
    stale = field_text(ns)
    ev('发现：手动输入框里留着上一轮粘贴核对用的全文草稿（%d 字符，取消不保存→草稿按 TC-006b 保留）。这是设计行为，'
       '但带着它继续测有误存风险——先清空。' % len(stale))
    ns = clear_field(ns)
    ev('已清空输入框草稿（全选＋删除）')
    key(PASTE, wait=1.0)
    ns = snap()
    got = field_text(ns)
    hide_ime()
    ns = tap('取消')
    check(not has(ns, '手动输入内容'), '取消没关掉输入框')
    check(got == 'QA_S2_EDITED' and ZWSP not in got, '长按复制读回不对：%r' % got)
    ev('TC-008 ✅ 长按「QA_S2_EDITED」（上一轮已执行，toast 已等到）后粘贴读回恰为该条原文 %r（无时间戳行、无零宽字符）' % got)
    # 重开确认草稿已空
    ns = snap()
    guard_ui(ns, '手动输入')
    tap('手动输入')
    ns = snap()
    check(field_text(ns) == '', '重开后草稿不为空：%r' % field_text(ns)[:60])
    hide_ime()
    tap('取消')
    ns = snap()
    check(count_text(ns) == 6, '计数不对：%r' % count_text(ns))
    ev('收尾：重开输入框为空；主列表仍 6 条')
    shot('a4c-end')


run(main)
