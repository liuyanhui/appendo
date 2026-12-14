# -*- coding: utf-8 -*-
"""批次二 S10·Δ2 对照：移出「目标已写全、源删除失败」之后，回到主列表能不能马上看到移出的条目。
同一份步骤分别装重构前（main@befbbea＝v1.6.2 代码）与重构后（batch2-refactor）的 qa 包各跑一遍，对照刷新键与界面读数。
设计 §11 Δ2 记的是「重构前回到主界面看不到刚移出的条目，要等下一次写入或冷启动」——这里拿真机证据核对这句话。
用法：python -u -I qa/suites/batch2-refactor/d2_move_out_ab.py <old|new>"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：common
from common import *  # noqa
from common import mc  # noqa

LABEL = sys.argv[1] if len(sys.argv) > 1 else '?'
TOPIC = 'ABFail'
SEED = [('2026-07-01 09:00:%02d.000' % i, 'A%d' % i) for i in range(1, 7)]
PAIR = [('2026-07-02 10:00:00.000', 'F3'), ('2026-07-02 10:00:01.000', 'F4')]


def multi_select(contents):
    ns = tap('多选')
    guard_ui(ns, mc('topBarSelectedCount', count=0))
    for i, c in enumerate(contents, 1):
        ns = select(ns, c)
        guard_ui(ns, mc('topBarSelectedCount', count=i))
    return ns


def ws_wait(name, n):
    for _ in range(10):
        in_app()
        ns = snap()
        if has(ns, name) and ws_count(ns) == n:
            return ns
        time.sleep(0.5)
    raise Fail('工作区「%s」没到 %d 条：%r' % (name, n, texts(ns)[:10]))


def chmod(mode):
    runas('chmod %s files/topics' % mode)
    ls = runas('ls -ld files/topics').split()[0]
    check(ls == ('dr-x------' if mode == '500' else 'drwx------'), 'chmod %s 没生效：%r' % (mode, ls))


def move_out(contents):
    """发起移出，返回 (toast, 点确认前后的刷新键)。"""
    ns = multi_select(contents)
    ns = tap(mc('BTN_MOVE_OUT'))
    guard_ui(ns, mc('BTN_MOVE_OUT'), mc('dlgMoveOutConfirmBody', n=len(contents)))
    kb = mtime_key()
    mark()
    tap_lowest(mc('BTN_MOVE_OUT'))
    return wait_toast('.*', timeout=8), kb, mtime_key()


def main():
    check(LABEL in ('old', 'new'), '用法：d2_move_out_ab.py <old|new>')
    expect_build(OLD_SHA16 if LABEL == 'old' else B2_SHA16, '重构前包' if LABEL == 'old' else '批次二包')
    expect_default_mode()
    wait_idle()
    ns = reset_default(SEED)
    guard_ui(ns, '已收集 6 条')
    int_put('topics/%s.md' % TOPIC, seed_main(PAIR))
    info = sh("dumpsys package %s | grep -m2 -E 'versionName|lastUpdateTime'" % PKG).replace('\n', ' ; ')
    apk = sh('sha256sum %s' % q(sh('pm path %s' % PKG).replace('package:', '').strip())).split()[0][:16]
    ev('Δ2 对照［%s］：装机＝%s；APK sha256 前 16 位 %s；起点主列表「已收集 6 条」（A1~A6）；内部主题「%s」2 条（F3、F4）' % (
        LABEL, info, apk, TOPIC))
    try:
        chmod('500')
        m_pre = ext_cat(MAIN)
        ns = tap('主题')
        ns = tap(TOPIC)
        ns = ws_wait(TOPIC, 2)
        t, kb, kf = move_out(('F3', 'F4'))
        ns = snap()
        r = rows(ns)
        check(t == mc('TOAST_MOVE_OUT_FAILED') and r[:2] == [mc('BTN_MOVE_OUT'), mc('dlgMoveOutConfirmBody', n=2)]
              and sorted(r[2:]) == sorted([mc('BTN_CANCEL'), mc('BTN_RETRY')]), '失败态不对：toast %r、%r' % (t, r))
        m_fail = ext_cat(MAIN)
        got = ext_cat(MAIN) == appended(m_pre, *PAIR)
        check(got, '主文件不是「原样在前＋F3、F4」：%r' % ents(m_fail)[-3:])
        ev('Δ2［%s］失败态：toast「%s」；对话框保持、确认钮为「重试」；此刻主文件已含 F3、F4（目标已写全）；刷新键 %s → %s（%s）' % (
            LABEL, t, kb, kf, '被触碰' if kf != kb else '未被触碰'))
        shot('b2-d2-%s-failed' % LABEL)
        # 失败态下按返回回到主列表：关框 → 退多选 → 主题页 → 主列表，逐次取快照看第一眼与随后的变化
        key(4)
        ns = snap()
        check(has(ns, '退出多选') and not has(ns, mc('BTN_RETRY')), '按返回一次后应关框留多选：%r' % texts(ns)[:8])
        key(4)
        t0 = time.time()
        tap('返回', settle_after=False)
        time.sleep(0.6)
        tap('返回', settle_after=False)
        samples = []
        for _ in range(14):
            try:
                s = parse(dump())
                samples.append((round(time.time() - t0, 1), count_text(s), len(entry_boxes(s, 'F3')), len(entry_boxes(s, 'F4'))))
            except Fail as ex:
                samples.append((round(time.time() - t0, 1), 'x', str(ex)[:30]))
            time.sleep(0.25)
        ns = snap()
        in_app()
        # 这一步是量读数、不是判据：两版各自「看到了什么」如实记（设计 §11 Δ2 说重构前看不到——拿它对照）
        seen = (count_text(ns) == 8 and len(entry_boxes(ns, 'F3')) == 1 and len(entry_boxes(ns, 'F4')) == 1)
        ever = [s for s in samples[1:] if len(s) == 4 and s[1] == 8 and s[2] == 1 and s[3] == 1]
        ev('Δ2［%s］失败态下按返回回到主列表：第一眼（离开工作区 %.1f 秒）＝「已收集 %s 条」、F3 %s 处、F4 %s 处；'
           '其后约 7 秒内各次读数（秒, 计数, F3, F4）＝%s' % (LABEL, samples[0][0], samples[0][1], samples[0][2], samples[0][3], samples[1:]))
        ev('Δ2［%s］读数结论：%s' % (
            LABEL, '第一眼即见移出的 F3、F4（「已收集 8 条」、各 1 条）' if seen else (
                '回主列表后 7 秒内出现过「已收集 8 条」（首现于第 %.1f 秒）' % ever[0][0] if ever else
                '回主列表后 7 秒内一直没出现移出的条目（末次读数 %s；文件里 F3、F4 共 %d 处）' % (
                    samples[-1][1:], len(ents(ext_cat(MAIN))) - len(ents(m_pre))))))
        shot('b2-d2-%s-main' % LABEL)
    finally:
        runas('chmod 700 files/topics')
    # 收尾收敛：重新移出一次（两版都如此），别把「两边都有」的状态留给后面的组
    ensure_main()
    dismiss_guide()
    ns = to_main()
    ns = tap('主题')
    ns = tap(TOPIC)
    ns = ws_wait(TOPIC, 2)
    t, kb, kf = move_out(('F3', 'F4'))
    ns = ws_wait(TOPIC, 0)
    ev('Δ2［%s］收尾：chmod 700 后重新勾 F3、F4 移出：toast「%s」；源主题 0 条；主文件＝%s；刷新键 %s → %s' % (
        LABEL, t, '原样' if ext_cat(MAIN) == m_fail else '变了', kb, kf))


run_b2(main)
