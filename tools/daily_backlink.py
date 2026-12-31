# -*- coding: utf-8 -*-
"""每日自动外链（GitHub Actions 调用）：向免登录目录站提交站点信息。
- simple: GET 取 cookie 后 POST 表单
- rich  : Zearches 等富表单（隐藏字段回填 + 停留≥12s）
每次结果写入 tools/backlinks_state.json，冷却期内不重复提交，失败次日重试。
用法: python3 tools/daily_backlink.py [--dry-run]
"""
import os, sys, re, json, time, datetime, subprocess, urllib.request, urllib.parse, urllib.error, http.cookiejar

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

SITE = {
    "url": "https://nenglu.nhpwr.com/",
    "name": "Nenghua Energy Router & DC Microgrid",
    "title": "Nenghua Energy Router and PV-Storage-DC Microgrid Manufacturer",
    "desc": "Jinan Nenghua manufactures multi-port energy routers, flexible interconnection devices, PV-storage-DC microgrid systems, MPPT controllers, PCS inverters and bidirectional DC/DC converters.",
    "full_description": (
        "Jinan Nenghua Electromechanical Equipment Co., Ltd. is a factory-direct manufacturer of energy routing and power conversion equipment in Jinan, China. "
        "The range covers multi-port energy routers (3-6 ports, 380V/750V/10kV), flexible interconnection devices for distribution areas, PV-storage-DC microgrid systems, "
        "high-power MPPT controllers, PCS bidirectional inverters, off-grid and grid-tie inverters for diesel, wind and hydro generation, and bidirectional DC/DC converters. "
        "Products support grid-tied and off-grid operation, multi-unit paralleling and RS485/CAN/Modbus communication for EMS integration."),
    "features": "\n".join([
        "Multi-port energy routers with 3-6 ports for 380V, 750V and 10kV systems",
        "Flexible interconnection devices for distribution area capacity sharing and PV consumption",
        "PV-storage-DC microgrid systems with 750V/375V/48V DC bus",
        "PCS bidirectional inverters and bidirectional DC/DC converters from 5kW to 1MW",
        "Off-grid inverters and wind/hydro/diesel grid-tie inverters",
    ]),
    "audience": "Distribution area operators, zero-carbon park and building owners, charging station integrators, microgrid EPCs and overseas renewable energy projects.",
    "use_case": "A zero-carbon park uses a multi-port energy router to combine 500kW PV, 1MWh storage, charging piles and grid; a distribution area uses flexible interconnection devices to share capacity between transformers.",
    "differentiator": "Factory-direct manufacturer in Jinan with standard and custom designs, selection support, Chinese and English website and 24h response.",
    "email": "18766446695@163.com",
}


def load(n, d=None):
    p = os.path.join(TOOLS, n)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d


def save(n, o):
    json.dump(o, open(os.path.join(TOOLS, n), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def val(v):
    if isinstance(v, str) and v.startswith("$"):
        return SITE.get(v[1:], v)
    return v


def submit(t):
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    page = t["page"]
    try:
        html = op.open(urllib.request.Request(page, headers={"User-Agent": UA}), timeout=25).read().decode("utf-8", "ignore")
    except Exception as e:
        return {"ok": False, "error": "GET %s" % str(e)[:120]}
    post = {k: val(v) for k, v in t.get("fields", {}).items()}
    if t.get("type") in ("rich", "token"):
        for m in re.finditer(r'<input[^>]*type="hidden"[^>]*>', html, re.I):
            tag = m.group(0)
            nm = re.search(r'name="([^"]+)"', tag)
            vl = re.search(r'value="([^"]*)"', tag)
            if nm and vl:
                post[nm.group(1)] = vl.group(1)
    if t.get("type") == "rich":
        for k in ("full_description", "features", "audience", "use_case", "differentiator"):
            post[k] = SITE[k]
        post["contact_email"] = SITE["email"]
        post["social_links"] = ""
        post["website"] = ""
        time.sleep(13)
    data = urllib.parse.urlencode(post, doseq=True).encode()
    hdr = {"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded",
           "Referer": page, "Origin": re.match(r"https?://[^/]+", t["post"]).group(0),
           "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
           "Accept-Language": "en-US,en;q=0.9", "Cache-Control": "no-cache"}
    try:
        r = op.open(urllib.request.Request(t["post"], data=data, headers=hdr), timeout=30)
        final = r.geturl(); body = r.read(6000).decode("utf-8", "ignore"); code = r.status
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": "HTTP %s %s" % (e.code, e.read(200).decode("utf-8", "ignore"))}
    except Exception as e:
        return {"ok": False, "error": str(e)[:140]}
    m = re.search(r"status=([a-z]+)", final)
    status = m.group(1) if m else ""
    ok = code < 400 and "status=error" not in final
    if t.get("type") == "token":
        low = body.lower()
        ok = (code < 400 and not any(w in low for w in ("error", "payment", "pay now", "captcha"))
              and not any(w in final.lower() for w in ("error", "login", "signin")))
    if t.get("type") == "rich":
        ok = (status == "success" or "booking.php" in final
              or (ok and re.search(r"status=success|thank you|submitted successfully", body, re.I) is not None))
        if "booking.php" in final:
            status = "queued"
    return {"ok": bool(ok), "code": code, "final": final[:160], "status": status or None}


def main():
    dry = "--dry-run" in sys.argv
    BA = None
    if not dry:
        try:
            import backlink_auto as BA
            new, _rep = BA.discover(verbose=False)
            print("discover: new=%d" % len(new), [t["name"] for t in new], flush=True)
        except Exception as e:
            BA = None
            print("discover fail:", repr(e)[:160], flush=True)
    targets = load("backlinks.json", [])
    state = load("backlinks_state.json", {})
    if not isinstance(state, dict):
        state = {}
    today = datetime.date.today().strftime("%Y-%m-%d")
    done = 0
    for t in targets:
        name = t["name"]
        st = state.get(name, {})
        if int(st.get("fails", 0)) >= 3 and not st.get("last_result", {}).get("ok"):
            continue  # 连续失败 3 次，跳过该站
        if st.get("last_result", {}).get("ok") and st.get("last_date"):
            try:
                last = datetime.datetime.strptime(st["last_date"], "%Y-%m-%d").date()
                if (datetime.date.today() - last).days < int(t.get("cooldown_days", 3)):
                    continue
            except Exception:
                pass
        if dry:
            print("dry", name, t["post"])
            continue
        res = BA.submit_auto(t) if (BA is not None and t.get("type") == "auto") else submit(t)
        st.update({"last_date": today, "last_result": res})
        st["ok_count"] = st.get("ok_count", 0) + (1 if res.get("ok") else 0)
        st["fails"] = 0 if res.get("ok") else int(st.get("fails", 0)) + 1
        st["try_count"] = st.get("try_count", 0) + 1
        state[name] = st
        done += 1
        print(name, res, flush=True)
    save("backlinks_state.json", state)
    if not dry:
        key = os.environ.get("INDEXNOW_KEY", "")
        cfgp = os.path.join(TOOLS, "indexnow.json")
        if not key and os.path.exists(cfgp):
            key = json.load(open(cfgp, encoding="utf-8")).get("key", "")
        if key:
            try:
                urls = [SITE["url"], SITE["url"] + "sitemap.xml", SITE["url"] + "product.html", SITE["url"] + "solution.html",
                        SITE["url"] + "product/energy-router.html", SITE["url"] + "product/pcs.html", SITE["url"] + "en/index.html"]
                data = json.dumps({"host": "nenglu.nhpwr.com", "key": key, "keyLocation": SITE["url"] + key + ".txt", "urlList": urls}).encode()
                req = urllib.request.Request("https://api.indexnow.org/indexnow", data=data,
                                             headers={"Content-Type": "application/json; charset=utf-8"})
                print("indexnow daily:", urllib.request.urlopen(req, timeout=20).status, flush=True)
            except Exception as e:
                print("indexnow daily fail:", e, flush=True)
        if done == 0:
            print("no directory due today (cooldown); indexnow push only", flush=True)
    if not dry and done and os.path.isdir(os.path.join(ROOT, ".git")):
        subprocess.call(["git", "add", "-A"], cwd=ROOT)
        subprocess.call(["git", "-c", "user.name=nh-bot", "-c", "user.email=bot@nhpwr.com", "commit", "-m", "backlinks %s" % today], cwd=ROOT)
        subprocess.call(["git", "push", "origin", "HEAD:main"], cwd=ROOT)


if __name__ == "__main__":
    main()
