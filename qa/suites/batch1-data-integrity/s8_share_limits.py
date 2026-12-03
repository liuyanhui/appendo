# -*- coding: utf-8 -*-
"""S8（默认文件）：TC-053 超长边界（10000 过／10001 拒）；TC-123 分享到达后配置变更不重复追加。
结束后 adb backup 取默认文件做字节级核对；夜间模式还原成 custom_schedule。"""
import sys
import threading
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, count_text, entries_of, share, to_main, run)
from abk import backup, decode_ab, external_files
from pk import cfg

T_OK = 'QA53A' + 'a' * 9995      # 恰 10000 字符
T_LONG = 'QA53B' + 'b' * 9996    # 10001 字符
T_123 = 'QA123_X'
TOO_LONG = '内容过长（上限 10000 字符），未追加'


def share_wait(text, timeout=10):
    toasts(reset=True)
    share(text)
    return wait_toast('.*', timeout=timeout)


def events_share(t_dev):
    """自 t_dev（设备 epoch）起 events 日志里 ShareReceiverActivity 的生命周期行摘要。"""
    log = sh("logcat -b events -d -v epoch | grep ShareReceiverActivity | tail -40")
    res = []
    for l in log.split('\n'):
        m = re.match(r'\s*(\d+\.\d+)\s+\d+\s+\d+\s+\w\s+(\w+): (.*)', l)
        if m and float(m.group(1)) >= t_dev:
            res.append('+%.2f %s' % (float(m.group(1)) - t_dev, m.group(2)))
    return res


def main():
    check(len(T_OK) == 10000 and len(T_LONG) == 10001, '长度不对')
    ns = to_main()
    guard_ui(ns, '已收集 7 条')
    # ---- TC-053
    t1 = share_wait(T_OK)
    launch(wait=2.5)
    in_app()
    ns = snap()
    n1 = count_text(ns)
    top = [n['text'] for n in ns if n['text'].startswith('QA53A')]
    ev('TC-053 分享恰 10000 字符（QA53A＋9995 个 a）：toast「%s」；「已收集 %s 条」；顶部卡片是这条（文本长 %s）' % (
        t1, n1, len(top[0]) if top else None))
    check(t1 == 'Appendo已收到' and n1 == 8 and top and len(top[0]) == 10000, 'TC-053 10000 不通过：' + repr((t1, n1)))
    t2 = share_wait(T_LONG)
    launch(wait=2.5)
    in_app()
    ns = snap()
    n2 = count_text(ns)
    has_long = any(n['text'].startswith('QA53B') for n in ns)
    ev('TC-053 %s 再分享 10001 字符（QA53B＋9996 个 b）：toast「%s」；「已收集 %s 条」（没增）；列表里没有这条（不截断、不落盘的界面腿；字节级见备份核对）' % (
        '✅' if (t2 == TOO_LONG and n2 == 8 and not has_long) else '❌', t2, n2))
    check(t2 == TOO_LONG and n2 == 8 and not has_long, 'TC-053 10001 不通过')

    # ---- TC-123：分享 → 接收窗口内切系统深浅
    check('custom_schedule' in sh('cmd uimode night'), '夜间模式不是 custom_schedule')
    toasts(reset=True)
    t_dev = dev_now()
    th = threading.Thread(target=share, args=(T_123,))
    th.start()
    time.sleep(0.05)
    sh('cmd uimode night yes')
    t_tog = time.time()
    th.join()
    t = wait_toast('.*', timeout=10)
    time.sleep(2.5)
    seen = toasts(reset=False)
    evs = events_share(t_dev)
    sh('cmd uimode night custom_schedule')
    time.sleep(1.0)
    launch(wait=3.0)
    in_app()
    ensure_app()
    ns = snap()
    n3 = count_text(ns)
    cnt = len([m for m in seen if m == 'Appendo已收到'])
    recreates = len([e for e in evs if 'wm_on_create_called' in e or 'wm_relaunch' in e])
    ok = (cnt == 1 and n3 == 9)
    ev('TC-123 %s 分享「%s」后 0.05 秒发 `cmd uimode night yes`（Activity 重建）：回执 toast「%s」出现 %d 次；「已收集 %s 条」（8→9，只追加一条）；'
       'ShareReceiverActivity 生命周期（+秒）＝%s；之后夜间模式还原 → %s' % (
           '✅' if ok else '❌', T_123, t, cnt, n3, evs[:14], sh('cmd uimode night').replace('\n', ' ').replace('Night mode:', '').strip()))
    check(ok, 'TC-123 不通过：' + repr((t, cnt, n3)))

    # ---- 字节级核对（adb backup）
    backup('final-default')
    files = external_files(decode_ab(OUT + '/final-default.ab'))
    data = files['ext/Appendo.md']
    with open(OUT + '/final-default.Appendo.md', 'wb') as f:
        f.write(data)
    text = data.decode('utf-8')
    head, es = entries_of(data)
    ok_b = (text.count(T_OK) == 1 and T_LONG[:200] not in text and text.count(T_123) == 1 and len(es) == 9
            and T_OK + '\n' in text)
    ev('默认文件字节级核对（adb backup）：Appendo.md %d 字节、%d 条＝%s；10000 字符那条完整在内（%s）；10001 字符那条不在文件里（%s）；「%s」恰好一条（%s）' % (
        len(data), len(es), [(t[:16], c[:10]) for t, c, b in es], text.count(T_OK) == 1 and (T_OK + '\n') in text,
        T_LONG[:200] not in text, T_123, text.count(T_123)))
    check(ok_b, '字节级核对不通过')


run(main, night=True)
