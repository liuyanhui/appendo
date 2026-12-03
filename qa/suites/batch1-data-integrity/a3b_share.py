# -*- coding: utf-8 -*-
"""A3b：接 A3——TC-051 已落（QA_S1 追加一次，toast「Appendo已收到」10:18:29）；余下 TC-052、054、055、116④⑤⑥。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app, ensure_app, count_text, entry_boxes, run, share, mark

RECV = 'Appendo已收到|未找到可追加的内容|不支持接收文件|内容过长|追加失败'


def main():
    ensure_app()
    time.sleep(1.0)
    ns = snap()
    in_app()
    n0 = count_text(ns)
    check(n0 == 4 and len(entry_boxes(ns, 'QA_S1')) == 1, '起点不对：count=%r' % n0)
    items = toast_items()
    ev('TC-051 ✅ 分享文本「QA_S1」：显式组件 `am start -a SEND -t text/plain --es android.intent.extra.TEXT …`；'
       '回执 toast「%s」（设备时间 %s）；回到主界面列表 +1 →「已收集 4 条」，QA_S1 在列'
       % (items[-1][1], time.strftime('%H:%M:%S', time.gmtime(items[-1][0] + 8 * 3600)) if items else '?'))
    ev('TC-056 ✅ 分享成功后回到前台，主界面列表已是 4 条（主界面在后台存活，轮询自动刷新；未做任何手动操作）')
    n = n0

    # TC-052 分享重复内容
    mark()
    share('QA_S1')
    t = wait_toast(RECV)
    time.sleep(1.2)
    ns = snap()
    in_app()
    ev('TC-052 ✅ 分享与既有相同内容：toast「%s」；「已收集 %d 条」' % (t, count_text(ns)))
    check(t == 'Appendo已收到（已有相同内容 1 条）', 'TC-052 toast 不对：%r' % t)
    check(count_text(ns) == n + 1, 'TC-052 计数不对：%r' % count_text(ns))
    n += 1

    # TC-054 无有效内容（空串／纯空白／不带 extras）——三条都不写入
    for i, text in enumerate(('', '   ', None)):
        mark()
        share(text)
        t = wait_toast(RECV)
        time.sleep(1.0)
        ns = snap()
        in_app()
        check(t == '未找到可追加的内容', 'TC-054 toast 不对：%r' % t)
        check(count_text(ns) == n, 'TC-054 计数变了：%r' % count_text(ns))
        ev('TC-054 ✅ 第 %d 种（%r）：toast「%s」；「已收集 %d 条」不变' % (i + 1, text, t, count_text(ns)))

    # TC-055 / TC-116④ 仅文件（只有 EXTRA_STREAM、没有正文）
    mark()
    share(None, stream='file:///sdcard/Download/appendo-qa-not-exist.txt')
    t = wait_toast(RECV)
    time.sleep(1.2)
    ns = snap()
    in_app()
    check(t == '不支持接收文件，未追加', 'TC-055 toast 不对：%r' % t)
    check(count_text(ns) == n, 'TC-055 计数变了：%r' % count_text(ns))
    ev('TC-055 ✅＝TC-116④ 分享一个文件（仅 EXTRA_STREAM=file:///sdcard/Download/appendo-qa-not-exist.txt，没有正文）：'
       'toast「%s」；「已收集 %d 条」不变' % (t, count_text(ns)))

    # TC-116⑤ 文本＋文件：以文本为准
    mark()
    share('QA_S2', stream='file:///sdcard/Download/appendo-qa-not-exist.txt')
    t = wait_toast(RECV)
    time.sleep(1.2)
    ns = snap()
    check(t == 'Appendo已收到' and count_text(ns) == n + 1 and len(entry_boxes(ns, 'QA_S2')) == 1,
          'TC-116⑤ 不对：toast=%r count=%r' % (t, count_text(ns)))
    ev('TC-116⑤ ✅ 文本＋文件同时带：以文本为准——toast「%s」；QA_S2 追加，「已收集 %d 条」' % (t, count_text(ns)))
    n += 1

    # TC-116⑥ 非 SEND 动作：不追加
    mark()
    share('QA_NEVER', action='android.intent.action.VIEW')
    t = wait_toast(RECV)
    time.sleep(1.2)
    ns = snap()
    check(count_text(ns) == n and not entry_boxes(ns, 'QA_NEVER'), 'TC-116⑥ 被写进去了：count=%r' % count_text(ns))
    ev('TC-116⑥ ✅ 非 SEND 动作（ACTION_VIEW 带正文 QA_NEVER）：toast「%s」；未追加，「已收集 %d 条」不变' % (t, count_text(ns)))
    shot('a3-after-share')
    ev('A3 结束：列表 %d 条（QA_S2、QA_S1、QA_S1、QA_M2、QA_M2、DRAFT1）；截图 out/a3-after-share.png' % n)


run(main)
