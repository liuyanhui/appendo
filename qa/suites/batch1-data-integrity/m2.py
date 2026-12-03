# -*- coding: utf-8 -*-
"""M2：TC-021 空列表归档拦截（先归档并清空到 0 条，测完恢复）。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, count_text, entries_ui, center, run


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '已收集 6 条')
    ns = tap('归档')
    guard_ui(ns, '将把已收集的 6 条全部备份为归档文件。')
    toasts(reset=True)
    ns = tap('归档并清空')
    t = wait_toast('.*', timeout=6)
    time.sleep(1.0)
    ns = snap()
    check(count_text(ns) == 0 and has(ns, '暂无收集内容'), '清空后不为空')
    arch = t.split('到 ')[-1].split('，')[0]
    ev('再归档并清空一次（toast「' + t + '」）→ 主列表「已收集 0 条」')

    # TC-021
    toasts(reset=True)
    ns = tap('归档')
    t = wait_toast('.*', timeout=5)
    ns = snap()
    check(t == '暂无内容可归档' and not has(ns, '归档并清空'), 'TC-021 不对：' + repr((t, [n['text'] for n in ns if n['text']])))
    ev('TC-021 ✅ 空列表点「归档」：toast「' + t + '」，不开二选一框')

    # 恢复
    ns = tap('菜单')
    ns = tap('归档管理')
    time.sleep(1.0)
    ns = snap()
    texts = [n['text'] for n in ns if n['text'] and n['text'] != '归档管理']
    check(texts[0] == arch, '首位归档卡不对：' + repr(texts[:2]))
    x, y = center([n for n in ns if n['text'] == arch][0]['box'])
    fg_ok()
    swipe(930, y, 150, y, 250, wait=1.2)
    ns = snap()
    guard_ui(ns, '追加到当前文档')
    toasts(reset=True)
    ns = tap('追加')
    t = wait_toast('.*', timeout=6)
    ns = tap('返回')
    ns = snap()
    check(count_text(ns) == 6, '恢复后不是 6 条')
    ev('恢复「' + arch + '」：toast「' + t + '」；主列表回到「已收集 6 条」')


run(main)
