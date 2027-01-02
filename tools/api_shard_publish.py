#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""telegra.ph / graph.org 分片并行发布器（GitHub Actions 上用：每个 shard 跑在独立 runner IP 上、独立新账号 token）。

用法: python3 tools/api_shard_publish.py --shard 3 --shards 32 --quota 500 --platforms telegraph,graph
- 文章切片：按平台错开偏移后取 todo（台账未发过的文章），再取 todo[shard::shards]，各 shard 天然不重叠。
- 每个 shard 写自己的台账 tools/api_backlinks_s<shard>.jsonl（api_publish.load_ledger 会聚合所有 api_backlinks*.jsonl）。
- 遇 FLOOD_WAIT 即停止该平台（保留已发结果），遇 ACCESS_TOKEN 错误自动重建账号。
"""
import argparse
import hashlib
import json
import os
import sys
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import api_publish as A  # noqa: E402

API = {
    'telegraph': {'api': 'https://api.telegra.ph', 'host': 'telegra.ph'},
    'graph': {'api': 'https://api.graph.org', 'host': 'graph.org'},
}


def log(*a):
    print('[shard]', time.strftime('%H:%M:%S'), *a, flush=True)


def new_account(sess, api):
    try:
        r = sess.get(api + '/createAccount', params={'short_name': 'nenglu', 'author_name': A.AUTHOR}, timeout=30)
        j = r.json()
    except Exception as e:
        return 'ERR', str(e)[:100]
    if j.get('ok'):
        return 'OK', j['result']['access_token']
    err = str(j.get('error') or '')
    if 'FLOOD' in err:
        return 'FLOOD', A._flood_sec(err)
    return 'ERR', err[:100]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shard', type=int, default=0)
    ap.add_argument('--shards', type=int, default=32)
    ap.add_argument('--quota', type=int, default=500, help='每个平台本 shard 最多发布条数')
    ap.add_argument('--platforms', default='telegraph,graph')
    ap.add_argument('--dpaste-quota', type=int, default=0, help='每 shard 额外发多少条 dpaste（0=不发）')
    ap.add_argument('--dpaste-sleep', type=float, default=1.3)
    ap.add_argument('--sleep', type=float, default=1.0)
    ap.add_argument('--goal', type=int, default=50000)
    args = ap.parse_args()

    used, counts, total = A.load_ledger()
    log('start total=%d/%d counts=%s shard=%d/%d' % (total, args.goal, dict(counts), args.shard, args.shards))
    if total >= args.goal:
        log('goal reached, nothing to do')
        return 0

    st = A.load_state()
    pool = A.load_pool()
    order = A.ordered_keys(pool, st.get('seed') or 20270101)
    n = len(order)
    plats = ['telegraph', 'graph']
    out_path = os.path.join(HERE, 'api_backlinks_s%d.jsonl' % args.shard)
    filed = sum(1 for _ in open(out_path, encoding='utf-8')) if os.path.exists(out_path) else 0
    log('pool=%d shard_file_rows=%d' % (n, filed))

    for platform in [x.strip() for x in args.platforms.split(',') if x.strip()]:
        if platform not in API:
            continue
        cfg = API[platform]
        pi = plats.index(platform)
        off = (pi * n) // len(plats)
        porder = order[off:] + order[:off]
        todo = [k for k in porder if k not in used[platform]]
        # 稳定分片归属（按 key 的 md5 取模）：同一篇永远归同一 shard，重复跑/轮转跑都不会跨 shard 撞车
        mine = [k for k in todo if int(hashlib.md5(k.encode('utf-8')).hexdigest(), 16) % args.shards == args.shard][: args.quota]
        log(platform, 'todo', len(todo), 'mine', len(mine))
        if not mine:
            continue
        sess = requests.Session()
        sess.headers.update({'User-Agent': A.UA})
        stt, tok = new_account(sess, cfg['api'])
        if stt != 'OK':
            log(platform, 'createAccount fail', stt, str(tok)[:120])
            continue
        log(platform, 'new token len', len(tok))
        n_ok = 0
        errs = 0
        flood = False
        with open(out_path, 'a', encoding='utf-8') as fo:
            for key in mine:
                if total >= args.goal:
                    break
                try:
                    doc = A.parse_article(key)
                    nodes = A.build_nodes(doc, A.DOMAIN + key)
                except Exception as e:
                    log(platform, 'parse fail', key, str(e)[:80])
                    continue
                status = 'ERR'
                val = ''
                for attempt in (1, 2):
                    try:
                        data = {'access_token': tok, 'title': doc['title'][:120], 'author_name': A.AUTHOR,
                                'content': json.dumps(nodes, ensure_ascii=False), 'return_content': 'false'}
                        r = sess.post(cfg['api'] + '/createPage', data=data, timeout=40)
                        j = r.json()
                    except Exception as e:
                        status, val = 'ERR', '%s %s' % (type(e).__name__, str(e)[:80])
                        time.sleep(2)
                        continue
                    if j.get('ok'):
                        res = j['result']
                        url = res.get('url') or ('https://%s/%s' % (cfg['host'], res.get('path', '')))
                        status, val = 'OK', url
                        break
                    err = str(j.get('error') or '')
                    if 'FLOOD' in err:
                        status, val = 'FLOOD', A._flood_sec(err)
                        break
                    if 'ACCESS_TOKEN' in err and attempt == 1:
                        s2, t2 = new_account(sess, cfg['api'])
                        if s2 == 'OK':
                            tok = t2
                            continue
                        status, val = ('FLOOD', t2) if s2 == 'FLOOD' else ('ERR', str(t2)[:100])
                        break
                    status, val = 'ERR', err[:100]
                if status == 'OK':
                    rec = {'p': platform, 'k': key, 'u': val, 'd': time.strftime('%Y-%m-%d'), 's': args.shard}
                    fo.write(json.dumps(rec, ensure_ascii=False) + '\n')
                    fo.flush()
                    used[platform].add(key)
                    counts[platform] += 1
                    total += 1
                    n_ok += 1
                    errs = 0
                    if n_ok % 20 == 0:
                        log(platform, 'progress', n_ok, 'total', total, '/', args.goal)
                    time.sleep(args.sleep)
                elif status == 'FLOOD':
                    log('FLOOD_WAIT', platform, val, 's after', n_ok, '-> stop platform')
                    flood = True
                    break
                else:
                    errs += 1
                    log('ERR', platform, key, str(val)[:100])
                    if errs >= 6:
                        log(platform, 'too many errors, stop platform')
                        break
                    time.sleep(2)
        log('== platform summary', platform, 'published', n_ok, 'total', total, '/', args.goal, 'flood' if flood else '')
        time.sleep(1.5)
    if args.dpaste_quota > 0 and 'dpaste' in [x.strip() for x in args.platforms.split(',')]:
        todo = [k for k in order if k not in used['dpaste']]
        mine = [k for k in todo if int(hashlib.md5(k.encode('utf-8')).hexdigest(), 16) % args.shards == args.shard][: args.dpaste_quota]
        log('dpaste todo', len(todo), 'mine', len(mine))
        if mine:
            sess = requests.Session()
            sess.headers.update({'User-Agent': A.UA})
            n_ok = 0
            errs = 0
            stop_p = False
            with open(out_path, 'a', encoding='utf-8') as fo:
                for key in mine:
                    if total >= args.goal or stop_p:
                        break
                    try:
                        doc = A.parse_article(key)
                        text = A.build_text(doc, A.DOMAIN + key)
                    except Exception as e:
                        log('dpaste parse fail', key, str(e)[:60])
                        continue
                    status, val = A.pub_dpaste(sess, doc['title'], text)
                    if status == 'OK':
                        rec = {'p': 'dpaste', 'k': key, 'u': val, 'd': time.strftime('%Y-%m-%d'), 's': args.shard}
                        fo.write(json.dumps(rec, ensure_ascii=False) + '\n')
                        fo.flush()
                        used['dpaste'].add(key)
                        counts['dpaste'] = counts.get('dpaste', 0) + 1
                        total += 1
                        n_ok += 1
                        errs = 0
                        if n_ok % 20 == 0:
                            log('dpaste progress', n_ok, 'total', total, '/', args.goal)
                        time.sleep(args.dpaste_sleep)
                    elif 'blocked' in str(val).lower() or 'http_4' in str(val):
                        log('dpaste stopped:', str(val)[:100])
                        stop_p = True
                    else:
                        errs += 1
                        log('dpaste ERR', key, str(val)[:90])
                        if errs >= 4:
                            stop_p = True
                        time.sleep(2)
            log('== platform summary dpaste published', n_ok, 'total', total, '/', args.goal)
    log('DONE shard=%d total=%d/%d counts=%s' % (args.shard, total, args.goal, dict(counts)))
    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)
