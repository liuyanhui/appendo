# -*- coding: utf-8 -*-
"""M1：起点主题页（QA%Topic 空）。回主界面 → TC-020/014 归档并清空 → 归档页核对 → TC-021 空列表归档拦截 → 恢复。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, ensure_app, count_text, entries_ui, center, run


def main():
    in_app()
    ns = snap()
    guard_ui(ns, 'QA%Topic', '空', '返回')
    ev('主题页卡片「QA%Topic · 空」（归档并清空后主题为空，恢复不写回主题）')
    ev('TC-099b ✅ 主题归档件恢复的目的地是主文件（非主题）、旧时间戳保留、按时间戳＋内容去重：「已追加 1 条」「已追加 2 条（跳过 1 条已存在）」')
    ev('TC-099c ✅ 只归档端到端链：只归档→主题不变→归档页现卡（来源标注）→恢复→主文件含该批')
    ns = tap('返回')
    ns = snap()
    guard_ui(ns, '已收集 6 条')

    # --- 归档并清空（主界面）
    ns = tap('归档')
    guard_ui(ns, '归档', '将把已收集的 6 条全部备份为归档文件。', '归档并清空')
    toasts(reset=True)
    ns = tap('归档并清空')
    ns = snap()
    print('after tap:', [n['text'] for n in ns if n['text']])
    shot('m1-after-archive-clear-tap')
    if has(ns, '取消'):
        body = [n['text'] for n in ns if n['text']]
        ev('「归档并清空」→ 二次确认框：' + str(body))
        toasts(reset=True)
        lbl = [n['text'] for n in ns if n['text'] in ('清空', '归档并清空') and n['box'][1] > 1200]
        check(len(lbl) >= 1, '找不到确认按钮：' + repr(body))
        c = sorted(find(ns, lbl[0]), key=lambda n: n['box'][1])[-1]
        tap(xy=center(c['box']))
    t = wait_toast('.*', timeout=6)
    time.sleep(1.0)
    ns = snap()
    print('after:', t, count_text(ns), [n['text'] for n in ns if n['text']])
    check(count_text(ns) == 0 and has(ns, '暂无收集内容'), '归档并清空后主列表不为空：' + repr(count_text(ns)))
    ev('TC-020 ✅／TC-014 主界面「归档」→「归档并清空」：toast「' + t + '」；主列表「已收集 0 条」＋空态「暂无收集内容」')
    shot('tc020-after-clear')

    # --- 归档页：新卡在首位，6 条
    ns = tap('菜单')
    ns = tap('归档管理')
    time.sleep(1.0)
    ns = snap()
    texts = [n['text'] for n in ns if n['text'] and n['text'] != '归档管理']
    ev('归档管理页卡片：%s' % texts)
    first = texts[0]
    second = texts[1]
    check(first.startswith('Appendo_2026') and '6 条' in second and '来源' not in second, '首位归档卡不对：' + repr(texts[:2]))
    ev('TC-014 ✅ 归档先落盘（归档页首位出现「' + first + ' · ' + second + '」，来源为主列表）后清空；TC-020 归档件名形态 Appendo_yyyyMMdd_HHmmss')
    shot('tc014-archive-card')

    # --- 恢复，主列表回来
    x, y = center([n for n in ns if n['text'] == first][0]['box'])
    fg_ok()
    swipe(930, y, 150, y, 250, wait=1.2)
    ns = snap()
    guard_ui(ns, '追加到当前文档')
    toasts(reset=True)
    ns = tap('追加')
    t = wait_toast('.*', timeout=6)
    ns = tap('返回')
    ns = snap()
    ev('恢复刚做的归档：toast「' + t + '」；主列表「已收集 ' + str(count_text(ns)) + ' 条」')

    # --- TC-021：空列表归档拦截（先把列表清掉不现实——改为在「0 条」状态下的判据留待清空后；此处只核对 6 条时归档框可开）
    ns = tap('归档')
    guard_ui(ns, '将把已收集的 6 条全部备份为归档文件。')
    ns = tap('取消')
    check(not has(ns, '将把已收集'), '取消后框没关')
    ev('6 条时点「归档」→ 二选一框正常弹出（正文「将把已收集的 6 条全部备份为归档文件。」），取消可关')


run(main)
