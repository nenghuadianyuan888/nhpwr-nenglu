# -*- coding: utf-8 -*-
"""全量 IndexNow 推送（Bing / Yandex / Naver / Seznam 等共用接口）。

读取 docs/sitemap.xml（sitemapindex）→ 各分片 URL → 每批 5000 条（IndexNow 单次上限 10000）
POST 到 https://api.indexnow.org/indexnow 与 https://www.bing.com/indexnow
回执写入 tools/indexnow_receipt.json（只保留最近 5 次）。

用法: python3 tools/indexnow_full.py [--dry-run] [--batch 5000]
GitHub Actions: .github/workflows/full-index-push.yml（每周一次 + 手动触发）
"""
import os, sys, re, json, time, datetime, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
TOOLS = os.path.join(ROOT, "tools")
DOMAIN = "https://nenglu.nhpwr.com"
HOST = "nenglu.nhpwr.com"
ENDPOINTS = ["https://api.indexnow.org/indexnow", "https://www.bing.com/indexnow"]


def load(name, default=None):
    p = os.path.join(TOOLS, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def collect_urls():
    sm = open(os.path.join(DOCS, "sitemap.xml"), encoding="utf-8").read()
    urls = []
    if "<sitemapindex" in sm:
        for su in re.findall(r"<loc>(.*?)</loc>", sm):
            f = os.path.join(DOCS, su.replace(DOMAIN + "/", ""))
            if os.path.exists(f):
                urls += re.findall(r"<loc>(.*?)</loc>", open(f, encoding="utf-8").read())
    else:
        urls = re.findall(r"<loc>(.*?)</loc>", sm)
    seen, out = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def post(endpoint, key, batch):
    data = json.dumps({"host": HOST, "key": key, "keyLocation": f"{DOMAIN}/{key}.txt", "urlList": batch}).encode("utf-8")
    req = urllib.request.Request(endpoint, data=data, headers={"Content-Type": "application/json; charset=utf-8",
                                                               "User-Agent": "nhpwr-indexnow/1.0"})
    try:
        r = urllib.request.urlopen(req, timeout=60)
        return {"status": r.status}
    except Exception as e:
        code = getattr(e, "code", None)
        return {"status": code, "error": str(e)[:160]}


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    batch_size = 5000
    for i, a in enumerate(args):
        if a == "--batch":
            batch_size = int(args[i + 1])
    cfg = load("indexnow.json", {})
    key = os.environ.get("INDEXNOW_KEY") or cfg.get("key", "")
    urls = collect_urls()
    batches = [urls[i:i + batch_size] for i in range(0, len(urls), batch_size)]
    print(f"urls={len(urls)} batches={len(batches)} key={'set' if key else 'missing'}", flush=True)
    if dry:
        for i, b in enumerate(batches):
            print(i + 1, len(b), b[0], "...", b[-1])
        return
    if not key:
        sys.exit("INDEXNOW_KEY missing")
    rec = {"date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "urls": len(urls),
           "batches": len(batches), "results": []}
    ok = 0
    for i, b in enumerate(batches):
        row = {"batch": i + 1, "count": len(b)}
        for ep in ENDPOINTS:
            res = post(ep, key, b)
            row[ep] = res
            healthy = res.get("status") in (200, 202)
            if healthy:
                ok += 1
            print(i + 1, ep, res, flush=True)
        rec["results"].append(row)
        time.sleep(2)
    hist = load("indexnow_receipt.json", [])
    hist = (hist + [rec])[-5:]
    json.dump(hist, open(os.path.join(TOOLS, "indexnow_receipt.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"done ok_requests={ok}/{len(batches) * len(ENDPOINTS)}")


if __name__ == "__main__":
    main()
