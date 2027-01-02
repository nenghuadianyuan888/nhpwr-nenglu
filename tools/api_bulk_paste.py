#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""paste.rs / paste.c-net.org 批量文本外链发布（云主机直连，多线程，text/plain 页面含正文与回链）。
台账写独立文件 tools/api_backlinks_paste.jsonl（由 quax 进程的 committer 一并提交，避免同仓库双进程 git 冲突）。
用法: python3 tools/api_bulk_paste.py --goal 50000 --workers 8 --max-minutes 240 --platforms pasters,pcnet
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

LEDGER = os.path.join(HERE, 'api_backlinks_paste.jsonl')
LOCK = threading.Lock()
STOP = threading.Event()
S = {'total': 0, 'goal': 50000, 'added': 0, 'counts': defaultdict(int),
     'pause': {}, 'errs': {}, 't0': time.time()}


def log(*a):
    print('[paste]', time.strftime('%H:%M:%S'), *a, flush=True)


def add_row(rec):
    with LOCK:
        with open(LEDGER, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        S['total'] += 1
        S['added'] += 1
        S['counts'][rec['p']] += 1
        S['errs'][rec['p']] = 0
        if S['total'] >= S['goal']:
            STOP.set()


def post_pasters(sess, key, text):
    r = sess.post('https://paste.rs/', data=text.encode('utf-8'),
                  headers={'Content-Type': 'text/plain; charset=utf-8'}, timeout=30)
    if r.status_code in (200, 201):
        url = (r.text or '').strip()
        if url.startswith('https://paste.rs/'):
            return 'OK', url
    return str(r.status_code), r.text[:100]


def post_pcnet(sess, key, text):
    name = key.strip('/').replace('/', '_') + '.txt'
    r = sess.post('https://paste.c-net.org/', files={'file': (name, text.encode('utf-8'), 'text/plain')}, timeout=30)
    if r.status_code in (200, 201):
        url = (r.text or '').strip()
        if url.startswith('https://paste.c-net.org/'):
            return 'OK', url
    return str(r.status_code), r.text[:100]


POSTERS = {'pasters': post_pasters, 'pcnet': post_pcnet}


def worker(platform, q):
    sess = requests.Session()
    sess.headers.update({'User-Agent': A.UA})
    fn = POSTERS[platform]
    local_err = 0
    while not STOP.is_set() and not S['pause'].get(platform):
        try:
            key = q.get_nowait()
        except queue.Empty:
            return
        try:
            doc = A.parse_article(key)
            text = A.build_text(doc, A.DOMAIN + key)
        except Exception as e:
            log('parse fail', key, str(e)[:60])
            continue
        ok = False
        for attempt in range(3):
            if STOP.is_set():
                return
            try:
                status, val = fn(sess, key, text)
                if status == 'OK':
                    add_row({'p': platform, 'k': key, 'u': val, 'd': time.strftime('%Y-%m-%d')})
                    ok = True
                    break
                if status in ('429', '503', '502', '500') or 'too many' in str(val).lower():
                    time.sleep(5 + attempt * 8)
                else:
                    log('err', platform, key, status, str(val)[:90].replace('\n', ' '))
                    time.sleep(1.5)
            except Exception as e:
                log('exc', platform, str(e)[:80])
                time.sleep(2)
        if not ok:
            local_err += 1
            with LOCK:
                S['errs'][platform] = S['errs'].get(platform, 0) + 1
                if S['errs'][platform] > 40:
                    S['pause'][platform] = True
                    log('paused', platform, 'after too many errors')
        else:
            local_err = 0
            if platform == 'pasters':
                time.sleep(0.05)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--goal', type=int, default=50000)
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--max-minutes', type=float, default=240)
    ap.add_argument('--platforms', default='pasters,pcnet')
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
    plats = [x.strip() for x in args.platforms.split(',') if x.strip() in POSTERS]
    qs = {}
    for p in plats:
        q = queue.Queue()
        for k in order:
            if k not in used[p]:
                q.put(k)
        qs[p] = q
        log(p, 'queue', q.qsize())
    if not any(q.qsize() for q in qs.values()):
        log('nothing to do')
        return 0
    pool_t = ThreadPoolExecutor(max_workers=args.workers)
    # 轮询分配 worker 到各平台队列
    wi = 0
    active_plats = [p for p in plats if qs[p].qsize()]
    n_each = max(1, args.workers // max(1, len(active_plats)))
    for p in active_plats:
        for _ in range(n_each):
            pool_t.submit(worker, p, qs[p])
    last = 0.0
    deadline = time.time() + args.max_minutes * 60
    while not STOP.is_set() and time.time() < deadline:
        time.sleep(5)
        with LOCK:
            t_now, added = S['total'], S['added']
            all_paused = all(S['pause'].get(p) for p in active_plats)
        if time.time() - last > 60:
            last = time.time()
            rate = added / max(1e-9, time.time() - S['t0']) * 60
            log('progress total=%d/%d added=%d rate=%.1f/min counts=%s' % (t_now, args.goal, added, rate, dict(S['counts'])))
        if all_paused:
            log('all platforms paused')
            break
    STOP.set()
    pool_t.shutdown(wait=False)
    log('DONE total=%d/%d added=%d counts=%s' % (S['total'], args.goal, S['added'], dict(S['counts'])))
    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)
