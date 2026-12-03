# -*- coding: utf-8 -*-
"""A6a：编辑首条 → 归档管理 → 左滑归档卡（探索恢复入口）。"""
import sys, time
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, count_text, entries_ui, field, field_text, hide_ime, mark)  # noqa
in_app()
ns = snap()
guard_ui(ns, '归档管理', 'Appendo_20261127_104108', '2026-11-27 10:41 · 5 条')
ev('归档管理页：卡片「Appendo_20261127_104108」·「2026-11-27 10:41 · 5 条」（只归档后主题/列表不受影响）')
ns = tap('返回')
ns = snap()
guard_ui(ns, '已收集 5 条')
check(entries_ui(ns)[0] == ('2026-11-27 10:20:09', 'QA_S2_EDITED'), '首条不对：' + repr(entries_ui(ns)[0]))
tap('QA_S2_EDITED')
ns = snap()
guard_ui(ns, '编辑条目')
check(field_text(ns) == 'QA_S2_EDITED', '编辑框初值不对')
tap(xy=center(field(ns)['box']), wait=0.9)
key(123, wait=0.3)
type_text('2')
time.sleep(0.4)
ns = snap()
check(field_text(ns) == 'QA_S2_EDITED2', '编辑框内容不对：' + repr(field_text(ns)))
hide_ime()
mark()
ns = tap('保存')
t = wait_toast('已保存|保存失败')
ns = snap()
es = entries_ui(ns)
check(t == '已保存' and es[0] == ('2026-11-27 10:20:09', 'QA_S2_EDITED2') and count_text(ns) == 5, '编辑后不对：' + repr((t, es)))
ev('首条改为「QA_S2_EDITED2」：toast「' + t + '」；时间仍显示 2026-11-27 10:20:09；5 条不变')
ns = tap('菜单')
guard_ui(ns, '归档管理')
ns = tap('归档管理')
ns = snap()
guard_ui(ns, 'Appendo_20261127_104108')
fg_ok()
swipe(930, 468, 150, 468, 250, wait=1.2)
ns = snap()
show(ns)
shot('a6a-after-left-swipe')
