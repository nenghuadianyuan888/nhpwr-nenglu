# -*- coding: utf-8 -*-
"""外链自动探测 + 自动提交（免登录目录站）。

探测：探测种子候选 URL、从聚合列表页抓候选链接，识别「无需登录、无云验证码、
带 URL 字段」的提交表单，自动生成字段映射并写入 tools/backlinks.json（type=auto）。
提交：按保存的映射重新抓取表单页（刷新隐藏 token / 算术验证题），填表 POST，
       结果写入 tools/backlinks_state.json。
用法：
  python3 tools/backlink_auto.py discover [--commit]
  python3 tools/backlink_auto.py submit   [--only name]
"""
import os, re, sys, json, time, html as htmlmod, random, datetime, ssl, http.cookiejar, urllib.request, urllib.parse, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

SITE = {
    "url": "https://nenglu.nhpwr.com/",
    "name": "Nenghua Energy Router & DC Microgrid",
    "title": "Nenghua Energy Router and PV-Storage-DC Microgrid Manufacturer",
    "title_short": "Nenghua Energy Router & Microgrid",
    "desc": "Jinan Nenghua manufactures multi-port energy routers, flexible interconnection devices, PV-storage-DC microgrid systems, MPPT controllers, PCS inverters and bidirectional DC/DC converters.",
    "desc_short": "Jinan Nenghua manufactures energy routers, flexible interconnection devices, PV-storage-DC microgrids, MPPT controllers, PCS and bidirectional DC/DC converters.",
    "keywords": "energy router, flexible interconnection device, PV-storage-DC microgrid, MPPT controller, PCS inverter, bidirectional DC/DC converter, off-grid inverter",
    "email": "18766446695@163.com",
    "person": "Nenghua Sales",
}

# 种子候选：已知/常见的免登录目录提交页
SEEDS = [
    "https://viesearch.com/submit",
    "https://www.activesearchresults.com/addwebsite.php",
    "https://www.247webdirectory.com/submit",
    "https://www.exactseek.com/add.html",
    "https://www.freewebsubmission.com/",
    "https://www.freeprwebdirectory.com/submit.php",
    "https://www.linkcentre.com/addurl/",
    "https://somuch.com/submit-links/",
    "https://www.a1webdirectory.org/submit",
    "https://gainweb.org/submit.php",
    "https://1abc.org/submit.php",
    "https://www.entireweb.com/free_submission/",
    "https://www.sonicrun.com/freelisting.html",
    "https://www.amfibi.com/addurl/",
    "https://www.1-hit.com/free-search-engine-submit.php",
    "https://www.jayde.com/submit.html",
    "https://zearches.com/?directory=business-company",
    "https://rjcwild.xyz/add.php",
    "https://www.submitexpress.com/free-url-submission.html",
    "https://www.add-business.com/submit.html",
    "https://www.websitepromotiondirectory.com/",
    "https://www.uk-web-directory.co.uk/submit.php",
    "https://www.free-seo-listing.com/submit.php",
    "https://www.directorycritic.com/free-directory-list.html",
]

# 聚合列表页：从里面自动抓 submit/addurl 链接扩充候选
LIST_PAGES = [
    "https://www.completeconnection.ca/search-engine-submission-sites-list/",
    "https://launchdirectories.com/free-web-directories",
]

CTX = ssl.create_default_context()
HINTS = ("energies", "energy", "power", "electrical", "solar", "pv", "industrial", "manufactur",
         "engineering", "utilities", "environment", "science", "technology", "business", "construction")


def load(n, d=None):
    p = os.path.join(TOOLS, n)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d


def save(n, o):
    json.dump(o, open(os.path.join(TOOLS, n), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def fetch(url, data=None, headers=None, timeout=25, opener=None):
    h = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
         "Accept-Language": "en-US,en;q=0.9"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    op = opener or urllib.request.build_opener(urllib.request.HTTPSHandler(context=CTX))
    r = op.open(req, timeout=timeout)
    body = r.read(400000).decode("utf-8", "ignore")
    return r.geturl(), r.status, body


def strip_tags(s):
    s = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", htmlmod.unescape(s)).strip()


def forms_of(page_html):
    return re.findall(r"<form[\s\S]*?</form>", page_html, re.I)


def fields_of(form_html):
    out = []
    for m in re.finditer(r"<(input|textarea|select)([^>]*)>", form_html, re.I):
        tag, attrs = m.group(1).lower(), m.group(2)
        def a(k):
            x = re.search(k + r'\s*=\s*["\']([^"\']*)["\']', attrs, re.I)
            return htmlmod.unescape(x.group(1)) if x else ""
        f = {"tag": tag, "type": a("type").lower(), "name": a("name"), "id": a("id"),
             "value": a("value"), "placeholder": a("placeholder"), "required": "required" in attrs.lower(),
             "checked": "checked" in attrs.lower(), "readonly": "readonly" in attrs.lower()}
        if tag == "select":
            j = form_html.find(m.group(0))
            seg = form_html[j: j + 60000]
            sm = re.search(r"<select[^>]*name=[\"']?%s[\"']?[^>]*>([\s\S]*?)</select>" % re.escape(f["name"]), seg, re.I)
            opts = []
            if sm:
                for o in re.finditer(r"<option[^>]*value=[\"']([^\"']*)[\"'][^>]*>([^<]*)", sm.group(1), re.I):
                    opts.append((o.group(1), strip_tags(o.group(2))))
            f["options"] = opts
        out.append(f)
    return out


def pick_select(f):
    opts = [(v, t.lower()) for v, t in f.get("options", []) if v]
    for h in HINTS:  # 按优先级逐级匹配，先能源/电力/工业再通用商业
        for v, low in opts:
            if h in low:
                return v
    return ""


def is_url_field(f):
    s = " ".join([f["name"], f["id"], f["placeholder"]]).lower()
    return bool(re.search(r"\b(url|website|web_site|site_url|siteurl|site|domain|link)\b", s.replace("_", " ").replace("-", " ")))


def guess_role(f):
    s = " ".join([f["name"], f["id"], f["placeholder"]]).lower()
    if re.search(r"captcha|verify_code|answer|human|math", s):
        return "captcha"
    if f["type"] == "email" or "email" in s or "e-mail" in s or "mail" in s:
        return "email"
    if re.search(r"keyword|meta_key", s):
        return "keywords"
    if re.search(r"desc|description|about|summary|detail", s):
        return "desc"
    if re.search(r"title|headline|subject|listing|site_?name|^name$", s):
        return "title"
    if re.search(r"owner|contact_?name|your_?name|full_?name|person", s):
        return "person"
    if is_url_field(f):
        return "url"
    if re.search(r"\bname\b", s):
        return "title"
    return ""


def solve_arithmetic(page_text):
    m = re.search(r"(\d+)\s*([+\-x×*])\s*(\d+)\s*=\s*\?", page_text)
    if not m:
        return ""
    a, op, b = int(m.group(1)), m.group(2), int(m.group(3))
    if op == "+":
        return str(a + b)
    if op == "-":
        return str(a - b)
    return str(a * b)


def analyze(page_url, opener=None):
    """返回该页可自动提交的表单描述列表（0 或 1 个）。"""
    try:
        final, code, ph = fetch(page_url, opener=opener)
    except Exception as e:
        return [], "fetch_error: %s" % str(e)[:80]
    if code >= 400:
        return [], "http_%s" % code
    low = ph.lower()
    if "cf-turnstile" in low or "challenges.cloudflare.com" in low or "recaptcha/api" in low or "hcaptcha.com" in low:
        return [], "captcha_cloudflare"
    res = []
    reasons = []
    for idx, fm in enumerate(forms_of(ph)):
        if re.search(r'type=["\']password', fm, re.I):
            reasons.append("has_password"); continue
        fl = fields_of(fm)
        urlf = [f for f in fl if f["tag"] == "input" and f["type"] not in ("hidden", "submit", "checkbox", "radio") and is_url_field(f)]
        if not urlf:
            reasons.append("no_url_field"); continue
        fa = re.search(r'action=["\']([^"\']*)["\']', fm, re.I)
        action = htmlmod.unescape(fa.group(1)) if fa else ""
        action = urllib.parse.urljoin(final, action) if action else final
        method = (re.search(r'method=["\']?(\w+)', fm, re.I) or [None, "get"])[1].lower()
        ap = urllib.parse.urlparse(action)
        if "search" in ap.path.lower() or "search" in ap.query.lower() or method == "get":
            reasons.append("search_or_get_form"); continue
        if re.search(r'type=["\']file', fm, re.I):
            reasons.append("file_upload"); continue
        # 页面级算术验证题（247webdirectory 类型）
        page_text = strip_tags(ph)
        mapping = []
        ok = True
        for f in fl:
            sname = (f["name"] + " " + f["id"]).lower()
            if f["tag"] == "input" and re.search(r"confirm|honeypot|nickname|leave.?this", sname):
                continue  # 蜜罐字段必须留空
            if not f["name"] or f["tag"] == "input" and f["type"] in ("submit", "image", "button", "file"):
                if f["tag"] == "input" and f["type"] == "submit" and f["name"] and not any(m["kind"] == "submit" for m in mapping):
                    mapping.append({"name": f["name"], "kind": "submit", "value": f["value"] or "Submit"})
                continue
            if f["tag"] == "input" and f["type"] == "hidden":
                mapping.append({"name": f["name"], "kind": "hidden", "value": f["value"]})
                continue
            if f["tag"] == "input" and f["type"] == "checkbox":
                s = sname
                if re.search(r"agree|terms|tos|rules|accept|read", s):
                    mapping.append({"name": f["name"], "kind": "check", "value": f["value"] or "Yes"})
                else:
                    mapping.append({"name": f["name"], "kind": "check", "value": f["value"] or "on"})
                continue
            if f["tag"] == "input" and f["type"] == "radio":
                mapping.append({"kind": "radio_group", "name": f["name"]})
                continue
            if f["tag"] == "select":
                v = pick_select(f)
                if f["required"] and not v:
                    ok = False; reasons.append("select_required:" + f["name"]); break
                if v:
                    mapping.append({"name": f["name"], "kind": "static", "value": v})
                continue
            if f["readonly"]:
                mapping.append({"name": f["name"], "kind": "hidden", "value": f["value"]})
                continue
            role = guess_role(f)
            if not role:
                if f["required"]:
                    ok = False; reasons.append("required_unknown:" + f["name"]); break
                continue
            mapping.append({"name": f["name"], "kind": "role", "role": role})
        if not ok:
            continue
        # 处理 radio 组：选 free / normal / checked / 第一个
        seen = set(); newmap = []
        for mp in mapping:
            if mp["kind"] == "radio_group":
                nm = mp["name"]
                if nm in seen:
                    continue
                seen.add(nm)
                radios = [f for f in fl if f["tag"] == "input" and f["type"] == "radio" and f["name"] == nm]
                pick = next((r for r in radios if re.search(r"normal|free|regular|^n$|^0$|^no$", (r["value"]).lower())), None)
                if not pick:
                    pick = next((r for r in radios if r["checked"]), None)
                if not pick:
                    pick = radios[0]
                newmap.append({"name": nm, "kind": "static", "value": pick["value"]})
            else:
                newmap.append(mp)
        mapping = newmap
        # 算术验证题
        if any(m["kind"] == "role" and m["role"] == "captcha" for m in mapping):
            ans = solve_arithmetic(page_text)
            if not ans:
                reasons.append("captcha_unsolved"); continue
            for m in mapping:
                if m["kind"] == "role" and m["role"] == "captcha":
                    m["kind"] = "static"; m["value"] = ans
        res.append({"form_index": idx, "page": page_url, "post": action, "mapping": mapping})
        break
    return res, (",".join(reasons) or "")


def role_value(role):
    return {
        "url": SITE["url"], "title": SITE["title_short"], "desc": SITE["desc_short"],
        "keywords": SITE["keywords"], "email": SITE["email"], "person": SITE["person"], "name": SITE["name"],
    }.get(role, "")


def build_post(desc, opener=None, ph=None, final=None):
    """按 mapping 填表；若提供页面则刷新 hidden/token 与验证题。"""
    data = []
    for m in desc["mapping"]:
        k = m["kind"]
        if k == "role":
            data.append((m["name"], role_value(m["role"])))
        elif k == "hidden":
            data.append((m["name"], m.get("value", "")))
        elif k == "static":
            data.append((m["name"], m.get("value", "")))
        elif k == "check":
            data.append((m["name"], m.get("value", "on")))
        elif k == "submit":
            data.append((m["name"], m.get("value", "Submit")))
    return urllib.parse.urlencode(data).encode()


def submit_auto(t):
    page = t["page"]
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj), urllib.request.HTTPSHandler(context=CTX))
    try:
        res, why = analyze(page, opener=op)
    except Exception as e:
        return {"ok": False, "error": "analyze " + str(e)[:100]}
    if not res:
        return {"ok": False, "error": "no_form:" + why}
    desc = res[0]
    # 隐藏 token 重新分析已带最新值；直接提交
    body = build_post(desc)
    hdr = {"Content-Type": "application/x-www-form-urlencoded", "Referer": page,
           "Origin": re.match(r"https?://[^/]+", desc["post"]).group(0), "Accept": "text/html,*/*"}
    try:
        final, code, html = fetch(desc["post"], data=body, headers=hdr, timeout=35, opener=op)
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": "HTTP %s %s" % (e.code, e.read(200).decode("utf-8", "ignore"))[:160]}
    except Exception as e:
        return {"ok": False, "error": str(e)[:140]}
    low = (html + " " + final).lower()
    good = any(w in low for w in ("thank you", "thanks for", "success", "submitted", "has been added", "added successfully", "received your", "pending review", "under review", "submission complete"))
    bad = any(w in low for w in ("captcha", "invalid", "error occurred", "required field", "please fill", "already exists", "not accepted", "spam"))
    ok = code < 400 and good and not bad
    return {"ok": bool(ok), "code": code, "final": final[:160], "good": good, "bad": bad}


def existing_targets():
    return load("backlinks.json", [])


def discover(verbose=True):
    targets = existing_targets()
    known = set()
    for t in targets:
        known.add((urllib.parse.urlparse(t.get("page", t.get("post", ""))).netloc.lower().replace("www.", "")))
    cands = list(SEEDS)
    # 动态候选：从聚合列表页抓外链
    for lp in LIST_PAGES:
        try:
            _, _, h = fetch(lp, timeout=20)
            for href in re.findall(r'href=["\'](https?://[^"\']+)["\']', h, re.I):
                if re.search(r"submit|add.?url|add.?link|add.?site|suggest", href, re.I):
                    cands.append(htmlmod.unescape(href))
        except Exception:
            pass
    seen = set(); new = []
    report = []
    for cu in cands:
        dom = urllib.parse.urlparse(cu).netloc.lower().replace("www.", "")
        if cu in seen or dom in seen:
            continue
        seen.add(cu)
        if dom in known:
            report.append({"url": cu, "status": "exists"})
            continue
        res, why = analyze(cu)
        if res:
            errs = [{"kind": "role", "role": ""}]
            new.append({"name": dom, "type": "auto", "page": cu, "post": res[0]["post"],
                        "mapping": res[0]["mapping"], "discovered_at": datetime.date.today().isoformat()})
            report.append({"url": cu, "status": "new"})
            known.add(dom)
        else:
            report.append({"url": cu, "status": "skip", "why": why})
        time.sleep(0.4)
    if new:
        targets.extend(new)
        save("backlinks.json", targets)
    oldrep = load("backlinks_discovered.json", {})
    if not isinstance(oldrep, dict):
        oldrep = {}
    oldrep.update({"last_run": datetime.datetime.now().isoformat(timespec="seconds"), "report": report})
    save("backlinks_discovered.json", oldrep)
    if verbose:
        for r in report:
            print(r["status"], r.get("url"), r.get("why", ""), flush=True)
    return new, report


def run_discover(commit=False):
    new, report = discover()
    print("discover new=%d total_candidates=%d" % (len(new), len(report)))
    if commit and new and os.path.isdir(os.path.join(ROOT, ".git")):
        import subprocess
        subprocess.call(["git", "add", "tools/backlinks.json", "tools/backlinks_discovered.json"], cwd=ROOT)
        subprocess.call(["git", "-c", "user.name=nh-bot", "-c", "user.email=bot@nhpwr.com", "commit", "-m", "backlink discover: +%d auto targets" % len(new)], cwd=ROOT)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "discover"
    if cmd == "discover":
        run_discover("--commit" in sys.argv)
    elif cmd == "submit":
        st = load("backlinks_state.json", {})
        if isinstance(st, list):
            st = {}
        todo = [t for t in existing_targets() if t.get("type") == "auto"]
        only = None
        if "--only" in sys.argv:
            only = sys.argv[sys.argv.index("--only") + 1]
        for t in todo:
            if only and only not in t["name"]:
                continue
            r = submit_auto(t)
            st[t["name"]] = {"last_date": datetime.date.today().strftime("%Y-%m-%d"), "last_result": r,
                             "ok_count": st.get(t["name"], {}).get("ok_count", 0) + (1 if r.get("ok") else 0)}
            print(t["name"], r, flush=True)
            save("backlinks_state.json", st)
