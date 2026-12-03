# -*- coding: utf-8 -*-
"""R2：TC-102 的目标选择步与同名指路步——TD-094 修复后的真机回归。
两宿主（主界面「移入」／工作区「移入其他主题」）× 两步 × 两种恢复（uiMode 重建／进程死亡重拉），共 8 条腿。
用法：r2_restore.py prep                 先备数据：没有 QA%Topic2 就经主界面移入流程建一个空主题
      r2_restore.py <腿> [<腿> ...]      腿＝main-select-ui | main-select-kill | main-same-ui | main-same-kill |
                                        ws-select-ui | ws-select-kill | ws-same-ui | ws-same-kill
结束把夜间模式还原成 custom_schedule。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, entries_ui, card_center, field_text, hide_ime, type_into,
                clear_field, to_main, restore_night, run)

TOPIC = 'QA%Topic'
TOPIC2 = 'QA%Topic2'
DRAFT = {'main': 'qa%topic2', 'ws': 'QA%TOPIC2'}   # 同名草稿：大小写不同，仍应判为同名并重推导出 QA%Topic2


def texts(ns):
    return [n['text'] for n in ns if n['text']]


def night(m, wait=2.5):
    sh('cmd uimode night ' + m)
    time.sleep(wait)


def kill_relaunch(wait=3.0):
    """进程死亡重拉：先按 HOME（系统只在 Activity 停下时保存状态）→ 同 uid kill -9 → 冷启动。"""
    key(3)
    time.sleep(1.8)
    pid = sh('pidof %s' % PKG)
    check(pid.isdigit(), '拿不到 pid')
    runas('kill -9 %s' % pid)
    time.sleep(1.5)
    check(sh('pidof %s' % PKG) == '', '进程没死')
    ns, o = launch(wait=wait)
    in_app()
    return ns, (re.search(r'LaunchState: (\w+)', o) or [None, '?'])[1]


def select_top(ns):
    top = entries_ui(ns)[0][1]
    x, y = card_center(ns, top, 0)
    tap(xy=(x, y))
    ns = snap()
    guard_ui(ns, '已选 1 条')
    return ns


def open_select(host):
    to_main()
    if host == 'main':
        ns = snap()
        if has(ns, '退出多选'):
            ns = tap('退出多选')
        ns = tap('多选')
        guard_ui(ns, '已选 0 条')
        ns = select_top(ns)
        ns = tap('移入')
    else:
        ns = tap('主题')
        ns = tap(TOPIC)
        in_app()
        guard_ui(ns, TOPIC, '多选')
        ns = tap('多选')
        guard_ui(ns, '已选 0 条')
        ns = select_top(ns)
        ns = tap('移入其他主题')
    guard_ui(ns, '移入主题', '新建主题…')
    return ns


def open_same(host):
    ns = open_select(host)
    ns = tap('新建主题…')
    guard_ui(ns, '新建主题')
    if field_text(ns) != '':   # 命名草稿关窗不丢（修订⑤）——上一次留下的先清掉
        ns = clear_field(ns)
    ns = type_into(ns, DRAFT[host])
    hide_ime()
    ns = snap()
    check(field_text(ns) == DRAFT[host], '输入框内容不对：%r' % field_text(ns))
    ns = tap('创建')
    guard_ui(ns, '移入该主题')   # 同名指路框的确认钮
    return ns


def judge(host, step, ns):
    t = texts(ns)
    if step == 'select':
        if host == 'main':
            ok = TOPIC in t and TOPIC2 in t
        else:
            ok = TOPIC2 in t and TOPIC not in t   # 工作区的目标列表排除当前主题
        return ok, [x for x in t if x != '移入主题']
    body = [x for x in t if x.startswith('已存在同名主题“')]   # 标题也叫「已存在同名主题」，正文带引号
    ok = len(body) == 1 and (TOPIC2 in body[0])
    return ok, t


def close_flow(host, step, ns):
    """关掉流程、退多选；工作区再退回主界面。"""
    if step == 'same':
        ns = tap('取消')            # 指路框「取消」→ 回命名框（草稿保留）
        ns = snap()
        guard_ui(ns, '新建主题')
        ns = tap('取消')            # 命名框「取消」→ 回目标选择框
    for _ in range(6):
        ns = snap()
        if has(ns, '退出多选'):
            break
        if any(has(ns, d) for d in ('移入主题', '新建主题…', '已存在同名主题', '移入该主题')):
            key(4)
        else:
            break
    if has(ns, '退出多选'):
        ns = tap('退出多选')
    if host == 'ws':
        ensure_app()
        ns = snap()
        for _ in range(3):
            if has(ns, '手动输入'):
                break
            if has(ns, '返回'):
                ns = tap('返回')
            ns = snap()
    return ns


def leg(host, step, how):
    name = '%s-%s-%s' % (host, step, how)
    ns = open_same(host) if step == 'same' else open_select(host)
    ok0, t0 = judge(host, step, ns)
    ev('R2 %s｜恢复前：%s → %s' % (name, '✅' if ok0 else '❌', t0))
    check(ok0, '恢复前的界面就不对')
    shot('r2-%s-before' % name)
    if how == 'ui':
        night('yes')
        first_ok, _ = judge(host, step, parse(dump()))   # 重建后的第一眼（不等稳定）
        ns = snap()
        in_app()
        ok1, t1 = judge(host, step, ns)
        shot('r2-%s-dark' % name)
        night('no', 3.0)
        ns = snap()
        in_app()
        ok2, t2 = judge(host, step, ns)
        how_txt = 'uiMode 重建（切深色 → 切浅色）'
    else:
        ns, ls = kill_relaunch(wait=0.8)
        first_ok, _ = judge(host, step, parse(dump()))   # 重拉后的第一眼（不等稳定）
        ns = snap()
        in_app()
        ok1, t1 = judge(host, step, ns)
        shot('r2-%s-relaunch' % name)
        time.sleep(2.0)
        ns = snap()
        in_app()
        ok2, t2 = judge(host, step, ns)
        how_txt = '进程死亡重拉（HOME → kill -9 → 冷启动，LaunchState=%s）' % ls
    ok = ok1 and ok2
    ev('R2 %s %s｜%s → 稳定后：%s %s；再等 2 秒／切回浅色：%s %s；重建后第一眼（不等稳定）%s' % (
        '✅' if ok else '❌', name, how_txt, '' if ok1 else '（不符）', t1, '' if ok2 else '（不符）', t2,
        '列表已就位' if first_ok else '列表还没到位（补数是异步的）'))
    close_flow(host, step, ns)
    check(ok, '这条腿不通过：%s' % name)


def prep():
    to_main()
    ns = tap('主题')
    if has(ns, TOPIC2):
        ev('R2 备数据：主题页已有「%s」，不重建：%s' % (TOPIC2, texts(ns)))
        tap('返回')
        return
    tap('返回')
    ns = open_select('main')
    ns = tap('新建主题…')
    guard_ui(ns, '新建主题')
    if field_text(ns) != '':
        ns = clear_field(ns)
    ns = type_into(ns, TOPIC2)
    hide_ime()
    ns = tap('创建')
    guard_ui(ns, '取消', '移入')
    body = [x for x in texts(ns) if x.startswith('将 1 条移入')]
    ns = tap('取消')
    ns = snap()
    ev('R2 备数据：经主界面移入流程「新建主题…」建空主题「%s」（进确认框「%s」后取消，空主题保留）' % (TOPIC2, body[:1]))
    ns = tap('退出多选')
    ns = tap('主题')
    check(has(ns, TOPIC) and has(ns, TOPIC2), '主题页没看到两个主题：%s' % texts(ns))
    ev('R2 备数据：主题页＝%s' % texts(ns))
    tap('返回')


def main():
    # 用户当场在用手机：等到连续 60 秒没有触摸再接管屏幕（最多等 30 分钟）；起点只要求不是深色覆盖
    check('yes' not in sh('cmd uimode night'), '夜间模式被别处改成了深色常驻')
    wait_user_idle(60.0, 1800.0)
    a = sys.argv[1:]
    try:
        if a == ['prep']:
            prep()
            return
        check(a, '没给腿名')
        for x in a:
            host, step, how = x.split('-')
            leg(host, step, how)
    finally:
        restore_night()


run(main, night=True)
