#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""vm 直连批量 API 外链发布器（快速补齐累计 goal=10000）：
  - envs.sh：多线程上传纯文本（text/plain 直出回链，可收录）
  - dpaste.com：单线程按 ~1.15s/条 节流（站点限速 1 req/s/IP）
台账直接追加到 tools/api_backlinks.jsonl（与 Actions 的 api_publish.py 共用同一格式/去重），
每隔若干秒自动 git pull --rebase + commit + push。与 Actions cron 互斥：跑之前先把 cron 停掉。

用法: python3 tools/api_bulk_vm.py --goal 10000 --envs-workers 4 --dpaste-interval 1.15
"""
import argparse
import json
import os
import queue
import subprocess
import sys
import threading
import time
from collections import defaultdict

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import api_publish as A  # noqa: E402

LOCK = threading.Lock()
STOP = threading.Event()
STATE = {'total': 0, 'goal': 10000, 'added': 0, 'errs': 0, 'plat_errs': defaultdict(int),
         'counts': defaultdict(int), 'paused': set(), 't0': time.time()}
ENVS_API = 'https://envs.sh'
DPASTE_API = 'https://dpaste.com/api/v2/'


def log(*a):
    print('[bulk]', time.strftime('%H:%M:%S'), *a, flush=True)


def git_commit_push(msg):
    def run(cmd):
        return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=120)
    try:
        run(['git', 'add', 'tools/api_backlinks.jsonl'])
        if run(['git', 'diff', '--cached', '--quiet']).returncode != 0:
            r = run(['git', '-c', 'user.name=nh-bot', '-c', 'user.email=bot@nhpwr.com', 'commit', '-q', '-m', msg])
            if r.returncode != 0:
                log('commit err', (r.stderr or r.stdout)[:120])
                return
        for _ in range(6):
            r = run(['git', 'pull', '--rebase', '-q', 'origin', 'main'])
            if r.returncode == 0:
                if run(['git', 'push', '-q', 'origin', 'HEAD:main']).returncode == 0:
                    log('pushed:', msg)
                    return
            else:
                run(['git', 'rebase', '--abort'])
            time.sleep(3)
        log('push failed:', msg)
    except Exception as e:
        log('git err', str(e)[:100])


def add_row(lock_held_rec):
    with LOCK:
        A.append_ledger(lock_held_rec)
        STATE['total'] += 1
        STATE['added'] += 1
        STATE['counts'][lock_held_rec['p']] += 1
        STATE['errs'] = 0
        if STATE['total'] >= STATE['goal']:
            STOP.set()


def make_envs_worker(q, name):
    def worker():
        s = requests.Session()
        s.headers.update({'User-Agent': A.UA})
        while not STOP.is_set() and 'envs' not in STATE['paused']:
            try:
                key = q.get_nowait()
            except queue.Empty:
                return
            try:
                doc = A.parse_article(key)
                text = A.build_text(doc, A.DOMAIN + key)
                fname = key.strip('/').replace('/', '_') + '.txt'
                ok = False
                for attempt in range(3):
                    if STOP.is_set():
                        return
                    try:
                        r = s.post(ENVS_API, files={'file': (fname, text.encode('utf-8'), 'text/plain')}, timeout=40)
                        t = r.text.strip()
                        if r.status_code in (200, 201) and t.startswith('http'):
                            add_row({'p': 'envs', 'k': key, 'u': t.split()[0], 'd': time.strftime('%Y-%m-%d')})
                            ok = True
                            break
                        if r.status_code in (429, 503):
                            time.sleep(8 + attempt * 8)
                        else:
                            log('envs err', key, r.status_code, t[:80])
                            time.sleep(2)
                    except Exception as e:
                        log('envs exc', key, str(e)[:80])
                        time.sleep(3)
                if not ok:
                    with LOCK:
                        STATE['plat_errs']['envs'] += 1
                        if STATE['plat_errs']['envs'] > 40:
                            STATE['paused'].add('envs')
                            log('envs paused after too many errors')
            except Exception as e:
                log('envs inner', str(e)[:80])
    return worker


def dpaste_loop(q):
    s = requests.Session()
    s.headers.update({'User-Agent': A.UA})
    last = [0.0]
    iv = STATE['dpaste_interval']

    def pace():
        with LOCK:
            dt = time.time() - last[0]
            if dt < iv:
                time.sleep(iv - dt)
            last[0] = time.time()

    while not STOP.is_set() and 'dpaste' not in STATE['paused']:
        try:
            key = q.get_nowait()
        except queue.Empty:
            return
        try:
            doc = A.parse_article(key)
            text = A.build_text(doc, A.DOMAIN + key)
            ok = False
            for attempt in range(4):
                if STOP.is_set():
                    return
                pace()
                try:
                    r = s.post(DPASTE_API, data={'content': text, 'expiry_days': '365'}, timeout=40)
                    loc = (r.headers.get('Location') or '').strip()
                    if not loc.startswith('http'):
                        t = r.text.strip()
                        loc = t.split()[0] if t.startswith('http') else ''
                    if loc.startswith('http'):
                        add_row({'p': 'dpaste', 'k': key, 'u': loc, 'd': time.strftime('%Y-%m-%d')})
                        ok = True
                        break
                    if r.status_code in (429, 503):
                        time.sleep(12 + attempt * 10)
                    else:
                        log('dpaste err', key, r.status_code, r.text[:80].replace('\n', ' '))
                        time.sleep(3)
                except Exception as e:
                    log('dpaste exc', key, str(e)[:80])
                    time.sleep(4)
            if not ok:
                with LOCK:
                    STATE['plat_errs']['dpaste'] += 1
                    if STATE['plat_errs']['dpaste'] > 25:
                        STATE['paused'].add('dpaste')
                        log('dpaste paused after too many errors')
        except Exception as e:
            log('dpaste inner', str(e)[:80])


def committer(interval):
    while not STOP.is_set():
        STOP.wait(interval)
        with LOCK:
            n = STATE['added'] - STATE.get('committed', 0)
        if n > 0:
            git_commit_push('api backlinks vm %s (+%d)' % (time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime()), n))
            with LOCK:
                STATE['committed'] = STATE['added']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--goal', type=int, default=10000)
    ap.add_argument('--envs-workers', type=int, default=4)
    ap.add_argument('--dpaste-interval', type=float, default=1.15)
    ap.add_argument('--dpaste-on', type=int, default=1)
    ap.add_argument('--max-minutes', type=float, default=120)
    ap.add_argument('--committer', type=float, default=0, help='每 N 秒自动 commit+push 一次（默认 0=只在结束时提交；运行中自动提交会与追加写文件句柄冲突）')
    args = ap.parse_args()
    STATE['goal'] = args.goal
    STATE['dpaste_interval'] = args.dpaste_interval

    st = A.load_state()
    used, counts, total = A.load_ledger()
    STATE['total'] = total
    STATE['counts'] = defaultdict(int, counts)
    log('start total=%d/%d counts=%s' % (total, args.goal, dict(counts)))
    pool = A.load_pool()
    order = A.ordered_keys(pool, st.get('seed') or 20270101)
    n = len(order)
    # 文章切片错开：envs 取前 70%，dpaste 从中间往后，避免同一篇文章被两平台重复发
    envs_order = order[: int(n * 0.7)]
    dpaste_order = order[int(n * 0.5):] + order[: int(n * 0.2)]
    q_envs = queue.Queue()
    for k in envs_order:
        if k not in used['envs']:
            q_envs.put(k)
    q_dpaste = queue.Queue()
    for k in dpaste_order:
        if k not in used['dpaste']:
            q_dpaste.put(k)
    log('queues envs=%d dpaste=%d' % (q_envs.qsize(), q_dpaste.qsize()))
    if total >= args.goal:
        log('goal already reached')
        return 0

    threads = []
    if args.committer:
        t = threading.Thread(target=committer, args=(args.committer,), daemon=True)
        t.start()
        threads.append(t)
    for i in range(max(1, args.envs_workers)):
        t = threading.Thread(target=make_envs_worker(q_envs, i), daemon=True)
        t.start()
        threads.append(t)
    if args.dpaste_on:
        t = threading.Thread(target=dpaste_loop, args=(q_dpaste,), daemon=True)
        t.start()
        threads.append(t)

    deadline = time.time() + args.max_minutes * 60
    last_report = 0
    while not STOP.is_set() and time.time() < deadline:
        time.sleep(5)
        with LOCK:
            t_now, added, postponed = STATE['total'], STATE['added'], set(STATE['paused'])
        if time.time() - last_report > 60:
            last_report = time.time()
            rate = added / max(1e-9, (time.time() - STATE['t0'])) * 60
            log('progress total=%d/%d added=%d rate=%.1f/min paused=%s counts=%s' % (
                t_now, args.goal, added, rate, sorted(postponed), dict(STATE['counts'])))
        if postponed >= {'envs', 'dpaste'} or (not args.dpaste_on and 'envs' in postponed):
            log('all platforms paused, exit')
            break
        if q_envs.empty() and (q_dpaste.empty() or not args.dpaste_on):
            time.sleep(20)
            if q_envs.empty() and (q_dpaste.empty() or not args.dpaste_on):
                log('queues empty, exit')
                break

    STOP.set()
    with LOCK:
        added = STATE['added']
        log('DONE total=%d/%d added=%d counts=%s' % (STATE['total'], args.goal, added, dict(STATE['counts'])))
    if added > STATE.get('committed', 0):
        git_commit_push('api backlinks vm +%d' % (added - STATE.get('committed', 0)))
    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)
