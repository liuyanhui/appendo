# -*- coding: utf-8 -*-
"""R3：TC-097 主题侧归档二选一框（TD-096 修复后）——两路各一句说明、紧贴各自的按钮；主界面侧不变；
工作区「只归档」真做一次（非破坏，主题条目不动）。用法：python -I r3_archive.py"""
import re
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, count_text, to_main, run

TOPIC = 'QA%Topic'


def rows(ns):
    """界面里的文字自上而下。"""
    return [n['text'] for n in sorted((x for x in ns if x['text']), key=lambda x: x['box'][1])]


def topic_count(ns):
    for n in ns:
        m = re.match(r'^(\d+) 条$', n['text'])
        if m:
            return int(m.group(1))
    return None


def main():
    wait_user_idle(60.0, 1800.0)
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if cmd in ('all', 'ws'):
        ws_part()
    if cmd in ('all', 'main'):
        main_part()


def ws_part():
    # ---- 工作区（主题侧）
    to_main()
    tap('主题')
    ns = tap(TOPIC)
    in_app()
    guard_ui(ns, TOPIC, '更多')
    n = topic_count(ns)
    check(n and n > 0, '主题里没有条目：%r' % n)
    ns = tap('更多')
    guard_ui(ns, '归档…')
    ns = tap('归档…')
    guard_ui(ns, '归档', '归档并清空', '只归档，保留列表', '取消')
    got = rows(ns)
    want = ['归档',
            '将备份并清空主题「%s」的 %d 条。' % (TOPIC, n), '归档并清空',
            '将备份主题「%s」的 %d 条（条目保留）。' % (TOPIC, n), '只归档，保留列表',
            '取消']
    shot('r3-ws-archive-dialog')
    ev('R3 %s 工作区「更多 → 归档…」对话框自上而下＝%s' % ('✅' if got == want else '❌', got))
    check(got == want, '工作区归档框的文字或顺序不对；期望＝%s' % want)

    toasts(reset=True)
    tap('只归档，保留列表', settle_after=False)
    t = wait_toast('.*', timeout=8)
    time.sleep(1.0)
    ns = snap()
    in_app()
    n2 = topic_count(ns)
    check(t == '已备份主题「%s」' % TOPIC and n2 == n, '只归档的结果不对：toast「%s」，%s 条（原 %d 条）' % (t, n2, n))
    ev('R3 ✅ 工作区点「只归档，保留列表」：toast「%s」；主题仍 %d 条' % (t, n2))


def main_part():
    # ---- 主界面侧（应与修复前相同：一句正文＋两钮）。字面取自 Microcopy.dlgArchiveBody（「已收集的」带「的」）
    to_main()
    ns = snap()
    c = count_text(ns)
    check(c and c > 0, '主列表计数读不到')
    ns = tap('归档')
    guard_ui(ns, '归档', '归档并清空', '只归档，保留列表', '取消')
    got = rows(ns)
    want = ['归档', '将把已收集的 %d 条全部备份为归档文件。' % c, '归档并清空', '只归档，保留列表', '取消']
    shot('r3-main-archive-dialog')
    ev('R3 %s 主界面「归档」对话框自上而下＝%s' % ('✅' if got == want else '❌', got))
    tap('取消')
    check(got == want, '主界面归档框变了；期望＝%s' % want)


run(main)
