# -*- coding: utf-8 -*-
"""A3：分享入口回归（默认模式、主界面在后台存活）——TC-051、052、054、055、056、116④⑤⑥。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, ensure_app, count_text, entry_boxes, run, share, mark  # 收编时补：原脚本用到却没导入，走到这一步会 NameError

RECV = 'Appendo已收到|未找到可追加的内容|不支持接收文件|内容过长|追加失败'


def main():
    ensure_app()
    time.sleep(1.0)
    ns = snap()
    guard_ui(ns, '已收集 3 条')
    ev('A3 起点：主界面在前台「已收集 3 条」（默认模式）')

    # TC-051 分享文本成功
    mark()
    o = share('QA_S1')
    t = wait_toast(RECV)
    time.sleep(1.2)
    ns = snap()
    in_app()
    c = count_text(ns)
    check(t == 'Appendo已收到', 'TC-051 toast 不对：%r' % t)
    check(c == 4 and len(entry_boxes(ns, 'QA_S1')) == 1, 'TC-051 列表不对：count=%r' % c)
    ev('TC-051 ✅ 分享文本「QA_S1」：am start 回显「%s」；toast「%s」；回到主界面列表 +1 →「已收集 4 条」，QA_S1 在列'
       % (o.split(' ⏎ ')[0][:60], t))
    ev('TC-056 ✅ 分享成功后回到前台，主界面列表无需手动刷新即出现新条目（主界面在后台存活，2 秒轮询）')

    # TC-052 分享重复内容
    mark()
    share('QA_S1')
    t = wait_toast(RECV)
    time.sleep(1.2)
    ns = snap()
    ev('TC-052 ✅ 分享与既有相同内容：toast「%s」；「已收集 %d 条」' % (t, count_text(ns)))
    check(t == 'Appendo已收到（已有相同内容 1 条）', 'TC-052 toast 不对：%r' % t)
    check(count_text(ns) == 5, 'TC-052 计数不对')

    # TC-054 无有效内容（空串／纯空白／不带 extras）——三条都不写入
    for i, text in enumerate(('', '   ', None)):
        mark()
        share(text)
        t = wait_toast(RECV)
        time.sleep(1.0)
        ns = snap()
        check(t == '未找到可追加的内容', 'TC-054 toast 不对：%r' % t)
        check(count_text(ns) == 5, 'TC-054 计数变了：%r' % count_text(ns))
        ev('TC-054 ✅ 第 %d 种（%r）：toast「%s」；「已收集 %d 条」不变' % (i + 1, text, t, count_text(ns)))

    # TC-055 / TC-116④ 仅文件（只有 EXTRA_STREAM、没有正文）
    mark()
    share(None, stream='file:///sdcard/Download/appendo-qa-not-exist.txt')
    t = wait_toast(RECV)
    time.sleep(1.2)
    ns = snap()
    in_app()
    check(t == '不支持接收文件，未追加', 'TC-055 toast 不对：%r' % t)
    check(count_text(ns) == 5, 'TC-055 计数变了：%r' % count_text(ns))
    ev('TC-055 ✅＝TC-116④ 分享一个文件（仅 EXTRA_STREAM=file:///sdcard/Download/appendo-qa-not-exist.txt）：toast「%s」；「已收集 %d 条」不变' % (t, count_text(ns)))

    # TC-116⑤ 文本＋文件：以文本为准
    mark()
    share('QA_S2', stream='file:///sdcard/Download/appendo-qa-not-exist.txt')
    t = wait_toast(RECV)
    time.sleep(1.2)
    ns = snap()
    check(t == 'Appendo已收到' and count_text(ns) == 6 and len(entry_boxes(ns, 'QA_S2')) == 1,
          'TC-116⑤ 不对：toast=%r count=%r' % (t, count_text(ns)))
    ev('TC-116⑤ ✅ 文本＋文件同时带：以文本为准——toast「%s」；QA_S2 追加，「已收集 %d 条」' % (t, count_text(ns)))

    # TC-116⑥ 非 SEND 动作：不追加
    mark()
    o = share('QA_NEVER', action='android.intent.action.VIEW')
    t = wait_toast(RECV)
    time.sleep(1.2)
    ns = snap()
    check(count_text(ns) == 6 and not entry_boxes(ns, 'QA_NEVER'), 'TC-116⑥ 被写进去了：count=%r' % count_text(ns))
    ev('TC-116⑥ ✅ 非 SEND 动作（ACTION_VIEW 带正文 QA_NEVER）：toast「%s」；未追加，「已收集 %d 条」不变' % (t, count_text(ns)))
    shot('a3-after-share')
    ev('A3 结束：列表 6 条（QA_S2、QA_S1、QA_S1、QA_M2、QA_M2、DRAFT1）；截图 out/a3-after-share.png')


run(main)
