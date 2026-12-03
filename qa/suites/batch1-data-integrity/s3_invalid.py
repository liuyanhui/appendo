# -*- coding: utf-8 -*-
"""S3：失效态一组（数据文件＝qa.md）。移走＝进入失效，移回＝恢复访问。
A TC-110⑤｜B TC-110①＋TC-012（冷启动）｜C TC-110②｜D TC-124｜E TC-110③｜F TC-110④｜G TC-111⑤"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, entries_ui, card_center, field_text, hide_ime, type_into, clear_field, to_main, run)
from pk import fsha, cfg, sp, recovery_files, open_picker, pick, REMOTE_DIR

QA = 'qa.md'
GONE = 'qa.moved'          # 同目录改名移走（选择器看不到，URI 指向的原路径不存在）
URI = 'content://com.android.externalstorage.documents/document/primary%3ADownload%2Fappendo-qa%2Fqa.md'
QA_ROWS = ['QA_SAF_B', 'QA_DUP', 'QA_DUP', 'QA_SAF_A']
TITLE = '数据文件访问已失效'


def move_away():
    sh('mv %s/%s %s/%s' % (REMOTE_DIR, QA, REMOTE_DIR, GONE))
    check(sh('ls %s' % REMOTE_DIR).split('\n').count(GONE) == 1, '移走失败')


def move_back():
    sh('mv %s/%s %s/%s' % (REMOTE_DIR, GONE, REMOTE_DIR, QA))
    check(fsha(QA)[0] == 'a08c7dda2292699b', '移回后 qa.md 字节不对')


def kill_app():
    pid = sh('pidof %s' % PKG)
    check(pid.isdigit(), '拿不到 qa 进程 pid：' + repr(pid))
    sh('run-as %s kill -9 %s' % (PKG, pid))
    time.sleep(1.5)
    check(not sh('pidof %s' % PKG), '进程没被杀掉')


def texts(ns):
    return [n['text'] for n in ns if n['text']]


def close_invalid_dialog():
    ns = snap()
    if has(ns, TITLE):
        key(4)
        ns = snap()
    check(not has(ns, TITLE), '失效对话框关不掉')
    return ns


def main():
    ns = to_main()
    guard_ui(ns, '已收集 4 条')
    check(cfg() == (True, URI), '起点配置不对：' + repr(cfg()))

    # ---- A. TC-110⑤：多选＋移入流程在途（确认步）→ 进程死亡 → 文件移走 → 重拉
    ns = tap('多选')
    guard_ui(ns, '已选 0 条')
    for c in ('QA_SAF_B', 'QA_SAF_A'):
        x, y = card_center(ns, c, 0)
        tap(xy=(x, y))
        ns = snap()
    guard_ui(ns, '已选 2 条')
    ns = tap('移入')
    guard_ui(ns, '移入主题', 'QA%Topic')
    ns = tap('QA%Topic')
    guard_ui(ns, '~将 2 条移入「QA%Topic」', '移入', '取消')
    key(3)   # HOME
    time.sleep(1.5)
    kill_app()
    move_away()
    ev('TC-110⑤ 前置：多选勾 2 条 → 移入流程走到确认步「将 2 条移入「QA%%Topic」…」→ HOME → kill -9 → `mv qa.md qa.moved` → 重拉' % ())
    pid = sh('pidof %s' % PKG)
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    shot('tc110-5-after')
    dlg_first = has(ns, TITLE)
    if dlg_first:
        ev('重拉后先看到的是失效对话框（覆盖在上面），看不到底下；按返回关闭后再核对')
        ns = close_invalid_dialog()
    t = texts(ns)
    ok = (not has(ns, '退出多选') and not has(ns, '已选 2 条') and not has(ns, '将 2 条移入')
          and has(ns, '自定义目录的数据文件暂时无法访问') and has(ns, '重新选择文件') and has(ns, '回退默认'))
    ev('TC-110⑤ %s 流程在途时进入失效态（进程死亡后文件已移走，带已保存的多选与流程步重拉）：失效对话框%s；关闭后%s多选态（无「退出多选」「已选 2 条」）、'
       '移入确认框%s；内容区＝失效面板「自定义目录的数据文件暂时无法访问」＋「重新选择文件」「回退默认」；界面文本＝%s' % (
           '✅' if ok else '❌', '已弹' if dlg_first else '没弹', '已自动退出' if not has(ns, '退出多选') else '仍在',
           '已关' if not has(ns, '将 2 条移入') else '仍在', t[:8]))
    check(ok, 'TC-110⑤ 不通过')
    check(cfg() == (True, URI), '失效后配置变了')

    # ---- B. TC-110① ＋ TC-012：文件不可访问时冷启动
    stop()
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    shot('tc110-1-dialog')
    body = [x for x in texts(ns) if x.startswith('自定义目录的数据文件暂时无法访问')]
    ok = (has(ns, TITLE) and has(ns, '重选文件') and has(ns, '回退默认') and len(body) == 1 and cfg() == (True, URI))
    ev('TC-110① %s ／ TC-012 %s 文件已移走（`mv qa.md qa.moved`）→ `am force-stop` → 冷启动：弹「%s」＋「重选文件」「回退默认」；正文＝%r；'
       '配置与授权保留（use_saf=true、file_uri 仍是原 URI）——没有静默空列表、没有自动回退；截图 out/tc110-1-dialog.png' % (
           '✅' if ok else '❌', '✅' if ok else '❌', TITLE, body[0][:40] + '…' if body else None))
    check(ok, 'TC-110① 不通过')

    # ---- C. TC-110②：关闭对话框 → 面板
    ns = close_invalid_dialog()
    t = texts(ns)
    ok = (has(ns, '自定义目录的数据文件暂时无法访问') and has(ns, '重新选择文件') and has(ns, '回退默认')
          and not any(x.startswith('已收集') for x in t) and '暂无收集内容' not in t and not has(ns, '多选'))
    ev('TC-110② %s 返回键关闭对话框（关闭＝配置与授权保留）：面板可见「自定义目录的数据文件暂时无法访问」＋「重新选择文件」「回退默认」；'
       '无「已收集 N 条」、无「暂无收集内容」、多选入口隐藏；界面文本＝%s' % ('✅' if ok else '❌', t[:10]))
    shot('tc110-2-panel')
    check(ok, 'TC-110② 不通过')

    # ---- D. TC-124：失效态下四个读类动作
    res = []
    for label in ('复制全部', '分享全部', '归档'):
        toasts(reset=True)
        tap(label)
        tt = wait_toast('.*', timeout=6)
        f = focus()
        ns = snap()
        res.append((label, tt, PKG in f, has(ns, '归档并清空')))
    tap('菜单')
    ns = snap()
    guard_ui(ns, '打开文件')
    toasts(reset=True)
    tap('打开文件')
    tt = wait_toast('.*', timeout=6)
    time.sleep(1.0)
    res.append(('打开文件', tt, PKG in focus(), None))
    ok = all(r[1] == '读取失败' and r[2] and not r[3] for r in res)
    parts = []
    for r0 in res:
        extra = '' if r0[3] is None else ('、开了归档框' if r0[3] else '、没开归档框')
        parts.append('%s → toast「%s」、仍在 qa 包（没拉起别的界面）%s' % (r0[0], r0[1], extra))
    ev('TC-124 %s 失效态下：%s' % ('✅' if ok else '❌', '；'.join(parts)))
    check(ok, 'TC-124 不通过')

    # ---- E. TC-110③：失效态下手动输入并保存
    ns = tap('手动输入')
    guard_ui(ns, '手动输入内容')
    check(field_text(ns) == '', '输入框初值不为空')
    ns = type_into(ns, 'DRAFT_INVALID')
    hide_ime()
    ns = snap()
    check(field_text(ns) == 'DRAFT_INVALID', '打字后内容不对')
    toasts(reset=True)
    ns = tap('保存')
    tt = wait_toast('.*', timeout=6)
    ns = snap()
    shot('tc110-3-after-save')
    ok = (tt == '追加失败' and not has(ns, '手动输入内容') and has(ns, TITLE) and recovery_files() == [])
    ev('TC-110③ %s 失效态下手动输入「DRAFT_INVALID」→ 保存：toast「%s」；输入框%s；失效对话框%s；内部目录恢复件＝%r（没留下 .pending）' % (
        '✅' if ok else '❌', tt, '已收起' if not has(ns, '手动输入内容') else '还开着',
        '重弹' if has(ns, TITLE) else '没重弹', recovery_files()))
    check(ok, 'TC-110③ 不通过')
    ns = close_invalid_dialog()
    ns = tap('手动输入')
    ns = snap()
    got = field_text(ns)
    ev('TC-110③ 草稿：%s 关掉重弹的失效对话框 → 再点「手动输入」：输入框内容＝%r' % ('✅' if got == 'DRAFT_INVALID' else '❌', got))
    check(got == 'DRAFT_INVALID', '草稿没保留')
    hide_ime()
    ns = clear_field(ns)
    ns = tap('取消')
    guard_ui(ns, '自定义目录的数据文件暂时无法访问')

    # ---- F. TC-110④：失效态下恢复访问后回前台
    pid0 = sh('pidof %s' % PKG)
    key(3)   # HOME
    time.sleep(1.5)
    move_back()
    ns, o = launch(wait=3.0)
    in_app()
    pid1 = sh('pidof %s' % PKG)
    rows = [r[1] for r in entries_ui(ns)]
    ok = (pid0 == pid1 and rows == QA_ROWS and not has(ns, TITLE) and not has(ns, '自定义目录的数据文件暂时无法访问'))
    ev('TC-110④ %s 失效态（面板）→ HOME → `mv qa.moved qa.md` 移回（字节仍 a08c7dda2292699b）→ 回到前台：列表恢复＝%s、'
       '「已收集 4 条」、无失效对话框；进程没换（pid %s → %s）＝无需重启' % (
           '✅' if ok else '❌', rows, pid0, pid1))
    check(ok, 'TC-110④ 不通过')

    # ---- G. TC-111⑤：回退默认 → 经菜单选回原文件
    stop()
    move_away()
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    guard_ui(ns, TITLE, '回退默认')
    ns = tap('回退默认')
    rows = [r[1] for r in entries_ui(ns)]
    c0 = cfg()
    ev('失效对话框点「回退默认」：列表＝%s（默认文件内容）；配置＝%r（use_saf=false、file_uri 已清）' % (rows[:3], c0))
    check(c0 == (False, None) and '已收集 5 条' in texts(ns), '回退默认后不对：' + repr((c0, texts(ns)[:6])))
    move_back()
    ns = open_picker()
    ns = pick(QA)
    in_app()
    rows = [r[1] for r in entries_ui(ns)]
    c1 = cfg()
    ev('TC-111⑤ %s 回退默认后经菜单「自定义目录 → 打开已有文件」选回 qa.md：列表＝原文件内容 %s；配置＝%r；qa.md 字节＝%s' % (
        '✅' if (rows == QA_ROWS and c1 == (True, URI)) else '❌', rows, c1[1][-20:], fsha(QA)[0]))
    check(rows == QA_ROWS and c1 == (True, URI), 'TC-111⑤ 不通过')


run(main)
