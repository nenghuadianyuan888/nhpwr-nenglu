#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""持续 API 外链发布：把站内技术文章镜像发布到 telegra.ph / graph.org / dpaste.com / envs.sh。
- 目标累计条数记在 state.goal（默认 10000），达成后自动空跑退出。
- 用 tools/api_backlinks.jsonl 追加式台账做去重（同一平台同一文章只发一次），state 只存 token/计数/限流。
- 每平台受 FLOOD_WAIT 限流时记录 flood_until 并跳过该平台，下次运行再继续。
用法: python3 tools/api_publish.py --quota telegraph=40,graph=40,dpaste=12,envs=12 [--dry] [--status]
"""
import argparse
import glob
import hashlib
import html
import json
import os
import random
import re
import sys
import time
from collections import defaultdict

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'docs')
STATE_PATH = os.path.join(ROOT, 'tools', 'api_publish_state.json')
LEDGER_PATH = os.path.join(ROOT, 'tools', 'api_backlinks.jsonl')
DOMAIN = 'https://nenglu.nhpwr.com'
AUTHOR = '济南能华机电'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/126.0 Safari/537.36')

PLATFORMS = {
    'telegraph': {'kind': 'telegraph', 'api': 'https://api.telegra.ph', 'host': 'telegra.ph', 'sleep': 1.1},
    'graph': {'kind': 'telegraph', 'api': 'https://api.graph.org', 'host': 'graph.org', 'sleep': 1.1},
    'dpaste': {'kind': 'dpaste', 'api': 'https://dpaste.com/api/v2/', 'sleep': 2.0},
    'envs': {'kind': 'envs', 'api': 'https://envs.sh', 'sleep': 1.0},
}
DEFAULT_QUOTA = 'telegraph=40,graph=40,dpaste=30,envs=30'


def log(*a):
    print('[api]', *a, flush=True)


# ---------------- state / ledger ----------------
def load_state():
    if os.path.exists(STATE_PATH):
        try:
            return json.load(open(STATE_PATH, encoding='utf-8'))
        except Exception:
            pass
    return {'goal': 10000, 'seed': 20270101, 'tokens': {}, 'flood': {}, 'fails': {}, 'created': time.strftime('%Y-%m-%d %H:%M:%S')}


def save_state(st):
    st['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
    tmp = STATE_PATH + '.tmp'
    json.dump(st, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
    os.replace(tmp, STATE_PATH)


def ledger_files():
    """所有外链台账文件：主台账 + 分片/批量台账（api_backlinks*.jsonl）"""
    return sorted(glob.glob(os.path.join(ROOT, 'tools', 'api_backlinks*.jsonl')))


def load_ledger():
    used = defaultdict(set)
    counts = defaultdict(int)
    total = 0
    for path in ledger_files():
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            p, k = o.get('p'), o.get('k')
            if not p or not k:
                continue
            used[p].add(k)
            counts[p] += 1
            total += 1
    return used, counts, total


def append_ledger(rec):
    with open(LEDGER_PATH, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')


# ---------------- content pool ----------------
def load_pool():
    pool = {}
    for f in sorted(glob.glob(os.path.join(DOCS, 'ai-index-*.json'))):
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        for p in (d.get('pages') or []):
            u = p.get('url', '')
            if '/tech/' not in u or p.get('lang', 'zh') != 'zh':
                continue
            path = u.replace(DOMAIN, '')
            if not path.startswith('/tech/') or path in pool:
                continue
            if not os.path.exists(os.path.join(DOCS, path.lstrip('/'))):
                continue
            pool[path] = {'title': (p.get('title') or '').replace('_能华机电', ''),
                          'desc': p.get('description') or ''}
    return pool


def ordered_keys(pool, seed):
    return sorted(pool, key=lambda k: hashlib.md5(('%s%s' % (seed, k)).encode('utf-8')).hexdigest())


def strip_tags(h):
    h = re.sub(r'<script.*?</script>|<style.*?</style>', '', h, flags=re.S)
    h = re.sub(r'<br\s*/?>', '\n', h)
    h = re.sub(r'<[^>]+>', '', h)
    return re.sub(r'[ \t]+', ' ', html.unescape(h)).strip()


TOKEN_RE = re.compile(r'<h2[^>]*>(.*?)</h2>|<h3[^>]*>(.*?)</h3>|<p[^>]*>(.*?)</p>|<ul[^>]*>(.*?)</ul>|<table[^>]*>(.*?)</table>', re.S)


def parse_article(path):
    full = os.path.join(DOCS, path.lstrip('/'))
    s = open(full, encoding='utf-8').read()
    m = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
    title = strip_tags(m.group(1)) if m else path
    m = re.search(r'<meta name="description" content="([^"]*)"', s)
    desc = html.unescape(m.group(1)) if m else ''
    m = re.search(r'<div class="crumb">(.*?)</div>', s, re.S)
    product_url, product_name = '', ''
    if m:
        links = re.findall(r'<a href="(/product/[^"]+)">(.*?)</a>', m.group(1))
        if links:
            product_url, product_name = links[-1][0], strip_tags(links[-1][1])
    i = s.find('<div class="prose">')
    seg = s[i:s.find('<div class="note"', i)] if i >= 0 else ''
    j = seg.find('<h2>相关阅读</h2>')
    if j >= 0:
        seg = seg[:j]
    blocks = []
    if seg:
        for m in TOKEN_RE.finditer(seg):
            if m.group(1) is not None:
                blocks.append(('h3', strip_tags(m.group(1))))
            elif m.group(2) is not None:
                blocks.append(('h4', strip_tags(m.group(2))))
            elif m.group(3) is not None:
                blocks.append(('p', strip_tags(m.group(3))))
            elif m.group(4) is not None:
                items = [strip_tags(x) for x in re.findall(r'<li[^>]*>(.*?)</li>', m.group(4), re.S)]
                if items:
                    blocks.append(('ul', [x for x in items if x]))
            else:
                rows = re.findall(r'<tr>(.*?)</tr>', m.group(5), re.S)
                vals = []
                for r in rows:
                    tds = [strip_tags(x) for x in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.S)]
                    if len(tds) >= 2 and tds[0] and tds[0] not in ('关键指标',):
                        vals.append('%s：%s' % (tds[0], tds[1]))
                if vals:
                    blocks.append(('table', vals))
    return {'title': title, 'desc': desc, 'product_url': product_url,
            'product_name': product_name, 'blocks': blocks}


def link_node(href, text):
    return {'tag': 'a', 'attrs': {'href': href}, 'children': [text]}


def build_nodes(doc, art_url):
    nodes = [{'tag': 'p', 'children': [doc['desc'] or doc['title']]}]
    size = len(doc['desc'])
    cnt = 0
    for kind, val in doc['blocks']:
        if cnt >= 16 or size > 3600:
            break
        if kind in ('h3', 'h4'):
            nodes.append({'tag': kind, 'children': [val[:90]]})
            cnt += 1
        elif kind == 'p':
            t = val[:420]
            nodes.append({'tag': 'p', 'children': [t]})
            size += len(t)
            cnt += 1
        elif kind == 'ul':
            items = val[:6]
            nodes.append({'tag': 'ul', 'children': [{'tag': 'li', 'children': [x[:180]]} for x in items]})
            cnt += 1
        elif kind == 'table':
            nodes.append({'tag': 'p', 'children': ['关键参数参考：' + '；'.join(x[:110] for x in val[:8]) + '。']})
            cnt += 1
    nodes.append({'tag': 'h3', 'children': ['相关资料与选型入口']})
    lis = [{'tag': 'li', 'children': [link_node(art_url, doc['title'][:80])]}]
    if doc['product_url']:
        lis.append({'tag': 'li', 'children': [link_node(DOMAIN + doc['product_url'], doc['product_name'] + '产品选型与参数')]})
    lis.append({'tag': 'li', 'children': [link_node(DOMAIN + '/product.html', '能华机电产品中心')]})
    lis.append({'tag': 'li', 'children': [link_node(DOMAIN + '/', '多端口能量路由器与光储直柔微电网系统厂家 · 济南能华机电')]})
    nodes.append({'tag': 'ul', 'children': lis})
    return nodes


def build_text(doc, art_url):
    lines = [doc['title'], '', doc['desc'], '']
    for kind, val in doc['blocks'][:16]:
        if kind == 'h3':
            lines += ['【' + val + '】', '']
        elif kind == 'h4':
            lines += ['## ' + val, '']
        elif kind == 'p':
            lines += [val[:420], '']
        elif kind == 'ul':
            lines += ['- ' + x[:180] for x in val[:6]] + ['']
        elif kind == 'table':
            lines += ['· ' + x[:120] for x in val[:8]] + ['']
    lines += ['相关资料：', art_url]
    if doc['product_url']:
        lines.append(DOMAIN + doc['product_url'])
    lines += [DOMAIN + '/product.html', DOMAIN + '/', '',
              '济南能华机电设备有限公司 · 多端口能量路由器 / 柔性互联装置 / 光储直柔微电网系统 / 光伏MPPT控制器 / PCS双向逆变器 / 离网逆变电源 / 双向DC/DC变换器']
    return '\n'.join(lines)


# ---------------- publishers ----------------
class Flood(Exception):
    def __init__(self, sec):
        self.sec = sec


def _flood_sec(err_text, default=1800):
    digits = ''.join(ch if ch.isdigit() else ' ' for ch in str(err_text)).split()
    for d in digits:
        try:
            n = int(d)
            if n > 30:
                return (n % 100000) + 60
        except Exception:
            pass
    return default


def ensure_token(sess, st, platform):
    tok = (st.get('tokens') or {}).get(platform)
    if tok:
        return tok
    api = PLATFORMS[platform]['api']
    r = sess.get(api + '/createAccount', params={'short_name': 'nenglu', 'author_name': AUTHOR}, timeout=30)
    j = r.json()
    if not j.get('ok'):
        err = str(j.get('error') or '')
        if 'FLOOD' in err:
            raise Flood(_flood_sec(err))
        raise RuntimeError('createAccount failed: %s' % err[:120])
    tok = j['result']['access_token']
    st.setdefault('tokens', {})[platform] = tok
    log('created account', platform, 'token len', len(tok))
    return tok


def pub_telegraph(sess, st, platform, title, nodes):
    api, host = PLATFORMS[platform]['api'], PLATFORMS[platform]['host']
    for attempt in (1, 2):
        tok = ensure_token(sess, st, platform)
        data = {'access_token': tok, 'title': title[:120], 'author_name': AUTHOR,
                'content': json.dumps(nodes, ensure_ascii=False), 'return_content': 'false'}
        r = sess.post(api + '/createPage', data=data, timeout=40)
        try:
            j = r.json()
        except Exception:
            return 'ERR', 'http_%s' % r.status_code
        if j.get('ok'):
            res = j['result']
            url = res.get('url') or ('https://%s/%s' % (host, res.get('path', '')))
            return 'OK', url
        err = str(j.get('error') or '')
        if 'FLOOD' in err:
            return 'FLOOD', _flood_sec(err)
        if 'ACCESS_TOKEN' in err and attempt == 1:
            st.get('tokens', {}).pop(platform, None)
            continue
        return 'ERR', err[:120]
    return 'ERR', 'token'


def pub_dpaste(sess, title, text):
    for payload in ({'content': text, 'title': title[:120], 'syntax': 'text', 'expiry_days': '365'},
                    {'content': text, 'expiry_days': '365'}):
        r = sess.post(PLATFORMS['dpaste']['api'], data=payload, timeout=40)
        if r.status_code == 429:
            return 'FLOOD', 1800
        t = r.text.strip()
        if r.status_code in (200, 201) and t.startswith('http'):
            return 'OK', t.split()[0]
        last = 'http_%s %s' % (r.status_code, t[:80].replace('\n', ' '))
        if r.status_code not in (400, 422):
            break
    return 'ERR', last


def pub_envs(sess, title, text):
    r = sess.post(PLATFORMS['envs']['api'],
                  files={'file': ('nenglu-article.txt', text.encode('utf-8'), 'text/plain')}, timeout=40)
    t = r.text.strip()
    if r.status_code in (200, 201) and t.startswith('http'):
        return 'OK', t.split()[0]
    if r.status_code == 429:
        return 'FLOOD', 1800
    return 'ERR', 'http_%s %s' % (r.status_code, t[:80].replace('\n', ' '))


# ---------------- main ----------------
def parse_quota(s):
    q = {}
    for part in s.split(','):
        part = part.strip()
        if not part:
            continue
        k, _, v = part.partition('=')
        if k in PLATFORMS:
            q[k] = int(v or 0)
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--quota', default=DEFAULT_QUOTA)
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--status', action='store_true')
    ap.add_argument('--max-hours', type=float, default=0, help='单次运行时间上限（小时），到时提前收尾')
    ap.add_argument('--rounds', type=int, default=1, help='同一进程内连续跑几轮（每轮按 quota 发一轮）')
    ap.add_argument('--round-sleep', type=float, default=20)
    args = ap.parse_args()

    st = load_state()
    goal = int(st.get('goal') or 10000)
    used, counts, total = load_ledger()
    if args.status or args.dry:
        log('status total=%d/%d counts=%s flood=%s' % (total, goal, dict(counts), st.get('flood', {})))
        if args.status:
            return 0
    pool = load_pool()
    order = ordered_keys(pool, st.get('seed') or 20270101)
    log('pool=%d total=%d/%d counts=%s' % (len(order), total, goal, dict(counts)))

    if total >= goal:
        log('goal reached: %d/%d, nothing to do' % (total, goal))
        return 0

    quota = parse_quota(args.quota)
    plats = list(PLATFORMS)  # 固定平台序号，按份额旋转文章池，避免 telegraph/graph 发同一篇文章造成站外重复
    started = time.time()
    for rnd in range(1, max(1, args.rounds) + 1):
      round_pub = 0
      for platform in quota:
          if total >= goal:
              break
          q = quota[platform]
          if q <= 0:
              continue
          fu = float((st.get('flood') or {}).get(platform) or 0)
          if fu > time.time():
              log('skip', platform, 'flood_wait_until', time.strftime('%H:%M:%S', time.localtime(fu)))
              continue
          cfg = PLATFORMS[platform]
          sess = requests.Session()
          sess.headers.update({'User-Agent': UA})
          used_p = used[platform]
          pi = plats.index(platform)
          off = (pi * len(order)) // len(plats)
          porder = order[off:] + order[:off]
          todo = [k for k in porder if k not in used_p]
          log(platform, 'used', len(used_p), 'todo', len(todo), 'quota', q)
          n = errs = 0
          for key in todo:
              if n >= q or total >= goal:
                  break
              if args.max_hours and time.time() - started > args.max_hours * 3600:
                  log('time budget reached, stop')
                  break
              fkey = '%s|%s' % (platform, key)
              if int((st.get('fails') or {}).get(fkey, 0)) >= 3:
                  continue
              try:
                  doc = parse_article(key)
              except Exception as e:
                  log('parse fail', key, str(e)[:80])
                  st.setdefault('fails', {})[fkey] = 3
                  continue
              if args.dry:
                  nodes = build_nodes(doc, DOMAIN + key)
                  print(json.dumps({'p': platform, 'k': key, 'title': doc['title'][:60], 'nodes': len(nodes), 'chars': len(json.dumps(nodes, ensure_ascii=False))}, ensure_ascii=False))
                  n += 1
                  continue
              art_url = DOMAIN + key
              try:
                  if cfg['kind'] == 'telegraph':
                      status, val = pub_telegraph(sess, st, platform, doc['title'], build_nodes(doc, art_url))
                  elif cfg['kind'] == 'dpaste':
                      status, val = pub_dpaste(sess, doc['title'], build_text(doc, art_url))
                  else:
                      status, val = pub_envs(sess, doc['title'], build_text(doc, art_url))
              except Flood as e:
                  st.setdefault('flood', {})[platform] = time.time() + e.sec
                  log('FLOOD(createAccount)', platform, e.sec, 's -> skip platform')
                  save_state(st)
                  break
              except Exception as e:
                  status, val = 'ERR', '%s: %s' % (type(e).__name__, str(e)[:100])
              if status == 'OK':
                  rec = {'p': platform, 'k': key, 'u': val, 'd': time.strftime('%Y-%m-%d')}
                  append_ledger(rec)
                  used_p.add(key)
                  counts[platform] += 1
                  total += 1
                  n += 1
                  errs = 0
                  if n % 10 == 0:
                      save_state(st)
                  log('OK', platform, '%d/%d' % (total, goal), val)
                  time.sleep(cfg.get('sleep', 1.2))
              elif status == 'FLOOD':
                  sec = int(val) if str(val).isdigit() else 1800
                  st.setdefault('flood', {})[platform] = time.time() + sec
                  log('FLOOD_WAIT', platform, sec, 's -> back off')
                  save_state(st)
                  break
              else:
                  st.setdefault('fails', {})[fkey] = int(st.get('fails', {}).get(fkey, 0)) + 1
                  errs += 1
                  log('ERR', platform, key, str(val)[:100])
                  if errs >= 6:
                      log('too many errors on', platform, '-> stop this run')
                      break
                  time.sleep(2.5)
          save_state(st)
          round_pub += n
          log('== platform summary', platform, 'published', n, 'total', total, '/', goal)
      save_state(st)
      log('== round %d/%d published %d total %d/%d counts %s' % (rnd, args.rounds, round_pub, total, goal, dict(counts)))
      if total >= goal:
          break
      if args.max_hours and time.time() - started > args.max_hours * 3600:
          log('time budget reached, stop')
          break
      if round_pub == 0 and rnd >= 2:
          log('nothing published this round (all flooded?), stop')
          break
      if rnd < args.rounds:
          time.sleep(args.round_sleep)

    save_state(st)
    log('DONE total=%d/%d counts=%s' % (total, goal, dict(counts)))
    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)
