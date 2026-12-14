# -*- coding: utf-8 -*-
"""批次二 S10·Cfg 组：配置变更（uiMode 切深浅＝Activity 重建）与进程死亡下的流程保全、陈旧目标校验（默认模式）——TC-105 三腿＋TC-102 六腿。

用法：python -u -I qa/suites/batch2-refactor/cfg_recreate.py [--fresh | --from <腿名> | --restore-only]
断点续跑（约 20 分钟，拆成 10 腿）：每过一腿，进度立刻落盘（qa/out/b2-progress.json）；手机中途被拿走、拔线、进程被杀，
下次再跑从第一腿没过的接着跑——续跑的那一腿先经恢复函数回到它的起点（at_main_empty_topics／at_ws_k1，自己核对起点，
不对就停）。已过的腿不重跑，证据行留在证据日志里。改了某一腿的代码，那一腿自动重跑；腿以外的小件改过了要人判断：
--from <腿名>＝从这一腿起重来，--fresh＝整份重来。--restore-only 只演练各腿的恢复函数（不记进度）。
全部腿都过了之后再跑：不碰手机，打印一行就退出。
起点：任意——开头 wait_idle＋reset_default 复位到默认模式「已收集 6 条」（C1~C6，C6 最新在顶），全程可重跑；
结束停在主界面「已收集 6 条」（不发 HOME，下一组接着跑）。系统深浅只在 TC-105 变体 B 与 TC-102 各腿里切，结束还原成 custom_schedule。
主题：B2Cfg2（各腿的主角）；B2CfgA 只是陪跑——工作区「移入其他主题」的目标列表要排除当前主题，只有一个主题时那条腿分不清
「列表补上了」与「列表回来是空的」（TD-094 的缺陷面貌），多一个主题才有可补的内容。
本机观察不到的（如实记）：
- 确认框开着时界面树只有对话框窗口：「计数仍是 6／1 条」要等取消关框后才看得到，框开着时的「未执行」以文件级字节不变为证；
- Activity 确实重建了没有直接信号——以系统深浅位真的翻转（dumpsys uimode）为旁证，重建本身沿用同组脚本的 uiMode 配置变更口径；
- 在途窗口（事务执行中被重建）真机命中不可靠——按用例口径由 JVM（MoveExecutionTest）替代，这里只测非在途。"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：common
from common import *  # noqa

TOPIC, TOPIC_B = 'B2Cfg2', 'B2CfgA'
DRAFT_NAME = 'b2cfg2'   # 与 TOPIC 只差大小写：同名检测不分大小写，应判为同名并指路
SEED = [('2026-05-01 08:00:%02d.000' % i, 'C%d' % i) for i in range(1, 7)]   # C1 最旧 → C6 最新（列表最新在顶）
S_FULL = seed_main(SEED)
S_NO1_ROWS, S_NO3_ROWS = SEED[1:], [r for r in SEED if r[1] != 'C3']         # 外部删掉 C1／C3
S_NO1, S_NO3 = seed_main(S_NO1_ROWS), seed_main(S_NO3_ROWS)
COUNT6 = '已收集 6 条'
MOVE_END = 123
HOW = '切深色 → 切浅色（uiMode 配置变更＝Activity 重建，两次）'
CTX = {}   # 跨小函数带文件快照（移出确认腿的「未执行」比对用）


# ---------------- 小件 ----------------

def tfile(name):
    return 'topics/%s.md' % name


def ui_contents(ns):
    """列表里自上而下的内容。"""
    return [c for _, c in entries_ui(ns)]


def pin_all():
    """钉住散落在界面源码里的字面（红线 6：比对字面从源码取；Microcopy 的经 mc() 取）。"""
    src_pin(
        ('ui/MainScreen.kt', '"已收集 $entryCount 条"'),
        ('ui/MainScreen.kt', 'contentDescription = "主题"'), ('ui/MainScreen.kt', 'contentDescription = "多选"'),
        ('ui/MultiSelect.kt', 'contentDescription = "退出多选"'),
        ('ui/TopicListScreen.kt', 'contentDescription = "新建主题"'), ('ui/TopicListScreen.kt', 'contentDescription = "返回"'),
        ('ui/TopicWorkspaceScreen.kt', 'contentDescription = "返回"'), ('ui/TopicWorkspaceScreen.kt', 'contentDescription = "新增"'),
        ('ui/TopicWorkspaceScreen.kt', 'contentDescription = "多选"'),
    )


def report(tc, name, ok, text):
    """一条证据＝一个判据：先落一行（✅／❌ 带观察值），再由 check 兜底——不通过就抛 Fail 中止。"""
    ev('%s %s %s：%s' % (tc, '✅' if ok else '❌', name, text))
    check(ok, '%s %s 不通过' % (tc, name))


def settle(ns, pred, tries=6):
    """等界面满足 pred（不满足就每 0.7 秒重取一次快照，最多 tries 次）；返回最后的快照，对错由调用方判。"""
    for _ in range(tries):
        if pred(ns):
            break
        time.sleep(0.7)
        ns = snap()
    return ns


def wait_main(n, tries=14):
    """等主界面加载完到 n 条：浏览态看「已收集 N 条」，多选态（顶栏被 contextual bar 顶掉）看列表条数与「退出多选」。"""
    last = []
    for _ in range(tries):
        in_app()
        last = snap()
        if has(last, '退出多选'):
            if len(entries_ui(last)) == n:
                return last
        elif count_text(last) == n:
            return last
        time.sleep(0.5)
    raise Fail('主界面没到 %d 条：计数=%r 文本=%r' % (n, count_text(last), rows(last)[:10]))


def wait_ws(n, tries=10):
    """等工作区「TOPIC」加载完：标题行计数到 n。"""
    last = []
    for _ in range(tries):
        in_app()
        last = snap()
        if has(last, TOPIC) and ws_count(last) == n:
            return last
        time.sleep(0.5)
    raise Fail('工作区「%s」没到 %d 条：计数=%r 文本=%r' % (TOPIC, n, ws_count(last), rows(last)[:10]))


def launch_state(o):
    m = re.search(r'LaunchState: (\w+)', o)
    return m.group(1) if m else '?'


def is_dark():
    """系统此刻是否深色（dumpsys uimode 的 mCurUiMode 夜间位）——切深浅真的生效了的旁证。"""
    return night_state()[1]


def fit(ok, ref, obs):
    """稳定后的界面与恢复前比：相符／不符（不符时带上实际文字）。"""
    return '相符' if ok and obs == ref else '不符：%s' % (obs,)


def multi_select(contents):
    """进多选态并逐条勾选（调用方保证宿主列表在浏览态）；逐步核对「已选 N 条」。"""
    ns = tap('多选')
    guard_ui(ns, mc('topBarSelectedCount', count=0), '退出多选')
    for i, c in enumerate(contents, 1):
        ns = select(ns, c)
        guard_ui(ns, mc('topBarSelectedCount', count=i))
    return ns


def at_step(ns, *labels):
    """流程对话框到了这一步（标题、末项／钮等都在）。"""
    return all(has(ns, x) for x in labels)


# ---------------- 起点 ----------------

def create_topic_here(name):
    """在主题页新建一个空主题：「新建主题」→ 命名框打字 →「创建」→ toast「已创建」；回主题页看到卡片（副文案「空」），文档＝纯文件头。"""
    ns = snap()
    guard_ui(ns, '返回', mc('DLG_NEW_TOPIC_TITLE'))   # 页顶栏按钮与命名框标题同字「新建主题」
    ns = tap(mc('DLG_NEW_TOPIC_TITLE'))
    guard_ui(ns, mc('DLG_NEW_TOPIC_TITLE'), mc('BTN_CREATE_TOPIC'))
    if field_text(ns) != '':                          # 命名草稿关窗不丢——上一轮留下的先清掉
        ns = clear_field(ns)
    ns = type_into(ns, name)
    hide_ime()
    ns = snap()
    check(field_text(ns) == name, '命名框内容不对：%r' % field_text(ns))
    mark()
    ns = tap(mc('BTN_CREATE_TOPIC'))
    t = wait_toast(re.escape(mc('TOAST_TOPIC_CREATED')), timeout=6)
    ns = settle(ns, lambda x: has(x, name) and not has(x, mc('BTN_CREATE_TOPIC')))
    check(has(ns, name) and has(ns, mc('TOPIC_EMPTY_SUBTITLE')) and not has(ns, mc('BTN_CREATE_TOPIC')),
          '建主题「%s」后主题页不对：toast %r、%r' % (name, t, rows(ns)))
    check(ext_cat(tfile(name)) == HEADER.encode('utf-8'), '新主题「%s」文档不是纯文件头：%r' % (name, ext_cat(tfile(name))[:60]))
    return ns


def prepare():
    """复位到「已收集 6 条」，主题页新建 B2Cfg2、B2CfgA，回主界面。"""
    reset_default(SEED)
    ns = wait_main(6)
    guard_ui(ns, COUNT6, '多选')
    check(ents(ext_cat(MAIN)) == SEED, '复位后主文件不是种子 6 条：%r' % ents(ext_cat(MAIN))[:2])
    tap('主题')
    for name in (TOPIC, TOPIC_B):
        ns = create_topic_here(name)
    check(has(ns, TOPIC) and has(ns, TOPIC_B), '主题页没看到两个主题：%r' % rows(ns))
    ev('Cfg 起点：复位后主列表「已收集 6 条」（C1~C6，文件级＝种子）；主题页新建「%s」「%s」各 toast「%s」、卡片副文案「%s」、文档＝纯文件头'
       % (TOPIC, TOPIC_B, mc('TOAST_TOPIC_CREATED'), mc('TOPIC_EMPTY_SUBTITLE')))
    tap('返回')
    ns = wait_main(6)
    guard_ui(ns, COUNT6, '多选')
    return ns


# ---------------- TC-105：陈旧目标校验 ----------------

def open_edit_draft():
    """主列表点「C1」→ 编辑框（初值＝原文）→ 光标移到末尾打 EDITED → 核对「C1EDITED」→ 收键盘。调用方保证主列表在浏览态。"""
    ns = snap()
    guard_ui(ns, '多选')                     # 浏览态才有「多选」入口（多选态下点卡片是勾选）
    ns = tap('C1')
    ns = snap()
    guard_ui(ns, mc('DLG_EDIT_TITLE'))
    check(field_text(ns) == 'C1', '编辑框初值不是原文：%r' % field_text(ns))
    tap(xy=center(field(ns)['box']), wait=0.9)
    key(MOVE_END, wait=0.3)
    type_text('EDITED')
    time.sleep(0.4)
    hide_ime()
    ns = snap()
    check(field_text(ns) == 'C1EDITED', '编辑框内容不对：%r' % field_text(ns))
    return ns


def clean_draft():
    """把「C1」的编辑草稿改回原文后取消（草稿只剩原文）。调用方保证主列表在浏览态。"""
    ns = tap('C1')
    ns = snap()
    guard_ui(ns, mc('DLG_EDIT_TITLE'))
    ns = clear_field(ns)                                 # 全选＋删除（退路逐个退格），核对为空
    type_text('C1')
    time.sleep(0.4)
    hide_ime()
    ns = snap()
    check(field_text(ns) == 'C1', '草稿没收干净：%r' % field_text(ns))
    ns = tap(mc('BTN_CANCEL'))
    check(not has(ns, mc('DLG_EDIT_TITLE')), '取消没关掉编辑框')
    return ns


def judge_stale(ns, data):
    """外部删掉 C1 之后的重拉／重建：(是否全对, 观察文本)。全对＝编辑框已关、计数与列表如实等于外部写入的那份、
    C1 与草稿 C1EDITED 都不在屏上（草稿没落到别的条目上）、主文件仍是外部写入的那份。"""
    r, ui, n = rows(ns), ui_contents(ns), count_text(ns)
    want = [c for _, c in ents(data)]
    closed = not has(ns, mc('DLG_EDIT_TITLE'))
    f = ext_cat(MAIN)
    ok = (closed and n == len(want) and sorted(ui) == sorted(want)
          and not any(x in ('C1', 'C1EDITED') for x in r) and f == data)
    return ok, '编辑框%s、「已收集 %s 条」、列表 %s、屏上文字里 C1／C1EDITED 出现 %d／%d 次、主文件%s' % (
        '已关' if closed else '还开着', n, ui, r.count('C1'), r.count('C1EDITED'),
        '仍是外部写入的那份' if f == data else '变了：%r' % [c for _, c in ents(f)])


# TC-105（原 tc105() 的说明）：TC-105：编辑框开 → 死亡窗口外部删该条目 → 恢复 → 框关＋草稿保留（进程死亡／Activity 重建两种恢复）；选中集经 retainedSelection 过滤。
# 应用只认自己的逻辑刷新键、不认文件真实 mtime——外部改写后它不会自己发现，要等下一次重载（重拉／重建）。
#
# 拆成三腿（断点续跑）：连着跑与拆腿前逐步相同；续跑时各腿先经恢复函数回到「主界面浏览态、已收集 6 条、浅色、无草稿」。


def tc105_a():
    """TC-105 变体 A（进程死亡）：A·框关 → A·草稿保留。每次杀之前都先 HOME——系统只在 Activity 停下时存状态。"""
    open_edit_draft()
    home()
    time.sleep(1.5)
    kill_app()
    ext_put(MAIN, S_NO1)
    ns, o = cold_start()
    ns = dismiss_guide(ns)
    ns = settle(ns, lambda x: judge_stale(x, S_NO1)[0])   # 初次重载完成后对账才关框：留几秒；一直开着就是 ❌
    ok, obs = judge_stale(ns, S_NO1)
    report('TC-105', 'A·框关', ok, '编辑框开着（C1EDITED）→ HOME → kill -9 → 外部删掉 C1 → 冷启（LaunchState=%s）：%s'
           % (launch_state(o), obs))
    home()
    time.sleep(1.5)
    kill_app()
    ext_put(MAIN, S_FULL)
    ns, o = cold_start()
    ns = dismiss_guide(ns)
    wait_main(6)
    ns = tap('C1')
    ns = snap()
    guard_ui(ns, mc('DLG_EDIT_TITLE'))
    got = field_text(ns)
    report('TC-105', 'A·草稿保留', got == 'C1EDITED',
           '框关之后不碰别的条目：再 HOME → kill -9 → 外部把 C1 原样放回 → 冷启（LaunchState=%s）「已收集 6 条」→ 点 C1：编辑框＝%r'
           % (launch_state(o), got))
    tap(mc('BTN_CANCEL'))
    clean_draft()


def tc105_b():
    """TC-105 变体 B：Activity 重建（切系统深浅）代替进程死亡——B·框关 → B·草稿保留。"""
    open_edit_draft()
    ext_put(MAIN, S_NO1)                    # 外部删掉正在编辑的那条
    night('yes', 3.0)
    ns = snap()
    in_app()
    dark = is_dark()
    ns = settle(ns, lambda x: judge_stale(x, S_NO1)[0])
    ok, obs = judge_stale(ns, S_NO1)
    report('TC-105', 'B·框关', ok and dark, '编辑框开着（C1EDITED）→ 外部删掉 C1 → 切深色（Activity 重建，系统深浅＝%s）：%s'
           % ('深色' if dark else '没切到深色', obs))
    ext_put(MAIN, S_FULL)                   # 应用不认真实 mtime，不会自己发现
    night('no', 3.0)
    ns = snap()
    in_app()
    light = not is_dark()
    wait_main(6)
    ns = tap('C1')
    ns = snap()
    guard_ui(ns, mc('DLG_EDIT_TITLE'))
    got = field_text(ns)
    report('TC-105', 'B·草稿保留', got == 'C1EDITED' and light,
           '外部把 C1 放回 → 切浅色（再重建，系统深浅＝%s）「已收集 6 条」→ 点 C1：编辑框＝%r'
           % ('浅色' if light else '没切回浅色', got))
    tap(mc('BTN_CANCEL'))
    clean_draft()


def tc105_sel():
    """TC-105 选中集过滤：多选勾 C2、C3 → 进程死亡 → 外部删掉 C3 → 重拉；之后还原成种子 6 条（TC-102 各腿的起点）。"""
    ns = snap()
    guard_ui(ns, '多选')
    multi_select(('C2', 'C3'))
    home()
    time.sleep(1.5)
    kill_app()
    ext_put(MAIN, S_NO3)
    ns, o = cold_start()
    ns = dismiss_guide(ns)
    ns = settle(ns, lambda x: has(x, '退出多选') and len(entries_ui(x)) == len(S_NO3_ROWS))   # 删的只有 C3：列表还有 5 条
    ui, f = ui_contents(ns), ents(ext_cat(MAIN))
    multi = has(ns, '退出多选')
    ok = (multi and has(ns, mc('topBarSelectedCount', count=1)) and ui.count('C2') == 1 and 'C3' not in ui
          and sorted(ui) == sorted(c for _, c in S_NO3_ROWS) and f == S_NO3_ROWS)
    report('TC-105', '选中集过滤', ok, '多选勾 C2、C3（「%s」）→ HOME → kill -9 → 外部删掉 C3 → 冷启（LaunchState=%s）：%s、%s、列表 %s、主文件 %d 条'
           % (mc('topBarSelectedCount', count=2), launch_state(o), '仍多选态（「退出多选」在）' if multi else '不在多选态',
              [x['text'] for x in ns if x['text'].startswith('已选')] or '没有「已选 N 条」', ui, len(f)))
    tap('退出多选')
    wait_main(len(S_NO3_ROWS))
    home()
    time.sleep(1.5)
    kill_app()
    ext_put(MAIN, S_FULL)
    ns, o = cold_start()
    ns = dismiss_guide(ns)
    ns = wait_main(6)
    guard_ui(ns, COUNT6, '多选')
    check(ext_cat(MAIN) == S_FULL, '还原后主文件不是种子 6 条')



# ---------------- TC-102：移入／移出／转移流程过重建保全（非在途） ----------------

def open_main_select():
    """主界面浏览态 → 多选勾 C6 →「移入」→ 目标选择框（两个主题此刻都是 0 条）。"""
    ns = snap()
    guard_ui(ns, '多选')
    multi_select(('C6',))
    ns = tap(mc('BTN_MOVE_IN'))
    ns = settle(ns, lambda x: at_step(x, mc('DLG_MOVE_TITLE'), mc('ITEM_NEW_TOPIC')))
    guard_ui(ns, mc('DLG_MOVE_TITLE'), mc('ITEM_NEW_TOPIC'), TOPIC, TOPIC_B)
    r = rows(ns)
    sub_re = re.escape(mc('topicCardSubtitle', count=0, timeLabel='')) + r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}'   # 卡片＝名称＋「N 条 · yyyy-MM-dd HH:mm」
    for x in (TOPIC, TOPIC_B):
        check(x in r and r.index(x) + 1 < len(r) and re.match(sub_re, r[r.index(x) + 1]) is not None,
              '目标框里「%s」的副文案不对：%r' % (x, r))
    return ns


def open_main_confirm():
    ns = open_main_select()
    ns = tap(TOPIC)
    return settle(ns, lambda x: has(x, mc('dlgMoveConfirmBody', n=1, topic=TOPIC)))


def open_main_same():
    """目标选择框 →「新建主题…」→ 命名框输入 b2cfg2（与 B2Cfg2 只差大小写）→「创建」→ 同名指路框。"""
    ns = open_main_select()
    ns = tap(mc('ITEM_NEW_TOPIC'))
    guard_ui(ns, mc('DLG_NEW_TOPIC_TITLE'), mc('BTN_CREATE_TOPIC'))
    if field_text(ns) != '':
        ns = clear_field(ns)
    ns = type_into(ns, DRAFT_NAME)
    hide_ime()
    ns = snap()
    check(field_text(ns) == DRAFT_NAME, '命名框内容不对：%r' % field_text(ns))
    mark()
    ns = tap(mc('BTN_CREATE_TOPIC'))
    stray = toasts(reset=False)
    check(not stray, '「创建」时出了 toast（应是同名指路，不是校验失败）：%r' % stray)
    return settle(ns, lambda x: has(x, mc('DLG_SAME_NAME_TITLE')))


def add_k1():
    """主界面 → 工作区「B2Cfg2」→「新增」K1：K1 由应用自己写进主题文档（ws-select-ui 腿的开头；续跑时由 at_ws_k1 调用补上）。"""
    to_workspace(TOPIC)
    wait_ws(0)
    ns = tap('新增')
    guard_ui(ns, mc('DLG_INPUT_TITLE'))
    ns = type_into(ns, 'K1')
    hide_ime()
    ns = snap()
    check(field_text(ns) == 'K1', '输入框内容不对：%r' % field_text(ns))
    mark()
    tap(mc('BTN_SAVE'))
    t = wait_toast('.*')
    ns = wait_ws(1)
    check(t == mc('toastAppendedToTopic', name=TOPIC), '新增 K1 的 toast 不对：%r' % t)
    check(not has(ns, mc('DLG_INPUT_TITLE')) and ui_contents(ns) == ['K1'], '新增 K1 后工作区不对：%r' % rows(ns))
    check(ext_cat(MAIN) == S_FULL, '新增到主题却动了主文件')
    ev('TC-102 前置：工作区「%s」点「新增」输入 K1 保存：toast「%s」；标题行 0→1 条' % (TOPIC, t))


def open_ws_select():
    """主界面 → 工作区「B2Cfg2」→ 新增 K1 → 多选勾 K1 →「移入其他主题」→ 目标选择框（排除当前主题）。"""
    add_k1()
    multi_select(('K1',))
    ns = tap(mc('BTN_MOVE_TO_OTHER'))
    return settle(ns, lambda x: at_step(x, mc('DLG_MOVE_TITLE'), mc('ITEM_NEW_TOPIC')))


def open_ws_out():
    """工作区浏览态 → 多选勾 K1 →「移出到主列表」→ 确认框。"""
    ns = snap()
    guard_ui(ns, '多选', TOPIC)
    multi_select(('K1',))
    ns = tap(mc('BTN_MOVE_OUT'))
    return settle(ns, lambda x: has(x, mc('dlgMoveOutConfirmBody', n=1)))


def j_select_main(ns):
    """主界面目标选择步：标题在首行、「新建主题…」在、两个主题都在列。"""
    r = rows(ns)
    return (r[:1] == [mc('DLG_MOVE_TITLE')] and mc('ITEM_NEW_TOPIC') in r and TOPIC in r and TOPIC_B in r), r


def j_confirm_main(ns):
    """主界面确认步：标题＋正文（所选 1 条、目标 B2Cfg2）在首两行，钮＝「移入」「取消」。"""
    r = rows(ns)
    return (r[:2] == [mc('DLG_MOVE_TITLE'), mc('dlgMoveConfirmBody', n=1, topic=TOPIC)]
            and sorted(r[2:]) == sorted([mc('BTN_MOVE_IN'), mc('BTN_CANCEL')])), r


def j_same(ns):
    """同名指路步：标题＋正文（含完整主题名）在首两行，钮＝「移入该主题」「取消」。"""
    r = rows(ns)
    return (r[:2] == [mc('DLG_SAME_NAME_TITLE'), mc('dlgSameNameBody', x=TOPIC)]
            and sorted(r[2:]) == sorted([mc('BTN_MOVE_TO_EXISTING'), mc('BTN_CANCEL')])), r


def j_select_ws(ns):
    """工作区目标选择步：标题在首行、「新建主题…」在、别的主题在列、当前主题 B2Cfg2 被排除。"""
    r = rows(ns)
    return (r[:1] == [mc('DLG_MOVE_TITLE')] and mc('ITEM_NEW_TOPIC') in r and TOPIC_B in r and TOPIC not in r), r


def j_confirm_out(ns):
    """移出确认步：标题与确认钮同字「移出到主列表」，正文「将 1 条移出到主列表。」，钮＝「移出到主列表」「取消」。"""
    r = rows(ns)
    return (r[:2] == [mc('BTN_MOVE_OUT'), mc('dlgMoveOutConfirmBody', n=1)]
            and sorted(r[2:]) == sorted([mc('BTN_MOVE_OUT'), mc('BTN_CANCEL')])), r


def open_ws_transfer_confirm():
    """工作区浏览态 → 多选勾 K1 →「移入其他主题」→ 目标框点「B2CfgA」→ 转移确认框。"""
    ns = snap()
    guard_ui(ns, '多选', TOPIC)
    multi_select(('K1',))
    ns = tap(mc('BTN_MOVE_TO_OTHER'))
    ns = settle(ns, lambda x: at_step(x, mc('DLG_MOVE_TITLE'), TOPIC_B))
    ns = tap(TOPIC_B)
    return settle(ns, lambda x: has(x, mc('dlgTransferConfirmBody', n=1, target=TOPIC_B, source=TOPIC)))


def j_confirm_transfer(ns):
    """转移确认步：标题「移入主题」＋正文（所选 1 条、目标 B2CfgA、源 B2Cfg2），钮＝「移入」「取消」。"""
    r = rows(ns)
    return (r[:2] == [mc('DLG_MOVE_TITLE'), mc('dlgTransferConfirmBody', n=1, target=TOPIC_B, source=TOPIC)]
            and sorted(r[2:]) == sorted([mc('BTN_MOVE_IN'), mc('BTN_CANCEL')])), r


def main_untouched():
    """移入确认框开着时的「未执行」：对话框盖住列表、计数此刻看不到——主文件字节仍＝种子（6 条）为证。"""
    same = ext_cat(MAIN) == S_FULL
    return same, '主文件字节%s' % ('仍＝种子 6 条' if same else '变了：%r' % [c for _, c in ents(ext_cat(MAIN))])


def out_untouched():
    """移出确认框开着时的「未执行」：主文件仍＝种子、主题文档仍＝新增 K1 后的那份（K1 没被移出）。"""
    m_now, t_now = ext_cat(MAIN), ext_cat(tfile(TOPIC))
    m_same, t_same = m_now == S_FULL, t_now == CTX['topic_k1']
    return m_same and t_same, '主文件%s；主题文档%s' % (
        '仍＝种子 6 条' if m_same else '变了：%r' % [c for _, c in ents(m_now)],
        '仍是 K1 那份' if t_same else '变了：%r' % [c for _, c in ents(t_now)])


def leg(name, open_flow, judge, untouched=None):
    """TC-102 的一条腿：走到该步 → 判恢复前 → 截图 → 切深色（uiMode 配置变更＝Activity 重建）→ 第一眼（不等稳定）与稳定后各判一次
    → 截图 → 切浅色（再重建）→ 再判 → 一行证据（✅／❌，check 兜底）。返回最后的快照，调用方接着关流程。
    untouched：确认步用——对话框盖住列表、计数此刻看不到，「未执行」以文件级字节不变为证。"""
    ns = open_flow()
    ok0, obs0 = judge(ns)
    if not ok0:
        report('TC-102', name, False, '恢复前的界面就不对：%s' % (obs0,))
    shot('b2-102-%s-before' % name)
    night('yes')
    dark = is_dark()
    try:
        first = '界面已就位' if judge(parse(dump()))[0] else '界面还没到位'   # 重建后第一眼（不等稳定）
    except Fail as ex:                     # 重建的半帧里前台护栏可能拦一下——第一眼取不到不算失败，如实记
        first = '（第一眼取不到：%s）' % str(ex)[:40]
    ns = snap()
    in_app()
    ns = settle(ns, lambda x: judge(x)[0], tries=4)   # 第一眼已如实记；稳定后的判读等重建落定（最多再取 4 次快照）
    ok1, obs1 = judge(ns)
    shot('b2-102-%s-dark' % name)
    night('no', 3.0)
    light = not is_dark()
    ns = snap()
    in_app()
    ns = settle(ns, lambda x: judge(x)[0], tries=4)
    ok2, obs2 = judge(ns)
    ok = ok0 and ok1 and ok2 and obs0 == obs1 == obs2 and dark and light
    if untouched is None:
        unt = '（非确认步，不适用）'
    else:
        ok_u, unt = untouched()
        ok = ok and ok_u
    report('TC-102', name, ok, '%s｜恢复前 %s → 切深色（重建，系统深浅＝%s）：第一眼%s、稳定后%s → 切浅色（再重建，系统深浅＝%s）：%s；未执行：%s'
           % (HOW, obs0, '深色' if dark else '没切到深色', first, fit(ok1, obs0, obs1),
              '浅色' if light else '没切回浅色', fit(ok2, obs0, obs2), unt))
    return ns


def close_by_back(ns, selected):
    """没有按钮的目标选择框：返回关掉（关全部，保持多选态与选中集）→ 退多选；返回退多选后的快照（两宿主通用）。"""
    ns = snap()
    if has(ns, mc('DLG_MOVE_TITLE')):
        key(4)
        ns = snap()
    guard_ui(ns, '退出多选', mc('topBarSelectedCount', count=selected))
    return tap('退出多选')


# TC-102（原 tc102() 的说明）：TC-102（非在途）：六条腿各走到该步，切深浅两次（Activity 重建）后仍在该步、文字与恢复前逐字相同。
#
# 六腿（断点续跑）：连着跑与拆腿前逐步相同。续跑时——主界面三腿与 ws-select-ui 先回到「主界面浏览态、两个主题都是 0 条」；
# 工作区后两腿先回到「工作区「B2Cfg2」浏览态、恰有 K1 一条」。


def tc102_1():
    """TC-102 ①：主界面·目标选择步（TD-094 回归：这一步过重建后目标列表曾回来是空的）。"""
    ns = leg('main-select-ui', open_main_select, j_select_main)
    close_by_back(ns, 1)
    wait_main(6)


def tc102_2():
    """TC-102 ②：主界面·确认步（含收尾）。"""
    ns = leg('main-confirm-ui', open_main_confirm, j_confirm_main, main_untouched)
    ns = tap(mc('BTN_CANCEL'))
    ns = snap()
    keep = has(ns, '退出多选') and has(ns, mc('topBarSelectedCount', count=1))
    if not keep:
        report('TC-102', 'main-confirm-ui·收尾', False, '「取消」后不在多选态「已选 1 条」：%r' % rows(ns))
    tap('退出多选')
    ns = wait_main(6)
    report('TC-102', 'main-confirm-ui·收尾', count_text(ns) == 6,
           '「取消」→ 仍多选「已选 1 条」（选中集保持）→ 退多选 →「已收集 %s 条」' % count_text(ns))


def tc102_3():
    """TC-102 ③：主界面·同名指路步（含收尾）。"""
    ns = leg('main-same-ui', open_main_same, j_same)
    ns = tap(mc('BTN_CANCEL'))                       # 指路框「取消」→ 回命名框
    guard_ui(ns, mc('DLG_NEW_TOPIC_TITLE'), mc('BTN_CREATE_TOPIC'))
    got = field_text(ns)
    hide_ime()                                       # 命名框重开会自动聚焦弹键盘
    report('TC-102', 'main-same-ui·收尾', got == DRAFT_NAME,
           '指路框「取消」→ 回命名框，输入仍是 %r（命名草稿过了两次重建还在）' % got)
    ns = tap(mc('BTN_CANCEL'))                       # 命名框「取消」→ 回目标选择框
    guard_ui(ns, mc('DLG_MOVE_TITLE'), mc('ITEM_NEW_TOPIC'))
    close_by_back(ns, 1)
    wait_main(6)


def tc102_4():
    """TC-102 ④：工作区·目标选择步（转移；排除当前主题）——先经「新增」给 B2Cfg2 加上 K1。"""
    ns = leg('ws-select-ui', open_ws_select, j_select_ws)
    CTX['topic_k1'] = ext_cat(tfile(TOPIC))
    close_by_back(ns, 1)
    wait_ws(1)


def tc102_4b():
    """TC-102 ④b：工作区·转移确认步（用例写的是移入／移出／转移三个动词的确认步各一腿；含收尾）。"""
    ns = leg('ws-transfer-confirm-ui', open_ws_transfer_confirm, j_confirm_transfer, out_untouched)
    ns = tap(mc('BTN_CANCEL'))
    ns = snap()
    keep = has(ns, '退出多选') and has(ns, mc('topBarSelectedCount', count=1))
    if not keep:
        report('TC-102', 'ws-transfer-confirm-ui·收尾', False, '「取消」后不在多选态「已选 1 条」：%r' % rows(ns))
    tap('退出多选')
    ns = wait_ws(1)
    report('TC-102', 'ws-transfer-confirm-ui·收尾', ui_contents(ns) == ['K1'],
           '「取消」→ 仍多选「已选 1 条」→ 退多选 → 工作区仍「1 条」（%s）' % ui_contents(ns))


def tc102_5():
    """TC-102 ⑤：工作区·移出确认步（含收尾与整组结束）。"""
    ns = leg('ws-confirm-ui', open_ws_out, j_confirm_out, out_untouched)
    ns = tap(mc('BTN_CANCEL'))
    ns = snap()
    keep = has(ns, '退出多选') and has(ns, mc('topBarSelectedCount', count=1))
    if not keep:
        report('TC-102', 'ws-confirm-ui·收尾', False, '「取消」后不在多选态「已选 1 条」：%r' % rows(ns))
    tap('退出多选')
    ns = wait_ws(1)
    k1_kept = ui_contents(ns) == ['K1']
    ws_to_main()
    ns = wait_main(6)
    report('TC-102', 'ws-confirm-ui·收尾', k1_kept and count_text(ns) == 6,
           '「取消」→ 仍多选「已选 1 条」→ 退多选 → 工作区仍「1 条」（K1）→ 返回主题页 → 返回主列表「已收集 %s 条」' % count_text(ns))
    check(ext_cat(MAIN) == S_FULL, '收尾后主文件不是种子 6 条')
    shot('b2-cfg-end')
    ev('Cfg 组结束：主列表「已收集 6 条」%s；主题「%s」1 条（K1）、「%s」空；截图 out/b2-cfg-end.png'
       % (ui_contents(ns), TOPIC, TOPIC_B))


# ---------------- 续跑起点：把状态恢复到各腿起步时的样子（只在断点续跑时调用；连着跑不调） ----------------

def at_main():
    """主界面各腿的起点：主界面浏览态、「已收集 6 条」、主文件＝种子、浅色、没有草稿（强停会丢掉应用里的已存状态）。"""
    restore_night()
    stop()
    if ext_cat(MAIN) != S_FULL:
        ext_put(MAIN, S_FULL)
    ns, _ = cold_start()
    ns = dismiss_guide(ns)
    ns = wait_main(6)
    guard_ui(ns, COUNT6, '多选')
    return ns


def at_main_topics():
    """主界面浏览态、已收集 6 条（at_main）＋两个主题都在。主题被别的脚本复位掉了（reset_default 会删主题）
    就照 prepare 的做法用界面补建。不要求主题是空的。"""
    ns = at_main()
    lost = [n for n in (TOPIC, TOPIC_B) if not ext_exists(tfile(n))]
    if lost:
        ev('（续跑）主题 %s 被别的脚本复位掉了——照 prepare 的做法经界面补建' % '、'.join(lost))
        tap('主题')
        for n in lost:
            create_topic_here(n)
        tap('返回')
        ns = wait_main(6)
        guard_ui(ns, COUNT6, '多选')
    return ns


def at_main_empty_topics():
    """TC-102 主界面三腿与 ws-select-ui 的起点：at_main_topics()＋两个主题都是 0 条（有别的内容报错）。
    认一种有条目的局面：ws-select-ui 腿被中断在「新增 K1」之后——K1 已经由应用写进「B2Cfg2」。那一腿要从头来，
    K1 得撤掉：应用强停后把主题文档写回纯文件头（新建的空主题就是这份字节，见 create_topic_here 的核对），
    再走 at_main_topics() 冷启动、核对两个主题都是 0 条。"""
    stop()
    have = app_entries(ext_cat(tfile(TOPIC))) if ext_exists(tfile(TOPIC)) else []
    if have:
        check(all(c == 'K1' for _, c in have), '续跑：主题「%s」不是空主题：%r' % (TOPIC, have[:3]))
        ev('（续跑）主题「%s」里有 K1 %d 条——不是这一腿的起点（ws-select-ui 那一腿被中断在「新增」之后会留下它）：应用强停后把文档写回纯文件头' % (
            TOPIC, len(have)))
        ext_put(tfile(TOPIC), HEADER.encode('utf-8'))
    ns = at_main_topics()
    for n in (TOPIC, TOPIC_B):
        check(not app_entries(ext_cat(tfile(n))), '续跑：主题「%s」不是空主题：%r' % (n, app_entries(ext_cat(tfile(n)))[:3]))
    return ns


def at_ws_k1():
    """工作区后两腿的起点：工作区「B2Cfg2」浏览态、恰有 K1 一条（K1 由应用自己经「新增」写入）；B2CfgA 仍是 0 条；
    主文件仍是种子 6 条。"""
    at_main_topics()
    have = app_entries(ext_cat(tfile(TOPIC)))
    check(all(c == 'K1' for _, c in have), '续跑：主题「%s」里有 K1 以外的内容：%r' % (TOPIC, have))
    check(not app_entries(ext_cat(tfile(TOPIC_B))), '续跑：主题「%s」不是空主题：%r' % (TOPIC_B, app_entries(ext_cat(tfile(TOPIC_B)))[:3]))
    if have:
        to_workspace(TOPIC)
        wait_ws(1)
    else:
        add_k1()
    CTX['topic_k1'] = ext_cat(tfile(TOPIC))
    ns = snap()
    guard_ui(ns, '多选', TOPIC)
    check(not has(ns, mc('DLG_MOVE_TITLE')) and not has(ns, '退出多选'), '续跑：工作区不在浏览态：%r' % rows(ns)[:8])
    return ns


def main():
    pin_all()
    restore_night()      # 上一轮若在切深浅的途中被杀（跑链被强停、拔线），先还原——下面那句核对才不会被自己的残留挡住
    wait_idle()
    expect_build()
    expect_default_mode()
    check('yes' not in sh('cmd uimode night'), '夜间模式被别处改成了深色常驻')
    try:
        run_legs('cfg_recreate', [
            ('起点', prepare, None),
            ('TC-105·变体A', tc105_a, at_main_empty_topics),
            ('TC-105·变体B', tc105_b, at_main_empty_topics),
            ('TC-105·选中集过滤', tc105_sel, at_main_empty_topics),
            ('TC-102·main-select-ui', tc102_1, at_main_empty_topics),
            ('TC-102·main-confirm-ui', tc102_2, at_main_empty_topics),
            ('TC-102·main-same-ui', tc102_3, at_main_empty_topics),
            ('TC-102·ws-select-ui', tc102_4, at_main_empty_topics),
            ('TC-102·ws-transfer-confirm-ui', tc102_4b, at_ws_k1),
            ('TC-102·ws-confirm-ui', tc102_5, at_ws_k1),
        ])
    finally:
        restore_night()


if __name__ == '__main__':
    run_b2(main, night=True)
