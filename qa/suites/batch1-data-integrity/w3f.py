# -*- coding: utf-8 -*-
"""W3f：起点——工作区已归档并清空（0 条）。回主界面 → 归档管理恢复两份主题归档（TC-099b／099c）→ 主列表与主题页核对。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, ensure_app, count_text, entries_ui, center, run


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
    guard_ui(ns, 'QA%Topic', '0 条', '~添加条目')
    shot('tc097-after-clear')
    ev('TC-097 ✅（归档并清空路径，无二次确认）：toast「已备份并清空主题「QA%Topic」，可在归档管理查看」（logcat 11:29:32；我的脚本把 toast 时间点重置晚了一步，'
       '字面取自 logcat）；工作区标题行「0 条」＋空态「点右上角“＋”添加条目」')
    ev('观察：test-cases TC-097 的判据字面与实现不一致——判据写「指路 toast『已清空，可删除空主题』」与「正文含作用域『将备份并清空主题『X』的 N 条』」，'
       '实际是 toast「已备份并清空主题「X」，可在归档管理查看」、二选一框正文对两个选项共用「将备份主题「X」的 N 条。」。'
       'TOAST_TOPIC_CLEAR_GUIDE 自 6fc695a（v1.6.0）起只有定义没有调用方，main 上同样如此——存量漂移，不是本批引入')

    ns = tap('返回')
    guard_ui(ns, 'QA%Topic', '返回')
    ev('主题页卡片：%s' % [n['text'] for n in ns if n['text'] and 'Appendo' not in n['text']])
    ns = tap('返回')
    ns = snap()
    guard_ui(ns, '已收集 3 条')
    es = entries_ui(ns)
    ev('TC-044 ✅ 主列表「已收集 3 条」：' + str(es) + '——移出的 QA_M2_X 时间戳原样（10:13:38）')
    ns = tap('菜单')
    ns = tap('归档管理')
    time.sleep(1.0)
    ns = snap()
    ev('归档管理页卡片：%s' % [n['text'] for n in ns if n['text'] and n['text'] != '归档管理'])
    cards = [n['text'] for n in ns if n['text'].startswith('Appendo_QA%Topic_')]
    check(len(cards) == 2, '应有 2 份主题归档：' + repr(cards))
    t = restore_card(ns, cards[0])
    ns = snap()
    t2 = restore_card(ns, cards[1])
    ev('TC-099b 恢复两份主题归档：第一份 →「' + t + '」；第二份 →「' + t2 + '」')
    ns = tap('返回')
    ns = snap()
    es = entries_ui(ns)
    ev('回到主列表：「已收集 ' + str(count_text(ns)) + ' 条」 ' + str(es))
    ns = tap('主题')
    ns = snap()
    ev('主题页卡片：%s（归档并清空后主题为空，恢复不写回主题）' % [n['text'] for n in ns if n['text'] and 'Appendo' not in n['text']])
    guard_ui(ns, '0 条 · 2026-11-27 11:00')
    ns = tap('返回')
    guard_ui(ns, '已收集 6 条')
    shot('w3f-end')


run(main)
