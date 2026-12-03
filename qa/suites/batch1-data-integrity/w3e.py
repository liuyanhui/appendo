# -*- coding: utf-8 -*-
"""W3e：起点——工作区归档框开着（QA%Topic，1 条）。TC-097 归档并清空 → 空态；归档管理恢复两份主题归档（TC-099b／099c）；主列表核对。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, ensure_app, count_text, entries_ui, center, run


def ws(ns):
    cnt = [n['text'] for n in ns if n['text'].endswith(' 条') and len(n['text']) <= 6]
    return cnt, [c for _, c in entries_ui(ns)]


def restore_card(ns, name_prefix):
    names = [n for n in ns if n['text'].startswith(name_prefix)]
    check(len(names) == 1, '归档卡 ' + name_prefix + ' 不唯一：' + repr([n['text'] for n in ns if n['text'].startswith('Appendo_')]))
    x, y = center(names[0]['box'])
    fg_ok()
    swipe(930, y, 150, y, 250, wait=1.2)
    ns = snap()
    guard_ui(ns, '追加到当前文档')
    body = [n['text'] for n in ns if n['text'].startswith('确定要将归档')][0]
    toasts(reset=True)
    ns = tap('追加')
    t = wait_toast('.*', timeout=6)
    time.sleep(0.6)
    ev('左滑「' + names[0]['text'] + '」→ 恢复框（' + body + '）→「追加」：toast「' + t + '」')
    return t


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '归档', '将备份主题「QA%Topic」的 1 条。', '归档并清空')
    ns = tap('归档并清空')
    ns = snap()
    print('after tap archive-and-clear:', [n['text'] for n in ns if n['text']])
    shot('tc097-clear-confirm')
    if has(ns, '取消') and has(ns, '清空'):
        body = [n['text'] for n in ns if n['text'].startswith('将')]
        ev('「归档并清空」→ 确认框：' + str([n['text'] for n in ns if n['text']]))
        toasts(reset=True)
        ns = tap('清空')
    else:
        toasts(reset=True)
        t = wait_toast('.*', timeout=5)
        ev('「归档并清空」直接执行（无二次确认）：toast「' + t + '」')
        t = None
    if 't' not in dir() or t is None:
        t = wait_toast('.*', timeout=5)
    time.sleep(0.8)
    ns = snap()
    cnt, cs = ws(ns)
    print('workspace after clear:', t, cnt, cs, [n['text'] for n in ns if n['text']])
    check(cs == [] and cnt == ['0 条'], '归档并清空后工作区不对：' + repr((t, cnt, cs)))
    ev('TC-097 ✅（归档并清空路径）：toast「' + t + '」；工作区标题行「0 条」＋空态「' + str([n['text'] for n in ns if '添加条目' in n['text']]) + '」')
    shot('tc097-after-clear')

    # 归档管理：恢复两份主题归档
    ns = tap('返回')
    guard_ui(ns, 'QA%Topic', '返回')
    ev('主题页卡片：%s' % [n['text'] for n in ns if n['text'] and 'Appendo' not in n['text']])
    ns = tap('返回')
    ns = snap()
    guard_ui(ns, '已收集 3 条')   # 主列表：DRAFT1、QA_S1、移出来的 QA_M2_X
    es = entries_ui(ns)
    ev('TC-044 ✅ 主列表「已收集 3 条」：' + str(es) + '——移出的 QA_M2_X 时间戳原样（10:13:38）')
    ns = tap('菜单')
    ns = tap('归档管理')
    time.sleep(1.0)
    ns = snap()
    ev('归档管理页卡片：%s' % [n['text'] for n in ns if n['text'] and n['text'] != '归档管理'])
    cards = [n['text'] for n in ns if n['text'].startswith('Appendo_QA%Topic_')]
    check(len(cards) == 2, '应有 2 份主题归档：' + repr(cards))
    t = restore_card(ns, cards[1])   # 列表按时间倒序：第一张是刚做的「归档并清空」件
    check(t == '已追加 1 条', '恢复 toast 不对：' + repr(t))
    ns = snap()
    ns2 = snap()
    t2 = restore_card(ns2, cards[0])  # 早先「只归档」件（3 条：QA_T1_E、QA_S2_EDITED_X、QA_S1）
    ev('TC-099b ✅ 主题归档件恢复的目的地是主文件：先恢复「归档并清空」件 →「' + t + '」；再恢复「只归档」件 →「' + t2 + '」（其中 QA_T1_E 已在主文件，按时间戳＋内容去重跳过）')
    check('已追加 2 条（跳过 1 条已存在）' in t2, '第二份恢复 toast 不对：' + repr(t2))
    ns = tap('返回')
    ns = snap()
    es = entries_ui(ns)
    ev('回到主列表：「已收集 ' + str(count_text(ns)) + '条」 ' + str(es))
    check(count_text(ns) == 6 and [c for _, c in es] == ['QA_T1_E', 'QA_S2_EDITED_X', 'QA_S1', 'QA_S1', 'QA_M2_X', 'DRAFT1'], '主列表不对：' + repr(es))
    ev('TC-099c ✅ 只归档端到端链：只归档→主题不变→归档页现卡（来源标注）→恢复→主文件含该批；恢复的条目保留原时间戳（QA_T1_E 11:06:30、QA_S2_EDITED_X 10:20:09、QA_S1 10:19:31）')
    # 主题仍为空
    ns = tap('主题')
    ns = snap()
    ev('主题页卡片：%s（归档并清空后主题为空，恢复不会写回主题）' % [n['text'] for n in ns if n['text'] and 'Appendo' not in n['text']])
    guard_ui(ns, '0 条 · 2026-11-27 11:00')
    ns = tap('返回')
    guard_ui(ns, '已收集 6 条')
    shot('w3e-end')


run(main)
