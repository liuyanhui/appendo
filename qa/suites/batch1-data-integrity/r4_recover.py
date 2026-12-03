# -*- coding: utf-8 -*-
"""R4：TC-013 的「提示」腿——TD-095 修复后，回滚每次都要出「检测到上次异常退出，已从备份恢复，请检查近期改动」。
前置：当前数据文件＝/sdcard/Download/appendo-qa/big.md（第一次先跑 `python -I s6_recover.py select`）。
用法：r4_recover.py seed             追加一条，让应用自己写出 .bak（内容＝写前的 big.md）
      r4_recover.py kill <秒> [次数]  写入窗口内杀进程 → 重拉（s6 的配方），每次都要出提示
      r4_recover.py staged [次数]     摆出「标记在、备份在、主文件被截成一半」→ 冷启动，每次都要回滚并提示
      r4_recover.py share [次数]      同上摆状态 → 分享接收（写路径）完成回滚并追加 → 再进主界面，提示要出现
      r4_recover.py default           big.md 移走 → 失效对话框「回退默认」（收尾用）"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from drv import run as adb_run
from ev import ev, guard_ui, in_app, entries_ui, count_text, to_main, share, run
from pk import cfg, read, write, recovery_files, runas, REMOTE_DIR
import s6_recover as s6

BIG = s6.BIG
TOAST = s6.TOAST_RECOVERED
HALF = SAF_DIR + '/big-half.md'


def pendings():
    return [r0 for r0 in recovery_files() if r0.endswith('_pending')]


def rec_names():
    """(bak 路径, pending 路径)——从内部目录现有的恢复件名取（文件名按 URI 哈希派生，不自己算）。"""
    fs = recovery_files()
    check(fs, '内部目录还没有恢复件（先跑 seed）：%r' % fs)
    stem = fs[0].split('appendo_saf_', 1)[1].rsplit('_', 1)[0]
    return 'files/appendo_saf_' + stem + '_bak', 'files/appendo_saf_' + stem + '_pending'


def bak_bytes(bak):
    return int(runas('sh -c %s' % q('wc -c < ' + bak)).strip())


def big_before():
    return open(s6.LOCAL_BIG, 'rb').read()


def do_seed():
    check(cfg()[0] and cfg()[1].endswith(BIG), '当前数据文件不是 big.md：' + repr(cfg()))
    check(not recovery_files(), '起点就有恢复件：' + repr(recovery_files()))
    b0 = big_before()
    check(read(BIG) == b0, 'big.md 不是原始内容')
    to_main()
    s6.input_clean()
    toasts(reset=True)
    ns = tap('手动输入')
    ns = s6.type_into(ns, 'SEED_ENTRY')
    s6.hide_ime()
    ns = tap('保存')
    t = wait_toast('.*', timeout=15)
    now = read(BIG)
    bak, pend = rec_names()
    ln = bak_bytes(bak)
    ok = (t == '已追加' and now.startswith(b0) and b'SEED_ENTRY' in now[len(b0):] and not pendings() and ln == len(b0))
    ev('R4 seed：追加「SEED_ENTRY」→ toast「%s」；主文件 %d → %d 字节；应用写出 .bak（%d 字节，写前是 %d 字节）＝%s；.pending 已清＝%s' % (
        t, len(b0), len(now), ln, len(b0), '内容长度与写前一致' if ln == len(b0) else '长度不一致', not pendings()))
    check(ok, 'seed 不通过')
    s6.do_reset()
    check(read(BIG) == b0 and not pendings() and bak_bytes(bak) == len(b0), '复位后状态不对')


def do_kill(sleep_s, n):
    b0 = big_before()
    res = []
    for i in range(n):
        if i:
            s6.do_reset()
        hit = s6.do_kill(sleep_s)
        if not hit:
            ev('（第 %d 次没杀进窗口：写入已完成、标记已删——不需要恢复；复位后再试）' % (i + 1))
            s6.do_reset()
            hit = s6.do_kill(sleep_s)
            check(hit, '第 %d 次补做仍没杀进窗口' % (i + 1))
        shown = s6.do_recover()
        res.append('有' if shown else '无')
        ev('R4 kill｜第 %d/%d 次：回滚后「已从备份恢复」提示＝%s' % (i + 1, n, res[-1]))
    ev('R4 %s 写入窗口内杀进程 %d 次：回滚每次都把主文件恢复到写前字节；提示出现 %d 次（%s）' % (
        '✅' if res.count('有') == n else '❌', n, res.count('有'), ''.join(res)))
    check(res.count('有') == n, '有杀进窗口却没提示的')


def stage(b0):
    """停应用 → 主文件换成前一半 → 标记写上备份的字节数。返回 (bak, pending)。"""
    bak, pend = rec_names()
    ln = bak_bytes(bak)
    check(ln == len(b0), '.bak 的长度（%d）与写前内容（%d）不一致' % (ln, len(b0)))
    stop()
    half = b0[:len(b0) // 2]
    with open(HALF, 'wb') as f:
        f.write(half)
    adb_run(['push', HALF, REMOTE_DIR + '/' + BIG], None, 120)
    check(read(BIG) == half, '截断后的 big.md 与推送内容不一致')
    runas('sh -c %s' % q('echo -n %d > %s' % (len(b0), pend)))
    check(runas('cat %s' % pend) == str(len(b0)), '标记内容不对')
    return bak, pend


def do_staged(n):
    b0 = big_before()
    check(cfg()[0] and cfg()[1].endswith(BIG), '当前数据文件不是 big.md：' + repr(cfg()))
    res = []
    for i in range(n):
        bak, pend = stage(b0)
        toasts(reset=True)
        o = sh('am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n %s/%s.MainActivity' % (PKG, NS), timeout=60)
        time.sleep(9.0)
        seen = toasts(reset=True)
        now = read(BIG)
        shown = TOAST in seen
        ok = shown and now == b0 and not pendings()
        res.append('有' if shown else '无')
        ev('R4 staged｜第 %d/%d 次：主文件截成一半＋标记在＋备份在 → 冷启动（LaunchState=%s）：toast 序列＝%r；主文件回到写前内容＝%s（%d 字节）；.pending 已删＝%s → %s' % (
            i + 1, n, (re.search(r'LaunchState: (\w+)', o) or [None, '?'])[1], seen, now == b0, len(now), not pendings(),
            '✅' if ok else '❌'))
        check(ok, '摆状态重拉这一轮不通过')
    ev('R4 %s 摆状态冷启动 %d 次：回滚 %d 次、提示 %d 次（%s）' % (
        '✅' if res.count('有') == n else '❌', n, n, res.count('有'), ''.join(res)))


def do_share(n):
    b0 = big_before()
    check(cfg()[0] and cfg()[1].endswith(BIG), '当前数据文件不是 big.md：' + repr(cfg()))
    for i in range(n):
        bak, pend = stage(b0)
        toasts(reset=True)
        out = share(text='AFTER_PATH_%d' % (i + 1))
        t1 = wait_toast('.*', timeout=15)
        mid = read(BIG)
        time.sleep(1.5)
        seen_mid = toasts(reset=False)
        # 再进主界面：第一次刷新应把写路径上那次回滚提示出来
        toasts(reset=True)
        ns, o = launch(wait=4.0)
        in_app()
        time.sleep(2.0)
        seen = toasts(reset=True)
        now = read(BIG)
        ok = (t1 == 'Appendo已收到' and now.startswith(b0) and ('AFTER_PATH_%d' % (i + 1)).encode() in now[len(b0):]
              and not pendings() and TOAST in seen and TOAST not in seen_mid)
        ev('R4 %s share｜第 %d/%d 次：摆状态后分享文本 → 接收回执 toast「%s」（此时还没出恢复提示＝%s）；主文件＝写前内容原样在前＋新条目在末尾＝%s；'
           '.pending 已删＝%s → 再进主界面（LaunchState=%s）：toast 序列＝%r' % (
               '✅' if ok else '❌', i + 1, n, t1, TOAST not in seen_mid, now.startswith(b0) and ('AFTER_PATH_%d' % (i + 1)).encode() in now[len(b0):],
               not pendings(), (re.search(r'LaunchState: (\w+)', o) or [None, '?'])[1], seen))
        check(ok, '写路径回滚后的提示没出现')


def do_default():
    check(cfg()[0] and cfg()[1].endswith(BIG), '起点不是 big.md：' + repr(cfg()))
    stop()
    sh('mv %s/%s %s/big.moved' % (REMOTE_DIR, BIG, REMOTE_DIR))
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    guard_ui(ns, '数据文件访问已失效', '回退默认')
    ns = tap('回退默认')
    c = cfg()
    cnt = count_text(ns)
    ok = (c == (False, None) and cnt == 10 and recovery_files() == [])
    ev('R4 收尾过渡：big.md 移走 → 冷启动弹「数据文件访问已失效」→「回退默认」：「已收集 %s 条」；配置＝%r；内部目录恢复件＝%r → %s' % (
        cnt, c, recovery_files(), '✅' if ok else '❌'))
    check(ok, '回退默认后不对')


def main():
    wait_user_idle(60.0, 1800.0)
    cmd = sys.argv[1]
    if cmd == 'seed':
        do_seed()
    elif cmd == 'kill':
        do_kill(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    elif cmd == 'staged':
        do_staged(int(sys.argv[2]) if len(sys.argv) > 2 else 6)
    elif cmd == 'share':
        do_share(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    elif cmd == 'default':
        do_default()
    else:
        raise Fail('不认识的子命令：%r' % cmd)


run(main)
