# -*- coding: utf-8 -*-
"""批次二 S10·S 组（一）：自定义目录（SAF）——TC-111③④⑤／TC-014（切换段）／TC-110①~⑤／TC-012／TC-124／TC-057／TC-126。
批次二重点腿：TC-057（D9 分享入口合流后，回退默认分支的句柄自带写后通知）、TC-110③（失效判定先于取句柄）、
TC-126（启动期读失败不崩溃；initHeader 不通知）。
起点：无——脚本自带复位（默认模式主列表 5 条 D1~D5）。收尾停在默认模式。
用法：python -u -I qa/suites/batch2-refactor/s1_saf_invalid.py [--fresh | --from <腿名> | --restore-only]
断点续跑（约 12 分钟，拆成 13 腿——PLAN）：每过一腿进度立刻落盘（qa/out/b2-progress.json）；手机中途被拿走、拔线、
进程被杀，下次再跑从第一腿没过的接着跑，已过的腿整块跳过（证据行留在证据日志里）。续跑的那一腿先经恢复函数回到它的
起点（to_valid_saf／to_invalid／to_panel／to_tc057／to_after_fallback／to_tc126，自己核对起点，不对就停）；
中途若停在自定义目录上，开头的 ensure_default_mode 先归位。--restore-only 只演练各腿的恢复函数（不记进度）。
全部腿都过了之后再跑：不碰手机，打印一行就退出。"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：common
from common import *  # noqa
from pk import pick, write, read, fsha, cfg, recovery_files, open_picker, REMOTE_DIR  # noqa

QA = 'qa.md'
GONE = 'qa.moved'
EMPTY = 'empty.md'
KEEP = 'Appendo.keep'
URI = 'content://com.android.externalstorage.documents/document/primary%3ADownload%2Fappendo-qa%2Fqa.md'
TS_A, TS_B = '2026-01-01 10:00:00.000', '2026-01-01 10:00:03.000'
QA_ROWS = ['QA_SAF_B', 'QA_DUP', 'QA_DUP', 'QA_SAF_A']
TOPIC = 'B2T'
FALLBACK = 'QA_FALLBACK'
DRAFT = 'DRAFT_INVALID'
DEFAULT_ROWS = [('2026-06-01 07:00:%02d.000' % i, 'D%d' % i) for i in range(1, 6)]
COUNT5 = '已收集 5 条'
COUNT6 = '已收集 6 条'


def ui_contents(ns):
    return [c for _, c in entries_ui(ns)]


def remote_exists(name):
    return sh('if [ -e %s/%s ]; then echo yes; fi' % (REMOTE_DIR, name)).strip() == 'yes'


def mv(a, b):
    sh('mv %s/%s %s/%s' % (REMOTE_DIR, a, REMOTE_DIR, b))


def rm_remote(*names):
    sh('rm -f %s' % ' '.join('%s/%s' % (REMOTE_DIR, n) for n in names))


def start_raw(wait=3.0):
    """只拉起、不读界面树（崩溃时前台不是 qa 包，要用调用方自己的断言报出来）。"""
    o = sh('am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n %s/%s.MainActivity' % (PKG, NS),
           timeout=60)
    time.sleep(wait)
    return o


def wait_picker():
    for _ in range(30):
        time.sleep(0.5)
        if 'documentsui' in focus():
            break
    time.sleep(1.0)
    check('documentsui' in focus(), '选择器没起来')


def pick_file(name):
    """主界面 → 菜单 → 自定义目录 → 打开已有文件 → 选择器选 <name>。返回切换后的主界面快照。"""
    open_picker()
    ns = pick(name)
    in_app()
    time.sleep(0.5)
    return snap()


def close_invalid_dialog():
    ns = snap()
    if has(ns, mc('DLG_SAF_INVALID_TITLE')):
        key(4)
        ns = snap()
    check(not has(ns, mc('DLG_SAF_INVALID_TITLE')), '失效对话框关不掉')
    return ns


def on_panel(ns):
    """失效面板在屏：一句说明＋两个出口，且没有假空态。"""
    t = texts(ns)
    return (has(ns, mc('PANEL_SAF_UNAVAILABLE')) and has(ns, mc('BTN_PICK_FILE'))
            and has(ns, mc('BTN_FALLBACK_DEFAULT')) and not any(x.startswith('已收集') for x in t)
            and '暂无收集内容' not in t)


def ensure_default_mode(label='起点归位：上一轮停在自定义目录'):
    """归回默认模式（可重跑）：若停在自定义目录，先回默认——测试目录整体改名让文件失效 →
    冷启弹失效对话框 →「回退默认」→ 目录改回。"""
    if not cfg()[0]:
        return
    stop()
    sh('rm -rf %s.bak; mv %s %s.bak' % (REMOTE_DIR, REMOTE_DIR, REMOTE_DIR))
    ns, _ = cold_start()
    guard_ui(ns, mc('DLG_SAF_INVALID_TITLE'), mc('BTN_FALLBACK_DEFAULT'))
    tap(mc('BTN_FALLBACK_DEFAULT'))
    time.sleep(1.0)
    sh('mv %s.bak %s' % (REMOTE_DIR, REMOTE_DIR))
    check(cfg() == (False, None), '归位默认模式失败：配置仍是 %r' % (cfg(),))
    ev('%s——测试目录临时改名 → 冷启弹失效对话框 →「回退默认」→ 目录改回' % label)


QA_BYTES = (HEADER + entry(TS_A, 'QA_SAF_A') + entry('2026-01-01 10:00:01.000', 'QA_DUP')
            + entry('2026-01-01 10:00:02.000', 'QA_DUP') + entry(TS_B, 'QA_SAF_B')).encode('utf-8')   # 起点写进 qa.md 的内容


# ---------------- 续跑起点：把状态恢复到各腿起步时的样子（只在断点续跑时调用；连着跑不调） ----------------

def repair_default_file():
    """TC-126 那一腿把 Appendo.md 换成了同名目录、原文件挪到 Appendo.keep；那一腿中途断了，先换回来（默认模式才读得了）。"""
    if ext_exists(KEEP):
        sh('rmdir %s; if [ -e %s ]; then rm -rf %s; fi' % (q(ext(MAIN)), q(ext(MAIN)), q(ext(MAIN))))
        sh('mv %s %s' % (q(ext(KEEP)), q(ext(MAIN))))
        ev('（续跑）上一轮在 TC-126 中途断了：Appendo.md 还是个目录——原文件已换回')


def keep_fallback_in_default():
    """默认模式的主文件＝D1~D5＋一条 FALLBACK（TC-057 回退默认的结局，共 6 条）——TC-111⑤、TC-126 的起点；不是就按这个内容摆好。
    先经 repair_default_file()：TC-126 那一腿中途断了的话，Appendo.md 此刻还是个目录。"""
    repair_default_file()
    rows_ = ents(ext_cat(MAIN))
    if not (len(rows_) == 6 and rows_[-1][1] == FALLBACK):
        ext_put(MAIN, seed_main(DEFAULT_ROWS + [('2026-06-02 07:00:00.000', FALLBACK)]))
        ev('（续跑）默认主文件里不是「D1~D5＋FALLBACK」——按 TC-057 的结局摆好（6 条）')


def to_valid_saf(fresh_default=False):
    at('续跑起点：回到「自定义目录＝qa.md、访问正常」')
    """回到「自定义目录＝qa.md、访问正常、主界面浏览态、已收集 4 条」——选完可写文档之后、进入失效态之前各腿的起点。
    fresh_default＝顺带把默认主文件写回 D1~D5（TC-057 的起点：回退默认后的条目不能已经带着上一次的 FALLBACK）。"""
    repair_default_file()
    if not remote_exists(QA) and remote_exists(GONE):
        mv(GONE, QA)
    want = (sha(QA_BYTES), len(QA_BYTES))
    if not remote_exists(QA) or fsha(QA) != want:
        check(not remote_exists(GONE) or fsha(GONE) != want, '续跑：qa.md 与 qa.moved 的字节都不是起点那份：%r／%r' % (
            fsha(QA) if remote_exists(QA) else None, fsha(GONE) if remote_exists(GONE) else None))
        write(QA, QA_BYTES)
        ev('（续跑）测试目录里的 qa.md 不在或字节不是起点那份——按起点配方重写')
    if not remote_exists(EMPTY) or fsha(EMPTY) != (sha(b''), 0):
        write(EMPTY, '')   # TC-014 切换段那一腿被中断在选了它之后：应用已给它补过文件头——写回 0 字节
        ev('（续跑）empty.md 不是 0 字节——重写')
    if fresh_default:
        ext_put(MAIN, seed_main(DEFAULT_ROWS))
    if cfg() != (True, URI):
        ensure_default_mode()
    stop()
    ensure_main()
    if cfg() != (True, URI):
        pick_file(QA)
    ns = snap()
    check(ui_contents(ns) == QA_ROWS and count_text(ns) == 4 and cfg() == (True, URI),
          '续跑：没回到「自定义目录＝qa.md、已收集 4 条」：列表＝%r 配置＝%r' % (ui_contents(ns), cfg()))
    return ns


def to_invalid():
    at('续跑起点：qa.md 移走、失效对话框在')
    """回到「qa.md 被移走、应用在失效态、失效对话框盖在上面」——TC-110①／TC-012、TC-110② 的起点。"""
    to_valid_saf()
    stop()
    mv(QA, GONE)
    ns, _ = cold_start()
    guard_ui(ns, mc('DLG_SAF_INVALID_TITLE'), mc('BTN_RESELECT_FILE'), mc('BTN_FALLBACK_DEFAULT'))
    return ns


def to_panel():
    """回到「qa.md 被移走、失效对话框已关、内容区是失效面板」——TC-124、TC-110③、TC-110④ 的起点。"""
    ns = to_invalid()
    ns = close_invalid_dialog()
    check(on_panel(ns), '续跑：关掉失效对话框后不是失效面板：%r' % texts(ns)[:8])
    return ns


def to_panel_no_draft():
    """TC-110③ 的起点：to_panel()＋「手动输入」的输入框是空的——那一腿被中断在打字之后的话草稿可能还留着：
    先点开看，不是空的就清掉再取消（与那一腿自己的收尾同一串动作）。"""
    ns = to_panel()
    ns = tap('手动输入')
    guard_ui(ns, mc('DLG_INPUT_TITLE'))
    if field_text(ns) != '':
        ev('（续跑）「手动输入」里还留着上一轮的草稿 %r——已清空' % field_text(ns))
        ns = clear_field(ns)
    ns = tap(mc('BTN_CANCEL'))
    check(on_panel(ns), '续跑：取消后没回到失效面板：%r' % (texts(ns)[:8],))
    return ns


def to_tc057():
    to_valid_saf(fresh_default=True)


def to_after_fallback():
    at('续跑起点：刚回退默认')
    """回到「刚回退默认」的局面——TC-111⑤ 的起点：qa.md 已移走、配置已是默认、默认主文件 D1~D5＋FALLBACK。
    （连着跑时这个回退是 TC-057 的分享路径做的；这里经失效对话框的「回退默认」摆出同一局面。）"""
    to_valid_saf()
    keep_fallback_in_default()
    stop()
    mv(QA, GONE)
    ns, _ = cold_start()
    guard_ui(ns, mc('DLG_SAF_INVALID_TITLE'), mc('BTN_FALLBACK_DEFAULT'))
    ns = tap(mc('BTN_FALLBACK_DEFAULT'))
    time.sleep(1.0)
    ns = snap()
    check(cfg() == (False, None) and count_text(ns) == 6, '续跑：回退默认后不对：配置＝%r 计数＝%r' % (cfg(), count_text(ns)))
    return ns


def to_tc126():
    """TC-126 的起点：自定义目录＝qa.md（访问正常）；默认主文件 D1~D5＋FALLBACK（那一腿自己回退默认后要看到 6 条）。"""
    keep_fallback_in_default()
    to_valid_saf()


PLAN = [
    ('起点·复位与前置', None),
    ('TC-111③·选可写文档', to_valid_saf),
    ('TC-111④·重选当前文件', to_valid_saf),
    ('TC-014·切换段', to_valid_saf),
    ('TC-110⑤·流程在途进入失效态', to_valid_saf),
    ('TC-110①＋TC-012·冷启动', to_invalid),
    ('TC-110②·关闭对话框', to_invalid),
    ('TC-124·四个读类动作', to_panel),
    ('TC-110③·手动输入保存', to_panel_no_draft),
    ('TC-110④·恢复访问回前台', to_panel),
    ('TC-057·分享回退默认', to_tc057),
    ('TC-111⑤·选回原文件', to_after_fallback),
    ('TC-126·启动期读失败', to_tc126),
]



def main():
    src_pin(('ui/MainScreen.kt', '"手动输入"'), ('ui/MainScreen.kt', 'Text("复制全部"'),
            ('ui/MainScreen.kt', 'Text("分享全部"'), ('ui/MainScreen.kt', '"暂无收集内容"'),
            ('ui/MainScreen.kt', '"已收集 $entryCount 条"'), ('ui/MainScreen.kt', '"选择存储位置"'),
            ('ui/MainScreen.kt', 'Text("暂不设置")'), ('ui/MainScreen.kt', 'contentDescription = "多选"'),
            ('ui/MainScreen.kt', 'contentDescription = "菜单"'), ('ui/MainScreen.kt', 'contentDescription = "主题"'),
            ('ui/TopicListScreen.kt', 'contentDescription = "新建主题"'), ('ui/TopicListScreen.kt', 'contentDescription = "返回"'))
    title = mc('DLG_SAF_INVALID_TITLE')
    read_failed = mc('TOAST_READ_FAILED')
    wait_idle()
    expect_build()
    ensure_default_mode()

    b = (sha(QA_BYTES), len(QA_BYTES))   # 写进 qa.md 的字节（pk.write 回读核对过）——各腿共用，续跑时也拿得到
    g0 = b
    L = Legs('s1_saf_invalid', PLAN)
    if L.drill:
        L.run_drill()
        ensure_default_mode('（演练）s1_saf_invalid 收尾归位：最后一腿的起点停在自定义目录')
        return

    if L.need('起点·复位与前置'):
        # ---- 起点与前置
        ns = reset_default(DEFAULT_ROWS)
        guard_ui(ns, COUNT5)
        check(len(ents(ext_cat(MAIN))) == 5, '起点主文件不是 5 条：%d' % len(ents(ext_cat(MAIN))))
        ev('S 起点：复位后默认模式主列表「%s」（D1~D5；文件级 5 条）；恢复件＝%r' % (COUNT5, recovery_files()))
        sh('mkdir -p %s' % REMOTE_DIR)
        write(QA, QA_BYTES)
        write(EMPTY, '')
        rm_remote(GONE, 'qa.md.bak')
        ev('S 前置：/sdcard/Download/appendo-qa/ 推入 qa.md（4 条：QA_SAF_A、QA_DUP×2、QA_SAF_B）与 empty.md（0 字节）')
        ns = tap('主题')
        ns = tap('新建主题')
        guard_ui(ns, mc('DLG_NEW_TOPIC_TITLE'))
        ns = type_into(ns, TOPIC)
        hide_ime()
        mark()
        ns = tap(mc('BTN_CREATE_TOPIC'))
        t = wait_toast('.*', timeout=5)
        ns = snap()
        check(t == mc('TOAST_TOPIC_CREATED') and has(ns, TOPIC), '建主题不对：toast=%r 界面＝%r' % (t, texts(ns)[:8]))
        ev('S 前置：主题页新建空主题「%s」（toast「%s」）' % (TOPIC, t))
        ns = tap('返回')
        guard_ui(ns, COUNT5)
        L.passed('起点·复位与前置')

    if L.need('TC-111③·选可写文档'):
        # ---- 1. TC-111③ 选可写文档
        ns = snap()
        guard_ui(ns, COUNT5, '菜单')
        ns = tap('菜单')
        ns = tap(mc('MENU_CUSTOM_DIR'))
        ns = snap()
        got = rows(ns)
        shot('b2-111-chooser')
        tail = sorted([mc('BTN_OPEN_EXISTING_FILE'), mc('BTN_CREATE_NEW_FILE'), mc('BTN_CANCEL')])
        check(len(got) == 5 and got[:2] == [mc('MENU_CUSTOM_DIR'), mc('DLG_STORAGE_CHOOSER_BODY')]
              and sorted(got[2:]) == tail, '自定义目录二选一框不对：%r' % (got,))
        ev('TC-111 前置：菜单 →「自定义目录」→ 二选一框（自上而下；同排按钮按界面树顺序）＝%s' % (got,))
        tap(mc('BTN_OPEN_EXISTING_FILE'))
        wait_picker()
        ns = pick(QA)
        in_app()
        time.sleep(0.5)
        ns = snap()
        lst = ui_contents(ns)
        c = cfg()
        check(lst == QA_ROWS and count_text(ns) == 4 and fsha(QA) == b and c == (True, URI),
              'TC-111③ 不对：列表＝%r 计数＝%r 字节一致＝%s 配置＝%r' % (lst, count_text(ns), fsha(QA) == b, c))
        shot('b2-111-3')
        ev('TC-111③ ✅ 选 qa.md：列表＝%s、「已收集 4 条」；qa.md 切换前后字节一致（%s，%d 字节）；配置＝自定义目录＋原 URI'
           % (lst, b[0], b[1]))
        L.passed('TC-111③·选可写文档')

    if L.need('TC-111④·重选当前文件'):
        # ---- 2. TC-111④ 重选当前同一文件
        c0, r0 = cfg(), recovery_files()
        ns = pick_file(QA)
        a, c1 = fsha(QA), cfg()
        lst = ui_contents(ns)
        check(a == b and c0 == c1 and lst == QA_ROWS and count_text(ns) == 4 and recovery_files() == r0 == [],
              'TC-111④ 不对：字节 %s→%s 配置 %r→%r 列表＝%r 恢复件＝%r' % (b[0], a[0], c0, c1, lst, recovery_files()))
        ev('TC-111④ ✅ 重选当前文件 qa.md：前后字节一致（%s／%s，%d 字节）；配置不变；列表仍＝%s；内部目录恢复件＝%r'
           % (b[0], a[0], a[1], lst, recovery_files()))
        L.passed('TC-111④·重选当前文件')

    if L.need('TC-014·切换段'):
        # ---- 3. TC-014 切换段：切到空文件显示空态
        at('选空文件 empty.md')
        ns = pick_file(EMPTY)
        t = texts(ns)
        e = read(EMPTY)
        check(count_text(ns) == 0 and has(ns, '暂无收集内容') and not any(x.startswith('QA_') for x in t)
              and e == HEADER.encode('utf-8'),
              'TC-014 切换段不对：计数＝%r 界面＝%r empty.md＝%r' % (count_text(ns), t[:8], e[:40]))
        shot('b2-014-empty')
        ev('TC-014 ✅ 切换段：选空文件 empty.md（0 字节）→「已收集 0 条」＋空态「暂无收集内容」，没有上一个文件的条目；'
           'empty.md 被应用补成文件头（%d 字节）' % len(e))
        at('切回 qa.md')
        ns = pick_file(QA)
        lst = ui_contents(ns)
        check(lst == QA_ROWS and count_text(ns) == 4 and fsha(QA) == b, '切回 qa.md 后不对：%r' % (lst,))
        ev('TC-014 ✅ 切回 qa.md：列表如实恢复＝%s，qa.md 字节仍＝%s。只读文档在本机造不出（共享存储经 FUSE 忽略 chmod）'
           '——TC-111①② 由 JVM 覆盖' % (lst, b[0]))
        L.passed('TC-014·切换段')

    if L.need('TC-110⑤·流程在途进入失效态'):
        # ---- 4. TC-110⑤ 移入流程在途时进入失效态
        ns = tap('多选')
        guard_ui(ns, mc('topBarSelectedCount', count=0))
        for content in ('QA_SAF_B', 'QA_SAF_A'):
            ns = select(ns, content)
        guard_ui(ns, mc('topBarSelectedCount', count=2))
        ns = tap(mc('BTN_MOVE_IN'))
        guard_ui(ns, mc('DLG_MOVE_TITLE'), TOPIC)
        ns = tap(TOPIC)
        confirm_body = mc('dlgMoveConfirmBody', n=2, topic=TOPIC)
        guard_ui(ns, confirm_body)
        at('多选已走到确认步；杀进程、移走 qa.md')
        home()
        time.sleep(1.5)
        kill_app()
        mv(QA, GONE)
        at('重拉核对')
        ns, _ = cold_start()
        dlg_first = has(ns, title)
        if dlg_first:
            ev('TC-110⑤ 重拉后先看到的是失效对话框（盖在上面），按返回关闭后再核对')
            ns = close_invalid_dialog()
        t = texts(ns)
        ok = (not has(ns, '退出多选') and not has(ns, mc('topBarSelectedCount', count=2)) and confirm_body not in t
              and on_panel(ns) and cfg() == (True, URI))
        shot('b2-110-5')
        ev('TC-110⑤ %s 流程在途时进入失效态（多选 2 条走到确认步 → HOME → kill -9 → qa.md 移走 → 带已保存状态重拉）：'
           '失效对话框%s；关闭后已退出多选（无「退出多选」「已选 2 条」）、移入确认框已关；内容区＝失效面板'
           '「%s」＋「%s」「%s」；配置与授权不变；界面文字＝%s' % (
               '✅' if ok else '❌', '已弹' if dlg_first else '没弹', mc('PANEL_SAF_UNAVAILABLE'),
               mc('BTN_PICK_FILE'), mc('BTN_FALLBACK_DEFAULT'), t[:8]))
        check(ok, 'TC-110⑤ 不通过')
        L.passed('TC-110⑤·流程在途进入失效态')

    if L.need('TC-110①＋TC-012·冷启动'):
        # ---- 5. TC-110① ＋ TC-012 冷启动
        stop()
        at('冷启动看失效对话框')
        ns, _ = cold_start()
        body = [x for x in texts(ns) if x.startswith(mc('DLG_SAF_INVALID_BODY')[:12])]
        held = sh('dumpsys activity permissions | grep -c appendo-qa').strip()
        ok = (has(ns, title) and has(ns, mc('BTN_RESELECT_FILE')) and has(ns, mc('BTN_FALLBACK_DEFAULT'))
              and body == [mc('DLG_SAF_INVALID_BODY')] and cfg() == (True, URI))
        shot('b2-110-1')
        ev('TC-110① %s ／ TC-012 %s 文件已移走 → force-stop → 冷启动：弹「%s」＋「%s」「%s」；正文与源码逐字相同＝%s；'
           '配置与授权保留（use_saf=true、file_uri 仍是原 URI；持久化授权行＝%s）——没有静默空列表、没有自动回退' % (
               '✅' if ok else '❌', '✅' if ok else '❌', title, mc('BTN_RESELECT_FILE'), mc('BTN_FALLBACK_DEFAULT'),
               body == [mc('DLG_SAF_INVALID_BODY')], held))
        check(ok, 'TC-110①／TC-012 不通过')
        L.passed('TC-110①＋TC-012·冷启动')

    if L.need('TC-110②·关闭对话框'):
        # ---- 6. TC-110② 关闭对话框 → 面板
        at('关对话框看面板')
        ns = close_invalid_dialog()
        t = texts(ns)
        ok = on_panel(ns) and not has(ns, '多选')
        shot('b2-110-2')
        ev('TC-110② %s 返回键关闭对话框（关闭＝配置与授权保留）：面板可见；无「已收集 N 条」、无「暂无收集内容」、多选入口隐藏；'
           '界面文字＝%s' % ('✅' if ok else '❌', t[:10]))
        check(ok, 'TC-110② 不通过')
        L.passed('TC-110②·关闭对话框')

    if L.need('TC-124·四个读类动作'):
        # ---- 7. TC-124 失效态下四个读类动作
        res = []
        for label in ('复制全部', '分享全部', mc('BTN_CELL_ARCHIVE')):
            at('读类动作：%s' % label)
            mark()
            tap(label, settle_after=False)
            tt = wait_toast('.*', timeout=6)
            f = focus()
            ns = snap()
            res.append((label, tt, PKG in f, has(ns, mc('BTN_ARCHIVE_AND_CLEAR'))))
        tap('菜单')
        ns = snap()
        guard_ui(ns, mc('MENU_OPEN_FILE'))
        at('读类动作：打开文件')
        mark()
        tap(mc('MENU_OPEN_FILE'), settle_after=False)
        tt = wait_toast('.*', timeout=6)
        time.sleep(1.0)
        res.append((mc('MENU_OPEN_FILE'), tt, PKG in focus(), None))
        ok = all(r0[1] == read_failed and r0[2] and not r0[3] for r0 in res)
        parts = []
        for r0 in res:
            extra = '' if r0[3] is None else ('、开了归档框' if r0[3] else '、没开归档框')
            parts.append('%s → toast「%s」、前台仍是 qa 包（没拉起别的界面）%s' % (r0[0], r0[1], extra))
        ev('TC-124 %s 失效态下：%s' % ('✅' if ok else '❌', '；'.join(parts)))
        check(ok, 'TC-124 不通过')
        L.passed('TC-124·四个读类动作')

    if L.need('TC-110③·手动输入保存'):
        # ---- 8. TC-110③ 失效态下手动输入并保存
        ns = snap()
        guard_ui(ns, mc('PANEL_SAF_UNAVAILABLE'), '手动输入')
        ns = tap('手动输入')
        guard_ui(ns, mc('DLG_INPUT_TITLE'))
        check(field_text(ns) == '', '输入框初值不为空：%r' % (field_text(ns),))
        ns = type_into(ns, DRAFT)
        hide_ime()
        ns = snap()
        check(field_text(ns) == DRAFT, '打字后内容不对：%r' % (field_text(ns),))
        at('失效态下保存')
        mark()
        ns = tap(mc('BTN_SAVE'))
        tt = wait_toast('.*', timeout=6)
        ns = snap()
        ok = (tt == mc('TOAST_APPEND_FAILED') and not has(ns, mc('DLG_INPUT_TITLE')) and has(ns, title)
              and recovery_files() == [])
        shot('b2-110-3')
        ev('TC-110③ %s 失效态下手动输入「%s」→ 保存：toast「%s」；输入框%s；失效对话框%s；内部目录恢复件＝%r（没留下 .pending）' % (
            '✅' if ok else '❌', DRAFT, tt, '已收起' if not has(ns, mc('DLG_INPUT_TITLE')) else '还开着',
            '重弹' if has(ns, title) else '没重弹', recovery_files()))
        check(ok, 'TC-110③ 不通过')
        at('草稿保留')
        ns = close_invalid_dialog()
        ns = tap('手动输入')
        ns = snap()
        got_draft = field_text(ns)
        check(got_draft == DRAFT, '草稿没保留：%r' % (got_draft,))
        ev('TC-110③ ✅ 草稿保留：关掉重弹的失效对话框 → 再点「手动输入」：输入框内容＝%r' % (got_draft,))
        ns = clear_field(ns)
        ns = tap(mc('BTN_CANCEL'))
        check(on_panel(ns), '取消后没回到失效面板：%r' % (texts(ns)[:8],))
        L.passed('TC-110③·手动输入保存')

    if L.need('TC-110④·恢复访问回前台'):
        # ---- 9. TC-110④ 失效态下恢复访问后回前台
        pid0 = sh('pidof %s' % PKG)
        home()
        time.sleep(1.5)
        mv(GONE, QA)
        at('恢复访问后回前台')
        ns, _ = cold_start()
        pid1 = sh('pidof %s' % PKG)
        lst = ui_contents(ns)
        ok = (pid0 == pid1 and lst == QA_ROWS and count_text(ns) == 4 and not has(ns, title)
              and not has(ns, mc('PANEL_SAF_UNAVAILABLE')))
        ev('TC-110④ %s 失效态（面板）→ HOME → qa.moved 移回（字节仍 %s）→ 回到前台：列表恢复＝%s、「已收集 4 条」、'
           '无失效对话框与面板；进程没换（pid %s → %s）＝无需重启' % (
               '✅' if ok else '❌', fsha(QA)[0], lst, pid0, pid1))
        check(ok, 'TC-110④ 不通过')
        L.passed('TC-110④·恢复访问回前台')

    if L.need('TC-057·分享回退默认'):
        # ---- 10. TC-057 分享遇 SAF 失效回退默认文件（D9：回退分支的句柄自带通知）
        check(cfg() == (True, URI), 'TC-057 起点≠自定义目录： %r' % (cfg(),))
        home()
        time.sleep(1.5)
        mv(QA, GONE)
        kb = mtime_key()
        at('qa.md 移走后分享')
        mark()
        share(FALLBACK)
        tt = wait_toast('.*', timeout=10)
        time.sleep(1.0)
        ka, c = mtime_key(), cfg()
        g = fsha(GONE)
        main_bytes = ext_cat(MAIN)
        me = ents(main_bytes)
        ok = (tt == mc('TOAST_APPENDED_TO_DEFAULT') and ka is not None and ka != kb and c == (False, None) and g == g0
              and len(me) == 6 and me[-1][1] == FALLBACK)
        shot('b2-057')
        ev('TC-057 前置：自定义目录＝qa.md（主界面显示其 4 条）→ HOME → qa.md 移走 → 分享文本「%s」给 qa 包' % FALLBACK)
        ev('TC-057 %s 分享回执 toast＝「%s」；之后配置＝%r（已回默认）；qa.moved 字节＝%s（%d 字节，与移走前相同＝新条目没写进原文件）；'
           '默认文件 %d 条、末条＝%s；刷新键由句柄 onWritten 自动触碰（%s → %s）——D9 合流后回退分支不再是无通知句柄' % (
               '✅' if ok else '❌', tt, c, g[0], g[1], len(me), me[-1][1], kb, ka))
        check(ok, 'TC-057 不通过')
        at('回主界面看列表')
        t0 = time.time()
        ensure_app()
        for _ in range(24):
            ns = snap()
            if count_text(ns) == 6:
                break
            time.sleep(0.5)
        lst = ui_contents(ns)
        ok = (count_text(ns) == 6 and lst and lst[0] == FALLBACK and not has(ns, title)
              and not has(ns, mc('PANEL_SAF_UNAVAILABLE')))
        ev('TC-057 %s 回主界面（应用未被重启，靠 2 秒轮询）：%.1f 秒内列表如实显示默认文件内容（%d 条，顶部＝%s），'
           '不弹失效对话框；界面文字＝%s' % ('✅' if ok else '❌', time.time() - t0, len(lst), lst[0] if lst else None,
                                      texts(ns)[:9]))
        check(ok, 'TC-057 回主界面的列表不对')
        L.passed('TC-057·分享回退默认')

    if L.need('TC-111⑤·选回原文件'):
        # ---- 11. TC-111⑤ 回退默认后经菜单选回原文件
        mv(GONE, QA)
        at('经菜单选回 qa.md')
        ns = pick_file(QA)
        lst = ui_contents(ns)
        c = cfg()
        check(lst == QA_ROWS and count_text(ns) == 4 and c == (True, URI) and fsha(QA) == g0,
              'TC-111⑤ 不对：列表＝%r 配置＝%r' % (lst, c))
        ev('TC-111⑤ ✅ 回退默认后经菜单「自定义目录 → 打开已有文件」选回 qa.md：列表＝原文件内容 %s；配置＝%r；qa.md 字节＝%s'
           % (lst, (c[0], c[1][-14:]), fsha(QA)[0]))
        L.passed('TC-111⑤·选回原文件')

    if L.need('TC-126·启动期读失败'):
        # ---- 12. TC-126 启动期读失败不崩溃（真机增强腿）
        stop()
        mv(QA, GONE)
        at('移走 qa.md 冷启、回退默认')
        ns, _ = cold_start()
        guard_ui(ns, title, mc('BTN_FALLBACK_DEFAULT'))
        ns = tap(mc('BTN_FALLBACK_DEFAULT'))
        time.sleep(1.0)
        ns = snap()
        check(cfg() == (False, None) and count_text(ns) == 6, '回退默认后不对：配置＝%r 计数＝%r' % (cfg(), count_text(ns)))
        ev('TC-126 前置：qa.md 移走 → 冷启弹失效对话框 →「回退默认」：配置＝默认；主列表「%s」' % COUNT6)
        keep = ext_cat(MAIN)
        at('把 Appendo.md 换成同名目录后冷启动')
        stop()
        sh('mv %s %s' % (q(ext(MAIN)), q(ext(KEEP))))
        sh('mkdir %s' % q(ext(MAIN)))   # 名为 Appendo.md 的「目录」：exists() 为真、读不了
        t0 = sh("date '+%m-%d %H:%M:%S.000'")
        start_raw()
        alive = sh('pidof %s' % PKG)
        f = focus()
        check(alive.isdigit() and PKG in f, 'TC-126 启动后进程不在或前台不是 qa 包：pid＝%r 前台＝%s' % (alive, f.strip()[:80]))
        ns = snap()
        guide = has(ns, '选择存储位置')
        if guide:
            ns = tap('暂不设置')
        t = texts(ns)
        fat = sh("logcat -d -v time -T '%s' | grep -E 'FATAL EXCEPTION|AndroidRuntime.*%s'" % (t0, PKG))
        n_fat = len([l for l in fat.splitlines() if l.strip()])
        ok = (has(ns, mc('PANEL_READ_FAILED')) and has(ns, mc('BTN_RETRY')) and not any(x.startswith('已收集') for x in t)
              and '暂无收集内容' not in t and n_fat == 0)
        shot('b2-126')
        ev('TC-126 %s 默认模式下数据文件读不了（把 Appendo.md 换成同名目录）→ 冷启动：不闪退（进程在、前台是 qa 包）；'
           '主界面显示「%s」与「%s」；无「已收集」「暂无收集内容」；启动以来 FATAL／AndroidRuntime 行 %d 条%s' % (
               '✅' if ok else '❌', mc('PANEL_READ_FAILED'), mc('BTN_RETRY'), n_fat,
               '；首启引导框同时在屏（读不到文件按首启处置），点「暂不设置」后见面板' if guide else ''))
        check(ok, 'TC-126 不通过')
        ev('TC-126 口径说明：建不出文件（外部存储不可写／已满）在真机上造不出，由 JVM FileBasedMarkdownFileIntegrityTest 覆盖；'
           '本腿构造的是「文件在、读不了」')
        at('换回原文件、重拉')
        stop()
        sh('rmdir %s; if [ -e %s ]; then rm -rf %s; fi' % (q(ext(MAIN)), q(ext(MAIN)), q(ext(MAIN))))
        sh('mv %s %s' % (q(ext(KEEP)), q(ext(MAIN))))
        ns, _ = cold_start()
        ns = dismiss_guide(ns)
        check(count_text(ns) == 6 and ext_cat(MAIN) == keep, 'TC-126 恢复后不对：计数＝%r' % (count_text(ns),))
        ev('TC-126 恢复：目录移除、原文件放回 → 重拉「%s」，文件字节与构造前相同' % COUNT6)
        # ---- 收尾
        at('收尾')
        rm_remote(GONE, EMPTY, 'qa.md.bak')
        check(not ext_exists(KEEP), '收尾：Appendo.keep 还在')
        ns = ensure_main()
        ev('S 组（一）结束：配置＝%r（默认模式）；主列表「已收集 %s 条」；恢复件＝%r；测试目录保留 qa.md 供软恢复段使用' % (
            cfg(), count_text(ns), recovery_files()))
        L.passed('TC-126·启动期读失败')
    L.finish()

run_b2(main, night=True)
