# -*- coding: utf-8 -*-
"""批次二 S10·M 组（一）：主界面的归档与恢复（默认模式）——TC-020／021／022／014（归档段）。
批次二重点：clear() 经当前文档句柄通知、善后清键（D2——刷新键终值与现状一致、主列表无闪烁）；
恢复追加（第 9 处手工调用已删）与免写不通知（Δ1）由刷新键的文件级读数佐证。
可重跑：脚本开头复位（强停 → shell 删数据文件 → 冷启重建），每次从「已收集 6 条」起步。
用法：python -u -I qa/suites/batch2-refactor/m1_archive.py [--fresh | --from <腿名> | --restore-only]
断点续跑（约 5 分钟，拆成 6 腿——PLAN）：每过一腿进度立刻落盘（qa/out/b2-progress.json）；手机中途被拿走、拔线、进程被杀，
下次再跑从第一腿没过的接着跑，已过的腿整块跳过（证据行留在证据日志里）。续跑的那一腿先经恢复函数回到它的起点并核对
（不对就停），上一腿留在 main 里的变量（归档件名、文件快照、界面快照）由 PLAN 的 rebind 按盘上现状补回。--restore-only 只演练各腿的恢复函数（不记进度）。
全部腿都过了之后再跑：不碰手机，打印一行就退出。改了某一腿的代码，它和它后面的腿重跑；--from <腿名> 从这一腿起重来，--fresh 整份重来。"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：common
from common import *  # noqa
from common import mc, src_pin  # noqa

TOPIC = 'B2Topic'
SEED = [('2026-02-01 10:00:%02d.000' % i, 'M%d' % i) for i in range(1, 7)]
DISP = ['2026-02-01 10:00:%02d' % i for i in range(1, 7)]
NAME_RE = r'(Appendo_\d{8}_\d{6}(?:_\d+)?)\.md'   # toast 里归档件名后面可能还有「，已清空」，不加 $


def del_one(ns, content):
    """主列表右滑一条 → 确认 → 删除。"""
    x, y = card_center(ns, content, 0)
    swipe_right_at(x, y)
    ns = snap()
    guard_ui(ns, mc('DLG_ENTRY_DELETE_TITLE'), mc('BTN_DELETE'))
    mark()
    ns = tap(mc('BTN_DELETE'))
    t = wait_toast('已删除|删除失败')
    check(t == mc('TOAST_ENTRY_DELETED'), '删除 toast 不对：%r' % t)
    return snap()


def restore(ns, name, n):
    """归档管理页：左滑指定归档卡 → 恢复框 → 追加。返回 (toast, 键前, 键后)。"""
    ns = swipe_left_card(ns, name)
    guard_ui(ns, mc('DLG_RESTORE_TITLE'), mc('BTN_APPEND'))
    want = mc('dlgRestoreBody', sourceLabel='归档', sourceName=name + '.md', entryCount=n)
    got = [x for x in texts(ns) if x.startswith('确定要将')]
    check(got == [want], '恢复框正文不对：%r；期望 %r' % (got, want))
    kb = mtime_key()
    mark()
    tap(mc('BTN_APPEND'))
    t = wait_toast('.*', timeout=8)
    return t, kb, mtime_key()


def back_to_main(count):
    ns = tap('返回')
    in_app()
    guard_ui(ns, '已收集 %d 条' % count)
    return ns


S_SEED = seed_main(SEED)
A1, A2 = 'Appendo_20260201_100001.md', 'Appendo_20260201_100002.md'   # 续跑时文件级摆出的两份归档件（连着跑时归档件是应用写的，内容与它们逐字节相同）


# ---------------- 续跑起点：把状态恢复到各腿起步时的样子（只在断点续跑时调用；连着跑不调） ----------------

def archives():
    """外部目录里现成的归档件名（不含 .md），由旧到新。"""
    return sorted(x[:-3] for x in ext_ls() if x != MAIN)


def seed_archives(n):
    """文件级摆出 n 份归档件（内容＝种子，与连着跑时应用写出的逐字节相同）。"""
    stop()
    for nm in (A1, A2)[:n]:
        ext_put(nm, S_SEED)


def at_start():
    """起点：默认模式主列表「已收集 6 条」（种子），无归档件、无主题；应用在主界面浏览态。"""
    ns = reset_default(SEED)
    guard_ui(ns, '已收集 6 条')
    return ns


def after_archive_only():
    """「只归档，保留列表」之后：主文件仍是种子 6 条，另有一份与它逐字节相同的归档件；应用在主界面浏览态。"""
    at_start()
    seed_archives(1)
    ns = ensure_main()
    check(count_text(ns) == 6 and archives() == [A1[:-3]] and ext_cat(MAIN) == S_SEED, '续跑：没回到「6 条＋一份归档件」：%r / %r' % (count_text(ns), archives()))
    return ns


def after_clear():
    """「归档并清空」之后：主文件＝纯文件头、两份归档件；应用在主界面（空态）。"""
    at_start()
    seed_archives(2)
    ext_put(MAIN, HEADER.encode('utf-8'))
    ns = ensure_main()
    check(count_text(ns) == 0 and has(ns, '暂无收集内容') and archives() == [A1[:-3], A2[:-3]],
          '续跑：没回到「空列表＋两份归档件」：%r / %r' % (count_text(ns), archives()))
    return ns


def after_restore():
    """「恢复」之后：主文件＝种子 6 条、两份归档件；应用在主界面浏览态。"""
    at_start()
    seed_archives(2)
    ns = ensure_main()
    check(count_text(ns) == 6 and archives() == [A1[:-3], A2[:-3]], '续跑：没回到「6 条＋两份归档件」：%r / %r' % (count_text(ns), archives()))
    return ns


def rebind_m1():
    """续跑时补回前面被跳过的腿留在 main 里的变量：归档件名取自盘上现状；m0＝种子字节；ns＝当前界面快照。"""
    a = archives()
    check(1 <= len(a) <= 2 and all(x in (A1[:-3], A2[:-3]) for x in a), '续跑：外部目录里的归档件不对：%r' % a)
    return {'name1': a[0], 'name2': a[-1], 'm0': S_SEED, 'ns': snap()}


PLAN = [
    ('起点·复位', None),
    ('TC-020·二选一框与只归档', at_start),
    ('TC-014·归档并清空', after_archive_only, rebind_m1),
    ('TC-021·0 条归档拦截', after_clear, rebind_m1),
    ('TC-022·恢复与免写', after_clear, rebind_m1),
    ('TC-022·部分已存在', after_restore, rebind_m1),
]

def main():
    src_pin(('ui/ArchiveListScreen.kt', ' · ${archive.entryCount} 条'),
            ('ui/ArchiveListScreen.kt', ' · 来源：$it'))
    wait_idle()
    expect_build()
    expect_default_mode()
    L = Legs('m1_archive', PLAN)
    if L.drill:
        L.run_drill()
        return

    if L.need('起点·复位'):
        ns = reset_default(SEED)
        guard_ui(ns, '已收集 6 条')
        check(ents(ext_cat(MAIN)) == SEED and ext_ls() == [MAIN], '复位后文件级不对：%r / %r' % (ents(ext_cat(MAIN))[:2], ext_ls()))
        ev('M 起点：复位后主列表「已收集 6 条」（M1~M6，文件级 6 条、无归档件、无主题）')
        L.passed('起点·复位')

    if L.need('TC-020·二选一框与只归档'):
        # --- TC-020：二选一框
        ns = tap('归档')
        want = [mc('DLG_ARCHIVE_TITLE'), mc('dlgArchiveBody', n=6), mc('BTN_ARCHIVE_AND_CLEAR'), mc('BTN_ARCHIVE_ONLY'), mc('BTN_CANCEL')]
        got = rows(ns)
        check(got == want, '归档二选一框不对：%r' % got)
        shot('b2-m-dialog')
        ev('TC-020 ✅ 网格「归档」→ 二选一框自上而下＝%s' % got)

        # --- TC-020：只归档，保留列表
        m0, k0 = ext_cat(MAIN), mtime_key()
        mark()
        ns = tap(mc('BTN_ARCHIVE_ONLY'))
        t = wait_toast('.*')
        name1 = (re.search(NAME_RE, t) or [None, None])[1]
        check(name1 is not None and t == mc('toastArchivedTo', name=name1 + '.md'), '只归档 toast 不对：%r' % t)
        check(count_text(ns) == 6 and ext_cat(MAIN) == m0, '只归档后主列表或主文件变了')
        check(name1 + '.md' in ext_ls() and ext_cat(name1 + '.md') == m0, '归档件没落盘或内容不等于主文件：%r' % ext_ls())
        check(mtime_key() == k0, '只归档动了刷新键：%s → %s' % (k0, mtime_key()))
        ev('TC-020 ✅「只归档，保留列表」：toast「%s」；主列表仍「已收集 6 条」、主文件字节不变；归档件名形态 Appendo_yyyyMMdd_HHmmss.md，'
           '内容与主文件逐字节相同（%d 字节）；刷新键不变（%s）' % (t, len(m0), k0))
        L.passed('TC-020·二选一框与只归档')

    if L.need('TC-014·归档并清空'):
        # --- TC-014（归档段）＋TC-020：归档并清空——连拍＋帧计数看有没有闪烁／多余刷新（D2）
        ns = tap('归档')
        guard_ui(ns, mc('BTN_ARCHIVE_AND_CLEAR'))
        xy = center_of(ns, mc('BTN_ARCHIVE_AND_CLEAR'))
        m0, k0 = ext_cat(MAIN), mtime_key()
        time.sleep(2.3)   # 计数从安静的界面起步（跨过一个轮询周期）
        gfx_reset()
        th, frames = burst('b2-m-clear', 5.0)
        time.sleep(0.3)
        mark()
        tap_xy(xy)
        t = wait_toast('.*')
        th.join(timeout=30)
        name2 = (re.search(NAME_RE, t) or [None, None])[1]
        check(name2 is not None and t == mc('toastArchivedAndCleared', name=name2 + '.md'), '归档并清空 toast 不对：%r' % t)
        ns = snap()
        check(count_text(ns) == 0 and has(ns, '暂无收集内容'), '归档并清空后主列表不为空：%r' % count_text(ns))
        time.sleep(1.5)
        fa = gfx_frames()
        time.sleep(4.5)
        fb = gfx_frames()
        br = burst_report(frames)
        main_after, arch = ext_cat(MAIN), ext_cat(name2 + '.md')
        k_after = mtime_key()
        check(main_after == HEADER.encode('utf-8') and ents(arch) == SEED, '清空后文件级不对：主 %r 归档 %d 条' % (main_after[:40], len(ents(arch))))
        check(sorted(ext_ls()) == sorted([MAIN, name1 + '.md', name2 + '.md']), '外部目录清单不对：%r' % ext_ls())
        check(k_after is None, '归档并清空后刷新键应为空（善后清键），实际 %r' % k_after)
        check(br['covered'] is not False, '连拍没覆盖到过渡（首末帧内容区相同）——这份连拍不能当证据')
        check(not br['aba'], '连拍出现回跳（画面 A→B→A）：%r' % br['seq'])
        ev('TC-014 ✅ 归档并清空：toast「%s」；归档件先落盘（%d 条）后清空（主文件＝纯文件头 %d 字节）；主列表「已收集 0 条」＋空态「暂无收集内容」' % (
            t, len(ents(arch)), len(main_after)))
        ev('TC-014 ✅ 刷新键（D2）：清空前 %s → 善后后无键（clear() 经当前文档句柄触碰、随后 clearFileLastModified 清掉，终值与现状一致）；'
           '连拍 %d 帧覆盖到过渡：内容区变化序列（帧号, 变化像素%%, y 范围）＝%s，无回跳；画面落定后 4.5 秒（跨 2 个轮询周期）应用渲染 %s 帧' % (
            k0, br['n'], br['seq'], None if fa is None or fb is None else fb - fa))
        L.passed('TC-014·归档并清空')

    if L.need('TC-021·0 条归档拦截'):
        # --- TC-021：0 条归档拦截
        mark()
        ns = tap('归档')
        t = wait_toast('.*')
        check(t == mc('TOAST_NOTHING_TO_ARCHIVE') and not has(ns, mc('BTN_ARCHIVE_AND_CLEAR')) and count_text(ns) == 0,
              'TC-021 不对：toast=%r count=%r' % (t, count_text(ns)))
        ev('TC-021 ✅ 空列表点「归档」：toast「%s」，不开二选一框，主文件不动（%d 字节）' % (t, len(ext_cat(MAIN))))
        L.passed('TC-021·0 条归档拦截')

    if L.need('TC-022·恢复与免写'):
        # --- TC-022：恢复（去重追加、原时间戳保留；刷新键由句柄触碰）
        ns = open_archive_list()
        cards = archive_cards(ns)
        check(cards == [name2, name1], '归档卡顺序不对：%r' % cards)
        subs = [n['text'] for n in ns if re.search(r'· \d+ 条$', n['text'])]
        check(len(subs) == 2 and all(re.match(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2} · 6 条$', s) for s in subs), '归档卡副文案不对：%r' % subs)
        ev('归档管理页卡片自上而下＝%s；副文案＝%s（无来源标注＝来自主列表）' % (cards, subs))
        t, kb, ka = restore(ns, name2, 6)
        check(t == mc('toastAppendedCount', added=6), '恢复 toast 不对：%r' % t)
        check(ka is not None and ka != kb, '恢复写盘后刷新键没被句柄触碰：%s → %s' % (kb, ka))
        ns = back_to_main(6)
        ui = entries_ui(ns)
        check([c for _, c in ui] == ['M%d' % i for i in range(6, 0, -1)] and [ts for ts, _ in ui] == DISP[::-1], '恢复后列表不对：%r' % ui)
        m_rest = ext_cat(MAIN)
        check(ents(m_rest) == SEED, '恢复后文件级不对：%r' % ents(m_rest))
        ev('TC-022 ✅ 左滑「%s」→ 恢复框正文「%s」→「追加」：toast「%s」；主列表「已收集 6 条」，M1~M6 原时间戳保留（文件级 6 条、'
           '与归档前%s）；刷新键 %s → %s（恢复追加由句柄 onWritten 触碰，第 9 处手工调用已删）' % (
               name2, mc('dlgRestoreBody', sourceLabel='归档', sourceName=name2 + '.md', entryCount=6), t,
               '逐字节相同' if m_rest == m0 else '字节不同（条目相同）', kb, ka))

        # 全部已存在：免写 → 不通知（Δ1）
        ns = open_archive_list()
        t, kb, ka = restore(ns, name2, 6)
        check(t == mc('toastAppendedCountSkipped', added=0, skipped=6), '全部已存在的恢复 toast 不对：%r' % t)
        check(ka == kb, '免写的恢复动了刷新键：%s → %s' % (kb, ka))
        check(ext_cat(MAIN) == m_rest, '全部已存在的恢复改了主文件')
        ns = back_to_main(6)
        ev('TC-022 ✅ 同一归档再恢复（全部已存在）：toast「%s」；主文件字节不变、仍「已收集 6 条」；刷新键不变（%s）——免写不通知' % (t, ka))
        L.passed('TC-022·恢复与免写')

    if L.need('TC-022·部分已存在'):
        # 部分已存在
        ns = del_one(ns, 'M2')
        ns = del_one(ns, 'M4')
        check(count_text(ns) == 4, '删两条后应 4 条：%r' % count_text(ns))
        ns = open_archive_list()
        t, kb, ka = restore(ns, name2, 6)
        check(t == mc('toastAppendedCountSkipped', added=2, skipped=4), '部分已存在的恢复 toast 不对：%r' % t)
        check(ka != kb, '部分恢复动了主文件却没触碰刷新键')
        ns = back_to_main(6)
        got = sorted(ents(ext_cat(MAIN)))
        check(got == sorted(SEED) and len(entry_boxes(ns, 'M2')) == 1 and len(entry_boxes(ns, 'M4')) == 1,
              '部分恢复后文件级不对：%d 条' % len(got))
        ev('TC-022 ✅ 删掉 M2、M4（4 条）后恢复：toast「%s」；按时间戳＋内容去重只补回 2 条，主列表回到「已收集 6 条」，文件级＝原 6 条各一次、时间戳原样；刷新键 %s → %s' % (
            t, kb, ka))

        shot('b2-m-end')
        ev('M 组（一）结束：主列表「已收集 6 条」；归档件 2 份（%r）；截图 out/b2-m-end.png' % sorted(ext_ls()))
        L.passed('TC-022·部分已存在')
    L.finish()

run_b2(main)
