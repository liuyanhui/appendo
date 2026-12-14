# -*- coding: utf-8 -*-
"""证据日志＋驾驶护栏。每条证据一行追加到 out/evidence-log.md，同时打印。"""
import re
import sys
import time

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 驾驭库与本文件同目录（qa/lib）
from drv import *  # noqa

LOG = OUT + '/evidence-log.md'


def ev(text):
    line = '- [%s] %s' % (time.strftime('%H:%M:%S'), text)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')
    print(line)


def guard_ui(ns, *labels):
    """界面上必须同时出现这些文本（前缀 ~ 表示包含匹配），否则抛 Fail——驾驶前核卡。"""
    for lb in labels:
        how = 'exact'
        if lb.startswith('~'):
            lb, how = lb[1:], 'contains'
        c = find(ns, lb, how)
        if not c:
            raise Fail('界面上没有 %r（核卡不通过，不点）' % lb)
    return True


def guard_one(ns, label, how='exact'):
    """恰好一个匹配，返回该节点（需要唯一定位时用）。"""
    c = find(ns, label, how)
    if len(c) != 1:
        raise Fail('%r 应恰好出现 1 次，实际 %d 次' % (label, len(c)))
    return c[0]


def in_app(pkg=PKG):
    f = focus()
    if '弹出式窗口' in f and pkg in sh('dumpsys window | grep -m1 mFocusedApp'):
        return f  # qa 包自己的下拉菜单
    if pkg not in f:
        raise Fail('前台不是 %s：%s' % (pkg, f))
    return f


def ensure_app(retries=2, idle=True):
    """确保 qa 包在前台；控制中心开着就收起后重拉。用户刚碰过手机（idle=True）就先等到安静 10 秒再抢前台。"""
    if idle:
        wait_user_idle(10.0)
    for _ in range(retries + 1):
        f = close_shade()
        if PKG in f:
            return f
        sh('am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n %s/com.yiyue31.android.appendo.MainActivity' % PKG)
        time.sleep(1.5)
    f = close_shade()
    if PKG not in f:
        raise Fail('qa 包拉不到前台：%s' % f)
    return f


def count_text(ns):
    """「已收集 N 条」的 N。"""
    for n in ns:
        m = re.match(r'已收集 (\d+) 条', n['text'])
        if m:
            return int(m.group(1))
    return None


def entry_boxes(ns, content):
    """主列表/工作区里内容文本所在的节点（精确匹配内容）。"""
    return [n for n in ns if n['text'] == content]


def ime_shown():
    o = sh("dumpsys input_method | grep -m1 -E 'mInputShown=|isInputViewShown='")
    return 'mInputShown=true' in o or 'isInputViewShown=true' in o


def hide_ime():
    """输入法开着就用返回键收起（只收输入法，不关对话框）。"""
    if ime_shown():
        key(4)
        time.sleep(0.5)
    return ime_shown()


def field(ns, index=0):
    e = [n for n in ns if n['cls'] == 'EditText']
    if len(e) <= index:
        raise Fail('界面上没有第 %d 个输入框' % index)
    return e[index]


def field_text(ns, index=0):
    return field(ns, index)['text']


def type_into(ns, s, index=0, wait=0.9):
    """点输入框聚焦、打字，返回新快照；核对输入框内容已含所打文本。"""
    tap(xy=center(field(ns, index)['box']), wait=wait)
    type_text(s)
    time.sleep(0.4)
    ns = snap()
    if s not in field_text(ns, index):
        raise Fail('输入框里没有刚打的字 %r，实际 %r' % (s, field_text(ns, index)))
    return ns


# ---- 手动输入对话框（主界面与工作区同构） ----
def input_open(title='手动输入内容'):
    ns = snap()
    guard_ui(ns, title)
    return ns


def input_type_fresh(s, title='手动输入内容'):
    ensure_app()
    ns = input_open(title)
    return type_into(ns, s)


def tap_outside_dialog(xy=(540, 2100)):
    """先收输入法，再点对话框外面（屏幕下方空白处，不碰状态栏与手势条）。"""
    hide_ime()
    tap(xy=xy, wait=1.0)


def tmsg(m):
    """toast 正文字面（wait_toast 已返回正文，这里保留旧名）。"""
    return m


def toast_now(pattern='.*'):
    """等一条匹配的 toast（调用方须先 toasts(reset=True) 再做动作），返回正文字面。"""
    return wait_toast(pattern)


def clear_field(ns, index=0):
    """清空一个输入框（全选＋删除；退路是逐个退格），返回新快照并核对为空。"""
    tap(xy=center(field(ns, index)['box']), wait=1.0)
    sh_full('input keycombination 113 29', timeout=20)  # CTRL_LEFT + A
    key(67, wait=0.5)  # DEL
    ns = snap()
    if field_text(ns, index) != '':
        key(123, wait=0.3)  # MOVE_END
        for _ in range(len(field_text(ns, index)) + 5):
            sh('input keyevent 67')
        time.sleep(0.5)
        ns = snap()
    check(field_text(ns, index) == '', '输入框没清空：%r' % field_text(ns, index)[:80])
    return ns


def input_clean():
    """确保手动输入框的草稿为空（开着就先清空取消；没开就开一次看）。返回主界面快照。"""
    ns = snap()
    if not has(ns, '手动输入内容'):
        guard_ui(ns, '手动输入')
        tap('手动输入')
        ns = snap()
    guard_ui(ns, '手动输入内容')
    if field_text(ns) != '':
        ev('手动输入框里有残留草稿（%d 字符），清空' % len(field_text(ns)))
        ns = clear_field(ns)
    hide_ime()
    ns = tap('取消')
    check(not has(ns, '手动输入内容'), '取消没关掉输入框')
    return ns


TS_RE = re.compile(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$')


def entries_ui(ns):
    """列表里自上而下的 (显示时间戳, 内容)。时间戳节点后面紧跟的内容节点算一条。"""
    out = []
    pend = None
    for n in ns:
        if n['cls'] != 'TextView' or not n['text']:
            continue
        if TS_RE.match(n['text']):
            pend = n['text']
            continue
        if pend is not None:
            out.append((pend, n['text']))
            pend = None
    return out


def card_center(ns, content, which=0):
    """同名内容第 which 条（自上而下）内容文本的中心点。"""
    bs = sorted(entry_boxes(ns, content), key=lambda n: n['box'][1])
    if len(bs) <= which:
        raise Fail('列表里没有第 %d 条 %r' % (which, content))
    return center(bs[which]['box'])


def swipe_right_at(x, y, ms=250, wait=1.2):
    fg_ok()
    swipe(150, y, 930, y, ms, wait=wait)


def mark():
    """把 toast 时间点推到现在。"""
    return toasts(reset=True)


def share(text=None, stream=None, mime='text/plain', action='android.intent.action.SEND', extra=True):
    """直接拉起 ShareReceiverActivity（显式组件），模拟系统分享面板选了 Appendo。"""
    cmd = 'am start -a %s' % action
    if mime:
        cmd += ' -t %s' % mime
    if text is not None:
        cmd += ' --es android.intent.extra.TEXT %s' % q(text)
    if stream is not None:
        cmd += ' --eu android.intent.extra.STREAM %s' % stream
    if not extra:
        cmd = 'am start -a %s' % action
    cmd += ' -n %s/%s.ShareReceiverActivity' % (PKG, 'com.yiyue31.android.appendo')
    rc, o, e = sh_full(cmd, timeout=60)
    return (o + ' ' + e).replace('\n', ' ⏎ ')[:300]


def share_expect(pattern, timeout=6.0):
    """分享并等回执 toast，返回正文字面。"""
    time.sleep(0.4)
    return wait_toast(pattern, timeout=timeout)


NIGHT_ORIG = 'custom_schedule'


def night_dump_dark(dump):
    """`dumpsys uimode` 的输出里系统此刻是否深色（mCurUiMode 的夜间位；读不到按浅色）。"""
    m = re.search(r'mCurUiMode=0x([0-9a-f]+)', dump)
    return bool(m) and (int(m.group(1), 16) & 0x30) == 0x20


def night_schedule_wants_dark(dump, hms):
    """日程（customStart／customEnd，跨午夜的区间也算）在 hms（'HH:MM:SS'）这一刻是否深色；输出里没有日程（如按日落日出）返回 None。"""
    ms = re.search(r'customStart=(\d\d):(\d\d) customEnd=?(\d\d):(\d\d)', dump)
    if not ms:
        return None
    s = int(ms.group(1)) * 3600 + int(ms.group(2)) * 60
    e = int(ms.group(3)) * 3600 + int(ms.group(4)) * 60
    h, mi, sec = [int(x) for x in hms.strip().split(':')]
    t = h * 3600 + mi * 60 + sec
    return (s <= t < e) if s <= e else (t >= s or t < e)


DLG = ('移入主题', '新建主题…', '新建主题', '编辑条目', '手动输入内容', '删除条目', '追加到当前文档', '归档',
       '数据文件访问已失效', '重新选择文件', '选择存储位置')


def to_main(max_steps=8):
    """从任意界面回到主界面浏览态（关对话框→退多选→逐级返回）。"""
    ensure_app()
    ns = snap()
    for _ in range(max_steps):
        if has(ns, '手动输入') and not has(ns, '退出多选') and not any(has(ns, d) for d in DLG if d != '归档'):
            return ns
        if any(has(ns, d) for d in DLG):
            key(4)
        elif has(ns, '退出多选'):
            tap('退出多选')
        else:
            tap('返回')
        ns = snap()
    raise Fail('回不到主界面浏览态：' + repr([n['text'] for n in ns if n['text']][:8]))


def night_state():
    """(夜间模式设置, 系统此刻是否深色, 日程此刻是否深色——读不到日程时 None)。"""
    dump = sh('dumpsys uimode')
    cur = sh('cmd uimode night').replace('Night mode:', '').strip()
    return cur, night_dump_dark(dump), night_schedule_wants_dark(dump, sh('date +%H:%M:%S'))


def restore_night():
    """脚本改过系统深浅模式时，无论成败都还原成会话开始时的 NIGHT_ORIG，并确认系统真的回到日程此刻的深浅。
    实测 2026-12-08（RMX3560／Android 14）：`cmd uimode night yes` 之后再 `cmd uimode night custom_schedule`，
    系统服务不重算（mComputedNightMode 停在 true）——整机一直停在深色直到下一个日程边界（那次手机深色了 34 分钟）。
    所以先显式设成日程此刻的值，再切回 NIGHT_ORIG，并核对 mCurUiMode；读不到日程（如按日落日出）时只切设置并如实记一行。
    读不到当前设置（设备没应答）就不动它，记一行。"""
    cur, dark, want = night_state()
    if not cur:
        ev('⚠ 读不到系统夜间模式设置（设备没应答？），没有动它')
        return
    if cur == NIGHT_ORIG and (want is None or dark == want):
        return
    if want is not None:
        sh('cmd uimode night %s' % ('yes' if want else 'no'))
        time.sleep(1.0)
    sh('cmd uimode night ' + NIGHT_ORIG)
    time.sleep(1.0)
    cur2, dark2, want2 = night_state()
    ev('还原系统夜间模式：%s → %s；系统深浅＝%s（日程此刻应为 %s）' % (
        cur, cur2, '深色' if dark2 else '浅色', '读不到日程' if want2 is None else ('深色' if want2 else '浅色')))


def run(main, night=False):
    try:
        main()
    except Fail as ex:
        ev('❌ 中止：%s' % ex)
        try:
            f = focus()
            print('focus:', f)
            if PKG in f or '弹出式窗口' in f:
                print('fail shot:', shot('fail-%s' % time.strftime('%H%M%S')))
                show(snap(settle=False))
            else:
                print('前台不是 qa 包（%s），不截图也不读界面树' % f.strip()[:60])
        except Exception as e:  # noqa
            print('失败后取现场也失败：%r' % e)
        if night:
            restore_night()
        sys.exit(3)


def run_ok_night():
    pass


# ---------------- 文件字节：条目块 ----------------
ENTRY_SPLIT = re.compile(r'(?=\n---\n\n## )')


def entries_of(data):
    """默认/主题/归档 md 的字节 → [(时间戳, 内容, 块字节)]。块＝从本条的 \n--- 到下一条之前，逐字节可比。"""
    text = data.decode('utf-8')
    chunks = ENTRY_SPLIT.split(text)
    head, blocks = chunks[0], chunks[1:]
    out = []
    for b in blocks:
        # 块的尾部分隔形态不一：追加写入的是「\n\n---\n」；被编辑过的末条会被裁成只有内容（无尾分隔）
        m = re.match(r'\n---\n\n## ([^\n]+)\n\n(.*?)(?:\n\n---\n?)?$', b, re.S)
        if not m:
            raise Fail('条目块形态不符：' + repr(b[:120]))
        out.append((m.group(1), m.group(2), b.encode('utf-8')))
    return head, out


def dump_entries(tag, data):
    head, es = entries_of(data)
    lines = ['%s：%d 字节 sha=%s；文件头 %r；%d 条' % (tag, len(data), sha(data), head, len(es))]
    for ts, c, blk in es:
        lines.append('   %-29s %-18s 块 %4d 字节 sha=%s' % (ts, c.replace(ZWSP, '<ZWSP>')[:18], len(blk), sha(blk)))
    return '\n'.join(lines), es


def diff_entries(before, after):
    """按时间戳＋内容比对两份条目块；返回 (未变列表, 变化列表)。"""
    b = {(t, c): blk for t, c, blk in before}
    a = {(t, c): blk for t, c, blk in after}
    same, changed = [], []
    for k in b:
        if k in a and a[k] == b[k]:
            same.append(k)
        else:
            changed.append(('变化', k))
    for k in a:
        if k not in b:
            changed.append(('新增', k))
    return same, changed
