# -*- coding: utf-8 -*-
"""TC-023 归档删除（P1 数据安全，只有真机通道）——v1.6.2 发布门槛 §0.3.2 第 3 项补腿，此前没有执行记录。

qa 包全新安装：装 → 过首启引导 → 分享进一条 → 只归档造出一份归档 → 归档管理右滑归档卡 → 取消（不删）
→ 再右滑 → 删除 → 归档列表空态；文件级：adb backup 取字节，删前归档 1 份、删后 0 份，主文件始终 1 条。
用法：python -u -I t023.py install | file <标签> | run | clean"""
import hashlib
import re
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from drv import run as adb_run
from ev import ev, guard_ui, in_app, count_text, entries_ui, share, toasts, wait_toast, run  # noqa
import abk

APK = APK_QA
SRC = SRC_MAIN
SEED = 'TC023_SEED'
NAME_RE = r'^Appendo_\d{8}_\d{6}$'
TS_RE = r'(?m)^## \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}'


def dialog_body():
    """确认框正文字面，从源码取（Kotlin 转义还原）。"""
    als = open(SRC + 'ui/ArchiveListScreen.kt', encoding='utf-8').read()
    m = re.search(r'Text\("(确定要删除归档 .*?)"\)', als)
    check(m is not None, '源码里没找到归档删除确认框正文')
    s = m.group(1)
    out, i = [], 0
    while i < len(s):
        if s[i] == '\\' and i + 1 < len(s):
            out.append({'n': '\n', '"': '"'}.get(s[i + 1], s[i + 1]))
            i += 2
        else:
            out.append(s[i])
            i += 1
    body = ''.join(out)
    check('${archiveToDelete!!.name}' in body, '确认框正文里没有名字占位')
    return body


def toast_received():
    """分享接收回执的字面，从源码取。"""
    mc = open(SRC + 'ui/Microcopy.kt', encoding='utf-8').read()
    m = re.search(r'const val TOAST_RECEIVED = "([^"]+)"', mc)
    check(m is not None, '源码里没找到 TOAST_RECEIVED')
    return m.group(1)


def cards(ns):
    return find(ns, NAME_RE, 'regex')


def swipe_card(ns):
    c = cards(ns)
    check(len(c) == 1, '归档卡应恰好 1 张，实际 %d' % len(c))
    x, y = center(c[0]['box'])
    fg_ok()
    swipe(150, y, 930, y, 250, wait=1.2)
    return c[0]['text']


def install():
    wait_user_idle(60.0, 420.0)
    stop()
    adb_run(['uninstall', PKG], None, 60)  # 万一还在
    r = adb_run(['install', APK], None, 240)
    out = (r.stdout + b' ' + r.stderr).decode('utf-8', 'replace').strip()
    check('Success' in out, '安装失败：%r' % out[:200])
    time.sleep(1.5)
    info = sh("dumpsys package %s | grep -m3 -E 'versionName|firstInstallTime|lastUpdateTime'" % PKG).replace('\n', ' ; ')
    remote = sh('sha256sum %s' % q(sh('pm path %s' % PKG).replace('package:', '').strip())).split()[0]
    local = hashlib.sha256(open(APK, 'rb').read()).hexdigest()
    ev('TC-023 准备：qa 包全新安装（%s）；装机字节与本地 APK %s' % (info, '相同' if remote == local else '不同'))
    check('versionName=1.6.2-qa' in info and remote == local, '装机核对不通过')
    seed()


def seed():
    """全新安装之后的准备①（可重跑）：过首启引导；列表为空才分享进一条。"""
    sh('cmd statusbar collapse')
    wait_user_idle(60.0, 420.0)
    info = sh("dumpsys package %s | grep -m2 -E 'versionName|firstInstallTime'" % PKG).replace('\n', ' ; ')
    ev('TC-023 准备：qa 包已装好（%s）' % info)
    ns, o = launch(wait=3.0)
    in_app()
    if has(ns, '暂不设置'):
        ns = tap('暂不设置')
    n0 = count_text(ns)
    check(n0 in (0, 1), '全新安装过首启引导后应「已收集 0 条」（重跑时允许 1 条）：%r' % n0)
    t = '（种子条目已在，未重复分享）'
    if n0 == 0:
        toasts(reset=True)
        share(SEED)
        t = wait_toast('^' + re.escape(toast_received()) + '$', timeout=8)
        ns, o = launch()
        in_app()
    guard_ui(ns, '已收集 1 条', '归档')
    check(any(SEED in c for _, c in entries_ui(ns)), '列表里没有种子条目')
    ev('TC-023 准备①：首启引导「暂不设置」→ 分享进「%s」，回执 toast「%s」；主列表「已收集 1 条」' % (SEED, t))
    sh('input keyevent HOME')


def make_archive():
    """准备②（只做一次）：主界面「归档」→「只归档，保留列表」，造出一份归档。"""
    sh('cmd statusbar collapse')
    wait_user_idle(60.0, 420.0)
    ns, o = launch(wait=2.5)
    in_app()
    guard_ui(ns, '已收集 1 条', '归档')
    toasts(reset=True)
    ns = tap('归档')
    guard_ui(ns, '将把已收集的 1 条全部备份为归档文件。', '只归档，保留列表')
    tap('只归档，保留列表', settle_after=False)
    t2 = wait_toast('^已归档到 ', timeout=6)
    ns = snap()
    check(count_text(ns) == 1, '只归档后主列表应仍是 1 条：%r' % count_text(ns))
    ev('TC-023 准备②：「归档」→ 二选一框（正文「将把已收集的 1 条全部备份为归档文件。」）→「只归档，保留列表」toast「%s」；主列表仍「已收集 1 条」' % t2)
    sh('input keyevent HOME')


def file(tag):
    sh('cmd statusbar collapse')
    wait_user_idle(60.0, 420.0)
    ns, o = launch(wait=2.5)
    in_app()
    files = abk.backup('t023-' + tag, timeout=90)
    ext = abk.external_files(files)
    arch = sorted(k for k in ext if re.match(r'^ext/(.*/)?Appendo_\d{8}_\d{6}(_\d+)?\.md$', k))
    main = ext.get('ext/Appendo.md')
    check(main is not None, '备份里没有默认主文件')
    n = len(re.findall(TS_RE, main.decode('utf-8', 'replace')))
    ev('TC-023 文件级（%s）：adb backup 里归档件 %d 份；主文件 %d 字节、%d 条、含种子=%s' % (
        tag, len(arch), len(main), n, SEED in main.decode('utf-8', 'replace')))
    return len(arch), n


def run_part():
    sh('cmd statusbar collapse')
    wait_user_idle(60.0, 420.0)
    ns, o = launch(wait=2.5)
    in_app()
    if has(ns, '删除归档'):  # 上一轮中止时留在确认框上：先取消，从干净状态起
        ns = tap('取消')
    if not has(ns, '菜单'):  # 不在主界面（比如停在归档管理）→ 回主界面
        tap('返回')
        ns = snap()
        in_app()
    guard_ui(ns, '已收集 1 条', '菜单')
    ns = tap('菜单')
    guard_ui(ns, '归档管理')
    ns = tap('归档管理')
    in_app()
    check(len(cards(ns)) == 1, '进归档管理应恰好 1 张归档卡：%d' % len(cards(ns)))
    name = cards(ns)[0]['text']
    sub = [n['text'] for n in ns if re.match(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2} · 1 条$', n['text'])]
    check(len(sub) == 1, '归档卡副文案应是「日期 · 1 条」：%r' % sub)
    # 确认框里写的是文件名（带 .md）；卡片标题不带扩展名
    want = dialog_body().replace('${archiveToDelete!!.name}', name + '.md')
    # ① 右滑 → 确认框 → 取消：归档还在
    check(swipe_card(ns) == name, '右滑的不是同一张卡')
    ns = snap()
    guard_ui(ns, '删除归档', '取消')
    got = [n['text'] for n in ns if n['text'].startswith('确定要删除归档')]
    check(got == [want], '确认框正文不对：%r；期望 %r' % (got, [want]))
    shot('t023-delete-dialog')
    tap('取消')
    ns = snap()
    check(len(cards(ns)) == 1 and not has(ns, '删除归档'), '取消后归档卡应还在')
    # ② 右滑 → 删除
    check(swipe_card(ns) == name, '右滑的不是同一张卡')
    ns = snap()
    guard_ui(ns, '删除归档', '删除')
    toasts(reset=True)
    tap('删除', settle_after=False)
    t = wait_toast('^已删除$', timeout=5)
    ns = snap()
    check(not cards(ns), '删除后仍有归档卡：%r' % [c['text'] for c in cards(ns)])
    guard_ui(ns, '暂无归档', '归档文件会显示在这里')
    tap('返回')
    ns = snap()
    in_app()
    guard_ui(ns, '已收集 1 条')
    ev('TC-023 ✅ 归档管理右滑归档卡「%s」→ 确认框「删除归档」正文 %s →「取消」后卡仍在 → 再右滑 →「删除」→ toast「%s」'
       '→ 列表空态「暂无归档」；回主界面仍「已收集 1 条」' % (name, ascii(want), t))
    sh('input keyevent HOME')


def clean():
    stop()
    r = adb_run(['uninstall', PKG], None, 60)
    sh('rm -f /sdcard/appendo-qa-ui.xml')
    sh('input keyevent HOME')
    left = sh('pm list packages | grep -c "%s"' % PKG).strip()
    ev('TC-023 收尾：qa 包卸载 %s；界面树临时文件已删；已发 HOME 回桌面；剩余 appendo 包＝日常包（%s）' % (
        (r.stdout + r.stderr).decode('utf-8', 'replace').strip().replace('\n', ' '),
        '是' if left == '0' else '否，qa 包还在'))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'install':
        run(install)
    elif cmd == 'seed':
        run(seed)
    elif cmd == 'archive':
        run(make_archive)
    elif cmd == 'file':
        run(lambda: file(sys.argv[2]))
    elif cmd == 'run':
        run(run_part)
    elif cmd == 'clean':
        run(clean)
