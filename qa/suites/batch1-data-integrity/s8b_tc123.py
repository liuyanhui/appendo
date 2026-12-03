# -*- coding: utf-8 -*-
"""S8b：TC-123 重做（上一版计数写错：wait_toast 命中后会清标记，后面的计数读成 0——toast 其实出现了）＋默认文件字节级核对（adb backup）。
夜间模式还原成 custom_schedule。"""
import sys
import threading
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, count_text, entries_of, share, to_main, run)
from abk import backup, decode_ab, external_files

T_123 = 'QA123_Y'
T_OK = 'QA53A' + 'a' * 9995
T_LONG = 'QA53B' + 'b' * 9996


def events_share(t_dev):
    log = sh("logcat -b events -d -v epoch | grep ShareReceiverActivity | tail -40")
    res = []
    for l in log.split('\n'):
        m = re.match(r'\s*(\d+\.\d+)\s+\d+\s+\d+\s+\w\s+(\w+): (.*)', l)
        if m and float(m.group(1)) >= t_dev:
            res.append('+%.2f %s' % (float(m.group(1)) - t_dev, m.group(2)))
    return res


def main():
    ns = to_main()
    guard_ui(ns, '已收集 9 条')
    ev('订正 16:41:03 那条「TC-123 ❌」：是脚本计数写错——`wait_toast` 命中后会把 toast 标记清掉，后面的计数因此读成 0；'
       '中止信息里实际返回的 toast 就是「Appendo已收到」，条数也只加了 1（8→9）。下面重做一遍并按正确方式计数')
    check('custom_schedule' in sh('cmd uimode night'), '夜间模式不是 custom_schedule')
    toasts(reset=True)
    t_dev = dev_now()
    th = threading.Thread(target=share, args=(T_123,))
    th.start()
    time.sleep(0.05)
    sh('cmd uimode night yes')
    th.join()
    time.sleep(4.0)
    seen = toasts(reset=True)
    evs = events_share(t_dev)
    sh('cmd uimode night custom_schedule')
    time.sleep(1.0)
    launch(wait=3.0)
    in_app()
    ensure_app()
    ns = snap()
    n3 = count_text(ns)
    cnt = len([m for m in seen if m == 'Appendo已收到'])
    ok = (cnt == 1 and n3 == 10 and len(seen) == 1)
    ev('TC-123 %s 分享「%s」后 0.05 秒发 `cmd uimode night yes`：接收 Activity 被重建（events 日志，+秒＝%s）；'
       '窗口内 toast 序列＝%r（回执「Appendo已收到」%d 次）；「已收集 %s 条」（9→10，只追加一条）；之后夜间模式还原 → %s' % (
           '✅' if ok else '❌', T_123, evs[:14], seen, cnt, n3,
           sh('cmd uimode night').replace('\n', ' ').replace('Night mode:', '').strip()))
    check(ok, 'TC-123 不通过：' + repr((seen, n3)))

    # ---- 字节级核对（adb backup）：TC-053 的落盘腿＋TC-123 两次各一条
    backup('final-default')
    files = external_files(decode_ab(OUT + '/final-default.ab'))
    data = files['ext/Appendo.md']
    with open(OUT + '/final-default.Appendo.md', 'wb') as f:
        f.write(data)
    text = data.decode('utf-8')
    head, es = entries_of(data)
    ok_b = (text.count(T_OK) == 1 and (T_OK + '\n') in text and T_LONG[:200] not in text
            and text.count('QA123_X') == 1 and text.count('QA123_Y') == 1 and len(es) == 10)
    ev('默认文件字节级核对（adb backup 取 Appendo.md）：%d 字节、%d 条＝%s；10000 字符那条完整在内（%s）；10001 字符那条不在文件里（%s，不截断不落盘）；'
       'QA123_X、QA123_Y 各恰好一条（%s、%s）' % (
           len(data), len(es), [(t[:16], c[:10]) for t, c, b in es], text.count(T_OK) == 1 and (T_OK + '\n') in text,
           T_LONG[:200] not in text, text.count('QA123_X'), text.count('QA123_Y')))
    check(ok_b, '字节级核对不通过')


run(main, night=True)
