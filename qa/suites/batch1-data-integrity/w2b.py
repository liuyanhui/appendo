# -*- coding: utf-8 -*-
"""W2b：TC-097 只归档（工作区）→ 回主界面 → 主界面只归档、编辑、恢复，造出同时间戳一对 → 多选移入主题。起点：工作区归档框开着。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, guard_one, in_app, ensure_app, count_text, entries_ui, field, field_text, hide_ime,
                card_center, center, entry_boxes, run)

MOVE_END = 123


def edit_in_main(content, suffix):
    ns = snap()
    guard_one(ns, content)
    tap(content)
    ns = snap()
    guard_ui(ns, '编辑条目')
    tap(xy=center(field(ns)['box']), wait=0.9)
    key(MOVE_END, wait=0.3)
    type_text(suffix)
    time.sleep(0.3)
    hide_ime()
    toasts(reset=True)
    ns = tap('保存')
    t = wait_toast('已保存|保存失败')
    check(t == '已保存', 'toast 不对：' + repr(t))
    return snap()


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '归档', '将备份主题「QA%Topic」的 3 条。', '只归档，保留列表')
    ev('工作区「更多 → 归档…」→ 二选一框：正文「将备份主题「QA%Topic」的 3 条。」（带作用域）＋归档并清空／只归档，保留列表／取消；截图 out/tc097-dialog.png')
    toasts(reset=True)
    ns = tap('只归档，保留列表')
    t = wait_toast('.*', timeout=5)
    ns = snap()
    guard_ui(ns, 'QA%Topic', '3 条', 'QA_T1_E', 'QA_S2_EDITED_X', 'QA_S1')
    ev('TC-097 ✅（只归档路径）「只归档，保留列表」：toast「' + t + '」；工作区仍「3 条」，条目不变')
    shot('tc097-after-archive-only')
    ns = tap('返回')
    guard_ui(ns, 'QA%Topic', '2 条 · 2026-11-27 11:00')
    ns = tap('返回')
    ns = snap()
    guard_ui(ns, '已收集 3 条')

    # ---- 主界面：只归档 → 编辑 QA_M2 → 恢复，造同时间戳一对
    toasts(reset=True)
    ns = tap('归档')
    guard_ui(ns, '只归档，保留列表')
    ns = tap('只归档，保留列表')
    t = wait_toast('.*', timeout=5)
    ns = snap()
    check(count_text(ns) == 3, '只归档后主列表变了')
    main_archive = t.split('到 ')[-1] if '到 ' in t else '?'
    ev('主界面「归档 → 只归档，保留列表」（3 条）：toast「' + t + '」；主列表仍 3 条')
    ns = edit_in_main('QA_M2', '_E')
    es = entries_ui(ns)
    check(count_text(ns) == 3 and ('2026-11-27 10:13:38', 'QA_M2_E') in es, '编辑后不对：' + repr(es))
    ev('主界面编辑「QA_M2」→「QA_M2_E」（时间仍 10:13:38）')

    # 归档管理：找到主界面那份归档并恢复
    ns = tap('菜单')
    guard_ui(ns, '归档管理')
    ns = tap('归档管理')
    time.sleep(1.0)
    ns = snap()
    print('archive page:', [(n['text'], n['box']) for n in ns if n['text']])
    show(ns)
    ev('归档管理页现有卡片：%s' % [n['text'] for n in ns if n['text'] and n['text'] not in ('归档管理',)])
    names = [n for n in ns if n['text'].startswith('Appendo_') and (main_archive.startswith(n['text']))]
    check(len(names) == 1, '找不到主界面那份归档卡（' + main_archive + '）：' + repr([n['text'] for n in ns if n['text'].startswith('Appendo_')]))
    x, y = center(names[0]['box'])
    fg_ok()
    swipe(930, y, 150, y, 250, wait=1.2)
    ns = snap()
    guard_ui(ns, '追加到当前文档')
    body = [n['text'] for n in ns if n['text'].startswith('确定要将归档')]
    toasts(reset=True)
    ns = tap('追加')
    t = wait_toast('.*', timeout=6)
    time.sleep(0.6)
    ev('左滑「' + names[0]['text'] + '」→ 恢复框（' + str(body) + '）→「追加」：toast「' + t + '」')
    check('已追加 1 条' in t, '恢复 toast 不对：' + repr(t))
    ns = tap('返回')
    ns = snap()
    es = entries_ui(ns)
    print('main:', count_text(ns), es)
    pair = [(ts, c) for ts, c in es if ts == '2026-11-27 10:13:38']
    check(count_text(ns) == 4 and [c for _, c in pair] == ['QA_M2_E', 'QA_M2'], '主界面没有造出一对：' + repr(es))
    ev('主界面恢复后：「已收集 4 条」；同时间戳一对 ' + str(pair) + '（文件顺序上恢复的那条在末尾，界面仍按时间倒序并列显示）')
    shot('w2b-main-pair')

    # ---- 多选两条 → 移入 QA%Topic
    ns = tap('多选')
    guard_ui(ns, '已选 0 条')
    x, y = card_center(ns, 'QA_M2_E', 0)
    tap(xy=(x, y))
    ns = snap()
    guard_ui(ns, '已选 1 条')
    x, y = card_center(ns, 'QA_M2', 0)
    tap(xy=(x, y))
    ns = snap()
    guard_ui(ns, '已选 2 条')
    ns = tap('移入')
    guard_ui(ns, '移入主题', 'QA%Topic')
    ns = tap('QA%Topic')
    guard_ui(ns, '将 2 条移入「QA%Topic」')
    toasts(reset=True)
    ns = tap('移入')
    t = wait_toast('.*', timeout=6)
    ns = snap()
    ev('主界面多选这一对 →「移入」→「QA%Topic」→ 确认：toast「' + t + '」；主列表「已收集 ' + str(count_text(ns)) + ' 条」 ' + str([c for _, c in entries_ui(ns)]))
    check(count_text(ns) == 2, '移入后主列表应为 2 条')


run(main)
