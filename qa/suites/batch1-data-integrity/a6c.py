# -*- coding: utf-8 -*-
"""A6c：TC-117 主界面腿——同时间戳两条：改前备份 → 编辑所点那条 → 备份比对 → 草稿不串 → 删一条 → 备份比对。"""
import sys, time
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, guard_one, in_app, ensure_app, count_text, entries_ui, field, field_text, hide_ime, mark,
                clear_field, card_center, swipe_right_at, dump_entries, diff_entries, run)  # noqa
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
    others = sorted(k for k in fl if k != 'ext/Appendo.md')
    ev('   备份内其余文件：' + str(others))
    return es, fl


def edit_open(content):
    ns = snap()
    guard_one(ns, content)
    tap(content)
    ns = snap()
    guard_ui(ns, '编辑条目')
    return ns


def edit_type(ns, s):
    tap(xy=center(field(ns)['box']), wait=0.9)
    key(123, wait=0.3)
    type_text(s)
    time.sleep(0.4)
    ns = snap()
    check(field_text(ns).endswith(s), '编辑框里没有刚打的字：' + repr(field_text(ns)))
    return ns


def main():
    ensure_app()
    ns = snap()
    es0 = entries_ui(ns)
    check(es0[0] == ('2026-11-27 10:20:09', 'QA_S2_EDITED2') and es0[1] == ('2026-11-27 10:20:09', 'QA_S2_EDITED'),
          '起点不对：' + repr(es0[:2]))
    ev('TC-117 构造完成（只归档 → 编辑首条 → 恢复该归档）：主列表顶部两条同为 2026-11-27 10:20:09，内容分别是 QA_S2_EDITED2 与 QA_S2_EDITED')
    shot('tc117-pair')

    before, fl1 = backup_md('a6-pair-before')
    ev('   归档文件：' + str(sorted(k for k in fl1 if 'archive' in k.lower() or 'Appendo_' in k)))

    # --- 编辑所点的那条（下面那条：QA_S2_EDITED）
    ensure_app()
    ns = edit_open('QA_S2_EDITED')
    ns = edit_type(ns, '_X')
    hide_ime()
    mark()
    ns = tap('保存')
    t = wait_toast('已保存|保存失败')
    ns = snap()
    es = entries_ui(ns)
    check(t == '已保存' and es[0] == ('2026-11-27 10:20:09', 'QA_S2_EDITED2') and es[1] == ('2026-11-27 10:20:09', 'QA_S2_EDITED_X')
          and count_text(ns) == 6, '编辑后不对：' + repr((t, es[:2], count_text(ns))))
    ev('TC-117 ✅ 主界面·编辑：点下面那条（QA_S2_EDITED）改成 QA_S2_EDITED_X，toast「' + t + '」；两条时间都仍是 10:20:09，上面那条（QA_S2_EDITED2）显示未变')
    shot('tc117-after-edit')

    # --- 两条之间切换编辑草稿不串
    ns = edit_open('QA_S2_EDITED_X')
    ns = edit_type(ns, 'DRAFT_A')
    hide_ime()
    ns = tap('取消')
    check(not has(ns, '编辑条目'), '取消没关')
    ns = edit_open('QA_S2_EDITED2')
    f2 = field_text(ns)
    check(f2 == 'QA_S2_EDITED2', '换到同时间戳的另一条，草稿串了：' + repr(f2))
    hide_ime()
    ns = tap('取消')
    ns = edit_open('QA_S2_EDITED_X')
    f1 = field_text(ns)
    check(f1 == 'QA_S2_EDITED_XDRAFT_A', '回到原来那条，草稿丢了：' + repr(f1))
    ns = clear_field(ns)
    hide_ime()
    ns = tap('取消')
    ns = edit_open('QA_S2_EDITED2')
    check(field_text(ns) == 'QA_S2_EDITED2', '再开另一条草稿串了：' + repr(field_text(ns)))
    hide_ime()
    ns = tap('取消')
    ev('TC-117 ✅／TC-006 同时间戳两条之间切换：在 QA_S2_EDITED_X 打了 DRAFT_A 后取消；开 QA_S2_EDITED2 是其原文；回到 QA_S2_EDITED_X 草稿仍是 …DRAFT_A（随后清空）——草稿归属按条目走，不串')

    mid, _ = backup_md('a6-pair-after-edit')
    same, changed = diff_entries(before, mid)
    ev('   改后比对（改前 vs 改后）：逐字节未变 ' + str(len(same)) + ' 条 ' + str([(t, c) for t, c in same]) + '；变化 ' + str(changed))
    check(all(c != 'QA_S2_EDITED2' for _, (t, c) in changed), '没点的那条变了')
    check(sorted(changed) == sorted([('变化', ('2026-11-27 10:20:09.547', 'QA_S2_EDITED'))]) or
          [k for _, k in changed] and all(t.startswith('2026-11-27 10:20:09.') for t, c in [k for _, k in changed])
          and len(changed) == 2, '变化集合不对：' + repr(changed))
    ts_after = [t for t, c, _ in mid if c == 'QA_S2_EDITED_X']
    check(ts_after == [t for t, c, _ in before if c == 'QA_S2_EDITED'], '编辑后时间戳行变了：' + repr(ts_after))
    ev('   → 所点那条只有内容行变了，时间戳行逐字节相同（' + str(ts_after) + '）；另一条同时间戳条目与其余条目逐字节不变')

    # --- 删一条：删被滑的那条（上面那条 QA_S2_EDITED2）
    ensure_app()
    ns = snap()
    x, y = card_center(ns, 'QA_S2_EDITED2', 0)
    swipe_right_at(x, y)
    ns = snap()
    guard_ui(ns, '删除条目')
    body = [n['text'] for n in ns if n['text'].startswith('确定要删除')]
    shot('tc117-delete-confirm')
    mark()
    ns = tap('删除')
    t = wait_toast('已删除|删除失败')
    ns = snap()
    es = entries_ui(ns)
    check(t == '已删除' and es[0] == ('2026-11-27 10:20:09', 'QA_S2_EDITED_X') and count_text(ns) == 5,
          '删除后不对：' + repr((t, es, count_text(ns))))
    ev('TC-117 ✅ 主界面·删除：右滑上面那条（QA_S2_EDITED2）→ 确认框（' + str(body) + '，内容不同不带重复提示）→ 删除：toast「' + t + '」；'
       '另一条 QA_S2_EDITED_X 仍在、时间仍 10:20:09；「已收集 5 条」')

    after, _ = backup_md('a6-pair-after-delete')
    same2, changed2 = diff_entries(mid, after)
    ev('   删后比对（改后 vs 删后）：逐字节未变 ' + str(len(same2)) + ' 条；变化 ' + str(changed2))
    check([k for _, k in changed2] == [('2026-11-27 10:20:09.547', 'QA_S2_EDITED2')] or
          (len(changed2) == 1 and changed2[0][0] == '变化' and changed2[0][1][1] == 'QA_S2_EDITED2'), '删后变化集合不对：' + repr(changed2))
    ev('   → 只少了被删的那一条；QA_S2_EDITED_X 与其余条目逐字节不变')


run(main)
