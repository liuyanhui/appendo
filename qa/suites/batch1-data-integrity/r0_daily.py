# -*- coding: utf-8 -*-
"""真机回归前后的日常包核对（只读；不打印日常包文件路径与内容）。
用法：r0_daily.py before   回归前取基线（落 out/daily-before-1202.txt）
      r0_daily.py after    回归后与基线比对"""
import re
import sys
from urllib.parse import unquote

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, run

F = OUT + '/daily-before-1202.txt'


def datafile():
    """日常包当前数据文件的（模式, 大小, sha256 前 16 位, 修改时间）——cat／stat／sha256sum 同口径。"""
    x = sh('run-as %s cat shared_prefs/appendo.xml' % DAILY)
    m = re.search(r'<string name="file_uri">(.*?)</string>', x)
    if not m or '<boolean name="use_saf" value="true"' not in x:
        return ('默认文件模式',)
    mm = re.search(r'document/primary%3A(.*)$', m.group(1))
    if not mm:
        return ('非 primary 文档',)
    qp = q('/storage/emulated/0/' + unquote(mm.group(1)))
    return ('自定义目录',
            sh('stat -c %s %s' % (q('%s'), qp)).strip(),
            sh('sha256sum %s' % qp).split()[0][:16],
            sh('stat -c %s %s' % (q('%y'), qp))[:19])


def main():
    when = sys.argv[1]
    rows = tree_hash(DAILY, EXT_DAILY)
    d = datafile()
    if when == 'before':
        with open(F, 'w', encoding='utf-8') as f:
            for r0 in rows:
                f.write('%s\t%d\t%s\n' % r0)
            f.write('DATAFILE\t%r\n' % (d,))
        ev('回归前日常包基线（只读）：内部文件 %d 项已落盘；数据文件＝%s' % (len(rows), d))
        return
    base = {}
    for l in open(F, encoding='utf-8'):
        p = l.rstrip('\n').split('\t')
        if len(p) == 3 and p[0] != 'DATAFILE':
            base[p[0]] = (int(p[1]), p[2])
        elif p[0] == 'DATAFILE':
            base_d = eval(p[1])
    now = {r0[0]: (r0[1], r0[2]) for r0 in rows}
    same = sorted(k for k in base if now.get(k) == base[k])
    changed = sorted(k for k in base if k in now and now[k] != base[k])
    gone = sorted(k for k in base if k not in now)
    added = sorted(k for k in now if k not in base)
    ok = (len(same) == len(base) and not changed and not gone and not added and d == base_d)
    ev('回归后日常包核对（只读）%s：内部文件 %d 项，与回归前基线逐项相同 %d 项；变了 %d 项；少了 %d 项；新增 %d 项；数据文件 %s' % (
        '✅' if ok else '❌', len(now), len(same), len(changed), len(gone), len(added), '与基线相同' if d == base_d else '与基线不同（%s → %s）' % (base_d, d)))
    check(ok, '日常包与回归前基线不一致')


run(main)
