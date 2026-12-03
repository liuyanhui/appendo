# -*- coding: utf-8 -*-
"""A6d：接 A6c——TC-117 草稿腿定论、改后备份比对、删除一条、删后备份比对。起点：X 的编辑框开着（内容为原文）。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, guard_one, in_app, ensure_app, count_text, entries_ui, field, field_text, hide_ime,
                card_center, swipe_right_at, dump_entries, diff_entries, entries_of, run)  # noqa
import abk  # noqa


def backup_md(tag):
    ensure_app()
    fl = abk.external_files(abk.backup(tag))
    check('ext/Appendo.md' in fl, '备份里没有 ext/Appendo.md')
    data = fl['ext/Appendo.md']
    with open(OUT + '/' + tag + '.Appendo.md', 'wb') as f:
        f.write(data)
    txt, es = dump_entries(tag, data)
    ev(txt.replace('\n   ', '\n      '))
    return es, fl


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '编辑条目')
    check(field_text(ns) == 'QA_S2_EDITED_X', '起点编辑框内容不对：' + repr(field_text(ns)))
    hide_ime()
    ns = tap('取消')
    check(not has(ns, '编辑条目'), '取消没关')
    ev('TC-117 ✅／TC-090b 同时间戳两条之间切换草稿不串：在 QA_S2_EDITED_X 里打了 DRAFT_A 后取消 → 打开同时间戳的 QA_S2_EDITED2，'
       '编辑框是它自己的原文（没有带出 X 的草稿——v1.6.1 及之前按时间戳归属，这里会串）→ 再开 QA_S2_EDITED_X 时是原文。'
       '说明：草稿只有一个槽位，「换条目即重置为原文」是 TC-006 的既有语义；我原先预期「回到 X 还留着 DRAFT_A」写错了预期，不是应用问题')

    mid, _ = backup_md('a6-pair-after-edit')
    before = entries_of((open(OUT + '/a6-pair-before.Appendo.md', 'rb').read()))[1]
    same, changed = diff_entries(before, mid)
    ev('   改后比对（改前 vs 改后）：逐字节未变 ' + str(len(same)) + ' 条 ' + str([(t, c) for t, c in same]) + '；变化 ' + str(changed))
    check(len(same) == 5 and len(changed) == 2 and sorted(k[1] for _, k in changed) == ['QA_S2_EDITED', 'QA_S2_EDITED_X'],
          '变化集合不对：' + repr(changed))
    t_before = [t for t, c, _ in before if c == 'QA_S2_EDITED']
    t_after = [t for t, c, _ in mid if c == 'QA_S2_EDITED_X']
    check(t_before == t_after == ['2026-11-27 10:20:09.401'], '时间戳行不对：' + repr((t_before, t_after)))
    ev('   → 所点那条只有内容行变了，时间戳行逐字节相同（## 2026-11-27 10:20:09.401）；同时间戳的另一条（QA_S2_EDITED2）与其余 4 条逐字节不变')

    # --- 删一条：删被滑的那条（上面那条 QA_S2_EDITED2）
    ensure_app()
    ns = snap()
    es0 = entries_ui(ns)
    check(es0[0] == ('2026-11-27 10:20:09', 'QA_S2_EDITED2') and es0[1] == ('2026-11-27 10:20:09', 'QA_S2_EDITED_X'), '起点不对：' + repr(es0[:2]))
    x, y = card_center(ns, 'QA_S2_EDITED2', 0)
    swipe_right_at(x, y)
    ns = snap()
    guard_ui(ns, '删除条目')
    body = [n['text'] for n in ns if n['text'].startswith('确定要删除')]
    shot('tc117-delete-confirm')
    toasts(reset=True)
    ns = tap('删除')
    t = wait_toast('已删除|删除失败')
    ns = snap()
    es = entries_ui(ns)
    check(t == '已删除' and es[0] == ('2026-11-27 10:20:09', 'QA_S2_EDITED_X') and count_text(ns) == 5,
          '删除后不对：' + repr((t, es, count_text(ns))))
    ev('TC-117 ✅ 主界面·删除：右滑上面那条（QA_S2_EDITED2）→ 确认框（' + str(body) + '；内容不同，不带重复条数提示）→ 删除：toast「' + t + '」；'
       '另一条 QA_S2_EDITED_X 仍在、时间仍 10:20:09；「已收集 5 条」')

    after, _ = backup_md('a6-pair-after-delete')
    same2, changed2 = diff_entries(mid, after)
    ev('   删后比对（改后 vs 删后）：逐字节未变 ' + str(len(same2)) + ' 条 ' + str([(t, c) for t, c in same2]) + '；变化 ' + str(changed2))
    check(len(changed2) == 1 and changed2[0][1][1] == 'QA_S2_EDITED2' and len(same2) == 5, '删后变化集合不对：' + repr(changed2))
    ev('   → 只少了被删的那一条；QA_S2_EDITED_X 与其余 4 条逐字节不变')


run(main)
