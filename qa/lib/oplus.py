# -*- coding: utf-8 -*-
"""realme「安装增强防护」引导页的分步驾驶（系统界面，可读可点）。用法：
  python -I oplus.py nodes                打印当前界面的文字与可点节点（只认安装／安全类系统界面）
  python -I oplus.py tapid <resource-id>  点指定 resource-id 的节点中心
  python -I oplus.py taptext <文字>       点精确文字的节点中心
  python -I oplus.py start <apk>          后台起 adb install（不等待），供引导页确认后完成
"""
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 驾驭库与本文件同目录（qa/lib）
from drv import ADB, OUT, sh, execout, focus  # noqa

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OK_FG = ('com.oplus.appdetail', 'com.android.packageinstaller', 'com.android.permissioncontroller',
         'com.oplus.safecenter', 'com.oplus.security')


def guarded():
    f = focus()
    if any(p in f for p in OK_FG):
        return f
    # 「更多」弹出的是 PopupWindow：只有它叠在安装引导页上才放行
    if 'PopupWindow' in f and any(p in sh('dumpsys window | grep -m1 mFocusedApp') for p in OK_FG):
        return f
    raise SystemExit('前台不是安装／安全类系统界面，不读不点：%s' % f[:120])


def nodes():
    guarded()
    d = execout('uiautomator dump /dev/tty').decode('utf-8', 'replace')
    i = d.find('<?xml')
    j = d.rfind('</hierarchy>')
    root = ET.fromstring(d[i:j + 12])
    out = []
    for n in root.iter('node'):
        # 只认安装／安全类界面包名下的节点：别叠在上面的通知横幅（SystemUI）不是我的目标，一个字也不读
        if not any(p in (n.get('package') or '') for p in OK_FG):
            continue
        rid = n.get('resource-id') or ''
        t, desc = n.get('text') or '', n.get('content-desc') or ''
        if n.get('clickable') == 'true' or t or desc:
            out.append((n.get('class').rsplit('.', 1)[-1], t, desc, rid, n.get('clickable'), n.get('enabled'), n.get('bounds')))
    return out


def show():
    print(focus()[:130])
    for cls, t, desc, rid, clk, en, b in nodes():
        print('  %-16s text=%r desc=%r id=%s click=%s enabled=%s %s' % (cls, t[:70], desc[:20], rid.rsplit('/', 1)[-1], clk, en, b))


def tap_node(pred, what):
    c = [x for x in nodes() if pred(x)]
    if len(c) != 1:
        raise SystemExit('要点的节点应恰好 1 个（%s），实际 %d 个' % (what, len(c)))
    m = re.match(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', c[0][6])
    x1, y1, x2, y2 = map(int, m.groups())
    sh('input tap %d %d' % ((x1 + x2) // 2, (y1 + y2) // 2))
    time.sleep(1.0)
    print('已点 %s；现在：' % what)
    show()


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd not in ('nodes', 'tapid', 'taptext', 'continue', 'start') or \
            (cmd in ('tapid', 'taptext', 'start') and len(sys.argv) < 3):
        print(__doc__)   # 不带参数或参数不全：打印用法，不抛 IndexError
        raise SystemExit(2)
    if cmd == 'nodes':
        show()
    elif cmd == 'tapid':
        tap_node(lambda x: x[3].endswith(sys.argv[2]), sys.argv[2])
    elif cmd == 'taptext':
        tap_node(lambda x: x[1] == sys.argv[2] or x[2] == sys.argv[2], sys.argv[2])
    elif cmd == 'continue':
        # 「…请谨慎安装使用。继续安装」是同一段文字末尾的链接：按文字框算出第二行里「继续安装」的位置再点
        guarded()
        c = [x for x in nodes() if x[3].endswith('tv_adv_desc')]
        if len(c) != 1 or not c[0][1].endswith('继续安装'):
            raise SystemExit('没找到以「继续安装」结尾的说明文字')
        m = re.match(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', c[0][6])
        x1, y1, x2, y2 = map(int, m.groups())
        x = int(x1 + (x2 - x1) * 0.606)
        y = int(y1 + (y2 - y1) * 0.77)
        sh('input tap %d %d' % (x, y))
        time.sleep(1.5)
        print('已点说明文字末尾的「继续安装」（%d, %d）；现在：' % (x, y))
        show()
    elif cmd == 'start':
        p = subprocess.Popen([ADB, 'install', sys.argv[2]], stdout=open(OUT + '/qa-install.out', 'wb'),
                             stderr=subprocess.STDOUT, creationflags=0x00000008)
        print('adb install 已在后台启动 pid=%d' % p.pid)
        end = time.time() + 20
        while time.time() < end:
            if 'appdetail' in focus() or 'packageinstaller' in focus():
                break
            time.sleep(0.5)
        show()
