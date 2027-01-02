#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第二轮探测：从 GitHub Actions 出口试 catbox / qu.ax / oshi.at / tmpfiles / txt.fyi / shz.al / paste.rs"""
import requests

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'
BODY = 'probe for nenglu backlink https://nenglu.nhpwr.com/ 能华电源\n'


def check(u):
    try:
        r = requests.get(u, timeout=20, headers={'User-Agent': UA})
        xr = r.headers.get('X-Robots-Tag', '-')
        noindex = ('noindex' in r.text[:3000].lower()) or ('noindex' in xr.lower())
        print('   check', u[:90], r.status_code, (r.headers.get('Content-Type') or '')[:30], 'xrobots:', xr[:30],
              'noindex:', noindex, 'has_link:', 'nenglu.nhpwr.com' in r.text, flush=True)
    except Exception as e:
        print('   check ERR', str(e)[:80], flush=True)


def tryit(name, fn):
    try:
        r = fn()
        t = (r.text or '').strip().replace('\n', ' ')
        print(name, r.status_code, t[:130], flush=True)
        u = ''
        for w in t.split():
            if w.startswith('http'):
                u = w.strip('",}'); break
        if not u and r.headers.get('Location'):
            u = r.headers['Location']
        if u:
            check(u)
    except Exception as e:
        print(name, 'ERR', str(e)[:90], flush=True)


tryit('catbox', lambda: requests.post('https://catbox.moe/user/api.php', data={'reqtype': 'fileupload'},
                                      files={'fileToUpload': ('probe.txt', BODY.encode(), 'text/plain')}, timeout=25, headers={'User-Agent': UA}))
tryit('qu.ax file', lambda: requests.post('https://qu.ax/upload.php', files={'file': ('probe.txt', BODY.encode(), 'text/plain')}, timeout=25, headers={'User-Agent': UA}))
tryit('qu.ax files[]', lambda: requests.post('https://qu.ax/upload.php', files={'files[]': ('probe.txt', BODY.encode(), 'text/plain')}, timeout=25, headers={'User-Agent': UA}))
tryit('oshi', lambda: requests.post('https://oshi.at', data={'expire': '43200'}, files={'f': ('probe.txt', BODY.encode(), 'text/plain')}, timeout=25, headers={'User-Agent': UA}))
tryit('tmpfiles', lambda: requests.post('https://tmpfiles.org/api/v1/upload', files={'file': ('probe.txt', BODY.encode(), 'text/plain')}, timeout=25, headers={'User-Agent': UA}))
tryit('txt.fyi', lambda: requests.post('https://txt.fyi/', data=BODY.encode(), timeout=25, headers={'User-Agent': UA}))
tryit('shz.al multipart content', lambda: requests.post('https://shz.al', files={'content': (None, BODY)}, timeout=25, headers={'User-Agent': UA}))
tryit('shz.al multipart file', lambda: requests.post('https://shz.al', files={'file': ('probe.txt', BODY.encode(), 'text/plain')}, timeout=25, headers={'User-Agent': UA}))
tryit('paste.rs put', lambda: requests.put('https://paste.rs/', data=BODY.encode(), timeout=25, headers={'User-Agent': UA}))
tryit('glanote', lambda: requests.post('https://glanote.com/api/articles', json={'title': 'probe nenglu', 'content': 'probe https://nenglu.nhpwr.com/ 能华电源'}, timeout=25, headers={'User-Agent': UA}))
print('PROBE2 DONE', flush=True)
