# -*- coding: utf-8 -*-
"""S2：TC-119 首启引导文案（清数据冷启）＋ TC-001 冷启冒烟＋ 备份通道探针。

本机 ROM 拒绝 shell `pm clear`（CLEAR_APP_USER_DATA），清数据＝卸载重装。qa 包此刻是 S1 刚装、
无 SP、无数据的状态（等价于全新安装），直接冷启即是首启。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app

ev('S1 备注：首次拉起用的是 `monkey -p … 1`，截图里没有首启对话框，事后手机停在通知栏／控制中心——'
   'monkey 计数为 1 仍会注入一个随机事件（下拉状态栏），首启对话框疑为被它关掉（qa 包当时无数据，无影响）。'
   '此后一律用 `am start -W` 拉起。')
ev('收起控制中心后前台：%s' % close_shade())

ev('S0 备注：本机（RMX3560 / Android 14 / 14.0.0.932(CN01)）`run-as <pkg>` 访问 /storage/emulated/0/Android/data/<pkg>/files '
   '报 Permission denied（cat、ls、stat 都是；上下文 runas_app），test-cases §0.2 的配方在这台机器上现在读不到外部私有目录。'
   '默认数据文件的字节级证据改走 `adb backup`（qa 包 debuggable），见下方探针。')
ev('S2 备注：`pm clear %s` 被 ROM 拒绝（SecurityException: CLEAR_APP_USER_DATA）；清数据须卸载重装。' % PKG)
st = sh('run-as %s ls -la files shared_prefs' % PKG).replace('\n', ' ⏎ ')
ev('TC-119 前置：qa 包为 S1 刚装状态——内部目录只有 profileInstalled、无 SP：%s' % st)
t0 = sh('date +%m-%d %H:%M:%S.000')

ns, o = launch(wait=2.5)
ev('冷启 `am start -W`：%s' % o.replace('\n', ' ⏎ '))
in_app()
guard_ui(ns, '选择存储位置')
lead = '建议将数据文件保存在外部存储位置，这样重装应用后主列表的数据不会丢失。移入主题的条目和归档保存在应用内，卸载会清除。'
lead_node = [n for n in ns if n['text'] == lead]
guard_ui(ns, '打开已有文件', '新建文件', '暂不设置')
p = shot('tc119-first-launch')
print('shot:', p)
if lead_node:
    ev('TC-119 ✅ 首启引导首句与 specs 111 字面逐字相等（单节点全文匹配）；框内另有「打开已有文件／新建文件／暂不设置」三钮；截图 out/tc119-first-launch.png')
else:
    joined = '\n'.join(n['text'] for n in ns)
    ev('TC-119 ❌ 首句不是单节点全文匹配；界面文本=%r' % joined[:400])
    raise Fail('TC-119 文案不符')
for n in ns:
    if n['text'] and n['text'] != lead:
        print('  节点：%r' % n['text'])

# --- 备份通道探针（默认文件此刻的字节）
import abk  # noqa
fl = abk.external_files(abk.backup('s2-first-launch'))
for k in sorted(fl):
    if not k.endswith('profileInstalled'):
        ev('备份探针：%s  %d 字节  sha=%s  内容=%r' % (k, len(fl[k]), sha(fl[k]), fl[k][:120].decode('utf-8', 'replace')))
check(any(k == 'ext/Appendo.md' for k in fl), '备份里没有 ext/Appendo.md')

# --- 仍无数据 → 仍算首启，引导会再弹；「暂不设置」后进主列表
ns, o = launch(wait=2.2)
if has(ns, '选择存储位置'):
    ns = tap('暂不设置')
in_app()
guard_ui(ns, '已收集 0 条', '暂无收集内容', '手动输入', '复制全部', '分享全部', '归档')
shot('tc001-cold-start')
ev('TC-001 ✅（qa 包）冷启冒烟：首启引导点「暂不设置」后主列表「已收集 0 条」＋空态「暂无收集内容」＋四动作网格；截图 out/tc001-cold-start.png')
fat = sh("logcat -d -v time -T '%s' | grep -E 'FATAL EXCEPTION|AndroidRuntime.*%s'" % (t0, PKG))
ev('logcat 自冷启起 FATAL/AndroidRuntime 命中 %d 行：%r' % (len([l for l in fat.splitlines() if l.strip()]), fat[:300]))
