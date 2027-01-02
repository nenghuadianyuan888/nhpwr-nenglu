#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qu.ax 批量文本外链发布（云主机直连，多线程 upload.php → https://qu.ax/<id> HTML 页面含正文与回链，保留约 31 天）。
台账追加 tools/api_backlinks.jsonl（p=quax），每 120s 自动 git pull --rebase + commit + push。
用法: python3 tools/api_bulk_quax.py --goal 50000 --workers 6 --max-minutes 240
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
from concurrent.futures import ThreadPoolExecutor

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import api_publish as A  # noqa: E402

API = 'https://qu.ax/upload.php'
LOCK = threading.Lock()
STOP = threading.Event()
S = {'total': 0, 'goal': 50000, 'added': 0, 'committed': 0, 'counts': defaultdict(int),
     'paused': False, 'errs': 0, 't0': time.time(), 'workers': 0}
COMMIT_LOCK = threading.Lock()


def log(*a):
    print('[quax]', time.strftime('%H:%M:%S'), *a, flush=True)


def git_commit_push(msg):
    def run(cmd):
        return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=120)

    with COMMIT_LOCK:
        try:
            if not os.path.exists(os.path.join(HERE, 'api_backlinks_paste.jsonl')):
                open(os.path.join(HERE, 'api_backlinks_paste.jsonl'), 'a', encoding='utf-8').close()
            run(['git', 'add', 'tools/api_backlinks.jsonl', 'tools/api_backlinks_paste.jsonl'])
            if run(['git', 'diff', '--cached', '--quiet']).returncode != 0:
                r = run(['git', '-c', 'user.name=nh-bot', '-c', 'user.email=bot@nhpwr.com', 'commit', '-q', '-m', msg])
                if r.returncode != 0:
                    log('commit err', (r.stderr or r.stdout)[:120])
                    return
            # 用 merge 而不是 rebase：发布线程在持续追加写 api_backlinks.jsonl，rebase 会因脏工作区直接失败；
            # 远端提交只动 s<N>.jsonl，与台账文件不重叠，merge 可直接通过（--autostash 也兜底）。
            for _ in range(8):
                run(['git', 'fetch', '-q', 'origin', 'main'])
                m = run(['git', '-c', 'rebase.autoStash=true', 'merge', '-q', '--no-edit', 'origin/main'])
                if m.returncode != 0:
                    run(['git', 'merge', '--abort'])
                    time.sleep(2)
                    continue
                if run(['git', 'push', '-q', 'origin', 'HEAD:main']).returncode == 0:
                    log('pushed:', msg)
                    return
                time.sleep(3)
            log('push failed:', msg)
        except Exception as e:
            log('git err', str(e)[:100])


def add_row(rec):
    with LOCK:
        A.append_ledger(rec)
        S['total'] += 1
        S['added'] += 1
        S['counts'][rec['p']] += 1
        S['errs'] = 0
        if S['total'] >= S['goal']:
            STOP.set()


def worker(q):
    sess = requests.Session()
    sess.headers.update({'User-Agent': A.UA})
    while not STOP.is_set() and not S['paused']:
        try:
            key = q.get_nowait()
        except queue.Empty:
            return
        try:
            doc = A.parse_article(key)
            text = A.build_text(doc, A.DOMAIN + key)
            ok = False
            for attempt in range(3):
                if STOP.is_set():
                    return
                try:
                    r = sess.post(API, files={'file': (key.strip('/').replace('/', '_') + '.txt', text.encode('utf-8'), 'text/plain')},
                                  timeout=40)
                    try:
                        j = r.json()
                    except Exception:
                        j = {}
                    if r.status_code == 200 and j.get('success'):
                        url = ((j.get('files') or [{}])[0].get('url') or '').strip()
                        if url.startswith('http'):
                            add_row({'p': 'quax', 'k': key, 'u': url, 'd': time.strftime('%Y-%m-%d')})
                            ok = True
                            break
                    if r.status_code in (429, 503):
                        time.sleep(6 + attempt * 6)
                    else:
                        log('err', key, r.status_code, r.text[:80].replace('\n', ' '))
                        time.sleep(2)
                except Exception as e:
                    log('exc', key, str(e)[:80])
                    time.sleep(3)
            if not ok:
                with LOCK:
                    S['errs'] += 1
                    if S['errs'] > 60:
                        S['paused'] = True
                        log('paused after too many errors')
        except Exception as e:
            log('inner', str(e)[:80])


def committer(interval):
    while not STOP.is_set():
        STOP.wait(interval)
        r = subprocess.run(['git', 'status', '--porcelain', '--', 'tools/api_backlinks.jsonl', 'tools/api_backlinks_paste.jsonl'],
                           cwd=ROOT, capture_output=True, text=True)
        dirty = [x for x in r.stdout.splitlines() if x.strip()]
        if dirty:
            with LOCK:
                n = S['added'] - S['committed']
            git_commit_push('api backlinks +%d %s' % (max(n, 0), time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime())))
            with LOCK:
                S['committed'] = S['added']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--goal', type=int, default=50000)
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--max-minutes', type=float, default=240)
    ap.add_argument('--commit-every', type=float, default=120)
    args = ap.parse_args()
    S['goal'] = args.goal
    st = A.load_state()
    used, counts, total = A.load_ledger()
    S['total'] = total
    S['counts'] = defaultdict(int, counts)
    log('start total=%d/%d counts=%s' % (total, args.goal, dict(counts)))
    if total >= args.goal:
        log('goal reached')
        return 0
    pool = A.load_pool()
    order = A.ordered_keys(pool, st.get('seed') or 20270101)
    q = queue.Queue()
    for k in order:
        if k not in used['quax']:
            q.put(k)
    log('quax queue', q.qsize())
    if q.qsize() == 0:
        log('nothing to do')
        return 0

    threading.Thread(target=committer, args=(args.commit_every,), daemon=True).start()
    pool_t = ThreadPoolExecutor(max_workers=args.workers)
    for _ in range(args.workers):
        pool_t.submit(worker, q)
    last = 0.0
    deadline = time.time() + args.max_minutes * 60
    while not STOP.is_set() and time.time() < deadline and not S['paused']:
        time.sleep(5)
        with LOCK:
            t_now, added = S['total'], S['added']
        if time.time() - last > 60:
            last = time.time()
            rate = added / max(1e-9, time.time() - S['t0']) * 60
            log('progress total=%d/%d added=%d rate=%.1f/min counts=%s' % (t_now, args.goal, added, rate, dict(S['counts'])))
    STOP.set()
    pool_t.shutdown(wait=False)
    time.sleep(2)
    with LOCK:
        added = S['added']
        pending = added - S['committed']
    log('DONE total=%d/%d added=%d pending_commit=%d' % (S['total'], args.goal, added, pending))
    if pending > 0:
        git_commit_push('api backlinks quax +%d' % pending)
    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)
