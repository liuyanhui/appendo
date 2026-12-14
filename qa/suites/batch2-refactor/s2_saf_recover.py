# -*- coding: utf-8 -*-
"""批次二 S10·S 组（二）：SAF 软恢复——TC-013 真机增强腿，含批次二 TD-090 的旧名恢复件兼容腿。
数据文件＝/sdcard/Download/appendo-qa/big.md（1500 条×约 4KB≈6MB，把写入窗口拉到可命中）。
恢复件两套命名：新名 appendo_saf_<URI 的 SHA-256 前 8 字节 16 位小写十六进制>_；旧名 appendo_saf_<uri.hashCode()>_。
用法（在仓库根目录：python -u -I qa/suites/batch2-refactor/s2_saf_recover.py <子命令>）：
  s2_saf_recover.py select            生成 big.md 并经菜单选为数据文件
  s2_saf_recover.py seed              追加一条让应用自己写出 .bak，核对新名；随后复位
  s2_saf_recover.py reset             big.md 推回原始内容 → force-stop → 重拉
  s2_saf_recover.py kill <秒> [次数]   写入窗口内杀进程（看门狗见 .pending 有内容即 kill -9）→ 重拉：回滚＋提示 → 再正常追加一条
  s2_saf_recover.py staged [次数]      摆「新名标记在、新名备份在、主文件截半」→ 冷启动：回滚＋提示
  s2_saf_recover.py legacy            旧名恢复件（旧版本留下）→ 升级后首次读：回滚＋提示＋旧件清理 → 再正常追加一条
  s2_saf_recover.py orphan            旧名孤立 .bak（无 .pending）：冷启动不回滚不提示；之后一次写成功即被清
  s2_saf_recover.py share [次数]      摆状态 → 分享接收（写路径）完成回滚并追加 → 再进主界面提示出现
  s2_saf_recover.py default           收尾：big.md 移走 → 失效对话框「回退默认」
  s2_saf_recover.py all               seed → kill → staged → legacy → orphan → share → default 连做
起点：select 需要停在默认模式；其余子命令需要当前数据文件已是 big.md。
断点续跑：`all` 拆成上面八腿，每过一腿进度立刻落盘（qa/out/b2-progress.json）；手机中途被拿走、拔线、进程被杀，
下次再跑 `all` 从第一腿没过的接着跑——已过的腿不重跑，证据行留在证据日志里。续跑时各腿先确认还在 big.md 上
（不是就重做 select），kill 腿先把 big.md 推回原始内容。全部腿都过了之后再跑 `all`：不碰手机，打印一行就退出。
选项（见 common.run_legs）：--fresh 整份重来；--from <腿名> 从这一腿起重来；--restore-only 只演练各腿的续跑起点（不记进度）。
单独点名的子命令（select／seed／kill …）不看进度、照常跑。"""
import datetime
import hashlib
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：common
from common import *  # noqa
from ev import input_clean  # noqa
from pk import pick, read, cfg, recovery_files, open_picker, REMOTE_DIR  # noqa

BIG = 'big.md'
N = 1500
PAD = 4000
BASE = datetime.datetime(2026, 3, 1, 0, 0, 0)
TEXT = 'RECOVER_TEST'
URI = 'content://com.android.externalstorage.documents/document/primary%3ADownload%2Fappendo-qa%2Fbig.md'
NEW_PREFIX = 'appendo_saf_' + hashlib.sha256(URI.encode('utf-8')).hexdigest()[:16] + '_'
LEGACY_PREFIX = 'appendo_saf_%d_' % java_hash(URI)
LOCAL_BIG = SAF_DIR + '/big.md'
BEFORE = SAF_DIR + '/big-before.md'
AFTER = SAF_DIR + '/big-after-kill.md'
HALF = SAF_DIR + '/big-half.md'
TOAST = mc('TOAST_RECOVERED_FROM_BACKUP')
APPENDED = mc('TOAST_APPENDED')
COUNT_N = '已收集 %d 条' % N

# 看门狗（沿 s6_recover.py 原配方）：在应用数据目录里轮询 .pending，一有内容就 sleep 后杀进程。
# 内层纯内建命令（不 fork），外层用时间封顶。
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


# ---------------- 小件 ----------------

def pendings():
    return [x for x in recovery_files() if x.endswith('_pending')]


def launch_state(o):
    m = re.search(r'LaunchState: (\w+)', o)
    return m.group(1) if m else '?'


def bak_len(name):
    o = runas('sh -c %s' % q('if [ -f files/%s ]; then wc -c < files/%s; fi' % (name, name))).strip()
    return int(o) if o.isdigit() else -1


def big_content():
    out = ['# Appendo\n']
    for i in range(N):
        ts = BASE + datetime.timedelta(milliseconds=i)
        out.append(entry(ts.strftime('%Y-%m-%d %H:%M:%S') + '.%03d' % (i % 1000), 'PAD_%04d ' % i + 'a' * PAD))
    return ''.join(out)


def big_before():
    return open(LOCAL_BIG, 'rb').read()


def push_big():
    data = big_before()
    adb_run(['push', LOCAL_BIG, REMOTE_DIR + '/' + BIG], None, 120)
    check(read(BIG) == data, 'big.md 推送后字节不一致')


def push_half(b0):
    half = b0[:len(b0) // 2]
    with open(HALF, 'wb') as f:
        f.write(half)
    adb_run(['push', HALF, REMOTE_DIR + '/' + BIG], None, 120)
    check(read(BIG) == half, '截断后的 big.md 与推送内容不一致')
    return half


def int_push(rel, data):
    """大文件进内部 files/<rel>：adb push 到 /data/local/tmp → run-as cp（不拿 stdin 管道喂 6MB），回读核对。"""
    tmp = SAF_DIR + '/_int_push.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    remote = '/data/local/tmp/appendo-b2-push.tmp'
    r = adb_run(['push', tmp, remote], None, 120)
    check(r.returncode == 0, '推送中转件失败：%s' % r.stderr.decode('utf-8', 'replace').strip()[-160:])
    sh('chmod 644 %s' % remote)
    runas('sh -c %s' % q('cp %s files/%s' % (remote, rel)))
    sh('rm -f %s' % remote)
    check(int_cat(rel) == data, '内部文件回读不一致：files/%s' % rel)


def append_one(text, timeout=15):
    """主界面手动输入追加一条，返回 (toast, 追加后的 big.md 字节)。调用前 mark() 过。"""
    input_clean()
    ns = tap('手动输入')
    ns = snap()
    guard_ui(ns, mc('DLG_INPUT_TITLE'))
    ns = type_into(ns, text)
    hide_ime()
    ns = tap(mc('BTN_SAVE'))
    return wait_toast('.*', timeout=timeout), read(BIG)


def rec_sizes():
    return [(l.split()[-1], l.split()[4]) for l in runas('ls -l files/').split('\n') if 'appendo_saf_' in l]


# ---------------- 子命令 ----------------

def do_select():
    check(not (cfg()[0] and cfg()[1] == URI), '当前数据文件已经是 big.md（要重选先跑 default 收尾）：%r' % (cfg(),))
    stop()
    left = recovery_files()
    if left:
        int_rm(*left)
    data = big_content().encode('utf-8')
    with open(LOCAL_BIG, 'wb') as f:
        f.write(data)
    sh('mkdir -p %s' % REMOTE_DIR)
    push_big()
    at('生成并推入 big.md')
    ev('TC-013 前置：生成 big.md（%d 条填充条目，%d 字节，sha %s）并推到 /sdcard/Download/appendo-qa/' % (N, len(data), sha(data)))
    ns = ensure_main()
    guard_ui(ns, '手动输入', '菜单')
    at('经选择器选 big.md')
    open_picker()
    ns = pick(BIG)
    in_app()
    time.sleep(1.0)
    ns = snap()
    ok = count_text(ns) == N and cfg()[1] == URI and sha(read(BIG)) == sha(data) and recovery_files() == []
    shot('b2-013-select')
    ev('TC-013 前置 %s：经菜单「自定义目录 → 打开已有文件」选 big.md：「已收集 %s 条」；配置＝自定义目录＋big.md 的 URI；'
       'big.md 字节不变（sha %s）；恢复件＝%r' % ('✅' if ok else '❌', count_text(ns), sha(data), recovery_files()))
    check(ok, '选 big.md 不通过：计数＝%r 配置＝%r' % (count_text(ns), cfg()))


def do_reset():
    check(cfg()[0] and cfg()[1] == URI, '当前数据文件不是 big.md（先跑 select）：%r' % (cfg(),))
    check(not pendings(), '起点就有 .pending：%r' % (recovery_files(),))
    push_big()
    at('big.md 推回原始内容后重拉')
    stop()
    ns, _ = cold_start(wait=3.0)
    ev('（复位）big.md 推回原始内容（sha %s）→ force-stop → 重拉：「已收集 %s 条」；恢复件＝%r' % (
        sha(big_before()), count_text(ns), recovery_files()))
    check(count_text(ns) == N, '复位后列表不是 %d 条：%r' % (N, count_text(ns)))


def clean_start(note):
    """回到已知起点：强停 → 清掉上一轮留下的恢复件（都是本脚本的测试产物）→ big.md 推回原始内容 → 重拉。"""
    check(cfg()[0] and cfg()[1] == URI, '当前数据文件不是 big.md（先跑 select）：%r' % (cfg(),))
    at('清场：%s' % note)
    stop()
    left = recovery_files()
    if left:
        int_rm(*left)
        ev('（%s：清掉上一轮留下的恢复件 %r）' % (note, left))
    do_reset()


def do_seed():
    clean_start('seed 起点')
    b0 = big_before()
    at('追加 SEED_ENTRY')
    mark()
    t, now = append_one('SEED_ENTRY')
    fs = sorted(recovery_files())
    ln = bak_len(NEW_PREFIX + 'bak')
    ok = (t == APPENDED and now.startswith(b0) and b'SEED_ENTRY' in now[len(b0):] and not pendings()
          and fs == [NEW_PREFIX + 'bak'] and ln == len(b0))
    ev('TC-013 新名核对 %s：追加「SEED_ENTRY」→ toast「%s」；主文件 %d → %d 字节；应用写出的备份件名＝%r'
       '（＝appendo_saf_<URI 的 SHA-256 前 8 字节 16 位小写十六进制>_bak）；.bak %d 字节（写前 %d 字节）；.pending 已清；'
       '旧名形态（%r）的文件没有产生' % ('✅' if ok else '❌', t, len(b0), len(now), fs, ln, len(b0), LEGACY_PREFIX + 'bak'))
    check(ok, '新名核对不通过：%r' % (rec_sizes(),))
    at('复位')
    do_reset()


def watcher(pid, sleep_s, out):
    out.append(sh_full('run-as %s sh -c %s' % (PKG, q(WATCH % (pid, sleep_s))), timeout=200))


def do_kill(sleep_s):
    check(cfg()[0] and cfg()[1] == URI, '当前数据文件不是 big.md：%r' % (cfg(),))
    check(not pendings(), '起点就有 .pending：%r' % (recovery_files(),))
    b0 = read(BIG)
    with open(BEFORE, 'wb') as f:
        f.write(b0)
    input_clean()
    guard_ui(snap(), '手动输入')
    pid = sh('pidof %s' % PKG)
    check(pid.isdigit(), '拿不到 pid：%r' % (pid,))
    out = []
    th = threading.Thread(target=watcher, args=(pid, sleep_s, out))
    th.start()
    time.sleep(1.0)
    at('看门狗已起，输入「%s」' % TEXT)
    ns = tap('手动输入')
    ns = snap()
    guard_ui(ns, mc('DLG_INPUT_TITLE'))
    ns = type_into(ns, TEXT)
    hide_ime()
    ns = snap()
    check(field_text(ns) == TEXT, '输入框内容不对：%r' % (field_text(ns),))
    # toast 标记打在点保存之前：这台 ROM 会在前台进程被杀后约 3 秒自动重拉应用，恢复与提示可能先于脚本的重拉发生
    mark()
    t0 = time.time()
    at('点保存，等看门狗在写入窗口内杀进程')
    tap(mc('BTN_SAVE'), settle_after=False)
    th.join(timeout=200)
    dt = time.time() - t0
    check(out and 'killed' in out[0][1], '看门狗没在窗口内杀到进程：%r' % (out,))
    at('读中断后的磁盘状态')
    alive = sh('pidof %s' % PKG)
    mid = read(BIG)
    rec = rec_sizes()
    with open(AFTER, 'wb') as f:
        f.write(mid)
    if mid == b0:
        where = '还没动（杀在写主文件之前）'
    elif TEXT.encode('utf-8') in mid[len(b0):]:
        where = '新内容已整份写入（杀在写主文件之后、删标记之前）'
    elif len(mid) < len(b0):
        where = '被截断，只写了一部分'
    else:
        where = '只写了一部分'
    ev('TC-013 写入窗口内中断：输入「%s」点保存 → 看门狗（run-as 同 uid，在应用数据目录轮询 .pending）见标记有内容后 %s 秒 kill -9；'
       '看门狗输出＝%r；点保存后 %.2f 秒进程已死（pid=%r），屏幕上没有崩溃对话框' % (TEXT, sleep_s, out[0][1], dt, alive or '-'))
    ev('TC-013 中断后磁盘状态：主文件 %d 字节（写前 %d 字节）→ %s；内部目录恢复件（名，字节数）＝%r' % (len(mid), len(b0), where, rec))
    names = [n for n, _ in rec]
    check(names == [NEW_PREFIX + 'bak', NEW_PREFIX + 'pending'] or not rec,
          '写入窗口内的恢复件名不是新名形态：%r' % (rec,))
    return bool(pendings())


def do_recover():
    at('等恢复提示')
    b0 = open(BEFORE, 'rb').read()
    killed = open(AFTER, 'rb').read()
    seen, hit, how, o = [], None, '', ''
    end = time.time() + 9   # 先等系统的自动重拉（进程死后约 3 秒）；等不到再由脚本重拉
    while time.time() < end:
        seen = toasts(reset=False)
        if TOAST in seen:
            hit = TOAST
            break
        time.sleep(0.5)
    if hit:
        how = '系统在进程被杀后自动重拉'
    else:
        ns, o = cold_start(wait=3.0)
        end = time.time() + 10
        while time.time() < end:
            seen = toasts(reset=False)
            if TOAST in seen:
                hit = TOAST
                break
            time.sleep(0.5)
        how = '脚本重拉（LaunchState=%s）' % launch_state(o)
    time.sleep(1.5)
    ensure_app()
    ns = snap()
    if has(ns, mc('DLG_INPUT_TITLE')):   # 重拉后输入框随已保存状态恢复，草稿还在：取消掉
        draft = field_text(ns)
        hide_ime()
        ns = tap(mc('BTN_CANCEL'))
        ev('（细节）重拉后输入框随已保存状态恢复，草稿「%s」还在，已取消' % draft)
    now = read(BIG)
    cnt = count_text(ns)
    ok = now == b0 and not pendings()
    ev('TC-013 %s 再读（%s）：toast 序列＝%r；主文件回到写前状态（%d 字节，与写前逐字节相同＝%s；中断时是 %d 字节）；'
       '「已收集 %s 条」；.pending 已删，内部目录剩＝%r' % (
           '✅' if ok else '❌', how, seen, len(now), now == b0, len(killed), cnt, recovery_files()))
    check(ok, 'TC-013 恢复不通过')
    at('恢复后追加 AFTER_RECOVER')
    mark()
    tt, now2 = append_one('AFTER_RECOVER')
    ok2 = tt == APPENDED and now2.startswith(b0) and b'AFTER_RECOVER' in now2[len(b0):] and not pendings()
    ev('TC-013 %s 恢复后追加「AFTER_RECOVER」：toast「%s」；文件＝写前内容原样在前、新条目接在末尾（%d → %d 字节）；.pending 已清' % (
        '✅' if ok2 else '❌', tt, len(b0), len(now2)))
    check(ok2, '恢复后追加不通过')
    return hit == TOAST


def do_kill_cmd(sleep_s, tries=1):
    shown_all = True
    res = []
    for i in range(tries):
        if i:
            do_reset()
        if do_kill(sleep_s):
            shown = do_recover()
            res.append('有' if shown else '无')
            shown_all = shown and shown_all
            ev('TC-013 kill｜第 %d/%d 次：回滚后「已从备份恢复」提示＝%s' % (i + 1, tries, res[-1]))
        else:
            ev('（第 %d 次没杀进窗口：写入已完成、标记已删——不需要恢复；复位后再试）' % (i + 1))
            do_reset()
    check(shown_all, '有杀进窗口却没提示的（%s）' % ''.join(res))


def stage(b0):
    """新版本的半写状态：停应用 → 主文件换成前一半 → 新名标记写上备份的字节数。"""
    bak = NEW_PREFIX + 'bak'
    ln = bak_len(bak)
    check(ln == len(b0), '新名 .bak 的长度（%d）与写前内容（%d）不一致' % (ln, len(b0)))
    check(not pendings(), '起点就有 .pending：%r' % (recovery_files(),))
    at('摆出半写状态')
    stop()
    half = push_half(b0)
    int_put(NEW_PREFIX + 'pending', str(len(b0)))
    check(int_cat(NEW_PREFIX + 'pending').decode('utf-8') == str(len(b0)), '标记内容不对')
    return half


def do_staged(n=1):
    clean_start('staged 起点')
    at('摆出新名备份')
    b0 = big_before()
    int_push(NEW_PREFIX + 'bak', b0)   # 新名备份＝写前全文（应用自己写出的那份逐字节相同——seed 腿核过）
    res = []
    for i in range(n):
        half = stage(b0)
        at('冷启动看回滚（第 %d 次）' % (i + 1))
        mark()
        ns, o = cold_start(wait=3.0)
        time.sleep(6.0)
        seen = toasts(reset=True)
        now = read(BIG)
        shown = TOAST in seen
        ok = shown and now == b0 and not pendings()
        res.append('有' if shown else '无')
        ev('TC-013 摆状态｜第 %d/%d 次：主文件截成一半（%d 字节）＋新名标记在（记 %d 字节）＋新名备份在 → 冷启动（LaunchState=%s）：'
           'toast 序列＝%r；主文件回到写前内容＝%s（%d 字节）；.pending 已删＝%s → %s' % (
               i + 1, n, len(half), len(b0), launch_state(o), seen, now == b0, len(now), not pendings(),
               '✅' if ok else '❌'))
        check(ok, '摆状态重拉这一轮不通过')
    ev('TC-013 ✅ 摆状态冷启动 %d 次：回滚 %d 次、提示 %d 次（%s）' % (n, n, res.count('有'), ''.join(res)))


def do_legacy():
    """批次二 TD-090 兼容腿：旧版本（uri.hashCode() 命名）留下恢复件 → 升级后首次读回滚并提示，旧件随后清理。"""
    clean_start('legacy 起点')
    at('摆出旧名恢复件')
    b0 = big_before()
    check(re.match(r'^appendo_saf_[0-9a-f]{16}_$', NEW_PREFIX) and re.match(r'^appendo_saf_-?\d+_$', LEGACY_PREFIX),
          '两套前缀形态不对：%r／%r' % (NEW_PREFIX, LEGACY_PREFIX))
    check(recovery_files() == [], '清场后仍有恢复件：%r' % (recovery_files(),))
    lbak, lpend = LEGACY_PREFIX + 'bak', LEGACY_PREFIX + 'pending'
    stop()
    half = push_half(b0)
    int_push(lbak, b0)
    int_put(lpend, str(len(b0)))
    check(int_cat(lpend).decode('utf-8') == str(len(b0)), '旧名标记内容不对')
    ev('TC-013 旧名兼容｜前置（模拟「旧版本写到一半被杀 → 升级」）：主文件截成一半（%d 字节）；旧名恢复件 %sbak（%d 字节＝写前全文）'
       '与 %spending（记 %d 字节）；新名恢复件不存在；旧名前缀＝%r（URI 的 Java hashCode）' % (
           len(half), LEGACY_PREFIX, bak_len(lbak), LEGACY_PREFIX, len(b0), LEGACY_PREFIX))
    at('冷启动：旧名恢复件回滚并提示')
    mark()
    ns, o = cold_start(wait=3.0)
    time.sleep(6.0)
    seen = toasts(reset=True)
    now = read(BIG)
    fs = sorted(recovery_files())
    shown = TOAST in seen
    ok = shown and now == b0 and fs == []
    ev('TC-013 %s 旧名恢复件：升级后首次读（冷启动，LaunchState=%s）：toast 序列＝%r；主文件回滚到写前内容＝%s（%d 字节，中断时 %d 字节）；'
       '旧名 .pending 与 .bak 均已清、新名恢复件从未产生（内部目录剩＝%r）' % (
           '✅' if ok else '❌', launch_state(o), seen, now == b0, len(now), len(half), fs))
    check(ok, '旧名恢复件兼容腿不通过')
    at('消费后再写一条')
    mark()
    tt, now2 = append_one('AFTER_LEGACY')
    fs2 = sorted(recovery_files())
    ok2 = (tt == APPENDED and now2.startswith(b0) and b'AFTER_LEGACY' in now2[len(b0):] and not pendings()
           and fs2 == [NEW_PREFIX + 'bak'])
    ev('TC-013 %s 旧名恢复件消费后再写一条「AFTER_LEGACY」：toast「%s」；主文件＝写前内容＋新条目（%d → %d 字节）；'
       '此时写出的备份件是新名 %r' % ('✅' if ok2 else '❌', tt, len(b0), len(now2), fs2))
    check(ok2, '旧名恢复件消费后的追加不通过')


def do_orphan():
    """旧名孤立 .bak（没有配套 .pending）：不参与判定——冷启动不回滚、不提示、主文件不动；之后一次写成功即被清。"""
    clean_start('orphan 起点')
    at('摆出旧名孤立备份')
    b0 = big_before()
    lbak = LEGACY_PREFIX + 'bak'
    stop()
    half = push_half(b0)
    int_push(lbak, b0)
    check(sorted(recovery_files()) == [lbak], '摆状态后恢复件不对：%r' % (recovery_files(),))
    at('冷启动：不回滚、不提示')
    mark()
    ns, o = cold_start(wait=3.0)
    time.sleep(6.0)
    seen = toasts(reset=True)
    now = read(BIG)
    fs = sorted(recovery_files())
    ok = TOAST not in seen and now == half and fs == [lbak]
    ev('TC-013 旧名孤立备份 %s：只有旧名 .bak、没有 .pending，主文件是半截 → 冷启动（LaunchState=%s）：toast 序列＝%r；'
       '主文件未被触碰＝%s（仍 %d 字节）；旧名 .bak 原样留着（读路径不清扫）＝%s' % (
           '✅' if ok else '❌', launch_state(o), seen, now == half, len(now), fs == [lbak]))
    check(ok, '旧名孤立备份腿（冷启动）不通过')
    at('写后清扫')
    do_reset()
    mark()
    tt, now2 = append_one('AFTER_ORPHAN')
    fs2 = sorted(recovery_files())
    ok2 = (tt == APPENDED and now2.startswith(b0) and b'AFTER_ORPHAN' in now2[len(b0):] and not pendings()
           and fs2 == [NEW_PREFIX + 'bak'])
    ev('TC-013 %s 旧名孤立备份：之后一次写成功（追加「AFTER_ORPHAN」，toast「%s」）→ 旧名 .bak 被清、写出的备份件是新名（内部目录＝%r）；'
       '主文件＝写前内容＋新条目' % ('✅' if ok2 else '❌', tt, fs2))
    check(ok2, '旧名孤立备份腿（写后清扫）不通过')


def do_share(n=1):
    clean_start('share 起点')
    at('摆出新名备份')
    b0 = big_before()
    int_push(NEW_PREFIX + 'bak', b0)
    for i in range(n):
        stage(b0)
        txt = 'AFTER_PATH_%d' % (i + 1)
        at('摆状态后分享（第 %d 次）' % (i + 1))
        mark()
        share(txt)
        t1 = wait_toast('.*', timeout=15)
        mid = read(BIG)
        time.sleep(1.5)
        seen_mid = toasts(reset=False)
        at('再进主界面看提示')
        mark()   # 再进主界面：第一次刷新应把写路径上那次回滚提示出来
        ns, o = cold_start(wait=4.0)
        time.sleep(2.0)
        seen = toasts(reset=True)
        now = read(BIG)
        tail_ok = now.startswith(b0) and txt.encode('utf-8') in now[len(b0):]
        ok = (t1 == mc('TOAST_RECEIVED') and tail_ok and not pendings() and TOAST in seen and TOAST not in seen_mid)
        ev('TC-013 share｜第 %d/%d 次：摆状态后分享文本 → 接收回执 toast「%s」（此时还没出恢复提示＝%s）；'
           '主文件＝写前内容原样在前＋新条目在末尾＝%s；.pending 已删＝%s → 再进主界面（LaunchState=%s）：toast 序列＝%r → %s' % (
               i + 1, n, t1, TOAST not in seen_mid, tail_ok, not pendings(), launch_state(o), seen, '✅' if ok else '❌'))
        check(ok, '写路径回滚后的提示没出现')
    ev('TC-013 ✅ 分享接收（写路径）完成回滚并追加 %d 次：再进主界面提示 %d 次' % (n, n))


def do_default():
    check(cfg()[0] and cfg()[1] == URI, '起点不是 big.md：%r' % (cfg(),))
    stop()
    sh('mv %s/%s %s/%s.moved' % (REMOTE_DIR, BIG, REMOTE_DIR, BIG))
    at('big.md 移走后冷启、回退默认')
    ns, _ = cold_start()
    guard_ui(ns, mc('DLG_SAF_INVALID_TITLE'), mc('BTN_FALLBACK_DEFAULT'))
    ns = tap(mc('BTN_FALLBACK_DEFAULT'))
    time.sleep(1.0)
    ns = snap()
    c = cfg()
    ok = c == (False, None) and recovery_files() == []
    ev('TC-013 收尾 %s：big.md 移走 → 冷启弹「%s」→「回退默认」：配置＝%r；主列表「已收集 %s 条」；恢复件＝%r（两套 .bak 随释放清掉）' % (
        '✅' if ok else '❌', mc('DLG_SAF_INVALID_TITLE'), c, count_text(ns), recovery_files()))
    sh('mv %s/%s.moved %s/%s' % (REMOTE_DIR, BIG, REMOTE_DIR, BIG))
    check(ok, '回退默认后不对')


def do_ensure_selected():
    """起点（第一腿）：数据文件已是 big.md、本地留有原始内容就什么都不做；否则重做 select。"""
    if cfg()[0] and cfg()[1] == URI and os.path.exists(LOCAL_BIG):
        ev('（当前数据文件已是 big.md，跳过 select）')
    else:
        do_select()


def ensure_on_big():
    at('续跑起点：确认还在 big.md 上')
    """续跑起点（select 之后各腿共用）：数据文件是 big.md、本地留有原始内容——不是就重做 select；本地那份不在了就按同一配方重新生成。"""
    if not (cfg()[0] and cfg()[1] == URI):
        do_select()
    elif not os.path.exists(LOCAL_BIG):
        data = big_content().encode('utf-8')
        with open(LOCAL_BIG, 'wb') as f:
            f.write(data)
        ev('（续跑）本地原始内容 %s 不在了——按同一配方重新生成（%d 字节，sha %s）' % (LOCAL_BIG, len(data), sha(data)))


def to_kill_start():
    at('续跑起点：big.md 推回原始内容')
    """kill 腿的续跑起点：big.md 推回原始内容、没有残留恢复件、应用重拉在主界面（同 seed 之后的局面）。"""
    ensure_on_big()
    clean_start('kill 起点')


def do_kill_once():
    do_kill_cmd(0.0, 1)


def do_staged_once():
    do_staged(1)


def do_share_once():
    do_share(1)


def do_all():
    """八腿连做（断点续跑）：每过一腿进度落盘；手机中途被拿走，下次 `all` 从第一腿没过的接着跑。
    select 之后的各腿本来就各自清场（clean_start），续跑只要确认还在 big.md 上；kill 腿的起点另由 to_kill_start 摆好。"""
    run_legs('s2_saf_recover', [
        ('select·选 big.md', do_ensure_selected, None),
        ('seed·新名核对', do_seed, ensure_on_big),
        ('kill·写入窗口内中断', do_kill_once, to_kill_start),
        ('staged·摆状态冷启动', do_staged_once, ensure_on_big),
        ('legacy·旧名恢复件', do_legacy, ensure_on_big),
        ('orphan·旧名孤立备份', do_orphan, ensure_on_big),
        ('share·写路径回滚', do_share_once, ensure_on_big),
        ('default·收回默认', do_default, ensure_on_big),
    ])
    if '--restore-only' in sys.argv and cfg()[0]:
        # 演练最后一腿停在 big.md 上，不留下自定义目录状态给后面的默认模式脚本
        stop()
        sh('rm -rf %s.bak; mv %s %s.bak' % (REMOTE_DIR, REMOTE_DIR, REMOTE_DIR))
        ns, _ = cold_start()
        guard_ui(ns, mc('DLG_SAF_INVALID_TITLE'), mc('BTN_FALLBACK_DEFAULT'))
        tap(mc('BTN_FALLBACK_DEFAULT'))
        time.sleep(1.0)
        sh('mv %s.bak %s' % (REMOTE_DIR, REMOTE_DIR))
        check(cfg() == (False, None), '演练收尾归位失败：配置仍是 %r' % (cfg(),))
        ev('（演练）s2_saf_recover 收尾归位：最后一腿的起点停在 big.md——测试目录临时改名 → 冷启弹失效对话框 →「回退默认」→ 目录改回')


def main():
    src_pin(('ui/MainScreen.kt', '"已收集 $entryCount 条"'), ('ui/MainScreen.kt', '"手动输入"'))
    wait_idle()
    expect_build()
    a = argv_args()   # 去掉 --fresh／--from／--restore-only 这些选项
    cmd = a[0] if a else 'all'
    if cmd == 'select':
        do_select()
    elif cmd == 'seed':
        do_seed()
    elif cmd == 'reset':
        do_reset()
    elif cmd == 'kill':
        do_kill_cmd(float(a[1]) if len(a) > 1 else 0.0, int(a[2]) if len(a) > 2 else 1)
    elif cmd == 'staged':
        do_staged(int(a[1]) if len(a) > 1 else 1)
    elif cmd == 'legacy':
        do_legacy()
    elif cmd == 'orphan':
        do_orphan()
    elif cmd == 'share':
        do_share(int(a[1]) if len(a) > 1 else 1)
    elif cmd == 'default':
        do_default()
    elif cmd == 'all':
        do_all()
    else:
        raise Fail('不认识的子命令：%r' % cmd)


run_b2(main)
