# -*- coding: utf-8 -*-
"""P1b 续：进程死亡后工作区输入框已恢复（对话框遮住标题，p1b 的「仍在工作区」判定误判）。
用截图＋保存去向核实宿主：点「保存」→ toast 应含主题名、工作区计数 +1、主列表计数不变。"""
import os
import shutil
import sys

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, count_text, field_text, hide_ime, to_main, run)


def main():
    ns = snap()
    guard_ui(ns, '手动输入内容', '保存')
    check(field_text(ns) == 'DEATH_WS', '草稿不对：' + repr(field_text(ns)))
    hide_ime()
    shot('tc104-ws-after')
    ev('订正：上一条「不在工作区」是脚本误判——对话框遮住标题，界面树只剩对话框窗口；'
       '截图 out/tc104-ws-after.png 顶栏是「← ＋ 复制全部 分享 ⋮ ✓」＝工作区（主界面没有返回箭头）')
    ns = tap('保存')
    t = wait_toast('已追加|追加失败')
    ns = snap()
    ev('恢复后点「保存」：toast「' + t + '」；界面文本：' + repr([n['text'] for n in ns if n['text']][:6]))
    check('已追加到「QA%Topic」' in t, 'toast 不含主题名')
    check(count_text(ns) == 3, '工作区计数应为 3：' + repr(count_text(ns)))
    check('DEATH_WS' in [n['text'] for n in ns], '新条目不在工作区')
    ev('TC-104 ✅ 工作区宿主：进程死亡后重拉 → 仍在工作区「QA%%Topic」、输入框恢复为开态、草稿 DEATH_WS 保留；保存落到主题（标题行「3 条」）' % ())
    ns = tap('返回')
    ns = tap('返回')
    ns = snap()
    guard_ui(ns, '已收集 5 条')
    ev('回主界面仍「已收集 5 条」（草稿没有落到主列表）')


run(main)
