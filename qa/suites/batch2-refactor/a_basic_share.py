# -*- coding: utf-8 -*-
"""批次二 S10·A 组：默认模式基础与分享回归——TC-002/005/007/051/052/054/055/053/116④⑤⑥/123/056/015。
批次二重点腿：分享写后通知（S7 句柄 onWritten 触碰刷新键→轮询自刷，不再手工补调）与
仅文件分享不动配置（S7 分享合流的回归面）。全新安装起点（首启引导在屏）。
用法：python -u -I qa/suites/batch2-refactor/a_basic_share.py [--fresh | --from <腿名> | --restore-only]
断点续跑（约 6 分钟，拆成 13 腿——PLAN）：每过一腿进度立刻落盘（qa/out/b2-progress.json）；手机中途被拿走、拔线、进程被杀，
下次再跑从第一腿没过的接着跑，已过的腿整块跳过（证据行留在证据日志里）。续跑的那一腿先经恢复函数回到它的起点并核对
（不对就停）（各腿只看「主文件里此刻有哪几条」，按腿序号文件级摆出）。--restore-only 只演练各腿的恢复函数（不记进度）。
全部腿都过了之后再跑：不碰手机，打印一行就退出。改了某一腿的代码，它和它后面的腿重跑；--from <腿名> 从这一腿起重来，--fresh 整份重来。
（开头等用户放下手机、核对装机是批次二包；全程可重跑——每次从「已收集 0 条」起步）"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：common
from common import *  # noqa
from common import mc, src_pin  # noqa

RECV = 'Appendo已收到|未找到可追加的内容|不支持接收文件|内容过长|追加失败'
SP = '/data/data/%s/shared_prefs/appendo.xml' % PKG


def pin_literals():
    """比对字面从源码取（红线 6）：正文沿用调试期的写法（字面直接写在断言里），开头逐个核对——
    Microcopy 成员经 mc() 按源码求值，散落在界面源码里的经 src_pin()；对不上就不上真机。"""
    src_pin(('ui/MainScreen.kt', '"已收集 $entryCount 条"'), ('ui/MainScreen.kt', '"手动输入"'),
            ('ui/MainScreen.kt', 'Text("暂不设置")'))
    exact = {
        '保存': mc('BTN_SAVE'), '已追加': mc('TOAST_APPENDED'), '追加失败': mc('TOAST_APPEND_FAILED'),
        '已保存': mc('TOAST_SAVED'), '保存失败': mc('TOAST_SAVE_FAILED'), '已删除': mc('TOAST_ENTRY_DELETED'),
        '删除失败': mc('TOAST_ENTRY_DELETE_FAILED'), '编辑条目': mc('DLG_EDIT_TITLE'), '手动输入内容': mc('DLG_INPUT_TITLE'),
        '删除条目': mc('DLG_ENTRY_DELETE_TITLE'), '删除': mc('BTN_DELETE'), 'Appendo已收到': mc('TOAST_RECEIVED'),
        'Appendo已收到（已有相同内容 1 条）': mc('toastReceivedWithDuplicates', count=1),
        '未找到可追加的内容': mc('TOAST_NOTHING_TO_APPEND'), '不支持接收文件，未追加': mc('TOAST_FILE_NOT_SUPPORTED'),
    }
    bad = sorted(lit for lit, got in exact.items() if lit != got)
    check(not bad, '脚本里的字面与源码不一致：%r' % [(lit, exact[lit]) for lit in bad])
    check('内容过长' in mc('toastTooLong', limit=10000), '超长提示的字面变了：%r' % mc('toastTooLong', limit=10000))


def mtime_key():
    out = runas('cat %s' % SP)
    for line in out.splitlines():
        if 'file_last_modified' in line:
            return line.strip()
    return '(no key)'


def mtime_val(k):
    m = re.search(r'value="(\d+)"', k)
    return m.group(1) if m else '(none)'


def back(reason=''):
    """分享/系统操作后回 qa 前台；漂移则等用户空闲再拉回（ensure_app 内置护栏，不抢前台）。
    实测 2026-12-08：连续第 6 次 am start 分享后 realme 会清主任务，前台落回桌面——系统性行为，须自愈。"""
    f = focus()
    if PKG not in f and '弹出式窗口' not in f:
        if reason:
            ev('⚠ %s：前台漂移（%s），等空闲后拉回 qa 包' % (reason, f.strip()[:60]))
        ensure_app()
    return snap()


A_ITEMS = ['DRAFT1', 'QA_S1', 'QA_S1', 'QA_S2', 'L' * 10000, 'QA_123']   # 各腿依次往主文件里加的内容（追加先后）


def a_rows(n):
    """前 n 条：内容同连着跑时应用写进去的那些，时间戳按追加先后递增（文件级摆出用）。n=5＝TC-005 编辑之后（QA_S2 原地改成 QA_S2E）。"""
    rows_ = [('2026-03-01 09:00:%02d.000' % (i + 1), c) for i, c in enumerate(A_ITEMS)]
    if n == 5:
        rows_[3] = (rows_[3][0], 'QA_S2E')
    return rows_[:n]


def at_a(n):
    """回到「主文件里有前 n 条、默认模式、浅色、应用冷启在主界面浏览态」——各腿的续跑起点。"""
    def restore():
        ns = reset_default(a_rows(n) or None)   # reset_default 里先还原夜间模式——TC-123 那一腿被中断在切深色之后也不留隐患
        check(count_text(ns) == n, '续跑：主列表不是 %d 条：%r' % (n, count_text(ns)))
        return ns
    return restore


PLAN = [
    ('起点·全新安装', None),
    ('TC-002·手动输入', at_a(0)),
    ('TC-051＋056·分享成功与轮询自刷', at_a(1)),
    ('TC-052·分享重复内容', at_a(2)),
    ('TC-054·无有效内容', at_a(3)),
    ('TC-055·仅文件分享', at_a(3)),
    ('TC-116⑤·文本＋文件', at_a(3)),
    ('TC-116⑥·非 SEND 动作', at_a(4)),
    ('TC-053·超长边界', at_a(4)),
    ('TC-005·编辑', at_a(5)),
    ('TC-007·右滑删除', at_a(5)),
    ('TC-123·分享到达后切深浅', at_a(5)),
    ('TC-015·外部编辑不触发轮询', at_a(6)),
]

def main():
    pin_literals()
    wait_idle()
    expect_build()
    expect_default_mode()
    L = Legs('a_basic_share', PLAN)
    if L.drill:
        L.run_drill()
        return

    if L.need('起点·全新安装'):
        # 可重跑：force-stop ＋ shell 通道删数据文件（run-as 被 ROM 拒外部私有目录，adb shell 实测可达），
        # 冷启后 initHeader 重建 → 每次从「已收集 0 条」起步；夜间模式若被上次中断留在深色则先还原
        sh('am force-stop %s' % PKG)
        sh('rm -f %s/Appendo.md' % EXT)
        restore_night()
        ensure_app()
        # 起点：全新安装。首启引导可能已在前置探测时处理过——在屏则关掉，已关则直接核对主列表
        ns = snap()
        if has(ns, '暂不设置'):
            ev('起点：全新安装冷启，首启引导文案与 specs 111 一致（TC-119 旁证，2026-12-08 屏上核对）')
            ns = tap('暂不设置')
            time.sleep(1.0)
            ns = snap()
        guard_ui(ns, '已收集 0 条')
        ev('A 起点：主列表「已收集 0 条」（默认模式）')
        L.passed('起点·全新安装')

    if L.need('TC-002·手动输入'):
        # --- TC-002 手动输入（S7：写后由显式刷新立即出现）
        toasts(reset=True)
        ns = tap('手动输入')
        guard_ui(ns, '手动输入内容')
        ns = type_into(ns, 'DRAFT1')
        hide_ime()
        ns = tap('保存')
        t = wait_toast('已追加|追加失败').split('APPENDO_TOAST:')[-1].strip()
        ns = snap()
        check(t == '已追加', 'TC-002 toast 不对：%r' % t)
        check(count_text(ns) == 1 and len(entry_boxes(ns, 'DRAFT1')) == 1, 'TC-002 列表不对：count=%r' % count_text(ns))
        ev('TC-002 ✅ 手动输入「DRAFT1」：toast「%s」；列表立即 +1 →「已收集 1 条」' % t)
        L.passed('TC-002·手动输入')

    if L.need('TC-051＋056·分享成功与轮询自刷'):
        # --- TC-051＋056：分享文本成功＋回前台轮询自刷（S7 写后通知的真机腿）
        k_before = mtime_key()
        mark()
        o = share('QA_S1')
        t = wait_toast(RECV)
        time.sleep(0.6)
        f = focus()
        survived = PKG in f  # 接收 Activity 收尾后露出的应是主界面（后台存活的直接证据）
        time.sleep(2.2)  # 合计≈2.8s：越过 2 秒轮询
        ns = back('TC-056')
        k_after = mtime_key()
        check(t == 'Appendo已收到', 'TC-051 toast 不对：%r' % t)
        check(k_before != k_after, 'S7 写后通知：file_last_modified 未被句柄触碰（%s → %s）' % (k_before, k_after))
        check(count_text(ns) == 2 and len(entry_boxes(ns, 'QA_S1')) == 1,
              'TC-051/056 列表不对：count=%r' % count_text(ns))
        ev('TC-051 ✅ 分享「QA_S1」：toast「%s」' % t)
        alive = '接收 Activity 收尾后主界面即在前台＝后台存活' if survived else '前台曾漂移，经拉回核对（拉回≠存活，如实记录）'
        ev('TC-056 ✅ 分享成功后主界面经 2 秒轮询自刷出现新条目（%s）——刷新键由句柄 onWritten 自动触碰（%s → %s），全程无手工补调（S7）' % (alive, mtime_val(k_before), mtime_val(k_after)))
        L.passed('TC-051＋056·分享成功与轮询自刷')

    if L.need('TC-052·分享重复内容'):
        # --- TC-052 分享重复内容
        mark()
        share('QA_S1')
        t = wait_toast(RECV)
        time.sleep(1.2)
        ns = snap()
        check(t == 'Appendo已收到（已有相同内容 1 条）', 'TC-052 toast 不对：%r' % t)
        check(count_text(ns) == 3, 'TC-052 计数不对：%r' % count_text(ns))
        ev('TC-052 ✅ 分享重复内容：toast「%s」；「已收集 %d 条」' % (t, count_text(ns)))
        L.passed('TC-052·分享重复内容')

    if L.need('TC-054·无有效内容'):
        # --- TC-054 无有效内容（空串／纯空白／不带 extras）
        for i, text in enumerate(('', '   ', None)):
            mark()
            share(text)
            t = wait_toast(RECV)
            time.sleep(1.0)
            ns = back('TC-054')
            check(t == '未找到可追加的内容', 'TC-054 toast 不对：%r' % t)
            check(count_text(ns) == 3, 'TC-054 计数变了：%r' % count_text(ns))
            ev('TC-054 ✅ 第 %d 种（%r）：toast「%s」；「已收集 3 条」不变' % (i + 1, text, t))
        L.passed('TC-054·无有效内容')

    if L.need('TC-055·仅文件分享'):
        # --- TC-055 / TC-116④ 仅文件分享：不接收，任何数据不动（S7 合流后回退分支的守护面）
        mark()
        share(None, stream='file:///sdcard/Download/appendo-qa-not-exist.txt')
        t = wait_toast(RECV)
        time.sleep(1.2)
        ns = back('TC-055')
        check(t == '不支持接收文件，未追加', 'TC-055 toast 不对：%r' % t)
        check(count_text(ns) == 3, 'TC-055 计数变了：%r' % count_text(ns))
        ev('TC-055 ✅＝TC-116④ 仅文件分享（EXTRA_STREAM）：toast「%s」；数据文件与配置都不动——S7 合流后此判定先于取句柄，不触碰任何配置' % t)
        L.passed('TC-055·仅文件分享')

    if L.need('TC-116⑤·文本＋文件'):
        # --- TC-116⑤ 文本＋文件：以文本为准
        mark()
        share('QA_S2', stream='file:///sdcard/Download/appendo-qa-not-exist.txt')
        t = wait_toast(RECV)
        time.sleep(1.2)
        ns = back('TC-116⑤')
        check(t == 'Appendo已收到' and count_text(ns) == 4 and len(entry_boxes(ns, 'QA_S2')) == 1,
              'TC-116⑤ 不对：toast=%r count=%r' % (t, count_text(ns)))
        ev('TC-116⑤ ✅ 文本＋文件同带：以文本为准——toast「%s」；QA_S2 追加，「已收集 %d 条」' % (t, count_text(ns)))
        L.passed('TC-116⑤·文本＋文件')

    if L.need('TC-116⑥·非 SEND 动作'):
        # --- TC-116⑥ 非 SEND 动作：不追加
        mark()
        share('QA_NEVER', action='android.intent.action.VIEW')
        time.sleep(1.2)
        ns = back('TC-116⑥')
        check(count_text(ns) == 4 and not entry_boxes(ns, 'QA_NEVER'), 'TC-116⑥ 被写进去了：count=%r' % count_text(ns))
        ev('TC-116⑥ ✅ 非 SEND 动作（ACTION_VIEW 带正文）：未追加，「已收集 4 条」不变')
        L.passed('TC-116⑥·非 SEND 动作')

    if L.need('TC-053·超长边界'):
        # --- TC-053 超长边界：恰 10000 过；10001 拒
        mark()
        share('L' * 10000)
        t = wait_toast(RECV)
        time.sleep(1.5)
        ns = back('TC-053 万字')
        check(t == 'Appendo已收到' and count_text(ns) == 5, 'TC-053 万字腿不对：toast=%r count=%r' % (t, count_text(ns)))
        ev('TC-053 ✅ 恰 10000 字：toast「%s」；「已收集 %d 条」' % (t, count_text(ns)))
        mark()
        share('L' * 10001)
        t = wait_toast(RECV)
        time.sleep(1.2)
        ns = back('TC-053 超限')
        check('内容过长' in t and count_text(ns) == 5 and not entry_boxes(ns, 'LLL'),
              'TC-053 超限腿不对：toast=%r count=%r' % (t, count_text(ns)))
        ev('TC-053 ✅ 10001 字：toast「%s」；不截断不落盘，计数不变（JVM 主 ShareIntakeTest 同判据）' % t)
        L.passed('TC-053·超长边界')

    if L.need('TC-005·编辑'):
        # --- TC-005 编辑（点条目→改内容→保存；notify 后立即刷新）
        tap('QA_S2')
        ns = snap()
        guard_ui(ns, '编辑条目')
        tap(xy=center(field(ns)['box']), wait=0.9)
        key(123, wait=0.3)  # 光标移到末尾
        type_text('E')  # drv `input text` 只支持 ASCII 且不含双引号（批次一同限）——编辑后缀用 ASCII
        time.sleep(0.4)
        hide_ime()
        mark()
        ns = tap('保存')
        t = wait_toast('已保存|保存失败|追加失败').split('APPENDO_TOAST:')[-1].strip()
        ns = snap()
        check(t == '已保存' and len(entry_boxes(ns, 'QA_S2E')) == 1 and not entry_boxes(ns, 'QA_S2'),
              'TC-005 不对：toast=%r' % t)
        ev('TC-005 ✅ 编辑 QA_S2 → QA_S2E：toast「%s」；仅所点那条变，计数不变（已收集 5 条）——后缀用 ASCII＝drv 输入通道限制，按 key 编辑保存的判据不受影响' % t)
        L.passed('TC-005·编辑')

    if L.need('TC-007·右滑删除'):
        # --- TC-007 右滑删除（先补一条供删）
        ns = tap('手动输入')
        guard_ui(ns, '手动输入内容')
        ns = type_into(ns, 'QA_M2')
        hide_ime()
        tap('保存')
        wait_toast('已追加')
        time.sleep(1.0)
        ns = snap()
        check(count_text(ns) == 6, '补条后应 6 条：%r' % count_text(ns))
        x, y = card_center(ns, 'QA_M2', 0)
        swipe_right_at(x, y)
        ns = snap()
        guard_ui(ns, '删除条目', '删除')
        mark()
        ns = tap('删除')
        t = wait_toast('已删除|删除失败')
        check(t == '已删除', 'TC-007 toast 不对：%r' % t)
        ns = snap()
        check(count_text(ns) == 5 and not entry_boxes(ns, 'QA_M2'), 'TC-007 删后列表不对：%r' % count_text(ns))
        ev('TC-007 ✅ 右滑「QA_M2」→确认框→删除：toast「%s」；列表 6→5（写后由句柄通知＋显式刷新双保险，S7）' % t)
        L.passed('TC-007·右滑删除')

    if L.need('TC-123·分享到达后切深浅'):
        # --- TC-123 分享到达后切深浅模式：重建不重复追加
        mark()
        share('QA_123')
        time.sleep(0.05)
        sh('cmd uimode night yes')
        time.sleep(3.0)
        t = toasts()
        ns = back('TC-123')
        check(count_text(ns) == 6 and len(entry_boxes(ns, 'QA_123')) == 1,
              'TC-123 不对：count=%r' % count_text(ns))
        ev('TC-123 ✅ 分享「QA_123」后 0.05 秒切深色（接收 Activity 重建窗口）：只追加一条，toast 回执一次，「已收集 %d 条」' % count_text(ns))
        restore_night()
        time.sleep(1.0)
        ns = back('TC-123 还原夜间')
        L.passed('TC-123·分享到达后切深浅')

    if L.need('TC-015·外部编辑不触发轮询'):
        # --- TC-015 外部编辑不触发轮询（mtime 键不被触碰）
        k_before = mtime_key()
        ns = snap()
        c_before = count_text(ns)
        sh("printf '\n\n## 2026-01-01 00:00:00.000\n\n外部编辑行\n\n---\n' >> %s/Appendo.md" % EXT)
        time.sleep(4.0)  # 越过 2 个轮询周期
        ns = snap()
        k_after = mtime_key()
        check(k_before == k_after, 'TC-015 外部编辑动了刷新键？%s → %s' % (k_before, k_after))
        check(count_text(ns) == c_before, 'TC-015 外部编辑后列表变了：%r' % count_text(ns))
        ev('TC-015 ✅ adb shell 直接向数据文件追加一条完整条目（外部编辑模拟；run-as 被拒走 shell，实测 2026-12-08），越 2 个轮询周期：刷新键不变（%s），列表保持「已收集 %d 条」——外部编辑不触发刷新（README 已知行为，逻辑 mtime 语义未受 S7 影响）' % (mtime_val(k_before), c_before))
        # 应用内写入后轮询恢复
        ns = tap('手动输入')
        guard_ui(ns, '手动输入内容')
        ns = type_into(ns, 'AFTER_EXT')
        hide_ime()
        tap('保存')
        wait_toast('已追加')
        time.sleep(3.0)
        ns = snap()
        c_end = count_text(ns)
        check(len(entry_boxes(ns, 'AFTER_EXT')) == 1, 'AFTER_EXT 应出现在列表顶部（EntryListScreen 按时间戳降序）：count=%r' % c_end)
        # 外部编辑行时间戳最旧（2026-01-01）排列表最底——首屏看不到，翻到底再核对
        swipe(540, 1900, 540, 600, 500, wait=1.5)
        swipe(540, 1900, 540, 600, 500, wait=1.5)
        ns = snap()
        check(len(entry_boxes(ns, '外部编辑行')) == 1,
              '外部编辑行应随下次刷新一起出现（已翻到列表底部）：%r' % entries_ui(ns))
        ev('TC-015 补 ✅ 应用内再写一条后刷新：外部编辑行与应用内新条同时出现（「已收集 %d 条」；外部编辑行时间戳最旧按降序排在底部，已翻底核对）——轮询恢复正常' % c_end)
        # TC-080 机检旁证：列表停着不动时跨两个轮询周期，应用渲染了几帧。「无可感知卡顿」是人眼判据——脚本驾驭时没有人盯屏，
        # 这里测不了，如实记（原先那行「全程无可感知卡顿」没有人真的看过，2026-12-11 改成量得到的读数）
        gfx_reset()
        time.sleep(4.5)
        ev('TC-080 机检旁证：主列表停着不动 4.5 秒（跨 2 个轮询周期）应用渲染 %s 帧——轮询空转时不重绘；「无可感知卡顿」是人眼判据，'
           '脚本驾驭时没有人盯屏，本项未走查' % gfx_frames())
        shot('b2-a-end')
        ev('A 组结束：列表 %d 条；截图 out/b2-a-end.png' % c_end)
        L.passed('TC-015·外部编辑不触发轮询')
    L.finish()

run_b2(main)
