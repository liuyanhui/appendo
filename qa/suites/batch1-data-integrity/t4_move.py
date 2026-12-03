# -*- coding: utf-8 -*-
"""T4：TC-050 续——选目标「QA%Topic」→ 确认 → 核对两侧。起点：移入主题目标选择框开着。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, count_text, entries_ui, mark, run)


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '移入主题', 'QA%Topic', '0 条 · 2026-11-27 11:00', '新建主题…')
    ev('点「移入」→ 目标选择框「移入主题」：列表「QA%Topic · 0 条 · 2026-11-27 11:00」＋「新建主题…」')
    ns = tap('QA%Topic')
    print('confirm dialog:', [n['text'] for n in ns if n['text']])
    guard_ui(ns, '移入')
    body = [n['text'] for n in ns if n['text'].startswith('将')]
    shot('tc050-confirm')
    mark()
    ns = tap('移入')
    t = wait_toast('.*', timeout=6)
    time.sleep(0.8)
    ns = snap()
    es = entries_ui(ns)
    print('after move:', t, count_text(ns), es, [n['text'] for n in ns if n['desc'] or '已选' in n['text']])
    ev('TC-050 确认框正文「' + (body[0] if body else '?') + '」→「移入」：toast「' + t + '」；主列表「已收集 ' + str(count_text(ns))
       + ' 条」，自上而下 ' + str([c for _, c in es]))
    check(count_text(ns) == 3 and not any('已选' in n['text'] for n in ns), '移入后主列表不对')
    shot('tc050-after')

    # 主题页与工作区核对
    ns = tap('主题')
    ns = snap()
    print('topics page:', [n['text'] for n in ns if n['text']])
    guard_ui(ns, 'QA%Topic')
    ev('主题页卡片：%s' % ' / '.join(n['text'] for n in ns if '条' in n['text']))
    ns = tap('QA%Topic')
    ns = snap()
    in_app()
    print('workspace:', [(n['text'], n['desc']) for n in ns if n['text'] or n['desc']])
    shot('tc050-workspace')
    ev('「QA%Topic」工作区：%s' % [n['text'] for n in ns if n['text']])
    guard_ui(ns, 'QA%Topic', '2 条', 'QA_S2_EDITED_X', 'QA_S1')
    ev('TC-050 ✅ 工作区「2 条」，含 QA_S2_EDITED_X 与 QA_S1；主列表剩 3 条（先写主题文档、后从主列表移除的组合事务结果两侧一致；'
       '文件级断言见下一次备份）')


run(main)
