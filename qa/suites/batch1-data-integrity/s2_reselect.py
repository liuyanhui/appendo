# -*- coding: utf-8 -*-
"""S2（SAF 段）：TC-111④ 重选当前同一文件（前后字节比对）；TC-014 切换段（切到空文件显示空态，再切回）。"""
import sys

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, entries_ui, to_main, run)
from pk import pick, fsha, cfg, sp, recovery_files, open_picker, REMOTE_DIR

QA = 'qa.md'


def main():
    ns = to_main()
    guard_ui(ns, '已收集 4 条')
    b = fsha(QA)
    c0 = cfg()
    r0 = recovery_files()
    ns = open_picker()
    ns = pick(QA)
    in_app()
    a = fsha(QA)
    c1 = cfg()
    rows = [r[1] for r in entries_ui(ns)]
    ev('TC-111④ %s 菜单 → 自定义目录 → 打开已有文件 → 重选当前文件 qa.md：前后字节一致（%s／%s，%d 字节）；'
       '配置不变（%s）；列表仍＝%s；内部目录恢复件＝%r' % (
           '✅' if (a == b and c0 == c1 and rows == ['QA_SAF_B', 'QA_DUP', 'QA_DUP', 'QA_SAF_A']) else '❌',
           b[0], a[0], a[1], c1[1][-22:], rows, recovery_files()))
    check(a == b and c0 == c1, '重选同一文件后字节或配置变了')
    check('已收集 4 条' in [n['text'] for n in ns], '计数不对')

    # ---- TC-014 切换段：切到空文件
    ns = open_picker()
    ns = pick('empty.md')
    in_app()
    texts = [n['text'] for n in ns if n['text']]
    e = fsha('empty.md')
    ev('TC-014 切换段 %s 选空文件 empty.md（0 字节）→ 列表＝%s；empty.md 变为 %r（%d 字节，应用补了文件头）；配置＝%s' % (
        '✅' if ('暂无收集内容' in texts and '已收集 0 条' in texts and not any(t.startswith('QA_') for t in texts)) else '❌',
        texts[:8], execout('cat %s/empty.md' % REMOTE_DIR).decode('utf-8'), e[1], cfg()[1][-14:]))
    check('暂无收集内容' in texts and '已收集 0 条' in texts, '空文件没显示空态')
    check(not any(t.startswith('QA_') for t in texts), '上一个文件的条目还在')
    shot('tc014-empty-switched')

    # 切回 qa.md
    ns = open_picker()
    ns = pick(QA)
    in_app()
    rows = [r[1] for r in entries_ui(ns)]
    ev('切回 qa.md → 列表＝%s；qa.md 字节仍＝%s' % (rows, fsha(QA)[0]))
    check(rows == ['QA_SAF_B', 'QA_DUP', 'QA_DUP', 'QA_SAF_A'], '切回后列表不对')


run(main)
