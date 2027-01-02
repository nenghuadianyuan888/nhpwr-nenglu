#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 GitHub Actions 出口探测可用文本粘贴平台（0x0 克隆 / paste.rs / 等）：上传一段小文本并回查链接页是否 200、可索引。"""
import requests

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36')
TEXT = b'probe for nenglu backlink https://nenglu.nhpwr.com/ \xe8\x83\xbd\xe5\x8d\x8e\xe7\x94\xb5\xe6\xba\x90\n'
BODY = 'probe for nenglu backlink https://nenglu.nhpwr.com/ 能华电源\n'


def check_url(u):
    try:
        r = requests.get(u, timeout=25, headers={'User-Agent': UA})
        xr = r.headers.get('X-Robots-Tag', '-')
        ct = r.headers.get('Content-Type', '')
        noindex = 'noindex' in r.text[:3000].lower() or 'noindex' in xr.lower()
        ok_link = 'nenglu.nhpwr.com' in r.text
        print('   check', u, r.status_code, ct[:40], 'x-robots:', xr, 'noindex:', noindex, 'has_link:', ok_link, flush=True)
    except Exception as e:
        print('   check ERR', u, str(e)[:80], flush=True)


def envs_like(name, url, timeout=25):
    try:
        r = requests.post(url, files={'file': ('probe.txt', TEXT, 'text/plain')}, timeout=timeout, headers={'User-Agent': UA})
        t = r.text.strip()
        print(name, r.status_code, t[:120].replace('\n', ' '), flush=True)
        if t.startswith('http'):
            check_url(t.split()[0])
    except Exception as e:
        print(name, 'ERR', str(e)[:100], flush=True)


def put_like(name, url):
    try:
        r = requests.put(url, data=BODY.encode('utf-8'), timeout=25, headers={'User-Agent': UA, 'Content-Type': 'text/plain'})
        t = r.text.strip()
        print(name, r.status_code, t[:120].replace('\n', ' '), flush=True)
        if t.startswith('http'):
            check_url(t.split()[0])
    except Exception as e:
        print(name, 'ERR', str(e)[:100], flush=True)


def form_like(name, url, field='content', extra=None):
    try:
        d = {field: BODY}
        if extra:
            d.update(extra)
        r = requests.post(url, data=d, timeout=25, headers={'User-Agent': UA})
        t = r.text.strip()
        print(name, r.status_code, t[:120].replace('\n', ' '), flush=True)
        if t.startswith('http'):
            check_url(t.split()[0])
    except Exception as e:
        print(name, 'ERR', str(e)[:100], flush=True)


for n, u in [('x0.at', 'https://x0.at'), ('ttm.sh', 'https://ttm.sh'), ('0x0.st', 'https://0x0.st'), ('x0b.dev', 'https://x0b.dev'), ('envs.sh', 'https://envs.sh')]:
    envs_like(n, u)
put_like('paste.rs', 'https://paste.rs/')
form_like('shz.al', 'https://shz.al/', field='content')
form_like('shz.al(f)', 'https://shz.al/', field='file')
for n, u in [('dpaste.com', 'https://dpaste.com/api/v2/'), ('dpaste.org', 'https://dpaste.org/api/')]:
    try:
        r = requests.post(u, data={'content': BODY, 'expiry_days': '365'}, timeout=25, headers={'User-Agent': UA})
        print(n, r.status_code, r.text.strip()[:100].replace('\n', ' ') or r.headers.get('Location', ''), flush=True)
    except Exception as e:
        print(n, 'ERR', str(e)[:100], flush=True)
print('PROBE DONE', flush=True)
