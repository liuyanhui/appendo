# -*- coding: utf-8 -*-
"""批次二 S10·T/W 组：主题与工作区（默认模式）——TC-050／044／045／047／048／090／093／094。

用法：python -u -I qa/suites/batch2-refactor/tw_topics.py [--fresh | --from <腿名> | --restore-only]
断点续跑（约 17 分钟，拆成 7 腿——PLAN）：每过一腿进度立刻落盘（qa/out/b2-progress.json）；手机中途被拿走、拔线、进程被杀，
下次再跑从第一腿没过的接着跑，已过的腿整块跳过（证据行留在证据日志里）。续跑的那一腿先经恢复函数回到它的起点并核对
（不对就停）。--restore-only 只演练各腿的恢复函数（不记进度）。
全部腿都过了之后再跑：不碰手机，打印一行就退出。改了某一腿的代码，它和它后面的腿重跑；--from <腿名> 从这一腿起重来，--fresh 整份重来。
起点：任意——开头 reset_default 复位到默认模式「已收集 8 条」，全程可重跑；结束停在主界面（不发 HOME，下一组接着跑）。
种子：T1 最新 → T8 最旧（先移出的 T1~T3 落在首屏，不用翻屏）。另经 run-as 往内部 files/topics/ 注入三个主题：
B2Dup＝主列表 T7／T8 的孪生（TC-048 用）；B2Fail、B2Fail2＝TC-047 的打断腿（只有内部目录能 chmod）。
本机造不出／观察不到的（如实记）：
- 移入方向的目标写失败：主题文档在外部存储，FUSE 拒 chmod——由 JVM TopicMoveTransactionTest 覆盖；
- 「主列表滚动位置不变」：工作区叠在主界面之上时主界面不在组合树里，回栈时重新组合并重读文件——只记刷新键与渲染帧数。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：common
from common import *  # noqa
import re  # noqa
import time  # noqa

TOPIC_SRC, TOPIC_DST = 'B2Src', 'B2Dst'
T_DUP, T_FAIL, T_FAIL2 = 'B2Dup', 'B2Fail', 'B2Fail2'
SEED = [('2026-03-01 09:00:%02d.000' % (9 - i), 'T%d' % i) for i in range(1, 9)]   # T1 最新 → T8 最旧
TS = dict((c, t) for t, c in SEED)
DUP = sorted(r for r in SEED if r[1] in ('T7', 'T8'))
FAIL = [('2026-04-01 10:00:00.000', 'F1'), ('2026-04-01 10:00:01.000', 'F2')]
FAIL2 = [('2026-04-01 10:01:00.000', 'F3'), ('2026-04-01 10:01:01.000', 'F4')]
MOVE_END = 123
TS_LINE = re.compile(r'^## \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(\.\d{1,3})?$')   # 同 EntryParser.TIMESTAMP_LINE_REGEX


# ---------------- 文件级小件（读侧；口径同 EntryParser.scanEntriesWithSpans） ----------------

def scan_file(data):
    """文件字节 → [(时间戳, 内容, 区间文本)]。时间戳行起一条、到下一条时间戳行前一行止；
    文件头与分隔线不算内容；内容首尾空白裁掉（同 parse 的 trim）。"""
    out, ts, buf, span = [], None, [], []
    for line in data.decode('utf-8').split('\n'):
        if TS_LINE.match(line):
            if ts is not None and '\n'.join(buf).strip():
                out.append((ts, '\n'.join(buf).strip(), '\n'.join(span)))
            ts, buf, span = line[3:].strip(), [], [line]
            continue
        if ts is None:
            continue
        span.append(line)
        if line != '---' and not line.startswith('# Appendo'):
            buf.append(line)
    if ts is not None and '\n'.join(buf).strip():
        out.append((ts, '\n'.join(buf).strip(), '\n'.join(span)))
    return out


def file_entries(data):
    """[(时间戳, 内容)]，文件顺序。"""
    return [(t, c) for t, c, _ in scan_file(data)]


def core(span):
    """区间正文：去掉尾部的分隔线与空行（末条被编辑后没有尾分隔、非末条带尾分隔——逐字节比对时抹平这一处）。"""
    return re.sub(r'(\n+---)*\n+$', '', span)


def file_blocks(data):
    """{(时间戳, 内容): 区间正文}。"""
    return dict(((t, c), core(s)) for t, c, s in scan_file(data))


def drifted(before, after):
    """before 里有、after 里变了或没了的条目（按内容列出）。"""
    b, a = file_blocks(before), file_blocks(after)
    return sorted(c for t, c in b if a.get((t, c)) != b[(t, c)])


def stray_lines(data):
    """既不是空行、分隔线、文件头、时间戳行，也不属于任何条目内容的行——应为空。"""
    owned = set()
    for _, c, s in scan_file(data):
        owned.update(s.split('\n'))
    return [l for l in data.decode('utf-8').split('\n')
            if l.strip() and l != '---' and l != '# Appendo' and not TS_LINE.match(l) and l not in owned]


def asc(rows):
    """按时间戳升序（事务往目标里拼接的次序）。"""
    return sorted(rows, key=lambda r: r[0])


def tfile(name):
    return 'topics/%s.md' % name


def topic_bytes(name):
    return ext_cat(tfile(name))


# ---------------- 界面小件 ----------------

def ui_contents(ns):
    return [c for _, c in entries_ui(ns)]


def ui_once(ns, content):
    return len(entry_boxes(ns, content)) == 1


def wait_main(n, tries=14):
    """等主界面加载完并到 n 条（浏览态看顶栏计数；多选态顶栏被 contextual bar 顶掉，看列表条数）。"""
    last = None
    for _ in range(tries):
        in_app()
        last = snap()
        if has(last, '退出多选'):
            if len(entries_ui(last)) == n:
                return last
        elif count_text(last) == n and has(last, '手动输入'):
            return last
        time.sleep(0.5)
    raise Fail('主界面没到 %d 条：计数=%r 文本=%r' % (n, count_text(last), texts(last)[:10]))


def wait_ws(name, n, tries=10):
    """等工作区加载完：标题行计数到 n。"""
    last = None
    for _ in range(tries):
        in_app()
        last = snap()
        if has(last, name) and ws_count(last) == n:
            return last
        time.sleep(0.5)
    raise Fail('工作区「%s」没到 %d 条：计数=%r 文本=%r' % (name, n, ws_count(last), texts(last)[:10]))


def tap_confirm(label):
    """点对话框的确认钮：标题与钮同字（移出）时点最靠下的那个；不同字（移入／转移）时就是唯一那个。"""
    ns = snap()
    c = sorted(find(ns, label), key=lambda x: x['box'][1])
    check(c, '找不到确认钮 %r：%r' % (label, texts(ns)))
    x, y = center(c[-1]['box'])
    return tap(xy=(x, y))


def dialog_head(ns, title, body):
    """对话框自上而下的文字：前两行是标题与正文，其余是按钮。"""
    r = rows(ns)
    check(r[:2] == [title, body], '对话框不对：%r；期望开头 %r' % (r, [title, body]))
    return r


def multi_select(contents):
    """进多选态并逐条勾选（调用方保证宿主列表在浏览态）；返回快照，逐步核对「已选 N 条」。"""
    ns = tap('多选')
    guard_ui(ns, mc('topBarSelectedCount', count=0))
    for i, c in enumerate(contents, 1):
        ns = select(ns, c)
        guard_ui(ns, mc('topBarSelectedCount', count=i))
    return ns


def pin_all():
    """钉住散落在界面源码里的字面（红线 6：比对字面从源码取；Microcopy 的经 mc() 取）。"""
    src_pin(
        ('ui/MainScreen.kt', '"已收集 $entryCount 条"'), ('ui/MainScreen.kt', '"手动输入"'),
        ('ui/MainScreen.kt', 'contentDescription = "主题"'), ('ui/MainScreen.kt', 'contentDescription = "多选"'),
        ('ui/TopicWorkspaceScreen.kt', 'contentDescription = "返回"'),
        ('ui/TopicWorkspaceScreen.kt', 'contentDescription = "新增"'),
        ('ui/TopicWorkspaceScreen.kt', 'contentDescription = "多选"'),
        ('ui/TopicWorkspaceScreen.kt', 'Text("加载中...")'),
        ('ui/TopicListScreen.kt', 'contentDescription = "新建主题"'),
        ('ui/TopicListScreen.kt', 'contentDescription = "返回"'),
        ('ui/MultiSelect.kt', 'contentDescription = "退出多选"'),
        ('data/TopicRepository.kt', '"first_move_guide_shown"'),
        ('data/ArchiveRepository.kt', 'SimpleDateFormat("yyyy-MM-dd HH:mm"'),
    )


def chmod_topics(mode):
    """内部 files/topics/ 改权限（run-as；外部存储上的主题目录 FUSE 拒 chmod，所以打断腿用内部主题）。返回 ls -ld。"""
    runas('chmod %s files/topics' % mode)
    ls = runas('ls -ld files/topics')
    check(ls.split()[0] == ('dr-x------' if mode == '500' else 'drwx------'), 'chmod %s 没生效：%r' % (mode, ls))
    return ls.split()[0]


def fail_move_out(contents):
    """在内部主题里发起移出并撞上源删段失败（目录 500）：返回 (快照, toast)。调用方保证已在工作区浏览态。"""
    ns = multi_select(contents)
    ns = tap(mc('BTN_MOVE_OUT'))
    dialog_head(ns, mc('BTN_MOVE_OUT'), mc('dlgMoveOutConfirmBody', n=len(contents)))
    mark()
    tap_confirm(mc('BTN_MOVE_OUT'))
    t = wait_toast('.*', timeout=8)
    return snap(), t


def judge_failed_dialog(ns, n):
    """失败态：对话框保持、确认钮变「重试」。"""
    r = dialog_head(ns, mc('BTN_MOVE_OUT'), mc('dlgMoveOutConfirmBody', n=n))
    check(sorted(r[2:]) == sorted([mc('BTN_CANCEL'), mc('BTN_RETRY')]), '失败态的按钮不对：%r' % r)
    check(not has(ns, mc('BTN_MOVING')), '还停在「移入中…」：%r' % r)


def move_out_ok(contents, toast):
    """发起移出并成功：返回 (快照, toast)。调用方保证已在工作区浏览态。"""
    ns = multi_select(contents)
    ns = tap(mc('BTN_MOVE_OUT'))
    dialog_head(ns, mc('BTN_MOVE_OUT'), mc('dlgMoveOutConfirmBody', n=len(contents)))
    mark()
    tap_confirm(mc('BTN_MOVE_OUT'))
    t = wait_toast('.*', timeout=8)
    ns = snap()
    check(t == toast, '移出 toast 不对：%r；期望 %r' % (t, toast))
    check(not has(ns, mc('BTN_RETRY')) and not has(ns, '退出多选'), '移出成功后对话框或多选态没收掉：%r' % texts(ns))
    return ns, t


W_TS = '2026-12-01 09:00:00.000'                                # 续跑时摆出的 W1（编辑后是 W1_E）的时间戳——比种子 T1~T8 都新
SRC_AFTER_WS = SEED[:2] + [SEED[3], (W_TS, 'W1_E')]              # 新增 W1、改成 W1_E、删掉 T3 之后的 B2Src：T1、T2、T4、W1_E
MAIN6_ROWS = SEED[4:] + [(TS['T4'], 'T4'), (W_TS, 'W1_E')]      # 移出 T4、W1_E 之后的主文件：T5~T8＋T4、W1_E（接在末尾）


# ---------------- 续跑起点：把状态恢复到各腿起步时的样子（只在断点续跑时调用；连着跑不调） ----------------

def seed_state(main_rows, src_rows, dst, dup_rows, fail_rows, fail2_rows):
    """文件级摆出局面：默认模式、浅色、主文件＝main_rows；外部 topics/ 里 B2Src＝src_rows（None＝不建这个主题）、
    B2Dst（dst 为真时＝纯文件头）；内部 files/topics/ 里 B2Dup／B2Fail／B2Fail2（[]＝纯文件头）。
    上一轮若停在 chmod 500 之后，先把内部主题目录放回可写。返回主界面浏览态的快照。"""
    runas('sh -c %s' % q('[ ! -d files/topics ] || chmod 700 files/topics'))
    reset_default(None)
    stop()
    ext_put(MAIN, seed_main(main_rows))
    sh('mkdir -p %s' % q(ext('topics')))
    if src_rows is not None:
        ext_put(tfile(TOPIC_SRC), seed_main(src_rows))
    if dst:
        ext_put(tfile(TOPIC_DST), HEADER.encode('utf-8'))
    for name, rows_ in ((T_DUP, dup_rows), (T_FAIL, fail_rows), (T_FAIL2, fail2_rows)):
        int_put(tfile(name), seed_main(rows_))
    ns, _ = cold_start()
    ns = dismiss_guide(ns)
    return wait_main(len(main_rows))


def at_tw(stage):
    """回到第 stage 腿的起点（1～6）。"""
    def restore():
        if stage == 1:        # 起点之后：主列表 8 条、三个内部主题在；应用在主界面
            ns = seed_state(SEED, None, False, DUP, FAIL, FAIL2)
            got = [c for _, c in app_entries(int_cat(tfile(T_DUP)))]
            check(got == [c for _, c in DUP], '续跑：内部主题 B2Dup 不对：%r' % (got,))
        elif stage == 2:      # TC-050 两腿之后：主列表 T5~T8、B2Src＝T1~T4；应用在主界面
            ns = seed_state(SEED[4:], SEED[:4], False, DUP, FAIL, FAIL2)
        elif stage == 3:      # 工作区三腿之后：主列表不变、B2Src＝T1、T2、T4、W1_E；应用在工作区「B2Src」浏览态
            seed_state(SEED[4:], SRC_AFTER_WS, False, DUP, FAIL, FAIL2)
            to_workspace(TOPIC_SRC)
            ns = wait_ws(TOPIC_SRC, 4)
            check(sorted(ui_contents(ns)) == sorted(['W1_E', 'T1', 'T2', 'T4']), '续跑：工作区「%s」不对：%r' % (TOPIC_SRC, ui_contents(ns)))
        elif stage == 4:      # TC-044·045·093b 之后：主列表 6 条（W1_E 在顶）、B2Src 与 B2Dst 空；应用在工作区「B2Dst」（空态）
            seed_state(MAIN6_ROWS, [], True, DUP, FAIL, FAIL2)
            to_workspace(TOPIC_DST)
            ns = wait_ws(TOPIC_DST, 0)
        elif stage == 5:      # TC-048 之后：同上，B2Dup 也空了；应用在主界面
            ns = seed_state(MAIN6_ROWS, [], True, [], FAIL, FAIL2)
            check(ui_contents(ns)[0] == 'W1_E', '续跑：主列表不对：%r' % ui_contents(ns))
        else:                 # TC-047A 之后：主文件多出 F1、F2，B2Fail 空；应用在工作区「B2Fail」（空态）
            seed_state(MAIN6_ROWS + FAIL, [], True, [], [], FAIL2)
            to_workspace(T_FAIL)
            ns = wait_ws(T_FAIL, 0)
        return ns
    return restore


def rebind_tw(*names):
    """续跑时补回前面被跳过的腿留在 main 里的变量：m_seed＝起点主文件（种子）；w_ts＝W1_E 的时间戳；ns＝当前界面快照。"""
    vals = {'m_seed': ext_cat(MAIN), 'w_ts': W_TS, 'ns': snap()}
    return dict((k, vals[k]) for k in names)


PLAN = [
    ('起点·复位与造数', None),
    ('TC-050·首次腿与第二次腿', at_tw(1), lambda: rebind_tw('m_seed', 'ns')),
    ('TC-094·090·093·工作区', at_tw(2)),
    ('TC-044·045·093b', at_tw(3), lambda: rebind_tw('w_ts', 'ns')),
    ('TC-048·移出 N=0', at_tw(4), lambda: rebind_tw('ns')),
    ('TC-047A·失败后重试收敛', at_tw(5), lambda: rebind_tw('ns')),
    ('TC-047B·失败态回主列表', at_tw(6), lambda: rebind_tw('ns')),
]

def main():
    pin_all()
    wait_idle()
    expect_build()
    expect_default_mode()
    L = Legs('tw_topics', PLAN)
    if L.drill:
        L.run_drill()
        return

    if L.need('起点·复位与造数'):
        # ---------------- 0. 复位与造数 ----------------
        reset_default(SEED)
        ns = wait_main(8)
        m_seed = ext_cat(MAIN)
        check(m_seed == seed_main(SEED), '起点主文件字节不对：%d 字节' % len(m_seed))
        int_put(tfile(T_DUP), seed_main(DUP))
        int_put(tfile(T_FAIL), seed_main(FAIL))
        int_put(tfile(T_FAIL2), seed_main(FAIL2))
        ns = tap('主题')
        ns = snap()
        guard_ui(ns, T_DUP, T_FAIL, T_FAIL2)
        sub_re = re.escape(mc('topicCardSubtitle', count=2, timeLabel='{T}')).replace(re.escape('{T}'), r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}')
        subs = [n['text'] for n in ns if re.match(sub_re, n['text'])]
        check(len(subs) == 3, '内部主题卡的副文案不对：%r' % texts(ns))
        tap('返回')
        ns = wait_main(8)
        ev('T/W 起点：复位后主列表「已收集 8 条」（文件级 8 条＝种子，sha %s）；经 run-as 往内部 files/topics/ 注入 B2Dup（T7／T8 的孪生）、'
           'B2Fail（F1、F2）、B2Fail2（F3、F4）——主题页三张卡都在、副文案「2 条 · 时间」＝应用合并扫描内外两处候选目录（TopicRepository.candidateTopicDirs）'
           % sha(m_seed))
        L.passed('起点·复位与造数')

    try:

        if L.need('TC-050·首次腿与第二次腿'):
            # ---------------- 1. TC-050·首次腿：首次移入（带首次指路后缀） ----------------
            k0 = mtime_key()
            ns = multi_select(('T1', 'T2', 'T3'))
            ns = tap(mc('BTN_MOVE_IN'))
            guard_ui(ns, mc('DLG_MOVE_TITLE'), mc('ITEM_NEW_TOPIC'))
            ns = tap(mc('ITEM_NEW_TOPIC'))
            guard_ui(ns, mc('DLG_NEW_TOPIC_TITLE'), mc('BTN_CREATE_TOPIC'))
            ns = type_into(ns, TOPIC_SRC)
            hide_ime()
            ns = snap()
            check(field_text(ns) == TOPIC_SRC, '命名框内容不对：%r' % field_text(ns))
            mark()
            ns = tap(mc('BTN_CREATE_TOPIC'))
            stray = toasts(reset=False)
            check(not stray, '建主题时出了 toast：%r' % stray)
            dialog_head(ns, mc('DLG_MOVE_TITLE'), mc('dlgMoveConfirmBody', n=3, topic=TOPIC_SRC))
            mark()
            tap_confirm(mc('BTN_MOVE_IN'))
            t = wait_toast('.*', timeout=8)
            ns = wait_main(5)
            check(t == mc('toastMovedCount', n=3) + mc('firstMoveGuideSuffix'), 'TC-050·首次腿 toast 不对：%r' % t)
            check(not has(ns, '退出多选') and ui_contents(ns) == ['T4', 'T5', 'T6', 'T7', 'T8'], 'TC-050·首次腿 主列表不对：%r' % ui_contents(ns))
            k1 = mtime_key()
            check(k1 is not None and k1 != k0, 'TC-050·首次腿 刷新键没被触碰：%r → %r' % (k0, k1))
            m1 = ext_cat(MAIN)
            check(m1 == seed_main(SEED[3:]) and drifted(m_seed, m1) == ['T1', 'T2', 'T3'],
                  'TC-050·首次腿 主文件不对：条目 %r、变化 %r' % (file_entries(m1), drifted(m_seed, m1)))
            t1a = topic_bytes(TOPIC_SRC)
            check(t1a == seed_main(asc(SEED[:3])), 'TC-050·首次腿 主题文档不对：%r' % file_entries(t1a))
            check(re.search(r'<boolean name="first_move_guide_shown" value="true"', sp_xml(SP_TOPICS)) is not None, '首次指路旗标没被置位')
            ev('TC-050·首次腿 ✅ 主列表多选 T1~T3 →「移入」→ 目标框「%s」（列表＋「%s」）→ 新建主题「%s」→ 确认框「%s」→ 移入：toast「%s」'
               '（首次移入带指路后缀）；主列表 8→5（T4~T8，T1~T3 的块从主文件移走、其余逐字节不变）；主题文档＝文件头＋T1~T3（原时间戳，按时间升序落盘）；'
               '刷新键 %s → %s（主文件由事务第 6 步 deleteEntries 写入，句柄 onWritten 触碰——旧的第 3 处手工调用已拆）'
               % (mc('DLG_MOVE_TITLE'), mc('ITEM_NEW_TOPIC'), TOPIC_SRC, mc('dlgMoveConfirmBody', n=3, topic=TOPIC_SRC), t, k0, k1))

            # ---------------- 2. TC-050·第二次腿：第二次移入（无后缀） ----------------
            ns = multi_select(('T4',))
            ns = tap(mc('BTN_MOVE_IN'))
            guard_ui(ns, mc('DLG_MOVE_TITLE'), TOPIC_SRC, mc('ITEM_NEW_TOPIC'))
            ns = tap(TOPIC_SRC)
            dialog_head(ns, mc('DLG_MOVE_TITLE'), mc('dlgMoveConfirmBody', n=1, topic=TOPIC_SRC))
            mark()
            tap_confirm(mc('BTN_MOVE_IN'))
            t = wait_toast('.*', timeout=8)
            ns = wait_main(4)
            check(t == mc('toastMovedCount', n=1), 'TC-050·第二次腿 toast 不对（不应再带指路后缀）：%r' % t)
            check(not has(ns, '退出多选') and ui_contents(ns) == ['T5', 'T6', 'T7', 'T8'], 'TC-050·第二次腿 主列表不对：%r' % ui_contents(ns))
            t1b = topic_bytes(TOPIC_SRC)
            check(t1b == appended(t1a, (TS['T4'], 'T4')), 'TC-050·第二次腿 主题文档不对：%r' % file_entries(t1b))
            check(ext_cat(MAIN) == seed_main(SEED[4:]) and drifted(m1, ext_cat(MAIN)) == ['T4'], 'TC-050·第二次腿 主文件不对')
            ev('TC-050·第二次腿 ✅ 再移入 T4 到已有主题「%s」：确认框「%s」→ toast「%s」（旗标已消费，无指路后缀）；主列表 5→4；'
               '主题文档 3→4 条（T4 接在末尾，原时间戳）、主文件只少 T4（其余逐字节不变）。'
               '移入方向的「失败可重试」在本机造不出（目标写失败＝FUSE 拒 chmod），由 JVM TopicMoveTransactionTest 覆盖'
               % (TOPIC_SRC, mc('dlgMoveConfirmBody', n=1, topic=TOPIC_SRC), t))
            L.passed('TC-050·首次腿与第二次腿')

        if L.need('TC-094·090·093·工作区'):
            # ---------------- 3. TC-094：工作区新增 ----------------
            to_workspace(TOPIC_SRC)
            ns = wait_ws(TOPIC_SRC, 4)
            check(ui_contents(ns) == ['T1', 'T2', 'T3', 'T4'], '工作区起点不对：%r' % ui_contents(ns))
            m0 = ext_cat(MAIN)
            k = mtime_key()
            t_before = topic_bytes(TOPIC_SRC)
            ns = tap('新增')
            guard_ui(ns, mc('DLG_INPUT_TITLE'))
            ns = type_into(ns, 'W1')
            hide_ime()
            ns = snap()
            check(field_text(ns) == 'W1', '输入框内容不对：%r' % field_text(ns))
            xy = center_of(ns, mc('BTN_SAVE'))   # 先取好坐标：tap() 会先取界面快照，动作会被推出连拍窗口
            gfx_reset()
            th, frames = burst('b2-094', 5.0)
            time.sleep(0.3)
            mark()
            tap_xy(xy)
            t = wait_toast('.*', timeout=8)
            try:
                first = ws_count(parse(dump()))   # 保存后第一眼（不等稳定）的标题行计数
            except Fail as ex:   # 对话框收尾的半帧里前台护栏可能拦一下——第一眼取不到不算失败，下面如实记
                first = '(第一眼取不到：%s)' % str(ex)[:40]
            ns = snap()
            th.join(timeout=20)
            br = burst_report(frames)
            check(br['covered'] is not False, 'TC-094 连拍没覆盖到过渡（首末帧内容区相同）——这份连拍不能当证据')
            check(t == mc('toastAppendedToTopic', name=TOPIC_SRC), 'TC-094 toast 不对：%r' % t)
            check(ws_count(ns) == 5 and ui_contents(ns)[0] == 'W1', 'TC-094 工作区不对：计数 %s、%r' % (ws_count(ns), ui_contents(ns)))
            t_after = topic_bytes(TOPIC_SRC)
            pe = file_entries(t_after)
            check(len(pe) == 5 and pe[4][1] == 'W1' and re.search(r'\.\d{3}$', pe[4][0]) is not None, 'TC-094 新条目不对：%r' % pe)
            check(t_after == appended(t_before, (pe[4][0], 'W1')) and drifted(t_before, t_after) == [], 'TC-094 主题文档其余条目变了：%r' % drifted(t_before, t_after))
            check(ext_cat(MAIN) == m0, 'TC-094 主文件被主题写入动了')
            check(mtime_key() == k, 'TC-094 主题写入触碰了主列表刷新键：%r → %r' % (k, mtime_key()))
            ev('TC-094 ✅ 工作区「＋」输入「W1」保存：toast「%s」（含主题名）；标题行 4→5（保存后第一眼＝%r）；新条目在顶部（%s，毫秒时间戳）；'
               '落主题文档（接在末尾，其余 4 条逐字节不变）；主文件与刷新键都不动（主题句柄不带通知）。连拍 %d 帧约 3 帧/秒：内容区变化序列 %s，回跳＝%s'
               '——这个帧率抓不到单帧闪动，「重载不闪 0」只有旁证（第一眼已是 5 条、无回跳），主证据在代码：titleCount 只在加载成功分支赋值'
               % (t, first, pe[4][0], br['n'], br['seq'], br['aba']))

            # ---------------- 4. TC-090：工作区编辑 ----------------
            ns = snap()
            ts_disp = entries_ui(ns)[0][0]
            w_ts = pe[4][0]
            ns = tap('W1')
            guard_ui(ns, mc('DLG_EDIT_TITLE'))
            check(field_text(ns) == 'W1', '编辑框初值不对：%r' % field_text(ns))
            tap(xy=center(field(ns)['box']), wait=0.9)
            key(MOVE_END, wait=0.3)
            type_text('_E')
            time.sleep(0.4)
            hide_ime()
            ns = snap()
            check(field_text(ns) == 'W1_E', '编辑框内容不对：%r' % field_text(ns))
            mark()
            ns = tap(mc('BTN_SAVE'))
            t = wait_toast('.*')
            ns = wait_ws(TOPIC_SRC, 5)
            check(t == mc('TOAST_SAVED'), 'TC-090 toast 不对：%r' % t)
            check(entries_ui(ns)[0] == (ts_disp, 'W1_E') and ui_contents(ns) == ['W1_E', 'T1', 'T2', 'T3', 'T4'],
                  'TC-090 工作区不对：%r' % entries_ui(ns))
            t_edit = topic_bytes(TOPIC_SRC)
            pe = file_entries(t_edit)
            check(pe[4] == (w_ts, 'W1_E') and drifted(t_after, t_edit) == ['W1'], 'TC-090 主题文档不对：%r、变化 %r' % (pe, drifted(t_after, t_edit)))
            check(not stray_lines(t_edit), 'TC-090 主题文档里多了行：%r' % stray_lines(t_edit)[:5])
            check(ext_cat(MAIN) == m0 and mtime_key() == k, 'TC-090 主文件或刷新键变了')
            ev('TC-090 ✅ 工作区点「W1」改成「W1_E」保存：toast「%s」；时间戳不变（显示 %s）；仍 5 条；落主题文档（只这一条变，其余 4 条逐字节不变）；'
               '主文件与刷新键不动（主题句柄不带通知）' % (t, ts_disp))

            # ---------------- 5. TC-093·工作区腿：工作区单条删除（非末条） ----------------
            ns = snap()
            x, y = card_center(ns, 'T3', 0)
            swipe_right_at(x, y)
            ns = snap()
            dialog_head(ns, mc('DLG_ENTRY_DELETE_TITLE'), mc('dlgEntryDeleteBody', duplicates=1))
            check(sorted(rows(ns)[2:]) == sorted([mc('BTN_CANCEL'), mc('BTN_DELETE')]), '删除确认框按钮不对：%r' % rows(ns))
            mark()
            ns = tap(mc('BTN_DELETE'))
            t = wait_toast('.*')
            ns = wait_ws(TOPIC_SRC, 4)
            check(t == mc('TOAST_ENTRY_DELETED'), 'TC-093·工作区腿 toast 不对：%r' % t)
            check(sorted(ui_contents(ns)) == sorted(['W1_E', 'T1', 'T2', 'T4']) and not has(ns, mc('DLG_ENTRY_DELETE_TITLE')),
                  'TC-093·工作区腿 工作区不对：%r' % ui_contents(ns))
            t_del = topic_bytes(TOPIC_SRC)
            check(file_entries(t_del) == [e for e in pe if e[1] != 'T3'], 'TC-093·工作区腿 主题文档条目不对：%r（期望 %r）' % (file_entries(t_del), [e for e in pe if e[1] != 'T3']))
            check(drifted(t_edit, t_del) == ['T3'] and not stray_lines(t_del), 'TC-093·工作区腿 主题文档别的条目变了：变化 %r、多行 %r' % (drifted(t_edit, t_del), stray_lines(t_del)[:5]))
            check(ext_cat(MAIN) == m0 and mtime_key() == k, 'TC-093·工作区腿 主文件或刷新键变了')
            ev('TC-093·工作区腿 ✅ 工作区右滑「T3」→ 确认框「%s」正文「%s」→ 删除：toast「%s」；标题行 5→4；主题文档只少 T3（其余逐字节不变）；'
               '主文件与刷新键不动' % (mc('DLG_ENTRY_DELETE_TITLE'), mc('dlgEntryDeleteBody', duplicates=1), t))
            L.passed('TC-094·090·093·工作区')

        if L.need('TC-044·045·093b'):
            # ---------------- 6. TC-044：移出 2 条 ----------------
            t_pre = topic_bytes(TOPIC_SRC)
            m_pre = ext_cat(MAIN)
            ns = multi_select(('W1_E', 'T4'))
            ns = tap(mc('BTN_MOVE_OUT'))
            dialog_head(ns, mc('BTN_MOVE_OUT'), mc('dlgMoveOutConfirmBody', n=2))
            check(sorted(rows(ns)[2:]) == sorted([mc('BTN_CANCEL'), mc('BTN_MOVE_OUT')]), '移出确认框按钮不对：%r' % rows(ns))
            kb = mtime_key()
            mark()
            tap_confirm(mc('BTN_MOVE_OUT'))
            t = wait_toast('.*', timeout=8)
            ka = mtime_key()
            ns = wait_ws(TOPIC_SRC, 2)
            check(t == mc('toastMovedOutCount', n=2), 'TC-044 toast 不对：%r' % t)
            check(ui_contents(ns) == ['T1', 'T2'], 'TC-044 工作区不对：%r' % ui_contents(ns))
            check(ka is not None and ka != kb, 'TC-044 刷新键没被触碰：%r → %r' % (kb, ka))
            m_post = ext_cat(MAIN)
            check(m_post == appended(m_pre, (TS['T4'], 'T4'), (w_ts, 'W1_E')), 'TC-044 主文件不是「原样在前＋两条按时间升序接在末尾」：%r' % file_entries(m_post))
            bt, bm = file_blocks(t_pre), file_blocks(m_post)
            check(bm[(TS['T4'], 'T4')] == bt[(TS['T4'], 'T4')] and bm[(w_ts, 'W1_E')] == bt[(w_ts, 'W1_E')],
                  'TC-044 移出的两条在主文件里与移出前的块不一致')
            t_post = topic_bytes(TOPIC_SRC)
            check(sorted(file_entries(t_post)) == sorted(SEED[:2]) and drifted(t_pre, t_post) == ['T4', 'W1_E'] and not stray_lines(t_post),
                  'TC-044 主题文档不对：%r、变化 %r' % (file_entries(t_post), drifted(t_pre, t_post)))
            ev('TC-044 ✅ 工作区勾「W1_E」「T4」→「%s」→ 确认框「%s」→ 确认：toast「%s」；工作区 4→2；主文件＝原样在前＋T4、W1_E 按时间升序接在末尾'
               '（两条的块与移出前逐字节相同、时间戳原样）；刷新键 %s → %s（移出目标＝主文件，由当前文档句柄 onWritten 触碰——旧的第 8 处手工调用已拆）'
               % (mc('BTN_MOVE_OUT'), mc('dlgMoveOutConfirmBody', n=2), t, kb, ka))
            ws_to_main()
            ns = wait_main(6)
            check(count_text(ns) == 6 and ui_contents(ns)[0] == 'W1_E' and ui_once(ns, 'T4'), 'TC-044 回到主列表不对：%r' % ui_contents(ns))
            ev('TC-044 ✅ 回主列表：「已收集 6 条」，自上而下 %s（T4、W1_E 时间戳原样）' % ui_contents(ns))
            shot('b2-044')

            # ---------------- 7. 建第二个主题 ----------------
            ns = tap('主题')
            ns = snap()
            ns = tap(mc('DLG_NEW_TOPIC_TITLE'))
            guard_ui(ns, mc('DLG_NEW_TOPIC_TITLE'), mc('BTN_CREATE_TOPIC'))
            ns = type_into(ns, TOPIC_DST)
            hide_ime()
            mark()
            ns = tap(mc('BTN_CREATE_TOPIC'))
            t = wait_toast('.*')
            ns = snap()
            check(t == mc('TOAST_TOPIC_CREATED') and has(ns, TOPIC_DST) and has(ns, mc('TOPIC_EMPTY_SUBTITLE')), '建主题「%s」不对：toast %r、%r' % (TOPIC_DST, t, texts(ns)))
            check(topic_bytes(TOPIC_DST) == HEADER.encode(), '新主题文档不是纯文件头：%r' % topic_bytes(TOPIC_DST)[:60])
            ev('T/W 前置：主题页新建「%s」：toast「%s」；卡片副文案「%s」；主题文档＝纯文件头' % (TOPIC_DST, t, mc('TOPIC_EMPTY_SUBTITLE')))

            # ---------------- 8. TC-045：转移 2 条 ----------------
            ns = tap(TOPIC_SRC)
            ns = wait_ws(TOPIC_SRC, 2)
            m_pre, k_pre = ext_cat(MAIN), mtime_key()
            ns = multi_select(('T1', 'T2'))
            ns = tap(mc('BTN_MOVE_TO_OTHER'))
            guard_ui(ns, mc('DLG_MOVE_TITLE'), TOPIC_DST, mc('ITEM_NEW_TOPIC'))
            check(not has(ns, TOPIC_SRC), '转移目标列表没有排除当前主题：%r' % texts(ns))
            ns = tap(TOPIC_DST)
            dialog_head(ns, mc('DLG_MOVE_TITLE'), mc('dlgTransferConfirmBody', n=2, target=TOPIC_DST, source=TOPIC_SRC))
            check(sorted(rows(ns)[2:]) == sorted([mc('BTN_CANCEL'), mc('BTN_MOVE_IN')]), '转移确认钮不对：%r' % rows(ns))
            mark()
            tap_confirm(mc('BTN_MOVE_IN'))
            t = wait_toast('.*', timeout=8)
            ns = wait_ws(TOPIC_SRC, 0)
            check(t == mc('toastMovedCount', n=2), 'TC-045 toast 不对：%r' % t)
            check(has(ns, mc('TOPIC_WORKSPACE_EMPTY_BODY')) and not has(ns, '退出多选'), 'TC-045 源工作区不对：%r' % texts(ns))
            check(topic_bytes(TOPIC_SRC) == HEADER.encode(), 'TC-045 源主题文档不是纯文件头：%r' % topic_bytes(TOPIC_SRC)[:60])
            dst = topic_bytes(TOPIC_DST)
            check(dst == seed_main(asc(SEED[:2])), 'TC-045 目标主题文档不对：%r' % file_entries(dst))
            check(ext_cat(MAIN) == m_pre and mtime_key() == k_pre, 'TC-045 转移动了主文件或刷新键')
            ev('TC-045 ✅ 「%s」勾 T1、T2 →「%s」→ 目标框里有「%s」、没有「%s」（排除当前主题）→ 确认框「%s」→ 移入：toast「%s」（复用移入词族）；'
               '源 2→0（空态引导句、主题文档＝纯文件头）；目标 0→2（T1、T2 原时间戳）；主文件与刷新键不动（转移不碰主文件）'
               % (TOPIC_SRC, mc('BTN_MOVE_TO_OTHER'), TOPIC_DST, TOPIC_SRC,
                  mc('dlgTransferConfirmBody', n=2, target=TOPIC_DST, source=TOPIC_SRC), t))
            ws_to_main()
            to_workspace(TOPIC_DST)
            ns = wait_ws(TOPIC_DST, 2)
            check(ui_contents(ns) == ['T1', 'T2'], 'TC-045 目标工作区不对：%r' % ui_contents(ns))
            ev('TC-045 ✅ 目标工作区「%s」：标题行 2 条，自上而下 %s' % (TOPIC_DST, ui_contents(ns)))

            # ---------------- 9. TC-093b：删到只剩纯文件头 ----------------
            for c, n_after in (('T2', 1), ('T1', 0)):
                ns = snap()
                x, y = card_center(ns, c, 0)
                swipe_right_at(x, y)
                ns = snap()
                dialog_head(ns, mc('DLG_ENTRY_DELETE_TITLE'), mc('dlgEntryDeleteBody', duplicates=1))
                mark()
                tap(mc('BTN_DELETE'), settle_after=False)
                t = wait_toast('.*')
                ns = wait_ws(TOPIC_DST, n_after)
                check(t == mc('TOAST_ENTRY_DELETED'), 'TC-093b toast 不对：%r' % t)
                if n_after == 0:
                    check(has(ns, mc('TOPIC_WORKSPACE_EMPTY_BODY')) and topic_bytes(TOPIC_DST) == HEADER.encode(),
                          'TC-093b 删空后不对：%r、%r' % (texts(ns), topic_bytes(TOPIC_DST)[:60]))
            check(ext_cat(MAIN) == m_pre and mtime_key() == k_pre, 'TC-093b 主文件或刷新键变了')
            ev('TC-093b ✅ 「%s」右滑删 T2、再删 T1（确认框正文「%s」）：toast「%s」×2；标题行 2→1→0；删空后空态引导句，'
               '主题文档＝纯文件头（文件级）；主文件与刷新键不动' % (TOPIC_DST, mc('dlgEntryDeleteBody', duplicates=1), mc('TOAST_ENTRY_DELETED')))
            L.passed('TC-044·045·093b')

        if L.need('TC-048·移出 N=0'):
            # ---------------- 10. TC-048：移出 N=0（Δ1） ----------------
            ws_to_main()
            ns = wait_main(6)
            m_pre, k_pre = ext_cat(MAIN), mtime_key()
            ev('TC-048 前置：主列表「已收集 6 条」=%s；内部主题「%s」里是主列表已有的 T7、T8（同时间戳同内容）' % (ui_contents(ns), T_DUP))
            to_workspace(T_DUP)
            ns = wait_ws(T_DUP, 2)
            ns, t = move_out_ok(('T7', 'T8'), mc('toastMovedOutAllExisting', m=2))
            ns = wait_ws(T_DUP, 0)
            check(has(ns, mc('TOPIC_WORKSPACE_EMPTY_BODY')) and int_cat(tfile(T_DUP)) == HEADER.encode(), 'TC-048 源主题没清空：%r' % int_cat(tfile(T_DUP))[:60])
            check(ext_cat(MAIN) == m_pre, 'TC-048 主文件被动了（不该写、不该重复）：%r' % file_entries(ext_cat(MAIN)))
            check(mtime_key() == k_pre, 'TC-048 免写却触碰了刷新键（Δ1）：%r → %r' % (k_pre, mtime_key()))
            ev('TC-048 ✅ 「%s」勾 T7、T8 →「%s」→ 确认框「%s」→ 确认：toast「%s」（无歧义）；源 2→0（主题文档＝纯文件头）；'
               '主文件字节不变（不写、不重复）；刷新键不变 %s（Δ1：目标免写不触碰刷新键——旧实现成功即手工触碰）'
               % (T_DUP, mc('BTN_MOVE_OUT'), mc('dlgMoveOutConfirmBody', n=2), t, k_pre))
            ws_to_main()
            ns = wait_main(6)
            check(ui_once(ns, 'T7') and ui_once(ns, 'T8') and ui_contents(ns)[0] == 'W1_E', 'TC-048 回主列表不对：%r' % ui_contents(ns))
            time.sleep(1.5)
            gfx_reset()
            time.sleep(4.5)   # 跨两个轮询周期
            nf = gfx_frames()
            ev('TC-048 观察：回主列表「已收集 6 条」，T7、T8 各 1 条；列表落定后 4.5 秒（跨 2 个轮询周期）应用渲染 %s 帧'
               '（刷新键未变，轮询不该重读）。「滚动位置不变」在这一步观察不到：工作区在前台时主界面不在组合树里，回栈时重新组合并重读文件——如实记' % nf)
            shot('b2-048')
            L.passed('TC-048·移出 N=0')

        if L.need('TC-047A·失败后重试收敛'):
            # ---------------- 11. TC-047 Phase A：失败 →「重试」钮收敛 ----------------
            chmod_topics('500')
            m_pre, kb = ext_cat(MAIN), mtime_key()
            to_workspace(T_FAIL)
            wait_ws(T_FAIL, 2)
            ns, t = fail_move_out(('F1', 'F2'))
            check(t == mc('TOAST_MOVE_OUT_FAILED'), 'TC-047A toast 不对：%r' % t)
            judge_failed_dialog(ns, 2)
            kf = mtime_key()
            check(kf is not None and kf != kb, 'TC-047A 失败态下刷新键没被触碰（Δ2）：%r → %r' % (kb, kf))
            m_fail = ext_cat(MAIN)
            check(m_fail == appended(m_pre, *FAIL), 'TC-047A 「目标已写全」不成立：%r' % file_entries(m_fail)[-3:])
            check(int_cat(tfile(T_FAIL)) == seed_main(FAIL), 'TC-047A 源主题文档被动了')
            shot('b2-047a-failed')
            chmod_topics('700')
            mark()
            ns = tap(mc('BTN_RETRY'))
            t_retry = wait_toast('.*', timeout=8)
            ns = wait_ws(T_FAIL, 0)
            check(t_retry == mc('toastMovedOutAllExisting', m=2), 'TC-047A 重试 toast 不对：%r' % t_retry)
            check(not has(ns, mc('BTN_RETRY')) and not has(ns, '退出多选') and has(ns, mc('TOPIC_WORKSPACE_EMPTY_BODY')),
                  'TC-047A 重试后流程没收敛：%r' % texts(ns))
            check(int_cat(tfile(T_FAIL)) == HEADER.encode(), 'TC-047A 重试后源主题不是纯文件头：%r' % int_cat(tfile(T_FAIL))[:60])
            check(ext_cat(MAIN) == m_fail, 'TC-047A 重试让主文件多出重复条目：%r' % file_entries(ext_cat(MAIN))[-3:])
            check(mtime_key() == kf, 'TC-047A 重试（目标免写）却动了刷新键：%r → %r' % (kf, mtime_key()))
            ev('TC-047A ✅ run-as chmod 500 files/topics → 「%s」勾 F1、F2 →「%s」→ 确认：toast「%s」；对话框保持、确认钮变「%s」；'
               '此刻主文件已含 F1、F2（各 1 条，「目标已写全」）、源主题未动、刷新键 %s → %s'
               '（Δ2：目标写成功即由句柄触碰——重构前这一支没有任何刷新信号）→ chmod 700 → 点「重试」：toast「%s」；'
               '对话框关、退多选、源 2→0（纯文件头）；主文件字节不变（幂等收敛无重复）、刷新键不变（目标免写）'
               % (T_FAIL, mc('BTN_MOVE_OUT'), t, mc('BTN_RETRY'), kb, kf, t_retry))
            shot('b2-047a')
            L.passed('TC-047A·失败后重试收敛')

        if L.need('TC-047B·失败态回主列表'):
            # ---------------- 12. TC-047 Phase B：失败态回主列表（Δ2 补步）→ 再进工作区 → 重试 ----------------
            chmod_topics('500')
            m_pre, kb = ext_cat(MAIN), mtime_key()
            n_expect = len(file_entries(m_pre)) + 2
            ws_to_main()
            ns = wait_main(len(file_entries(m_pre)))
            to_workspace(T_FAIL2)
            wait_ws(T_FAIL2, 2)
            ns, t = fail_move_out(('F3', 'F4'))
            check(t == mc('TOAST_MOVE_OUT_FAILED'), 'TC-047B toast 不对：%r' % t)
            judge_failed_dialog(ns, 2)
            kf = mtime_key()
            check(kf is not None and kf != kb, 'TC-047B 失败态下刷新键没被触碰（Δ2）：%r → %r' % (kb, kf))
            m_fail = ext_cat(MAIN)
            check(m_fail == appended(m_pre, *FAIL2), 'TC-047B 「目标已写全」不成立：%r' % file_entries(m_fail)[-3:])
            key(4)   # 失败态下按返回：关对话框（流程关、多选态与选中集保持）
            ns = snap()
            check(has(ns, '退出多选') and has(ns, mc('topBarSelectedCount', count=2)) and not has(ns, mc('BTN_RETRY')),
                  'TC-047B 按返回后的状态不对：%r' % texts(ns))
            key(4)   # 再按返回：退多选（浏览态顶栏没有「移出到主列表」钮，多选 contextual bar 才有）
            ns = snap()
            check(not has(ns, mc('BTN_MOVE_OUT')) and not has(ns, '退出多选') and ws_count(ns) == 2 and not has(ns, mc('BTN_RETRY')),
                  'TC-047B 退多选后不对：%r' % texts(ns))
            t_back = time.time()
            tap('返回', settle_after=False)   # 工作区 → 主题页
            time.sleep(0.8)
            ns = snap()
            guard_ui(ns, '主题', '返回')
            tap('返回', settle_after=False)   # 主题页 → 主列表
            time.sleep(0.6)
            first = parse(dump())
            t_seen = time.time()
            ns = snap()
            check(count_text(first) == n_expect and ui_once(first, 'F3') and ui_once(first, 'F4'), 'TC-047B 回到主列表的第一眼不对：计数 %r、%r' % (count_text(first), texts(first)[:8]))
            guard_ui(ns, '已收集 %d 条' % n_expect)
            check(ui_once(ns, 'F3') and ui_once(ns, 'F4') and ext_cat(MAIN) == m_fail, 'TC-047B 主列表不对：%r' % ui_contents(ns)[:6])
            ev('TC-047B ✅（Δ2 补步）chmod 500 → 「%s」勾 F3、F4 → 移出失败（toast「%s」、对话框变「%s」、刷新键 %s → %s）→ 失败态下按返回回主列表：'
               '从离开工作区到读到主列表 %.2f 秒，第一眼已是「已收集 %d 条」且 F3、F4 各 1 条——主列表随即出现这些条目'
               % (T_FAIL2, t, mc('BTN_RETRY'), kb, kf, t_seen - t_back, n_expect))
            shot('b2-047b-main')
            to_workspace(T_FAIL2)
            ns = wait_ws(T_FAIL2, 2)
            check(not has(ns, mc('BTN_RETRY')) and not has(ns, '退出多选') and sorted(ui_contents(ns)) == ['F3', 'F4'],
                  'TC-047B 再进工作区的状态不对（应为全新状态：无对话框、非多选）：%r' % texts(ns))
            ev('TC-047B 观察：再进工作区「%s」是全新状态——失败对话框与多选态不随回栈保留（主题页回栈即销毁该条目的已存状态），'
               '所以这里的「重试」＝重新勾选 F3、F4 再移出一次；「重试」钮本身的收敛已在 Phase A 验过' % T_FAIL2)
            chmod_topics('700')
            ns, t = move_out_ok(('F3', 'F4'), mc('toastMovedOutAllExisting', m=2))
            ns = wait_ws(T_FAIL2, 0)
            check(has(ns, mc('TOPIC_WORKSPACE_EMPTY_BODY')) and int_cat(tfile(T_FAIL2)) == HEADER.encode(), 'TC-047B 重试后源主题不对：%r' % int_cat(tfile(T_FAIL2))[:60])
            check(ext_cat(MAIN) == m_fail and mtime_key() == kf, 'TC-047B 重试让主文件或刷新键变了')
            ws_to_main()
            ns = wait_main(n_expect)
            check(ui_once(ns, 'F3') and ui_once(ns, 'F4') and ext_cat(MAIN) == m_fail, 'TC-047B 重试后主列表不对：%r' % ui_contents(ns)[:8])
            ev('TC-047B ✅ chmod 700 → 重新勾 F3、F4 → 移出：toast「%s」；源 2→0（纯文件头）；主文件字节与刷新键都不变——重试幂等收敛无重复'
               % t)
            shot('b2-047b')

    # （原在 finally 之后）收尾
            left = dict((n, len(ents(ext_cat(tfile(n))))) for n in (TOPIC_SRC, TOPIC_DST))
            left.update(dict((n, len(ents(int_cat(tfile(n))))) for n in (T_DUP, T_FAIL, T_FAIL2)))
            check(all(v == 0 for v in left.values()), '收尾时主题不为空：%r' % left)
            shot('b2-tw-end')
            ev('T/W 组结束：主列表「已收集 %d 条」%s；主题 B2Src／B2Dst／B2Dup／B2Fail／B2Fail2 文件级均 0 条'
               % (count_text(ns), ui_contents(ns)[:4]))
            L.passed('TC-047B·失败态回主列表')

    finally:
        runas('chmod 700 files/topics')   # 无论成败都把内部主题目录放回可写

    L.finish()

if __name__ == '__main__':
    run_b2(main)
