# -*- coding: utf-8 -*-
"""批次二 S10·M 组（二）：主题侧的归档与主题归档件恢复（默认模式）——TC-097／099c／099b。
批次二重点：主题文档的写入（归档、清空）不带通知——主文件与刷新键都不动；主题归档件恢复写到主文件时由句柄触碰刷新键。
可重跑：脚本开头复位，经主列表移入造出「B2Topic」3 条起步（移入本身只是前置，TC-050 的正式证据在 T/W 组）。
用法：python -u -I qa/suites/batch2-refactor/m2_topic_archive.py [--fresh | --from <腿名> | --restore-only]
断点续跑（约 8 分钟，拆成 6 腿——PLAN）：每过一腿进度立刻落盘（qa/out/b2-progress.json）；手机中途被拿走、拔线、进程被杀，
下次再跑从第一腿没过的接着跑，已过的腿整块跳过（证据行留在证据日志里）。续跑的那一腿先经恢复函数回到它的起点并核对
（不对就停），上一腿留在 main 里的变量（文件快照、刷新键、对话框文字、界面快照）由 PLAN 的 rebind 按盘上现状补回。--restore-only 只演练各腿的恢复函数（不记进度）。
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
TS_M5 = SEED[4][0]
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


T_FILE = 'topics/%s.md' % TOPIC
T_ARC = ('Appendo_B2Topic_20260201_100003.md', 'Appendo_B2Topic_20260201_100004.md')   # 续跑时文件级摆出的两份主题归档件（旧、新）
T_ROWS = [SEED[2], SEED[4], SEED[5]]                                                   # M3、M5、M6
T6 = seed_main(T_ROWS)                                                                 # 主题文档（3 条）与主题归档件的字节
MAIN3 = seed_main([SEED[0], SEED[1], SEED[3]])                                          # 移入之后的主文件：M1、M2、M4
MAIN6 = appended(MAIN3, *T_ROWS)                                                       # 主题归档件恢复之后的主文件：原样在前＋M3、M5、M6 接在末尾


# ---------------- 续跑起点：把状态恢复到各腿起步时的样子（只在断点续跑时调用；连着跑不调） ----------------

def at_start():
    """起点：默认模式主列表「已收集 6 条」（种子），无归档件、无主题；应用在主界面浏览态。"""
    ns = reset_default(SEED)
    guard_ui(ns, '已收集 6 条')
    return ns


def after_prep():
    """「建主题并移入 3 条」之后：主列表 3 条（M1、M2、M4）、主题「B2Topic」3 条（应用自己移入时写的）、无归档件；应用在主界面。"""
    at_start()
    prep()
    ns = snap()
    check(count_text(ns) == 3 and [c for _, c in ents(ext_cat(T_FILE))] == ['M3', 'M5', 'M6']
          and not [f for f in ext_ls() if f.startswith('Appendo_')],
          '续跑：没回到「主列表 3 条＋主题 3 条」：%r / %r / %r' % (count_text(ns), ents(ext_cat(T_FILE))[:3], ext_ls()))
    return ns


def after_archive_only():
    """「只归档」之后：上一腿的局面＋一份主题归档件（3 条，与主题文档逐字节相同）；应用在工作区「B2Topic」浏览态。"""
    after_prep()
    ext_put(T_ARC[0], ext_cat(T_FILE))
    ns = to_workspace(TOPIC)
    check(ws_count(ns) == 3, '续跑：工作区不是 3 条：%r' % ws_count(ns))
    return ns


def after_restore():
    """「只归档端到端链」之后：主文件 6 条、主题仍 3 条、一份主题归档件；应用在主界面浏览态。"""
    after_prep()
    stop()
    ext_put(MAIN, MAIN6)
    ns = ensure_main()
    check(count_text(ns) == 6, '续跑：主列表不是 6 条：%r' % count_text(ns))
    return ns


def after_clear():
    """「归档并清空」之后：主题文档＝纯文件头、两份主题归档件、主文件 6 条；应用在工作区「B2Topic」（空态）。"""
    after_restore()
    stop()
    ext_put(T_FILE, HEADER.encode('utf-8'))
    ext_put(T_ARC[0], T6)
    ext_put(T_ARC[1], T6)
    ensure_main()
    ns = to_workspace(TOPIC)
    check(ws_count(ns) == 0 and has(ns, mc('TOPIC_WORKSPACE_EMPTY_BODY')), '续跑：工作区不是空态：%r' % rows(ns)[:6])
    return ns


def rebind_m2():
    """续跑时补回前面被跳过的腿留在 main 里的变量：文件快照与刷新键按盘上现状重取；want 与「TC-097·只归档」腿里那份
    逐字相同（改那里要一并改这里）；ns＝当前界面快照。"""
    return {'topic0': ext_cat(T_FILE),
            'want': [mc('DLG_ARCHIVE_TITLE'), mc('dlgTopicArchiveClearBody', n=3, topic=TOPIC), mc('BTN_ARCHIVE_AND_CLEAR'),
                     mc('dlgTopicArchiveOnlyBody', n=3, topic=TOPIC), mc('BTN_ARCHIVE_ONLY'), mc('BTN_CANCEL')],
            'm_main': ext_cat(MAIN), 'k_main': mtime_key(), 'ns': snap()}


PLAN = [
    ('起点·复位', None),
    ('前置·建主题并移入 3 条', at_start),
    ('TC-097·只归档', after_prep, rebind_m2),
    ('TC-099c·只归档端到端链', after_archive_only, rebind_m2),
    ('TC-097·归档并清空', after_restore, rebind_m2),
    ('TC-099b·主题归档件恢复的目的地', after_clear, rebind_m2),
]



def prep():
    """原 main 里「前置·建主题并移入 3 条」那一腿的正文（原样搬来；续跑时恢复函数也调它）。"""
    # --- 主题准备（顺带走一遍主列表移入；TC-050 的正式证据在 T/W 组）
    ns = tap('主题')
    ns = tap('新建主题')
    guard_ui(ns, mc('DLG_NEW_TOPIC_TITLE'))
    ns = type_into(ns, TOPIC)
    hide_ime()
    mark()
    ns = tap(mc('BTN_CREATE_TOPIC'))
    t = wait_toast('.*')
    check(t == mc('TOAST_TOPIC_CREATED') and has(ns, TOPIC), '建主题不对：%r' % t)
    ns = tap('返回')
    guard_ui(ns, '已收集 6 条')
    ns = tap('多选')
    guard_ui(ns, mc('topBarSelectedCount', count=0))
    for c in ('M3', 'M5', 'M6'):
        ns = select(ns, c)
    guard_ui(ns, mc('topBarSelectedCount', count=3))
    ns = tap(mc('BTN_MOVE_IN'))
    guard_ui(ns, mc('DLG_MOVE_TITLE'), TOPIC, mc('ITEM_NEW_TOPIC'))
    ns = tap(TOPIC)
    guard_ui(ns, mc('dlgMoveConfirmBody', n=3, topic=TOPIC))
    mark()
    ns = tap(mc('BTN_MOVE_IN'))
    t = wait_toast('.*', timeout=8)
    check(t == mc('toastMovedCount', n=3) + mc('firstMoveGuideSuffix'), '首次移入 toast 不对：%r' % t)
    ns = snap()
    check(count_text(ns) == 3, '移入后主列表应 3 条：%r' % count_text(ns))
    m_main, k_main = ext_cat(MAIN), mtime_key()
    topic = ext_cat('topics/%s.md' % TOPIC)
    check([c for _, c in ents(topic)] == ['M3', 'M5', 'M6'], '主题文档不对：%r' % ents(topic))
    ev('M 前置：新建主题「%s」；主列表多选 M3、M5、M6 →「移入」→ 确认（「%s」）：toast「%s」；主列表「已收集 3 条」；主题文档 3 条' % (
        TOPIC, mc('dlgMoveConfirmBody', n=3, topic=TOPIC), t))
    return m_main, k_main


def main():
    src_pin(('ui/ArchiveListScreen.kt', ' · ${archive.entryCount} 条'),
            ('ui/ArchiveListScreen.kt', ' · 来源：$it'))
    wait_idle()
    expect_build()
    expect_default_mode()
    L = Legs('m2_topic_archive', PLAN)
    if L.drill:
        L.run_drill()
        return

    if L.need('起点·复位'):
        ns = reset_default(SEED)
        guard_ui(ns, '已收集 6 条')
        ev('M（二）起点：复位后主列表「已收集 6 条」（M1~M6，文件级 6 条、无归档件、无主题）')
        L.passed('起点·复位')

    if L.need('前置·建主题并移入 3 条'):
        m_main, k_main = prep()
        L.passed('前置·建主题并移入 3 条')

    if L.need('TC-097·只归档'):
        # --- TC-097：工作区二选一框两路各一句（只归档）
        ns = to_workspace(TOPIC)
        n = ws_count(ns)
        check(n == 3, '工作区应 3 条：%r' % n)
        topic0 = ext_cat('topics/%s.md' % TOPIC)
        ns = tap('更多')
        ns = tap('归档…')
        want = [mc('DLG_ARCHIVE_TITLE'), mc('dlgTopicArchiveClearBody', n=3, topic=TOPIC), mc('BTN_ARCHIVE_AND_CLEAR'),
                mc('dlgTopicArchiveOnlyBody', n=3, topic=TOPIC), mc('BTN_ARCHIVE_ONLY'), mc('BTN_CANCEL')]
        got = rows(ns)
        check(got == want, '工作区归档框不对：%r' % got)
        shot('b2-m-ws-dialog')
        ev('TC-097 ✅ 工作区「更多 → 归档…」二选一框自上而下＝%s（两路各一句、紧贴各自的按钮）' % got)
        mark()
        ns = tap(mc('BTN_ARCHIVE_ONLY'))
        t = wait_toast('.*')
        check(t == mc('toastTopicArchived', topic=TOPIC), '只归档 toast 不对：%r' % t)
        check(ws_count(ns) == 3 and ext_cat('topics/%s.md' % TOPIC) == topic0, '只归档后主题变了')
        check(ext_cat(MAIN) == m_main and mtime_key() == k_main, '只归档动了主文件或刷新键')
        ev('TC-097 ✅「只归档，保留列表」：toast「%s」；主题仍 3 条、主题文档字节不变；主文件与刷新键都不动' % t)
        L.passed('TC-097·只归档')

    if L.need('TC-099c·只归档端到端链'):
        # --- TC-099c：只归档端到端链
        ns = ws_to_main()
        guard_ui(ns, '已收集 3 条')
        ns = open_archive_list()
        cards = archive_cards(ns)
        tcards = [c for c in cards if c.startswith('Appendo_%s_' % TOPIC)]
        check(cards[0] == tcards[0] and len(tcards) == 1, '主题归档卡不对：%r' % cards)
        sub = [n['text'] for n in ns if re.search(r'来源：%s$' % re.escape(TOPIC), n['text'])]
        check(len(sub) == 1 and re.match(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2} · 3 条 · 来源：%s$' % re.escape(TOPIC), sub[0]), '主题归档卡副文案不对：%r' % sub)
        name_t1 = tcards[0]
        t, kb, ka = restore(ns, name_t1, 3)
        check(t == mc('toastAppendedCount', added=3) and ka != kb, '主题归档恢复不对：%r %s→%s' % (t, kb, ka))
        ns = back_to_main(6)
        check(len(entry_boxes(ns, 'M3')) == 1 and len(entry_boxes(ns, 'M5')) == 1 and len(entry_boxes(ns, 'M6')) == 1, '主题归档恢复后主列表不对')
        check(ext_cat('topics/%s.md' % TOPIC) == topic0, '恢复写了主题文档')
        ev('TC-099c ✅ 只归档端到端链：只归档→主题不变（3 条）→ 归档页首位现新卡「%s」副文案「%s」→ 左滑恢复 toast「%s」→ '
           '主列表 3 →「已收集 6 条」（M3、M5、M6 各一条，原时间戳）；主题文档不变' % (name_t1, sub[0], t))
        # 上一腿的恢复把 M3、M5、M6 写回了主文件（主文件与刷新键都因这次写入变了）——下面「都不动」改以恢复后的读数为基线
        m_main, k_main = ext_cat(MAIN), mtime_key()
        L.passed('TC-099c·只归档端到端链')

    if L.need('TC-097·归档并清空'):
        # --- TC-097：归档并清空
        ns = to_workspace(TOPIC)
        ns = tap('更多')
        ns = tap('归档…')
        got = rows(ns)
        check(got == want, '工作区归档框不对：%r' % got)
        mark()
        ns = tap(mc('BTN_ARCHIVE_AND_CLEAR'))
        t = wait_toast('.*', timeout=8)
        ns = snap()
        check(t == mc('toastTopicArchivedAndCleared', topic=TOPIC), '归档并清空 toast 不对：%r' % t)
        check(ws_count(ns) == 0 and has(ns, mc('TOPIC_WORKSPACE_EMPTY_BODY')), '归档并清空后工作区不对：%r' % rows(ns))
        topic1 = ext_cat('topics/%s.md' % TOPIC)
        check(topic1 == HEADER.encode('utf-8'), '归档并清空后主题文档应为纯文件头：%r' % topic1[:60])
        check(ext_cat(MAIN) == m_main and mtime_key() == k_main,
              '主题归档并清空动了主文件或刷新键：主文件 %s、刷新键 %s → %s' % (
                  '没变' if ext_cat(MAIN) == m_main else '变了', k_main, mtime_key()))
        shot('b2-m-ws-cleared')
        ev('TC-097 ✅「归档并清空」（无二次确认）：toast「%s」；工作区标题行「0 条」＋引导句「%s」；主题文档＝纯文件头；'
           '主文件与刷新键都不动（主题句柄的 clear() 不带通知）' % (t, mc('TOPIC_WORKSPACE_EMPTY_BODY')))
        L.passed('TC-097·归档并清空')

    if L.need('TC-099b·主题归档件恢复的目的地'):
        # --- TC-099b：主题归档件恢复的目的地是主文件
        ns = ws_to_main()
        ns = del_one(ns, 'M5')
        ns = del_one(ns, 'M6')
        check(count_text(ns) == 4, '删两条后应 4 条：%r' % count_text(ns))
        ns = open_archive_list()
        tcards = [c for c in archive_cards(ns) if c.startswith('Appendo_%s_' % TOPIC)]
        check(len(tcards) == 2 and archive_cards(ns)[0] == tcards[0], '主题归档卡应 2 张：%r' % tcards)
        t1, kb, ka = restore(ns, tcards[0], 3)          # 列表倒序：首张＝刚做的「归档并清空」件
        check(t1 == mc('toastAppendedCountSkipped', added=2, skipped=1), '恢复主题归档件（清空件）toast 不对：%r' % t1)
        ns = snap()
        t2, kb, ka = restore(ns, tcards[1], 3)          # 早先「只归档」件
        check(t2 == mc('toastAppendedCountSkipped', added=0, skipped=3) and ka == kb, '恢复主题归档件（只归档件）toast 不对：%r' % t2)
        ns = back_to_main(6)
        raw = ext_cat(MAIN)
        got = sorted(app_entries(raw))   # 应用口径解析——见下面的观察行
        check(got == sorted(SEED), '主题归档恢复后文件级不对：%d 条；与种子不同的条目 %r' % (
            len(got), [x for x in got if x not in SEED]))
        # 既有观察项（TD-002，main 同款）：应用删掉靠后的条目会留下双 --- 尾，之后再追加，两条之间就隔三条分隔线；
        # 应用解析器把 --- 行当分隔线跳过，条目内容不受影响——但 qa/lib 的块正则会把多出的 --- 算进上一条的内容
        text = raw.decode('utf-8')
        gap = text[text.index('\n\nM3\n') + 5:text.index('## ' + TS_M5)] if '\n\nM3\n' in text and '## ' + TS_M5 in text else '(取不到)'
        ev('TC-099b 观察：删掉末尾的 M5、M6 再恢复后，M3 与 M5 之间＝%r（删除靠后的条目会留双 --- 尾——既有观察项，'
           'EntryParser 批次二未改；应用口径解析文件级＝原 6 条各一次、时间戳原样）' % gap)
        check(ext_cat('topics/%s.md' % TOPIC) == HEADER.encode('utf-8'), '主题归档恢复写了主题文档')
        ns = tap('主题')
        card_sub = [n['text'] for n in ns if re.match(r'^(0 条 · |空$)', n['text'])]
        check(has(ns, TOPIC) and len(card_sub) == 1, '主题页卡片不对：%r' % texts(ns))
        ev('TC-099b ✅ 主题归档件恢复的目的地是主文件（非主题）：先删 M5、M6（主列表 4 条）→ 恢复「%s」toast「%s」→ 恢复「%s」toast「%s」'
           '（第二份全部已存在、免写、刷新键不变）→ 主列表回到「已收集 6 条」，文件级＝原 6 条各一次、时间戳原样；主题仍空（卡片副文案「%s」，主题文档＝纯文件头）' % (
               tcards[0], t1, tcards[1], t2, card_sub[0]))
        ns = tap('返回')
        guard_ui(ns, '已收集 6 条')
        shot('b2-m2-end')
        ev('M 组（二）结束：主列表「已收集 6 条」；主题「%s」空；归档件 %d 份；截图 out/b2-m2-end.png'
           % (TOPIC, len([f for f in ext_ls() if f.startswith('Appendo_')])))
        L.passed('TC-099b·主题归档件恢复的目的地')
    L.finish()

run_b2(main)
