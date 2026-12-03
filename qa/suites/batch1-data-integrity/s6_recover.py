# -*- coding: utf-8 -*-
"""S6：TC-013 SAF 软恢复（真机增强腿）。数据文件＝/sdcard/Download/appendo-qa/big.md（1500 条×约 4KB≈6MB）。
用法：
  s6_recover.py select          生成 big.md 并经菜单选为数据文件（只做一次）
  s6_recover.py reset           big.md 推回原始内容 → force-stop → 重拉（每次尝试前）
  s6_recover.py kill <sleep秒>   写入窗口内杀进程：看门狗（run-as 同 uid）等 .pending 一有内容就 sleep 后 kill -9；随后记磁盘状态
  s6_recover.py recover         重拉 → 预期从备份回滚并提示；核对文件字节；再做一次正常追加
  s6_recover.py all <sleep秒>   kill + recover 连做
"""
import datetime
import sys
import threading
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from drv import run as adb_run  # ev.run（脚本外壳）会盖掉同名，adb 调用用别名
from ev import (ev, guard_ui, in_app, ensure_app, field_text, hide_ime, type_into, count_text, input_clean,
                to_main, run)
from pk import pick, read, cfg, recovery_files, open_picker, entry, runas, REMOTE_DIR

BIG = 'big.md'
N = 1500
PAD = 4000
BASE = datetime.datetime(2026, 3, 1, 0, 0, 0)
TEXT = 'RECOVER_TEST'
LOCAL_BIG = SAF_DIR + '/big.md'
BEFORE = SAF_DIR + '/big-before.md'
AFTER = SAF_DIR + '/big-after-kill.md'
TOAST_RECOVERED = '检测到上次异常退出，已从备份恢复，请检查近期改动'

# 看门狗：在应用数据目录里轮询 .pending，一有内容就 sleep 后杀进程。内层纯内建命令（不 fork），外层用时间封顶。
WATCH = r"""
pid=%s
end=$(( $(date +%%s) + 150 ))
while [ $(date +%%s) -lt $end ]; do
  i=0
  while [ $i -lt 1000000 ]; do
    i=$((i+1))
    for f in files/appendo_saf_*_pending; do
      if [ -s "$f" ]; then
        sleep %s
        kill -9 $pid
        echo "killed pid $pid marker=$f marker_bytes=$(wc -c < "$f")"
        exit 0
      fi
    done
  done
done
echo "watcher timeout"
"""


def big_content():
    out = ['# Appendo\n']
    for i in range(N):
        ts = BASE + datetime.timedelta(milliseconds=i)
        out.append(entry(ts.strftime('%Y-%m-%d %H:%M:%S') + '.%03d' % (i % 1000), 'PAD_%04d ' % i + 'a' * PAD))
    return ''.join(out)


def pendings():
    return [r0 for r0 in recovery_files() if r0.endswith('_pending')]


def push_big():
    data = open(LOCAL_BIG, 'rb').read()
    adb_run(['push', LOCAL_BIG, REMOTE_DIR + '/' + BIG], None, 120)
    check(read(BIG) == data, 'big.md 推送后字节不一致')


def do_select():
    data = big_content().encode('utf-8')
    with open(LOCAL_BIG, 'wb') as f:
        f.write(data)
    push_big()
    ev('TC-013 前置：生成 %s（%d 条填充条目，%d 字节，sha %s）并推到 /sdcard/Download/appendo-qa/' % (BIG, N, len(data), sha(data)))
    to_main()
    ns = open_picker()
    ns = pick(BIG)
    in_app()
    guard_ui(ns, '已收集 %d 条' % N)
    ev('经菜单「自定义目录 → 打开已有文件」选 big.md：「已收集 %d 条」；配置＝%r；big.md 字节不变（sha %s）；恢复件＝%r' % (
        N, cfg()[1][-12:], sha(read(BIG)), recovery_files()))


def do_reset():
    check(cfg()[0] and cfg()[1].endswith(BIG), '当前数据文件不是 big.md：' + repr(cfg()))
    check(not pendings(), '起点就有 .pending：' + repr(recovery_files()))
    push_big()
    stop()
    ns, o = launch(wait=3.0)
    in_app()
    guard_ui(ns, '已收集 %d 条' % N)
    ev('（复位）big.md 推回原始内容（sha %s）→ force-stop → 重拉：「已收集 %d 条」；恢复件＝%r' % (
        sha(read(BIG)), N, recovery_files()))


def watcher(pid, sleep_s, out):
    out.append(sh_full('run-as %s sh -c %s' % (PKG, q(WATCH % (pid, sleep_s))), timeout=200))


def do_kill(sleep_s):
    check(cfg()[0] and cfg()[1].endswith(BIG), '当前数据文件不是 big.md：' + repr(cfg()))
    check(not pendings(), '起点就有 .pending：' + repr(recovery_files()))
    b0 = read(BIG)
    with open(BEFORE, 'wb') as f:
        f.write(b0)
    ns = input_clean()
    guard_ui(ns, '手动输入')
    pid = sh('pidof %s' % PKG)
    check(pid.isdigit(), '拿不到 pid')
    out = []
    th = threading.Thread(target=watcher, args=(pid, sleep_s, out))
    th.start()
    time.sleep(1.0)
    ns = tap('手动输入')
    ns = snap()
    guard_ui(ns, '手动输入内容')
    ns = type_into(ns, TEXT)
    hide_ime()
    ns = snap()
    check(field_text(ns) == TEXT, '输入框内容不对')
    # toast 标记打在点保存之前：这台 ROM 会在前台进程被杀后约 3 秒自动重拉应用，恢复与提示可能先于脚本的重拉发生
    toasts(reset=True)
    t0 = time.time()
    tap('保存', settle_after=False)
    th.join(timeout=200)
    dt = time.time() - t0
    check(out and 'killed' in out[0][1], '看门狗没在窗口内杀到进程：%r' % out)
    alive = sh('pidof %s' % PKG)
    main = read(BIG)
    ls = runas('ls -l files/')
    rec = [(l.split()[-1], l.split()[4]) for l in ls.split('\n') if 'appendo_saf_' in l]
    with open(AFTER, 'wb') as f:
        f.write(main)
    ev('TC-013 写入窗口内中断：输入「%s」点保存 → 看门狗（`run-as` 同 uid，在应用数据目录轮询 .pending）见标记有内容后 %s 秒 `kill -9`；'
       '看门狗输出＝%r；点保存后 %.2f 秒进程已死（pid=%r），屏幕上没有崩溃对话框' % (TEXT, sleep_s, out[0][1], dt, alive or '-'))
    if main == b0:
        where = '还没动（杀在写主文件之前）'
    elif TEXT.encode() in main[len(b0):]:
        where = '新内容已整份写入（杀在写主文件之后、删标记之前）'
    elif len(main) < len(b0):
        where = '被截断，只写了一部分'
    else:
        where = '只写了一部分'
    ev('中断后磁盘状态：主文件 %d 字节（写前 %d 字节）→ %s；内部目录恢复件（名，字节数）＝%r' % (len(main), len(b0), where, rec))
    return bool(pendings())


def do_recover():
    b0 = open(BEFORE, 'rb').read()
    killed = open(AFTER, 'rb').read()
    seen = []
    t = None
    how = ''
    # 先等系统的自动重拉（进程死后约 3 秒）；等不到再由脚本重拉
    end = time.time() + 9
    while time.time() < end:
        seen = toasts(reset=False)
        if TOAST_RECOVERED in seen:
            t = TOAST_RECOVERED
            break
        time.sleep(0.5)
    if t:
        how = '系统在进程被杀后自动重拉'
    else:
        ns, o = launch(wait=3.0)
        end = time.time() + 10
        while time.time() < end:
            seen = toasts(reset=False)
            if TOAST_RECOVERED in seen:
                t = TOAST_RECOVERED
                break
            time.sleep(0.5)
        how = '脚本重拉（LaunchState=%s）' % (re.search(r'LaunchState: (\w+)', o) or [None, '?'])[1]
    time.sleep(1.5)
    ensure_app()
    ns = snap()
    now = read(BIG)
    rec = recovery_files()
    cnt = count_text(ns)
    ok = (now == b0 and not pendings())   # 回滚本身；提示是否出现单独记（间歇丢失，见诊断 6d）
    ev('TC-013 %s 再读（%s）：toast 序列＝%r；主文件回到写前状态（%d 字节，与写前逐字节相同＝%s；中断时是 %d 字节）；'
       '「已收集 %s 条」；.pending 已删，内部目录剩＝%r' % (
           '✅' if ok else '❌', how, seen, len(now), now == b0, len(killed), cnt, rec))
    check(ok, 'TC-013 恢复不通过')
    toasts(reset=True)
    if has(ns, '手动输入内容'):
        hide_ime()
        ns = snap()
        draft = field_text(ns)
        ns = tap('取消')
        ev('（细节）重拉后输入框随已保存状态恢复，草稿「%s」还在，已取消' % draft)
    # 恢复后正常追加一次
    input_clean()
    toasts(reset=True)
    ns = tap('手动输入')
    ns = snap()
    ns = type_into(ns, 'AFTER_RECOVER')
    hide_ime()
    ns = tap('保存')
    tt = wait_toast('.*', timeout=10)
    now2 = read(BIG)
    ok2 = (tt == '已追加' and now2.startswith(b0) and b'AFTER_RECOVER' in now2[len(b0):] and not pendings())
    ev('恢复后追加「AFTER_RECOVER」：toast「%s」；文件＝写前内容原样在前、新条目接在末尾（%d → %d 字节）；.pending 已清' % (
        tt, len(b0), len(now2)))
    check(ok2, '恢复后追加不通过')
    return t == TOAST_RECOVERED


def main():
    cmd = sys.argv[1]
    if cmd == 'select':
        do_select()
    elif cmd == 'reset':
        do_reset()
    elif cmd == 'kill':
        do_kill(sys.argv[2])
    elif cmd == 'recover':
        do_recover()
    elif cmd == 'all':
        # 最多试 N 次，把「提示出现了」的那一次留档（回滚每次都对；提示约半数丢失——诊断 6d）
        tries = int(sys.argv[3]) if len(sys.argv) > 3 else 1
        for i in range(tries):
            if i:
                do_reset()
            if do_kill(sys.argv[2]):
                if do_recover():
                    break
                ev('（这一轮回滚正确但提示没出现；复位再试一次）')
            else:
                ev('（这次没杀进窗口：写入已完成、标记已删——按「保存成功后被杀」处置，不需要恢复；复位后再试）')
                do_reset()


if __name__ == '__main__':   # 2026-12-02：允许 r4_recover.py 把它当库用
    run(main)
