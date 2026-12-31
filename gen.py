# -*- coding: utf-8 -*-
"""能华 · 多端口能量路由器 / 光储直柔产品站静态生成器（中文根目录 + /en）"""
import os, json, html, shutil, re, datetime, math, glob
import content as C
import extras as X
import articles as A
import bulk as B

E = html.escape
BASE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(BASE, "docs")
D = C.COMPANY["domain"]
CO = C.COMPANY
LINE_BY_KEY = {l["key"]: l for l in C.LINES}
LINE_BY_SLUG = {l["slug"]: l for l in C.LINES}
PROD_BY_SLUG = {}
for _l in C.LINES:
    for _p in _l["products"]:
        PROD_BY_SLUG[_p["slug"]] = _p
SOL_BY_SLUG = {s["slug"]: s for s in X.SOLUTIONS}
ART_BY_SLUG = {a[0]: a for a in A.ARTICLES}


def w(path, content):
    p = os.path.join(DOCS, path.lstrip("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(content)


def load_extra_news():
    f = os.path.join(BASE, "tools", "extra_news.json")
    if os.path.exists(f):
        try:
            return json.load(open(f, encoding="utf-8"))
        except Exception:
            return []
    return []


def all_news():
    news = [dict(n) for n in X.NEWS_SEED] + load_extra_news()
    news.sort(key=lambda n: n.get("date", ""), reverse=True)
    return news


def art_body(art):
    """按大纲要点 + 产品线知识生成文章正文 HTML"""
    slug, title, typ, lk, mkw, lts, outline, tgt = art
    L = LINE_BY_KEY[lk]
    facts = []
    for para in L["intro"]:
        for s in re.split(r"(?<=。)", para):
            if s.strip():
                facts.append(s.strip())
    for k, v in L["table"]:
        facts.append(f"在{k}方面，{L['name']}的常见配置为{v}。")
    for cfg in L["configs"]:
        facts.append(f"典型配置参考：{cfg}")
    for q, a_ in L["faq"]:
        facts.append(a_)
    n = len(facts)
    seed = sum(ord(c) for c in slug)
    conn = ["", "需要说明的是，", "从工程实践看，", "选型时可以重点关注：", "结合现场条件，"]
    out = []
    lead = f"{L['brief']}本文围绕“{title}”展开，从{'、'.join(outline[:3])}等 {len(outline)} 个方面梳理要点，供选型与方案设计参考。"
    out.append(f'<p class="lead">{E(lead)}</p>')
    for i, point in enumerate(outline):
        out.append(f"<h2>{E(point)}</h2>")
        pick = [facts[(seed + i * 5 + j * 3) % n] for j in range(3)]
        p1 = f"围绕「{point}」，{L['name']}的常规做法是先明确接入对象与运行工况，再核对参数与配置。{pick[0]}"
        p2 = f"{conn[(i % 4) + 1]}{pick[1]}{pick[2]}"
        out.append(f"<p>{E(p1)}</p><p>{E(p2)}</p>")
        if i == 1:
            out.append('<table><tr><th>关键指标</th><th>典型配置（按型号与项目核定）</th></tr>' +
                       "".join(f"<tr><td>{E(k)}</td><td>{E(v)}</td></tr>" for k, v in L["table"][:6]) + "</table>")
    out.append("<h2>典型配置参考</h2><ul>" + "".join(f"<li>{E(c)}</li>" for c in L["configs"]) + "</ul>")
    out.append("<h2>常见问题</h2>")
    for q, a_ in L["faq"][:3]:
        out.append(f"<h3>{E(q)}</h3><p>{E(a_)}</p>")
    return "".join(out)


class Site:
    PAGE_SIZE_TECH = 12
    PAGE_SIZE_NEWS = 12

    def __init__(self):
        self.news = all_news()
        self.pages = []  # (path, title, desc, type, keywords)
        self.tech_pages = 1
        self.bulk_urls = []
        self.bulk_desc = sorted(B.iter_records(), key=lambda r: (r["date"], r["gid"]), reverse=True)
        self.bulk_by_line = {l["key"]: [r for r in self.bulk_desc if r["line"] == l["key"]] for l in C.LINES}
        self.tech_pages = max(1, math.ceil(len(self.bulk_desc) / 24))

    # ---------- 公共组件 ----------
    def head(self, title, desc, path, en=False, keywords="", extra="", og="/assets/img/og.jpg"):
        canon = D + path
        alt_en = path if en else ("/en" + path if path != "/index.html" else "/en/index.html")
        alt_zh = ("/en" + path) if not en else (path[3:] if path.startswith("/en/") else "/index.html")
        if alt_zh.startswith("/en/index.html"):
            alt_zh = "/index.html"
        if path == "/en/index.html":
            alt_zh = "/index.html"
        if path == "/index.html":
            alt_en = "/en/index.html"
        kw = keywords or "多端口能量路由器,柔性互联装置,光储直柔微电网系统,光伏MPPT控制器,PCS双向逆变器,离网逆变电源,双向DC/DC变换器"
        org = {"@context": "https://schema.org", "@type": "Organization", "name": CO["name"], "url": D,
               "logo": D + "/assets/img/logo.svg", "telephone": "+86-531-68684888", "email": CO["email"],
               "address": {"@type": "PostalAddress", "streetAddress": "高新区联合财富广场1号楼1506", "addressLocality": "济南市",
                           "addressRegion": "山东省", "addressCountry": "CN"},
               "description": CO["desc"]}
        return f'''<!DOCTYPE html>
<html lang="{'en' if en else 'zh-CN'}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<meta name="keywords" content="{E(kw)}">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
<link rel="canonical" href="{canon}">
<link rel="alternate" hreflang="zh-CN" href="{D}{alt_zh}">
<link rel="alternate" hreflang="en" href="{D}{alt_en}">
<link rel="alternate" hreflang="x-default" href="{D}{alt_zh}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{CO['brand']}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{canon}"><meta property="og:image" content="{D}{og}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/assets/img/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.feishu.cn">
<link rel="stylesheet" href="/assets/css/site.css">
<script type="application/ld+json">{json.dumps(org, ensure_ascii=False)}</script>
{extra}
</head>'''

    def logo(self):
        return f'<a class="logo" href="/index.html" aria-label="{CO["brand"]} 首页"><img src="/assets/img/logo.svg" alt="{CO["brand"]}"></a>'

    def header(self, active="", en=False):
        items = ""
        for href, label in C.NAV:
            en_href = {"/index.html": "/en/index.html", "/product.html": "/en/product.html", "/solution.html": "/en/solution.html",
                       "/about.html": "/en/about.html", "/contact.html": "/en/contact.html"}.get("/" + href, "/en/" + href)
            h = en_href if en else "/" + href
            if en and href not in ("index.html", "product.html", "solution.html", "about.html", "contact.html"):
                continue
            lb = {"首页": "Home", "产品展示": "Products", "解决方案": "Solutions", "项目案例": "Projects", "技术文章": "Tech",
                  "新闻中心": "News", "关于我们": "About", "联系我们": "Contact"}[label] if en else label
            cls = ' class="on"' if href.replace(".html", "") == active else ""
            items += f'<a href="{h}"{cls}>{lb}</a>'
        lang = '<a href="/index.html">中文</a>' if en else '<a href="/en/index.html">EN</a>'
        return f'''<header class="hd"><div class="wrap">{self.logo()}
  <nav class="nav" id="nav">{items}<a href="{"https://wa.me/8618766446695" if en else "tel:" + CO["tel"]}" target="_blank" rel="noopener">{"WhatsApp" if en else "服务热线"}</a></nav>
  <div class="hd-tools"><div class="hd-tel">全国服务热线<b>{CO["tel"]}</b></div>
    <a class="btn" href="{"/en/contact.html" if en else "/contact.html"}">{"Get a Quote" if en else "获取报价"}</a>
    <button class="burger" id="burger" aria-label="菜单"><i></i><i></i><i></i></button></div>
</div></header>'''

    def fixbar(self, en=False):
        return f'''<div class="fixbar" id="fixbar">
  <button type="button" id="fixwx" aria-label="微信"><svg viewBox="0 0 24 24"><path d="M9 4C5.1 4 2 6.6 2 9.9c0 1.9 1.1 3.6 2.8 4.7L4.2 17l2.7-1.3c.6.2 1.3.3 2 .3 3.9 0 7-2.6 7-5.9S12.9 4 9 4zm-2.3 4.4a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8zm4.6 0a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8zM16.5 9.3c3 0 5.5 2 5.5 4.6 0 1.4-.8 2.7-2 3.6l.4 1.7-2-1c-.6.2-1.2.3-1.9.3-3 0-5.5-2-5.5-4.6 0-2.6 2.5-4.6 5.5-4.6z"/></svg>微信</button>
  <a class="phone" href="tel:{CO['tel']}"><svg viewBox="0 0 24 24"><path d="M6.6 3h3.2l1.6 4-2.4 1.5c.9 2.4 2.6 4.1 5 5l1.5-2.4 4 1.6v3.2c0 .9-.7 1.7-1.6 1.8C10.4 18.8 5.2 13.6 4.4 6.2 4.3 5.3 5.1 4.5 6 4.4L6.6 3z"/></svg>电话</a>
  <a href="mailto:{CO['email']}"><svg viewBox="0 0 24 24"><path d="M3 5h18v14H3V5zm2 2v.5l7 4.5 7-4.5V7H5zm14 2.7-6.4 4.1a1 1 0 0 1-1.1 0L5 9.7V17h14v-7.3z"/></svg>邮箱</a>
  <a href="https://wa.me/8618766446695" target="_blank" rel="noopener"><svg viewBox="0 0 24 24"><path d="M12 3a9 9 0 0 0-7.7 13.6L3 21l4.6-1.2A9 9 0 1 0 12 3zm4.2 12.4c-.2.5-1 .9-1.5 1-.4 0-.9 0-1.5-.2-2.2-.7-3.9-2.4-4.8-4.5-.2-.5-.4-1.2-.1-1.8.2-.4.5-.7.8-.9.2-.1.5-.1.7 0l.2.4.6 1.4c.1.2 0 .4-.1.5l-.4.5c.5 1 1.3 1.8 2.3 2.3l.5-.4c.1-.1.3-.2.5-.1l1.4.6c.2.1.3.4.2.7z"/></svg>WA</a>
  <div class="fixpop" id="fixpop"><b>客服微信 · {CO['mobile']}</b><img src="/assets/img/qr-wechat.jpg" alt="客服微信二维码"><p>扫码添加，发送功率与工况获取选型建议</p></div>
</div>
<a class="consult" href="/contact.html"><i>问</i>在线咨询</a>
<button class="totop" id="totop" aria-label="回到顶部">↑</button>'''

    def footer(self, en=False):
        lines = "".join(f'<a href="/{"en/" if en else ""}product/{l["slug"]}.html">{E(l["en_name"] if en else l["name"])}</a>' for l in C.LINES)
        nav = "".join(f'<a href="/{"en/" if en else ""}{h}">{lb}</a>' for h, lb in
                      [("index.html", "Home" if en else "首页"), ("product.html", "Products" if en else "产品展示"),
                       ("solution.html", "Solutions" if en else "解决方案"), ("about.html", "About" if en else "关于我们"),
                       ("contact.html", "Contact" if en else "联系我们")])
        idx = (f'<a href="/sitemap.xml">sitemap</a><a href="/robots.txt">robots</a><a href="/llms.txt">llms.txt</a>'
               f'<a href="/llms-full.txt">llms-full.txt</a><a href="/ai-index.json">AI 数据索引</a><a href="/rss.xml">RSS</a>'
               f'<a href="/en/index.html">English</a>')
        return f'''<footer class="ft">
  <div class="wrap"><div class="ft-nav">{nav}</div>
  <div class="ft-cols">
    <div><h5>{"Service Hotline" if en else "免费热线"}</h5><b><a href="tel:{CO['tel']}">{CO['tel']}</a></b></div>
    <div><h5>{"Email" if en else "邮箱"}</h5><b><a href="mailto:{CO['email']}">{CO['email']}</a></b></div>
    <div><h5>{"Address" if en else "地址"}</h5><b>{"Jinan High-tech Zone, Shandong, China" if en else CO['addr']}</b></div>
    <div><div class="ft-qr"><img src="/assets/img/qr-wechat.jpg" alt="客服微信二维码"><small>{"WeChat / WhatsApp" if en else "微信公众号 / 客服微信"}<br>{CO['whatsapp']}</small></div></div>
  </div>
  <div class="ft-links"><b>{"Products" if en else "产品线"}</b>{lines}</div>
  <div class="ft-links" style="border-top:0"><b>{"Index" if en else "数据索引"}</b>{idx}</div>
  <div class="ft-bot"><span>© {CO['year']} {CO['name']}　{"All rights reserved." if en else "保留所有权利"}</span>
  <span>{"Jinan, Shandong, China" if en else CO['addr']}　<a href="/{"en/" if en else ""}contact.html">{"Contact" if en else "联系我们"}</a></span></div>
  </div></footer>'''

    def page(self, title, desc, path, body, en=False, active="", keywords="", extra="", og="/assets/img/og.jpg", track=True):
        desc = (desc or "").strip()
        if len(desc) > 158:
            desc = desc[:156].rstrip("，,、；; ") + ("." if en else "。")
        if len(desc) < 60:
            desc = desc + (" Nenghua provides selection support, configuration notes and quotation reference for projects." if en else "能华机电提供选型、参数配置与报价参考，支持按项目定制，欢迎来电或在线咨询。")
        if track:
            self.pages.append((path, title, desc, "en" if en else "zh", keywords))
        doc = self.head(title, desc, path, en, keywords, extra, og) + f'''
<body>
<a class="skip" href="#main">Skip to content</a>
{self.header(active, en)}
<main id="main">{body}</main>
{self.footer(en)}
{self.fixbar(en)}
<script>
(function(){{
  var b=document.getElementById('burger'),n=document.getElementById('nav');
  if(b&&n)b.addEventListener('click',function(){{n.classList.toggle('open')}});
  var w=document.getElementById('fixwx'),p=document.getElementById('fixpop');
  if(w&&p)w.addEventListener('click',function(e){{e.stopPropagation();p.classList.toggle('on')}});
  document.addEventListener('click',function(e){{if(p&&p.classList.contains('on')&&!p.contains(e.target)&&e.target!==w)p.classList.remove('on')}});
  var t=document.getElementById('totop');
  if(t){{window.addEventListener('scroll',function(){{t.classList.toggle('on',window.scrollY>420)}});t.addEventListener('click',function(){{window.scrollTo({{top:0,behavior:'smooth'}})}});}}
}})();
</script>
</body></html>'''
        w(path, doc)

    def hero(self, title, sub, img="p17.png", crumb=None, chips=None):
        c = ""
        if crumb:
            parts = []
            for i, (n, h) in enumerate(crumb):
                if h:
                    parts.append(f'<a href="{h}">{E(n)}</a>')
                else:
                    parts.append(f"<em>{E(n)}</em>")
            c = f'<div class="crumb">{"<span>/</span>".join(parts)}</div>'
        ch = ""
        if chips:
            ch = '<div class="chips">' + "".join(f"<span>{E(x)}</span>" for x in chips) + "</div>"
        return f'''<section class="page-hero"><div class="wrap">
  <h1>{E(title)}</h1><p>{E(sub)}</p>{c}{ch}
</div></section>'''

    def crumb_ld(self, crumb, path):
        items = []
        for i, (n, h) in enumerate(crumb):
            items.append({"@type": "ListItem", "position": i + 1, "name": n, "item": D + (h if h and h.startswith("/") else path)})
        return json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}, ensure_ascii=False)

    def sec_head(self, ey, h2, p="", more="", more_href="#"):
        m = f'<a class="more" href="{more_href}">{more}</a>' if more else ""
        para = f"<p>{E(p)}</p>" if p else ""
        return f'<div class="sec-hd"><div><div class="ey">{E(ey)}</div><h2>{E(h2)}</h2>{para}</div>{m}</div>'

    def cta(self, en=False):
        return f'''<section class="cta"><div class="wrap"><div><h2>{"Need a selection and quotation?" if en else "需要选型建议与报价？"}</h2>
<p>{"Send voltage, power and load conditions, our engineers reply within 24 hours." if en else "提供电压、功率与负荷工况，工程师 24 小时内回复选型建议与报价。"}</p></div>
<div class="btnrow"><a class="btn" href="/{"en/" if en else ""}contact.html">{"Get a Quote" if en else "提交询价"}</a><a class="btn ghost" href="tel:{CO['tel']}">{CO['tel']}</a></div></div></section>'''

    def sidebar(self, active_slug, en=False):
        items = "".join(f'<li><a class="{"on" if l["slug"] == active_slug else ""}" href="/{"en/" if en else ""}product/{l["slug"]}.html">{E(l["en_name"] if en else l["name"])}</a></li>' for l in C.LINES)
        return f'''<aside class="side">
  <div class="s-hd"><b>{"Products" if en else "产品展示"}</b><small>{"PRODUCTS" if en else "PRODUCTS"}</small></div>
  <ul>{items}</ul>
  <div class="s-cta"><b>{"Selection support" if en else "选型有疑问？"}</b>{"Send your voltage, power and load list." if en else "告诉我电压等级、功率与负荷清单，获取选型建议。"}
  <a class="btn" href="/{"en/" if en else ""}contact.html">{"Contact us" if en else "立即咨询"}</a></div>
</aside>'''

    # ---------- 首页 ----------
    def build_index(self):
        hero_list = [
            "多端口能量路由器 ｜ 3~6 端口，380V/750V/10kV，单端口 30kW~1MW",
            "柔性互联装置 ｜ 台区柔性合环、容量互济、光伏就地消纳",
            "光储直柔微电网 ｜ 750V/375V/48V 直流母线，并网/离网双模式",
            "PCS 双向逆变器 ｜ 30kW~1MW，并网/离网/构网，效率≥98.5%",
            "光伏 MPPT 控制器 ｜ 12V~750V，1kW~200kW，多路独立追踪",
            "离网逆变 / 并网逆变电源 ｜ 10kW~2MW，工频隔离与防孤岛保护",
            "双向 DC/DC 变换器 ｜ 5kW~500kW，隔离型/非隔离型，多机并联",
        ]
        hl = "".join(f"<li>{E(x)}</li>" for x in hero_list)
        collage = "".join(f'<figure><img src="/assets/img/products/{p}" alt="能华{d}" loading="lazy"></figure>' for p, d in
                          [("p17.png", "多端口能量路由器"), ("p4.png", "光储直柔微电网系统"), ("p21.png", "PCS双向逆变器"),
                           ("p2.png", "柔性互联装置"), ("p22.png", "光伏MPPT控制器"), ("p14.png", "并网逆变电源")])
        prod_cards = "".join(f'''<a class="pcard" href="/product/{l['slug']}.html"><div class="ph"><img src="/assets/img/products/{l['img']}" alt="{E(l['name'])}" loading="lazy"></div>
<h3>{E(l['name'])}</h3><p>{E(l['spec'])}</p><span class="go">查看详情 →</span></a>''' for l in C.LINES)

        # 解决方案拼图（前5个）
        sols = X.SOLUTIONS[:5]
        mosaic = "".join(f'<a href="/solution/{s["slug"]}.html"><img src="/assets/img/products/{s["img"]}" alt="{E(s["name"])}" loading="lazy"><span>{E(s["name"])}</span></a>' for s in sols)

        cases = "".join(f'''<a class="case-card" href="/case/{c['slug']}.html"><div class="ph"><img src="/assets/img/products/{c['img']}" alt="{E(c['name'])}" loading="lazy"></div>
<div class="bd"><h3>{E(c['name'])}</h3><span class="arw">→</span></div></a>''' for c in X.CASES[:3])

        news = self.news[:3]
        ncards = ""
        for i, n in enumerate(news):
            ncards += f'''<a class="ncard" href="/news/{n['slug']}.html"><div class="cover c{i+1}"><b>{E(n['title'][:26])}</b></div>
<div class="bd"><time>{E(n['date'])}</time><h3>{E(n['title'])}</h3><p>{E(n['desc'])}</p><span class="rm">READ MORE</span></div></a>'''

        adv = [("8 大产品线", "能量路由 · 柔性互联 · 光储直柔 · 变流变换"),
               ("源头厂家", "济南研发生产，支持非标定制与成套供货"),
               ("中英双语", "中文站 + /en 英文站，服务海外项目"),
               ("选型支持", "按工况给出配置清单、参数表与报价")]
        advh = "".join(f"<div><b>{a}</b><small>{b}</small></div>" for a, b in adv)

        body = f'''<section class="hero"><div class="wrap">
  <div><span class="eyebrow">ENERGY ROUTER &amp; DC MICROGRID</span>
  <h1>多端口能量路由器<br><em>光储直柔</em>核心设备制造商</h1>
  <p class="sub">能量路由 · 柔性互联 · 光储直柔 · 双向变流，一站式选型与成套供货</p>
  <ul class="hero-list">{hl}</ul>
  <div class="hero-cta"><a class="btn" href="/product.html">查看全部产品</a><a class="btn ghost" href="/contact.html">获取选型方案</a></div></div>
  <div class="collage">{collage}</div>
</div></section>

<div class="wrap"><div class="adv">{advh}</div></div>

<section class="sec"><div class="wrap">
  {self.sec_head("PRODUCTS", "产品展示", "8 大产品线覆盖能量路由、柔性互联、光储直柔与双向变流全链条。", "了解更多", "/product.html")}
  <div class="grid g4">{prod_cards}</div>
</div></section>

<section class="sec alt"><div class="wrap">
  {self.sec_head("SOLUTIONS", "解决方案", "面向建筑、园区、台区、海岛与充电站等场景，提供系统架构、设备清单与配置思路。", "了解更多", "/solution.html")}
  <div class="mosaic">{mosaic}</div>
</div></section>

<section class="sec"><div class="wrap">
  {self.sec_head("CASES", "项目案例", "覆盖零碳园区、台区改造、海岛离网、工商业储能、小水电并网与通信基站等典型场景。", "了解更多", "/case.html")}
  <div class="cases">{cases}</div>
</div></section>

<section class="sec alt"><div class="wrap">
  {self.sec_head("NEWS", "新闻中心", "产品动态、技术文章与选型指南，每日更新。", "了解更多", "/news.html")}
  <div class="news3">{ncards}</div>
</div></section>
{self.cta()}'''
        title = "多端口能量路由器_光储直柔微电网系统_PCS双向逆变器厂家-能华机电"
        desc = CO["desc"]
        self.page(title, desc, "/index.html", body, False, "index", keywords="多端口能量路由器,光储直柔微电网系统,柔性互联装置,PCS双向逆变器,光伏MPPT控制器,离网逆变电源,双向DC/DC变换器")

    # ---------- 产品中心 ----------
    def prod_card(self, l, en=False):
        return f'''<a class="lcard" href="/{"en/" if en else ""}product/{l['slug']}.html"><div class="ph"><img src="/assets/img/products/{l['img']}" alt="{E(l['en_name'] if en else l['name'])}" loading="lazy"></div>
<div class="bd"><h3>{E(l['en_name'] if en else l['name'])}</h3><p>{E(l['spec'])}</p><span class="kw">{"View details →" if en else "进入产品线 →"}</span></div></a>'''

    def build_product_hub(self, en=False):
        cards = "".join(self.prod_card(l, en) for l in C.LINES)
        if en:
            body = self.hero("Products", "Multi-port energy routers, flexible interconnection devices, DC microgrids, PCS, MPPT controllers, off-grid and grid-tie inverters, bidirectional DC/DC converters.", crumb=[("Home", "/en/index.html"), ("Products", None)]) + f'''
<section><div class="layout"><aside class="side"><div class="s-hd"><b>Products</b><small>PRODUCTS</small></div><ul>{''.join(f'<li><a href="/en/product/{l["slug"]}.html">{E(l["en_name"])}</a></li>' for l in C.LINES)}</ul></aside>
<div class="main"><div class="grid g3">{cards}</div></div></div></section>{self.cta(True)}'''
            self.page("Products - Energy Router, DC Microgrid, PCS Inverter Manufacturer | Nenghua", "Nenghua manufactures multi-port energy routers, flexible interconnection devices, PV-storage-DC microgrids, MPPT controllers, PCS inverters, off-grid inverters and bidirectional DC/DC converters.", "/en/product.html", body, True, "product")
        else:
            body = self.hero("产品展示", "8 大产品线：多端口能量路由器、柔性互联装置、光储直柔微电网系统、光伏MPPT控制器、PCS双向逆变器、大功率离网逆变电源、发电机及风力水利发电并网逆变电源、双向DC/DC变换器。",
                             img="p17.png", crumb=[("首页", "/index.html"), ("产品展示", None)]) + f'''
<section><div class="layout">{self.sidebar("", False)}
<div class="main"><div class="grid g3">{cards}</div>
<h2>产品选型怎么开始？</h2>
<p>先明确应用场景与接入对象：台区互济与配网改造优先看柔性互联装置与多端口能量路由器；建筑与园区直流配电看光储直柔微电网系统；储能与充电站看 PCS 双向逆变器与双向 DC/DC 变换器；离网与弱电网地区看离网逆变电源、并网逆变电源与 MPPT 控制器。</p>
<p>每个产品线页面都提供参数表、典型配置与常见问题，可在页面下方直接提交询价，或致电 {CO['tel']} 获取工程师选型建议。</p>
</div></div></section>{self.cta()}'''
            self.page("产品展示_多端口能量路由器_光储直柔_柔性互联装置_能华机电", "能华机电产品展示：多端口能量路由器、柔性互联装置、光储直柔微电网系统、光伏MPPT控制器、PCS双向逆变器、大功率离网逆变电源、并网逆变电源、双向DC/DC变换器。",
                      "/product.html", body, False, "product", keywords="多端口能量路由器,柔性互联装置,光储直柔微电网系统,光伏MPPT控制器,PCS双向逆变器,离网逆变电源,并网逆变电源,双向DC/DC变换器")

    def build_line(self, l, en=False):
        pre = "/en" if en else ""
        path = f"{pre}/product/{l['slug']}.html"
        name = l["en_name"] if en else l["name"]
        brief = l.get("en_brief") if en and l.get("en_brief") else l["brief"]
        crumb = [("Home", "/en/index.html") if en else ("首页", "/index.html"), ("Products" if en else "产品展示", f"{pre}/product.html"), (name, None)]
        hero = self.hero(name, brief, l["img"], crumb, [l["spec"]])
        if en:
            pts = "".join(f"<li>{E(x)}</li>" for x in l.get("en_points", []))
            prods = "".join(f'<a class="lcard" href="/en/product/{l["slug"]}/{p["slug"]}.html"><div class="ph"><img src="/assets/img/products/{p["img"]}" alt="{E(p["en_name"])}" loading="lazy"></div><div class="bd"><h3>{E(p["en_name"])}</h3><p>{E(p["en_brief"])}</p></div></a>' for p in l["products"])
            body = hero + f'''<section><div class="layout">{self.sidebar(l["slug"], True)}
<div class="main"><p class="lead">{E(l["en_summary"])}</p>
<h2>Key features</h2><ul class="check">{pts}</ul>
<h2>Models</h2><div class="grid g2">{prods}</div>
<h2>Typical applications</h2><p>{E(l["brief"])} Typical configurations include grid-tied/off-grid microgrids, industrial parks, charging stations and distribution area interconnection.</p>
<div class="btnrow"><a class="btn" href="/en/contact.html">Get a quote</a><a class="btn ghost" href="/en/solution.html">Solutions</a></div>
</div></div></section>{self.cta(True)}'''
            self.page(f"{l['en_name']} Manufacturer | Nenghua", l["en_summary"][:150], path, body, True, "product", keywords=l["en_name"])
            return
        # 中文
        intro = "".join(f"<p>{E(p)}</p>" for p in l["intro"])
        table = "".join(f"<tr><th>{E(k)}</th><td>{E(v)}</td></tr>" for k, v in l["table"])
        cfg = "".join(f"<li>{E(c)}</li>" for c in l["configs"])
        prods = "".join(f'''<a class="lcard" href="/product/{l['slug']}/{p['slug']}.html"><div class="ph"><img src="/assets/img/products/{p['img']}" alt="{E(p['name'])}" loading="lazy"></div>
<div class="bd"><h3>{E(p['name'])}</h3><p>{E(p['spec'])}</p><span class="kw">查看详情 →</span></div></a>''' for p in l["products"])
        faq = "".join(f"<dt>{E(q)}</dt><dd>{E(a)}</dd>" for q, a in l["faq"])
        rel_sol = [s for s in X.SOLUTIONS if s["line"] == l["key"]]
        rel = "".join(f'<a href="/solution/{s["slug"]}.html">{E(s["name"])}<small>解决方案</small></a>' for s in rel_sol)
        rels = "".join(f'<a href="/tech/{a[0]}.html">{E(a[1])}<small>技术文章</small></a>' for a in A.ARTICLES if a[3] == l["key"])[:4]
        # 只保留前4篇
        arts = [a for a in A.ARTICLES if a[3] == l["key"]][:4]
        rel_art = "".join(f'<a href="/tech/{a[0]}.html">{E(a[1])}<small>技术文章</small></a>' for a in arts)
        faq_ld = json.dumps({"@context": "https://schema.org", "@type": "Product", "name": l["name"], "brand": {"@type": "Brand", "name": CO["brand"]},
                             "description": l["brief"], "manufacturer": {"@type": "Organization", "name": CO["name"]}, "category": l["name"]}, ensure_ascii=False)
        body = hero + f'''<section><div class="layout">{self.sidebar(l["slug"], False)}
<div class="main"><p class="lead">{E(l["brief"])}</p>
{intro}
<h2>{E(l["name"])}产品</h2><div class="grid g2">{prods}</div>
<h2>技术参数</h2><table class="table">{table}</table>
<h2>典型配置参考</h2><ul class="check">{cfg}</ul>
<h2>常见问题</h2><div class="faq"><dl>{faq}</dl></div>
<div class="btnrow"><a class="btn" href="/contact.html?product={E(l["name"])}">获取{l["name"]}报价</a><a class="btn ghost" href="tel:{CO['tel']}">电话 {CO['tel']}</a></div>
<h2>相关解决方案</h2><div class="rel">{rel}{rel_art}</div>
</div></div></section>{self.cta()}'''
        title = f"{l['name']}_{l['spec'].split('｜')[0].strip()}_厂家报价-能华机电"
        desc = f"{l['brief']}涵盖{ '、'.join(k for k in l['keywords'][:4]) }等选型要点，提供参数表、配置清单与报价。"[:150]
        faq_page = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in l["faq"]]}, ensure_ascii=False)
        extra = f'<script type="application/ld+json">{faq_ld}</script><script type="application/ld+json">{faq_page}</script><script type="application/ld+json">{self.crumb_ld(crumb, path)}</script>'
        self.page(title, desc, path, body, False, "product", keywords=",".join(l["keywords"]), extra=extra)

    def build_product_detail(self, p, en=False):
        l = p["line"]
        pre = "/en" if en else ""
        path = f"{pre}/product/{l['slug']}/{p['slug']}.html"
        name = p["en_name"] if en else p["name"]
        crumb = [("Home", "/en/index.html") if en else ("首页", "/index.html"), ("Products" if en else "产品展示", f"{pre}/product.html"),
                 (l["en_name"] if en else l["name"], f"/product/{l['slug']}.html"), (name, None)]
        hero = self.hero(name, p.get("en_brief") if en else p["brief"], p["img"], crumb, [p["spec"]])
        if en:
            body = hero + f'''<section><div class="layout">{self.sidebar(l["slug"], True)}<div class="main">
<div class="pbody"><div class="pimg"><img src="/assets/img/products/{p['img']}" alt="{E(name)}"></div>
<div class="pmeta"><h2>{E(name)}</h2><p>{E(p['en_brief'])}</p><ul class="check">{''.join(f"<li>{E(x)}</li>" for x in p['features'])}</ul></div></div>
<p>{E(p['en_brief'])} For detailed specifications and selection support, contact our engineers.</p>
<div class="btnrow"><a class="btn" href="/en/contact.html">Get a quote</a></div></div></div></section>{self.cta(True)}'''
            self.page(f"{p['en_name']} | Nenghua", p["en_brief"][:150], path, body, True, "product", keywords=p["en_name"])
            return
        intro = "".join(f"<p>{E(x)}</p>" for x in p["intro"])
        feats = "".join(f"<li>{E(x)}</li>" for x in p["features"])
        table = "".join(f"<tr><th>{E(k)}</th><td>{E(v)}</td></tr>" for k, v in p["table"])
        faq = "".join(f"<dt>{E(q)}</dt><dd>{E(a)}</dd>" for q, a in p["faq"])
        other = "".join(f'<a href="/product/{l["slug"]}/{q["slug"]}.html">{E(q["name"])}<small>{E(q["spec"])}</small></a>' for q in l["products"] if q["slug"] != p["slug"])
        rel_sol = "".join(f'<a href="/solution/{s["slug"]}.html">{E(s["name"])}<small>解决方案</small></a>' for s in X.SOLUTIONS if s["line"] == l["key"])
        body = hero + f'''<section><div class="layout">{self.sidebar(l["slug"], False)}<div class="main">
<div class="pbody"><div class="pimg"><img src="/assets/img/products/{p['img']}" alt="{E(p['name'])}"></div>
<div class="pmeta"><h2>{E(p['name'])}</h2><p>{E(p['brief'])}</p>
<ul class="check">{feats}</ul>
<div class="btnrow"><a class="btn" href="/contact.html?product={E(p['name'])}">获取报价</a><a class="btn ghost" href="tel:{CO['tel']}">电话咨询</a></div></div></div>
{intro}
<h2>技术参数</h2><table class="table">{table}</table>
<h2>常见问题</h2><div class="faq"><dl>{faq}</dl></div>
<h2>相关产品与方案</h2><div class="rel">{other}{rel_sol}</div>
</div></div></section>{self.cta()}'''
        title = f"{p['name']}_{p['spec'].split('｜')[0].strip()}_参数选型-能华机电"
        desc = f"{p['brief']}功率、电压与配置可按项目定制，提供参数表与选型建议。"[:150]
        ld = json.dumps({"@context": "https://schema.org", "@type": "Product", "name": p["name"], "brand": {"@type": "Brand", "name": CO["brand"]},
                         "description": p["brief"], "category": l["name"],
                         "manufacturer": {"@type": "Organization", "name": CO["name"]}}, ensure_ascii=False)
        self.page(title, desc, path, body, False, "product", keywords=",".join([p["name"], l["name"]] + l["keywords"][:3]),
                  extra=f'<script type="application/ld+json">{ld}</script>')

    # ---------- 解决方案 ----------
    def build_solution_hub(self, en=False):
        pre = "/en" if en else ""
        if en:
            cards = "".join(f'<a class="lcard" href="/en/solution/{s["slug"]}.html"><div class="ph"><img src="/assets/img/products/{s["img"]}" alt="{E(s["en_name"])}" loading="lazy"></div><div class="bd"><h3>{E(s["en_name"])}</h3><p>{E(s["en_brief"])}</p></div></a>' for s in X.SOLUTIONS)
            body = self.hero("Solutions", "Application solutions for buildings, parks, distribution areas, islands, charging stations and industrial sites.", crumb=[("Home", "/en/index.html"), ("Solutions", None)]) + f'''<section><div class="layout"><div class="main"><div class="grid g3">{cards}</div></div></div></section>{self.cta(True)}'''
            self.page("Solutions - DC Microgrid & Flexible Interconnection | Nenghua", "Application solutions for PV-storage-DC buildings, distribution area flexible interconnection, PV-storage-charging stations, islands and zero-carbon parks.", "/en/solution.html", body, True, "solution")
            return
        cards = "".join(f'''<a class="lcard" href="/solution/{s['slug']}.html"><div class="ph"><img src="/assets/img/products/{s['img']}" alt="{E(s['name'])}" loading="lazy"></div>
<div class="bd"><h3>{E(s['name'])}</h3><p>{E(s['brief'])}</p><span class="kw">{E(s['scene'])}</span></div></a>''' for s in X.SOLUTIONS)
        body = self.hero("解决方案", "面向建筑、园区、配电台区、海岛、充电站、数据中心与工业厂区的能源系统解决方案。", "p4.png",
                         [("首页", "/index.html"), ("解决方案", None)]) + f'''<section><div class="layout"><div class="main">
<div class="grid g3">{cards}</div>
<h2>方案选择的三个问题</h2>
<p>第一，能量从哪里来、到哪里去：以光伏与储能为主看光储直柔与光储充方案；以配网互济为主看台区柔性互联方案；无市电地区看海岛离网与光柴储方案。第二，电压等级与容量：低压 380V/750V 适合单体 1MW 以下，10kV 中压适合兆瓦级与台区互济。第三，运行目标：降电费、提消纳、保供电还是达标排放，不同目标决定设备配置与 EMS 策略。</p>
</div></div></section>{self.cta()}'''
        self.page("解决方案_光储直柔_台区柔性互联_光储充一体化_能华机电", "能华机电解决方案：光储直柔建筑、台区柔性互联、光储充一体化充电站、交直流混合微电网、零碳园区、海岛离网、5G基站、数据中心直流供电、光柴储、风电小水电并网、工业削峰填谷、偏远地区离网光伏。",
                  "/solution.html", body, False, "solution", keywords="光储直柔解决方案,台区柔性互联解决方案,光储充一体化方案,零碳园区解决方案,海岛微电网方案,交直流混合微电网方案")

    def build_solution_detail(self, s, en=False):
        pre = "/en" if en else ""
        path = f"{pre}/solution/{s['slug']}.html"
        name = s["en_name"] if en else s["name"]
        crumb = [("Home", "/en/index.html") if en else ("首页", "/index.html"), ("Solutions" if en else "解决方案", f"{pre}/solution.html"), (name, None)]
        hero = self.hero(name, s.get("en_brief") if en else s["brief"], s["img"], crumb, [s["scene"]] if not en else None)
        l = LINE_BY_KEY[s["line"]]
        if en:
            body = hero + f'''<section><div class="layout"><div class="main"><p class="lead">{E(s["en_brief"])}</p>
<h2>Recommended products</h2><div class="rel">{''.join(f'<a href="/en/product/{x["slug"]}.html">{E(x["en_name"])}<small>Product line</small></a>' for x in [l])}{''.join(f'<a href="/en/solution/{t["slug"]}.html">{E(t["en_name"])}<small>Solution</small></a>' for t in X.SOLUTIONS if t["line"] == s["line"] and t["slug"] != s["slug"])}</div>
<div class="btnrow"><a class="btn" href="/en/contact.html">Get a solution</a></div></div></div></section>{self.cta(True)}'''
            self.page(f"{s['en_name']} Solution | Nenghua", s["en_brief"][:150], path, body, True, "solution", keywords=s["en_name"])
            return
        pain = "".join(f"<li>{E(x)}</li>" for x in s["pain"])
        arch = "".join(f"<li>{E(x)}</li>" for x in s["arch"])
        dev = "".join(f'<a href="/product/{d["slug"]}.html">{E(d["name"])}<small>{E(d["spec"])}</small></a>' if False else f"<li>{E(x)}</li>" for x in s["devices"])
        ben = "".join(f"<li>{E(x)}</li>" for x in s["benefit"])
        faq = "".join(f"<dt>{E(q)}</dt><dd>{E(a)}</dd>" for q, a in s["faq"])
        # 推荐产品链接
        related = [l] + [x for x in C.LINES if x["key"] != l["key"] and x["key"] in ("L1", "L5", "L8")]
        rel = "".join(f'<a href="/product/{x["slug"]}.html">{E(x["name"])}<small>{E(x["spec"])}</small></a>' for x in related[:4])
        arts = [a for a in A.ARTICLES if a[3] == s["line"]][:3]
        rel_art = "".join(f'<a href="/tech/{a[0]}.html">{E(a[1])}<small>技术文章</small></a>' for a in arts)
        body = hero + f'''<section><div class="layout"><div class="main">
<p class="lead">{E(s["brief"])}</p>
<h2>场景痛点</h2><ul class="check">{pain}</ul>
<h2>系统架构</h2><ul class="check">{arch}</ul>
<h2>推荐设备清单</h2><ul class="check">{dev}</ul>
<h2>方案价值</h2><ul class="check">{ben}</ul>
<h2>常见问题</h2><div class="faq"><dl>{faq}</dl></div>
<h2>相关产品与文章</h2><div class="rel">{rel}{rel_art}</div>
<div class="btnrow"><a class="btn" href="/contact.html?product={E(s['name'])}">获取方案与报价</a><a class="btn ghost" href="tel:{CO['tel']}">电话咨询</a></div>
</div></div></section>{self.cta()}'''
        title = f"{s['name']}_方案设计_设备配置-能华机电"
        desc = f"{s['brief']}提供系统架构、设备清单、配置要点与常见问题说明。"[:150]
        self.page(title, desc, path, body, False, "solution", keywords=",".join([s["name"], s["scene"], l["name"]]),
                  extra=f'<script type="application/ld+json">{self.crumb_ld(crumb, path)}</script>')

    # ---------- 技术文章 ----------
    def build_tech(self, en=False):
        arts = A.ARTICLES
        if en:
            body = self.hero("Technical Articles", "Selection guides and technical notes for energy routers, DC microgrids and power converters.", crumb=[("Home", "/en/index.html"), ("Tech", None)]) + f'''<section><div class="layout"><div class="main"><div class="grid g2">{''.join(f'<a class="lcard" href="/en/product/{LINE_BY_KEY[a[3]]["slug"]}.html"><div class="bd"><h3>{E(a[1])}</h3><p>{E(LINE_BY_KEY[a[3]]["en_name"])}</p></div></a>' for a in arts[:8])}</div></div></div></section>{self.cta(True)}'''
            self.page("Technical Articles | Nenghua", "Technical articles and selection guides for energy routers, PV-storage-DC microgrids, PCS and DC/DC converters.", "/en/tech.html", body, True, "tech")
            return
        cards = "".join(f'''<a class="lcard" href="/tech/{a[0]}.html"><div class="bd"><span class="kw">{E(a[2])}</span><h3 style="margin-top:8px">{E(a[1])}</h3>
<p>主词：{E(a[4])} ｜ 长尾：{E(a[5].replace(', ', '、')[:40])}</p></div></a>''' for a in arts)
        total_bulk = len(self.bulk_desc)
        latest = "".join(self.bulk_card(r) for r in self.bulk_desc[:24])
        linehubs = "".join(f'<a class="lcard" href="/tech/hub-{l["slug"]}.html"><div class="bd"><span class="kw">{B.NK[l["key"]]} 个关键词</span><h3 style="margin-top:8px">{E(l["name"])}</h3><p>' + E(l["spec"]) + f'</p></div></a>' for l in C.LINES)
        body = self.hero("技术文章", f"围绕 8 大产品线的原理科普、选型指南、对比评测、方案设计与故障排查文章，共 {total_bulk + len(arts):,} 篇，每日更新。", "p22.png",
                         [("首页", "/index.html"), ("技术文章", None)]) + f'''<section><div class="layout"><div class="main">
<div class="tags">{''.join(f'<a href="/tech/hub-{l["slug"]}.html">{E(l["name"])}</a>' for l in C.LINES)}</div>
<h2>按产品线浏览</h2><div class="grid g4">{linehubs}</div>
<h2>精选技术文章</h2><div class="grid g3">{cards}</div>
<h2>最新技术文章</h2><div class="grid g3">{latest}</div>
{self.pager(1, self.tech_pages, "/tech.html", "/tech/page-", "技术文章")}
</div></div></section>{self.cta()}'''
        self.page("技术文章_能量路由器_光储直柔_储能变流器选型指南_能华机电", f"能华机电技术文章 {total_bulk + len(arts):,} 篇：多端口能量路由器原理与选型、光储直柔系统设计、储能PCS选型、MPPT控制器原理、离网逆变电源容量计算、双向DC/DC变换器原理等。", "/tech.html",
                  body, False, "tech", keywords="多端口能量路由器原理,光储直柔系统设计,储能PCS选型,MPPT控制器原理,双向DC/DC变换器原理")

    # ---------- 批量技术文章（20,000 篇）与关键词 hubs ----------
    def pager(self, pn, total, first, prefix, label="技术文章"):
        if total <= 1:
            return ""
        href = lambda k: first if k == 1 else f"{prefix}{k}.html"
        pg = []
        if pn > 1:
            pg.append(f'<a href="{href(pn - 1)}">上一页</a>')
        nums = sorted(set([1, total] + list(range(max(1, pn - 3), min(total, pn + 3) + 1))))
        prev = 0
        for k in nums:
            if prev and k - prev > 1:
                pg.append("<span>…</span>")
            pg.append(f"<em>{k}</em>" if k == pn else f'<a href="{href(k)}">{k}</a>')
            prev = k
        if pn < total:
            pg.append(f'<a href="{href(pn + 1)}">下一页</a>')
        return f'<nav class="pager" aria-label="{label}分页">' + "".join(pg) + "</nav>"

    def bulk_card(self, r):
        return f'''<a class="lcard" href="{r["path"]}"><div class="bd"><span class="kw">{E(r["ang"])}</span><h3 style="margin-top:8px;font-size:16px">{E(r["title"])}</h3>
<p>{E(r["kw"])} ｜ {E(r["scene"])} ｜ {E(r["date"])}</p></div></a>'''

    def bulk_facts(self, lk):
        if not hasattr(self, "_bf"):
            self._bf = {}
        if lk in self._bf:
            return self._bf[lk]
        L = LINE_BY_KEY[lk]
        facts = []
        for para in L["intro"]:
            for x in re.split(r"(?<=。)", para):
                if x.strip():
                    facts.append(x.strip())
        for k, v in L["table"]:
            facts.append(f"在{k}方面，{L['name']}的常见配置为{v}。")
        for cfg in L["configs"]:
            facts.append(f"典型配置参考：{cfg}")
        for q, a_ in L["faq"]:
            facts.append(a_)
        self._bf[lk] = facts
        return facts

    def build_bulk_article(self, r):
        lk = r["line"]
        L = LINE_BY_KEY[lk]
        facts = self.bulk_facts(lk)
        nf = len(facts)
        g = r["gid"]
        pick = lambda k: facts[(g * 7 + k * 11) % nf]
        wrap = lambda k: B.WRAP[(g + k * 3) % len(B.WRAP)]
        conn = lambda k: B.FACTS_CONN[(g + k * 5) % len(B.FACTS_CONN)]
        kw, scene, ang = r["kw"], r["scene"], r["ang"]
        tgt = L["products"][g % len(L["products"])]
        out = []
        lead = f"{r['scene_txt']}本文围绕「{kw}」在{scene}中的应用，从{ang}角度梳理{r['ang_topic']}，并给出参数配置、设备选型与常见问题参考。"
        out.append(f'<p class="lead">{E(lead)}</p>')
        out.append(f"<h2>一、{E(scene)}场景的需求特点</h2>")
        out.append(f"<p>{E(wrap(0))}{E(r['scene_txt'])}{E(pick(0))}</p>")
        out.append(f"<p>{E(conn(1))}{E(pick(1))}{E(pick(2))}对{scene}项目来说，{E(kw)}的{ang}需要同时核对容量、电压等级、运行方式与通讯接口。</p>")
        subs = [("二、核心思路与关键参数", 0), ("三、配置与实施要点", 1), ("四、核对清单与注意事项", 2)]
        for h, i in subs:
            out.append(f"<h2>{h}</h2>")
            para = r["ang_paras"][i % len(r["ang_paras"])]
            out.append(f"<p>{E(wrap(i + 1))}围绕「{r['ang_topic']}」，{E(para)}结合{scene}的现场条件，{E(kw)}的常规做法是先明确接入对象与运行工况，再核对参数与配置。{E(pick(i + 3))}</p>")
            out.append(f"<p>{E(conn(i + 2))}{E(pick(i + 4))}{E(pick(i + 5))}</p>")
            if i == 1:
                out.append('<table><tr><th>关键指标</th><th>典型配置（按型号与项目核定）</th></tr>' +
                           "".join(f"<tr><td>{E(k)}</td><td>{E(v)}</td></tr>" for k, v in L["table"][:6]) + "</table>")
        out.append("<h2>五、典型配置与设备组合</h2><ul>" + "".join(f"<li>{E(c)}</li>" for c in L["configs"]) + "</ul>")
        h = int(r["idx"] % 900) + 100
        out.append(f"<p>以{scene}项目为例，可先按 {h} kVA 级容量做初步配置：{E(kw)}负责主功率变换，配合{E(tgt['name'])}（{E(tgt['spec'].replace('｜', ' / '))}）完成端口接入，具体容量、电压等级与接口要求以技术协议与现场实测为准（配置编号 NH-B{g:05d}）。</p>")
        out.append("<h2>六、常见问题</h2>")
        for q, a_ in L["faq"][:3]:
            out.append(f"<h3>{E(q)}</h3><p>{E(a_)}</p>")
        rel = ""
        for cg in B.cluster_gids(r, 6):
            cr = B.record(cg)
            rel += f'<a href="{cr["path"]}">{E(cr["title"])}<small>{E(cr["ang"])}</small></a>'
        rel += f'<a href="{r["hub"]}">{E(kw)}全部文章<small>关键词专题</small></a>'
        rel += f'<a href="{r["line_hub"]}">{E(L["name"])}全部技术文章<small>产品线</small></a>'
        rel += f'<a href="/product/{L["slug"]}.html">{E(L["name"])}产品参数<small>产品线</small></a>'
        body = self.hero(r["title"], f"{r['ang']} ｜ 关键词：{kw} ｜ {scene}", r["img"],
                         [("首页", "/index.html"), ("技术文章", "/tech.html"), (L["name"], "/tech/hub-" + L["slug"] + ".html"), (ang, None)]) + f'''<section><div class="layout"><div class="main"><div class="prose">
<div class="art-meta"><span>栏目：{E(r['ang'])}</span><span>产品线：{E(L['name'])}</span><span>关键词：{E(kw)}</span><span>更新：{E(r['date'])}</span></div>
{"".join(out)}
<div class="note">本文为技术说明与选型参考，具体参数以项目技术协议、产品铭牌与现场实测为准。</div>
<h2>相关阅读</h2><div class="rel">{rel}</div>
<div class="btnrow"><a class="btn" href="/contact.html?product={E(L['name'])}">获取选型与报价</a><a class="btn ghost" href="tel:{CO['tel']}">电话咨询</a></div>
</div></div></div></section>{self.cta()}'''
        desc = r["desc"]
        crumb = [("首页", "/index.html"), ("技术文章", "/tech.html"), (L["name"], "/tech/hub-" + L["slug"] + ".html"), (r["title"], r["path"])]
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": r["title"], "description": desc,
              "datePublished": r["date"], "dateModified": r["date"], "author": {"@type": "Organization", "name": CO["name"]},
              "publisher": {"@type": "Organization", "name": CO["name"]}, "mainEntityOfPage": D + r["path"],
              "keywords": f"{kw},{r['ang']},{scene}"}
        extra = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script><script type="application/ld+json">{self.crumb_ld(crumb, r["path"])}</script>'
        self.page(r["title"] + "_能华机电", desc, r["path"], body, False, "tech",
                  keywords=",".join([kw, r["ang"], scene, L["name"]]), extra=extra, og="/assets/img/products/" + r["img"], track=False)

    def build_bulk(self):
        self.bulk_urls = []
        for r in B.iter_records():
            self.build_bulk_article(r)
            self.bulk_urls.append((r["path"], r["date"]))
        self.build_bulk_hubs()

    def build_bulk_hubs(self):
        # 关键词专题页 + 产品线 hub
        for l in C.LINES:
            lk = l["key"]
            kws = B.kw_list(lk)
            hub_links = "".join(f'<a href="/tech/kw-{l["slug"]}-{k["i"]}.html">{E(k["kw"])}</a>' for k in kws)
            latest = "".join(self.bulk_card(r) for r in self.bulk_by_line[lk][:24])
            body = self.hero(f"{l['name']}技术文章", f"{l['name']}（{l['spec']}）相关技术文章 {B.PER_LINE:,} 篇，覆盖 {len(kws)} 个关键词、14 类选题方向。", l["img"],
                             [("首页", "/index.html"), ("技术文章", "/tech.html"), (l["name"], None)]) + f'''<section><div class="layout"><div class="main">
<p class="lead">{E(l['brief'])}</p>
<h2>关键词专题（{len(kws)} 个）</h2><div class="tags" style="gap:6px">{hub_links}</div>
<h2>最新文章</h2><div class="grid g3">{latest}</div>
<div class="btnrow"><a class="btn" href="/product/{l['slug']}.html">查看{E(l['name'])}产品参数</a><a class="btn ghost" href="/contact.html?product={E(l['name'])}">获取报价</a></div>
</div></div></section>{self.cta()}'''
            il = json.dumps({"@context": "https://schema.org", "@type": "ItemList", "name": f"{l['name']}技术文章",
                             "numberOfItems": B.PER_LINE,
                             "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": D + r["path"], "name": r["title"]} for i, r in enumerate(self.bulk_by_line[lk][:24])]}, ensure_ascii=False)
            self.page(f"{l['name']}技术文章_{B.PER_LINE}篇选型与方案_能华机电",
                      f"{l['name']}技术文章汇总：{l['spec']}，涵盖原理、选型、安装调试、故障处理、成本预算与验收测试等 {B.PER_LINE:,} 篇文章。",
                      f"/tech/hub-{l['slug']}.html", body, False, "tech", keywords=f"{l['name']},技术文章,选型,方案,价格",
                      extra=f'<script type="application/ld+json">{il}</script><script type="application/ld+json">{self.crumb_ld([("首页", "/index.html"), ("技术文章", "/tech.html"), (l["name"], f"/tech/hub-{l['slug']}.html")], f"/tech/hub-{l['slug']}.html")}</script>')
            for k in kws:
                gids = B.kw_hub_gids(lk, k["i"] - 1)
                cards = "".join(self.bulk_card(B.record(g)) for g in gids)
                nb = [kws[(k["i"] - 1 + d) % len(kws)] for d in (-2, -1, 1, 2)]
                nb_links = "".join(f'<a href="/tech/kw-{l["slug"]}-{x["i"]}.html">{E(x["kw"])}</a>' for x in nb)
                b2 = self.hero(k["kw"], f"关键词专题：{k['kw']}相关技术文章 {len(gids)} 篇 ｜ 产品线：{l['name']}", l["img"],
                               [("首页", "/index.html"), ("技术文章", "/tech.html"), (l["name"], f"/tech/hub-{l['slug']}.html"), (k["kw"], None)]) + f'''<section><div class="layout"><div class="main">
<p class="lead">{E(l['brief'])}本专题汇总「{E(k["kw"])}」的选型指南、方案设计、安装调试、故障排查与报价参考文章。</p>
<div class="grid g3">{cards}</div>
<h2>相关关键词专题</h2><div class="tags">{nb_links}</div>
<div class="btnrow"><a class="btn" href="/product/{l['slug']}.html">{E(l['name'])}产品参数</a><a class="btn ghost" href="/contact.html?product={E(l['name'])}">获取{E(k["kw"])}报价</a></div>
</div></div></section>{self.cta()}'''
                self.page(f"{k['kw']}_技术文章_{len(gids)}篇_选型与报价_能华机电",
                          f"{k['kw']}技术专题：{l['name']}（{l['spec']}）相关文章 {len(gids)} 篇，覆盖选型、配置、安装调试、故障处理与采购预算。",
                          f"/tech/kw-{l['slug']}-{k['i']}.html", b2, False, "tech", keywords=f"{k['kw']},{l['name']},选型,价格,方案")
        # 全部文章分页（第 2 页起；第 1 页为 /tech.html）
        ps = 24
        total = max(1, math.ceil(len(self.bulk_desc) / ps))
        self.tech_pages = total
        for pn in range(2, total + 1):
            chunk = self.bulk_desc[(pn - 1) * ps: pn * ps]
            cards = "".join(self.bulk_card(r) for r in chunk)
            body = self.hero(f"技术文章列表 第{pn}页", f"全部技术文章按发布时间排列，共 {len(self.bulk_desc):,} 篇，第 {pn}/{total} 页。", "p22.png",
                             [("首页", "/index.html"), ("技术文章", "/tech.html"), (f"第{pn}页", None)]) + f'''<section><div class="layout"><div class="main">
<div class="grid g3">{cards}</div>
{self.pager(pn, total, "/tech.html", "/tech/page-", "技术文章")}
</div></div></section>{self.cta()}'''
            self.page(f"技术文章第{pn}页_共{total}页_能华机电", f"能华机电技术文章列表第 {pn} 页：能量路由器、光储直柔、储能PCS、MPPT控制器、离网逆变电源、并网逆变电源、双向DC/DC变换器技术文章。",
                      f"/tech/page-{pn}.html", body, False, "tech")

    def build_article(self, art):
        slug, title, typ, lk, mkw, lts, outline, tgt = art
        l = LINE_BY_KEY[lk]
        path = f"/tech/{slug}.html"
        crumb = [("首页", "/index.html"), ("技术文章", "/tech.html"), (l["name"], f"/product/{l['slug']}.html")]
        hero = self.hero(title, f"{typ} ｜ 主词：{mkw}", "p22.png", crumb, [typ, l["name"]])
        html_body = art_body(art)
        related = [a for a in A.ARTICLES if a[3] == lk and a[0] != slug][:4]
        rel_art = "".join(f'<a href="/tech/{a[0]}.html">{E(a[1])}<small>技术文章</small></a>' for a in related)
        target = PROD_BY_SLUG.get(tgt)
        rel_prod = ""
        if target:
            rel_prod = f'<a href="/product/{l["slug"]}/{target["slug"]}.html">{E(target["name"])}<small>{E(target["spec"])}</small></a>'
        rel = rel_prod + f'<a href="/tech/hub-{l["slug"]}.html">更多{E(l["name"])}技术文章<small>{B.PER_LINE:,}篇</small></a><a href="/product/{l["slug"]}.html">{E(l["name"])}<small>产品线</small></a>'
        sol = next((s for s in X.SOLUTIONS if s["line"] == lk), None)
        if sol:
            rel += f'<a href="/solution/{sol["slug"]}.html">{E(sol["name"])}<small>解决方案</small></a>'
        body = hero + f'''<section><div class="layout"><div class="main"><div class="prose">
<div class="art-meta"><span>栏目：{E(typ)}</span><span>产品线：{E(l["name"])}</span><span>关键词：{E(mkw)}</span></div>
{html_body}
<div class="note">本文为技术说明与选型参考，具体参数以项目技术协议、产品铭牌与现场实测为准。</div>
<h2>相关阅读</h2><div class="rel">{rel}{rel_art}</div>
<div class="btnrow"><a class="btn" href="/contact.html?product={E(l['name'])}">获取选型与报价</a></div>
</div></div></div></section>{self.cta()}'''
        desc = f"{title}：{l['brief']}"[:150]
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
              "datePublished": "2026-12-31", "author": {"@type": "Organization", "name": CO["name"]},
              "publisher": {"@type": "Organization", "name": CO["name"]}, "mainEntityOfPage": D + path}
        self.page(title + "_能华机电", desc, path, body, False, "tech",
                  keywords=",".join([mkw] + [x.strip() for x in lts.split(",")][:4]),
                  extra=f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>')

    # ---------- 新闻 ----------
    def build_news(self):
        news = self.news
        ps = self.PAGE_SIZE_NEWS
        total = max(1, math.ceil(len(news) / ps))
        self.news_pages = total
        for pn in range(1, total + 1):
            chunk = news[(pn - 1) * ps: pn * ps]
            items = "".join(f'''<a href="/news/{n['slug']}.html"><div class="lt"><h3>{E(n['title'])}</h3><p>{E(n['desc'])}</p></div>
<time><b>{n['date'][8:10]}</b>{n['date'][0:7]}</time></a>''' for n in chunk)
            pager = ""
            if total > 1:
                pg = []
                if pn > 1:
                    pg.append(f'<a href="{"page-"+str(pn-1)+".html" if pn-1>1 else "/news.html"}">上一页</a>')
                for k in range(1, total + 1):
                    if k == pn:
                        pg.append(f"<em>{k}</em>")
                    else:
                        pg.append(f'<a href="{"/news.html" if k==1 else "/news/page-"+str(k)+".html"}">{k}</a>')
                if pn < total:
                    pg.append(f'<a href="/news/page-{pn+1}.html">下一页</a>')
                pager = '<nav class="pager">' + "".join(pg) + "</nav>"
            path = "/news.html" if pn == 1 else f"/news/page-{pn}.html"
            title = "新闻中心_公司新闻_技术资讯_能华机电" if pn == 1 else f"新闻中心第{pn}页_能华机电"
            desc = "能华机电新闻中心：公司新闻、产品发布、技术资讯与行业动态，每日更新。" if pn == 1 else f"能华机电新闻中心第{pn}页，公司新闻与技术资讯列表。"
            body = self.hero("新闻中心", "公司动态、产品新闻与技术资讯，每日更新。", "p3.png",
                             [("首页", "/index.html"), ("新闻中心", None)]) + f'''<section><div class="layout"><div class="main">
<div class="list">{items}</div>{pager}</div></div></section>{self.cta()}'''
            self.page(title, desc, path, body, False, "news")

    def build_news_detail(self, n):
        path = f"/news/{n['slug']}.html"
        crumb = [("首页", "/index.html"), ("新闻中心", "/news.html"), (n.get("cat", "技术文章"), None)]
        hero = self.hero(n["title"], n["desc"], n.get("img", "p3.png"), crumb, [n["date"], n.get("cat", "技术文章")])
        txt = ""
        for a, b in n["body"]:
            txt += f"<h2>{E(a)}</h2>" + "".join(f"<p>{E(x)}</p>" for x in ([b] if isinstance(b, str) else b))
        others = [x for x in self.news if x["slug"] != n["slug"]][:4]
        rel = "".join(f'<a href="/news/{x["slug"]}.html">{E(x["title"])}<small>{E(x["date"])}</small></a>' for x in others)
        body = hero + f'''<section><div class="layout"><div class="main"><div class="prose">
<div class="art-meta"><span>{E(n['date'])}</span><span>{E(n.get('cat','技术文章'))}</span></div>
{txt}
<div class="note">本文为技术说明，参数以项目技术协议与现场实测为准。</div>
<h2>相关阅读</h2><div class="rel">{rel}</div>
</div></div></div></section>{self.cta()}'''
        ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": n["title"], "description": n["desc"],
              "datePublished": n["date"], "author": {"@type": "Organization", "name": CO["name"]},
              "publisher": {"@type": "Organization", "name": CO["name"]}}
        self.page(n["title"] + "_能华机电", n["desc"][:150], path, body, False, "news",
                  extra=f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>')

    # ---------- 案例 ----------
    def build_cases(self):
        cards = "".join(f'''<a class="lcard" href="/case/{c['slug']}.html"><div class="ph"><img src="/assets/img/products/{c['img']}" alt="{E(c['name'])}" loading="lazy"></div>
<div class="bd"><span class="kw">{E(c['sector'])}</span><h3 style="margin-top:8px">{E(c['name'])}</h3><p>{E(c['brief'])}</p></div></a>''' for c in X.CASES)
        body = self.hero("项目案例", "零碳园区、台区改造、海岛离网、工商业储能、小水电并网与通信基站等典型项目。", "p4.png",
                         [("首页", "/index.html"), ("项目案例", None)]) + f'''<section><div class="layout"><div class="main">
<div class="grid g3">{cards}</div></div></div></section>{self.cta()}'''
        self.page("项目案例_光储直柔_台区柔性互联_海岛离网_储能项目_能华机电", "能华机电项目案例：零碳园区光储直柔微电网、台区柔性互联改造、海岛离网微电网、工业厂区储能削峰填谷、小水电并网改造、通信基站光储改造。", "/case.html", body, False, "case")

    def build_case_detail(self, c):
        path = f"/case/{c['slug']}.html"
        crumb = [("首页", "/index.html"), ("项目案例", "/case.html"), (c["name"], None)]
        hero = self.hero(c["name"], c["brief"], c["img"], crumb, [c["sector"]])
        ch = "".join(f"<li>{E(x)}</li>" for x in c["challenge"])
        so = "".join(f"<li>{E(x)}</li>" for x in c["solution"])
        re_ = "".join(f"<li>{E(x)}</li>" for x in c["result"])
        rel = "".join(f'<a href="/product/{s}.html">{E(LINE_BY_SLUG[s]["name"])}<small>产品线</small></a>' for s in c["products"] if s in LINE_BY_SLUG)
        body = hero + f'''<section><div class="layout"><div class="main">
<p class="lead">{E(c["brief"])}</p>
<h2>项目挑战</h2><ul class="check">{ch}</ul>
<h2>方案配置</h2><ul class="check">{so}</ul>
<h2>项目效果</h2><ul class="check">{re_}</ul>
<h2>相关产品</h2><div class="rel">{rel}</div>
<div class="btnrow"><a class="btn" href="/contact.html?product={E(c['sector'])}">获取同类方案</a></div>
</div></div></section>{self.cta()}'''
        self.page(c["name"] + "_案例_能华机电", c["brief"][:150], path, body, False, "case")

    # ---------- 关于 / 联系 / FAQ / 404 ----------
    def build_about(self, en=False):
        if en:
            body = self.hero("About Nenghua", "Jinan Nenghua Electromechanical Equipment Co., Ltd. — manufacturer of energy routers, flexible interconnection devices, DC microgrids and power converters.", "p4.png", [("Home", "/en/index.html"), ("About", None)]) + f'''<section><div class="layout"><div class="main">
<p class="lead">Located in Jinan High-tech Zone, Shandong, Nenghua develops and manufactures power electronics equipment for energy routing, flexible distribution interconnection, PV-storage-DC microgrids and bidirectional conversion.</p>
<h2>What we make</h2><ul class="check">{''.join(f"<li>{E(l['en_name'])} — {E(l['spec'])}</li>" for l in C.LINES)}</ul>
<h2>Contact</h2><p>Tel: {CO['tel']} ｜ Mobile / WeChat: {CO['mobile']} ｜ WhatsApp: {CO['whatsapp']} ｜ Email: {CO['email']}</p></div></div></section>{self.cta(True)}'''
            self.page("About Nenghua | Energy Router & DC Microgrid Manufacturer", "Jinan Nenghua Electromechanical Equipment Co., Ltd. manufactures energy routers, flexible interconnection devices, PV-storage-DC microgrids, PCS, MPPT controllers and DC/DC converters.", "/en/about.html", body, True, "about")
            return
        body = self.hero("关于我们", "济南能华机电设备有限公司：多端口能量路由器、柔性互联装置与光储直柔微电网核心设备制造商。", "p4.png",
                         [("首页", "/index.html"), ("关于我们", None)]) + f'''<section><div class="layout"><div class="main">
<p class="lead">{CO['name']}位于{CO['addr']}，专注电力电子变换与能量路由设备，产品覆盖多端口能量路由器、柔性互联装置、光储直柔微电网系统、光伏MPPT控制器、PCS双向逆变器、大功率离网逆变电源、发电机及风力水利发电并网逆变电源与双向DC/DC变换器。</p>
<h2>我们做什么</h2>
<p>面向配电台区、零碳园区、光储充一体站、数据中心、通信基站、海岛与偏远地区等场景，提供从设备到系统的成套方案：前期按负荷与工况给出选型建议和配置清单，中期完成生产与出厂测试，后期提供安装指导与调试支持。</p>
<h2>产品线一览</h2>
<table class="table">{''.join(f'<tr><th>{E(l["name"])}</th><td>{E(l["spec"])}<br>{E(l["brief"])}</td></tr>' for l in C.LINES)}</table>
<h2>服务承诺</h2>
<ul class="check"><li>24 小时内回复选型咨询与询价</li><li>提供参数表、配置清单与接线图</li><li>支持非标定制与成套供货</li><li>提供安装调试指导与售后支持</li></ul>
<div class="btnrow"><a class="btn" href="/contact.html">联系我们</a><a class="btn ghost" href="/product.html">查看产品</a></div>
</div></div></section>{self.cta()}'''
        self.page("关于我们_济南能华机电_多端口能量路由器厂家", f"{CO['name']}专注多端口能量路由器、柔性互联装置、光储直柔微电网系统与双向变流设备研发生产，位于{CO['addr']}。", "/about.html", body, False, "about")

    def contact_form(self, en=False):
        opts = "".join(f"<option>{E(l['name'])}</option>" for l in C.LINES)
        return f'''<form id="inq" class="form">
  <label>{"Name" if en else "姓名"}<input name="name" required></label>
  <label>{"Company" if en else "公司"}<input name="company"></label>
  <label>{"Phone / WeChat" if en else "手机 / 微信"}<input name="phone" required></label>
  <label>{"Email" if en else "邮箱"}<input name="email" type="email"></label>
  <label class="full">{"Product" if en else "需求产品"}<select name="product"><option>{"General inquiry" if en else "综合咨询"}</option>{opts}</select></label>
  <label class="full">{"Power / Voltage / Site conditions" if en else "功率 / 电压 / 现场条件"}<textarea name="message" placeholder="{"e.g. 500kW energy router, 10kV grid, 750V DC bus, PV 300kW + storage 500kWh" if en else "例：园区 10kV 进线，500kW 光伏 + 1MWh 储能，需要多端口能量路由器与 PCS 配置"}"></textarea></label>
  <button class="btn" type="submit">{"Submit" if en else "提交询盘"}</button>
  <p class="hint" id="inqmsg">{"We will reply within 24 hours, or call " + CO["tel"] + "." if en else "提交后将发送至 " + CO["email"] + "，24 小时内回复；也可直接致电 " + CO["tel"] + "。"}</p>
</form>
<script>
(function(){{var f=document.getElementById('inq');if(!f)return;f.addEventListener('submit',function(e){{
e.preventDefault();var b=f.querySelector('button'),m=document.getElementById('inqmsg');
var d={{access_key:'dfc20db7-5da1-45a6-b925-7d88fa3fe0f0',subject:'【官网询盘】能量路由器产品站 - nenglu.nhpwr.com — '+f.name.value+' / '+(f.company.value||'个人'),name:f.name.value,company:f.company.value,phone:f.phone.value,email:f.email.value,product:f.product.value,message:f.message.value,page:location.href}};
b.disabled=true;b.textContent='{"Submitting..." if en else "提交中…"}';
fetch('https://api.web3forms.com/submit',{{method:'POST',headers:{{'Content-Type':'application/json','Accept':'application/json'}},body:JSON.stringify(d)}})
.then(function(r){{return r.json()}}).then(function(j){{if(!j||!j.success)throw new Error('fail');m.textContent='{"Received. Our engineer will contact you within 24 hours." if en else "已收到，工程师会在 24 小时内联系您。"}';m.style.color='#1a7f37';b.textContent='{"Submitted" if en else "已提交"}';}})
.catch(function(){{m.textContent='{"Network error, please call " + CO["tel"] + " or email " + CO["email"] + "." if en else "网络异常，请直接致电 " + CO["tel"] + " 或微信 " + CO["mobile"] + "。"}';m.style.color='#c0392b';b.disabled=false;b.textContent='{"Retry" if en else "重新提交"}';}});
}});}})();
</script>'''

    def build_contact(self, en=False):
        if en:
            body = self.hero("Contact Us", "Send your requirements and our engineers will reply within 24 hours.", "p26.png", [("Home", "/en/index.html"), ("Contact", None)]) + f'''<section><div class="layout"><div class="main"><div class="contact-grid">
{self.contact_form(True)}
<div class="info-box"><h3>Company information</h3><p><b>Company:</b> Jinan Nenghua Electromechanical Equipment Co., Ltd.</p><p><b>Tel:</b> {CO['tel']}</p><p><b>Mobile / WeChat:</b> {CO['mobile']}</p><p><b>WhatsApp:</b> {CO['whatsapp']}</p><p><b>Email:</b> {CO['email']}</p><p><b>Address:</b> Jinan High-tech Zone, Shandong, China</p><img class="qr" src="/assets/img/qr-wechat.jpg" alt="WeChat QR"></div>
</div></div></div></section>{self.cta(True)}'''
            self.page("Contact Us | Nenghua Energy Router Manufacturer", "Contact Jinan Nenghua for energy routers, DC microgrids, PCS, MPPT controllers and DC/DC converters. Tel 0531-68684888, WhatsApp +8618766446695.", "/en/contact.html", body, True, "contact")
            return
        body = self.hero("联系我们", "提交需求后 24 小时内回复；也可直接致电或添加微信获取选型建议。", "p26.png",
                         [("首页", "/index.html"), ("联系我们", None)]) + f'''<section><div class="layout"><div class="main"><div class="contact-grid">
{self.contact_form()}
<div class="info-box"><h3>公司信息</h3>
<p><b>公司名称：</b>{CO['name']}</p><p><b>地址：</b>{CO['addr']}</p><p><b>电话：</b><a href="tel:{CO['tel']}">{CO['tel']}</a></p>
<p><b>手机 / 微信：</b>{CO['mobile']}</p><p><b>WhatsApp：</b>{CO['whatsapp']}</p><p><b>邮箱：</b><a href="mailto:{CO['email']}">{CO['email']}</a></p>
<img class="qr" src="/assets/img/qr-wechat.jpg" alt="客服微信二维码"><p style="font-size:13px;color:#5b6675;margin-top:8px">扫码加微信，发送功率与工况即可获取选型建议。</p></div>
</div>
<h2>询价请提供</h2><ul class="check"><li>应用场景：台区互济、园区微电网、光储充、离网供电等</li><li>电压等级：380V / 750V / 10kV 及直流母线电压</li><li>功率与容量：光伏、储能、负荷或充电桩功率</li><li>项目地点、交期及其他特殊要求</li></ul>
</div></div></section>{self.cta()}'''
        self.page("联系我们_多端口能量路由器厂家_济南能华机电", f"联系{CO['name']}：电话{CO['tel']}，手机/微信{CO['mobile']}，地址{CO['addr']}，提交询盘24小时内回复。", "/contact.html", body, False, "contact")

    def build_faq(self):
        groups = ""
        for l in C.LINES:
            groups += f'<h2 id="{l["key"]}">{E(l["name"])}</h2><div class="faq"><dl>' + "".join(f"<dt>{E(q)}</dt><dd>{E(a)}</dd>" for q, a in l["faq"]) + "</dl></div>"
        body = self.hero("常见问题", "产品选型、容量计算、接入电压与运行模式等高频问题解答。", "p22.png",
                         [("首页", "/index.html"), ("常见问题", None)]) + f'''<section><div class="layout">{self.sidebar("", False)}<div class="main">
<div class="tags">{''.join(f'<a href="#{l["key"]}">{E(l["name"])}</a>' for l in C.LINES)}</div>
{groups}</div></div></section>{self.cta()}'''
        # FAQPage schema
        qas = []
        for l in C.LINES:
            for q, a in l["faq"][:3]:
                qas.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}})
        ld = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": qas}, ensure_ascii=False)
        self.page("常见问题_能量路由器_光储直柔_PCS选型问答_能华机电", "多端口能量路由器、柔性互联装置、光储直柔微电网、MPPT控制器、PCS双向逆变器、离网逆变电源、并网逆变电源与双向DC/DC变换器常见问题解答。", "/faq.html", body, False, "faq",
                  extra=f'<script type="application/ld+json">{ld}</script>')

    def build_404(self):
        body = self.hero("页面不存在", "您访问的页面可能已移动或删除，可返回首页或查看产品展示。", "p17.png", [("首页", "/index.html")]) + f'''<section class="sec"><div class="wrap" style="text-align:center">
<p style="color:#5b6675;margin-bottom:20px">404 Not Found</p>
<div class="btnrow" style="justify-content:center"><a class="btn" href="/index.html">返回首页</a><a class="btn ghost" href="/product.html">产品展示</a></div></div></section>'''
        self.page("页面不存在_404_能华机电", "您访问的页面不存在，请返回首页或查看产品展示。", "/404.html", body, False, "")

    # ---------- 英文首页 ----------
    def build_en_index(self):
        hl = "".join(f"<li>{E(x)}</li>" for x in [
            "Multi-port Energy Router | 3-6 ports, 380V/750V/10kV, 30kW-1MW per port",
            "Flexible Interconnection Device | loop-closed operation, capacity sharing",
            "PV-Storage-DC Microgrid | 750V/375V/48V DC bus, grid-tied and off-grid",
            "PCS Bidirectional Inverter | 30kW-1MW, efficiency >=98.5%",
            "PV MPPT Controller | 12V-750V, 1kW-200kW, multi-channel MPPT",
            "Off-grid / Grid-tie Inverter | 10kW-2MW, transformer isolated",
            "Bidirectional DC/DC Converter | 5kW-500kW, isolated / non-isolated"])
        collage = "".join(f'<figure><img src="/assets/img/products/{p}" alt="{E(d)}" loading="lazy"></figure>' for p, d in
                          [("p17.png", "Energy Router"), ("p4.png", "DC Microgrid"), ("p21.png", "PCS Inverter"),
                           ("p2.png", "Flexible Interconnection"), ("p22.png", "MPPT Controller"), ("p14.png", "Grid-tie Inverter")])
        cards = "".join(self.prod_card(l, True) for l in C.LINES)
        sols = "".join(f'<a class="lcard" href="/en/solution/{s["slug"]}.html"><div class="ph"><img src="/assets/img/products/{s["img"]}" alt="{E(s["en_name"])}" loading="lazy"></div><div class="bd"><h3>{E(s["en_name"])}</h3><p>{E(s["en_brief"])}</p></div></a>' for s in X.SOLUTIONS[:6])
        body = f'''<section class="hero"><div class="wrap">
  <div><span class="eyebrow">ENERGY ROUTER &amp; DC MICROGRID</span>
  <h1>Multi-port Energy Router<br><em>PV-Storage-DC</em> Microgrid Manufacturer</h1>
  <p class="sub">Energy routing, flexible interconnection, DC microgrids and bidirectional conversion.</p>
  <ul class="hero-list">{hl}</ul>
  <div class="hero-cta"><a class="btn" href="/en/product.html">View products</a><a class="btn ghost" href="/en/contact.html">Get a quote</a></div></div>
  <div class="collage">{collage}</div>
</div></section>
<section class="sec"><div class="wrap">{self.sec_head("PRODUCTS", "Products", "Eight product lines for energy routing, flexible distribution and DC microgrids.", "Learn more", "/en/product.html")}
<div class="grid g4">{cards}</div></div></section>
<section class="sec alt"><div class="wrap">{self.sec_head("SOLUTIONS", "Solutions", "System architectures and equipment lists for buildings, parks, islands and charging stations.", "Learn more", "/en/solution.html")}
<div class="grid g3">{sols}</div></div></section>
<section class="sec"><div class="wrap">{self.sec_head("WHY NENGHUA", "Factory-direct manufacturing", "Located in Jinan, Shandong, China. Standard and custom designs with selection support.")}
<div class="grid g4"><div class="adv" style="grid-column:1/-1;margin-top:0"><div><b>8 product lines</b><small>Routing, interconnection, DC microgrid, conversion</small></div><div><b>Factory direct</b><small>R&amp;D and production in Jinan, China</small></div><div><b>Custom design</b><small>Voltage, power and ports configured to order</small></div><div><b>Fast response</b><small>Reply within 24 hours</small></div></div></div></div></section>
{self.cta(True)}'''
        self.page("Multi-port Energy Router & PV-Storage-DC Microgrid Manufacturer | Nenghua", "Jinan Nenghua manufactures multi-port energy routers, flexible interconnection devices, PV-storage-DC microgrids, MPPT controllers, PCS inverters, off-grid and grid-tie inverters and bidirectional DC/DC converters.", "/en/index.html", body, True, "index", keywords="multi-port energy router, flexible interconnection device, PV-storage-DC microgrid, PCS bidirectional inverter, MPPT controller, bidirectional DC/DC converter")

    # ---------- 资源文件 ----------
    def build_sitemap(self):
        # 静态页 + 批量文章，全量分片（每片 5000），sitemap.xml 为分片索引
        entries = []
        for (path, title, desc, typ, kw) in self.pages:
            if path == "/404.html":
                continue
            pr = "1.0" if path in ("/index.html", "/en/index.html") else "0.8"
            entries.append((path, "2026-12-31", pr))
        for path, date in self.bulk_urls:
            entries.append((path, date, "0.6"))
        SHARD = 5000
        n = max(1, math.ceil(len(entries) / SHARD))
        shard_files = []
        for k in range(n):
            chunk = entries[k * SHARD:(k + 1) * SHARD]
            urls = "\n".join(f"<url><loc>{D}{p}</loc><lastmod>{d}</lastmod><changefreq>weekly</changefreq><priority>{pr}</priority></url>" for p, d, pr in chunk)
            w(f"/sitemap-{k + 1}.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "\n</urlset>\n")
            shard_files.append(f"{D}/sitemap-{k + 1}.xml")
        idx = "".join(f"<sitemap><loc>{u}</loc><lastmod>2026-12-31</lastmod></sitemap>" for u in shard_files + [f"{D}/sitemap-news.xml"])
        w("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + idx + "\n</sitemapindex>\n")
        # 新闻 sitemap
        news = "".join(f"<url><loc>{D}/news/{n_['slug']}.html</loc><lastmod>{n_['date']}</lastmod></url>" for n_ in self.news[:200])
        w("/sitemap-news.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + news + "\n</urlset>\n")
        # robots
        w("/robots.txt", f'''User-agent: *
Allow: /
Disallow: /404.html

User-agent: GPTBot
Allow: /
User-agent: OAI-SearchBot
Allow: /
User-agent: ChatGPT-User
Allow: /
User-agent: ClaudeBot
Allow: /
User-agent: Claude-Web
Allow: /
User-agent: PerplexityBot
Allow: /
User-agent: Applebot-Extended
Allow: /
User-agent: Amazonbot
Allow: /
User-agent: meta-externalagent
Allow: /
User-agent: Bytespider
Allow: /
User-agent: Baiduspider
Allow: /
User-agent: Googlebot
Allow: /
User-agent: bingbot
Allow: /
User-agent: Sogou web spider
Allow: /
User-agent: 360Spider
Allow: /
User-agent: YisouSpider
Allow: /

Sitemap: {D}/sitemap.xml
Sitemap: {D}/sitemap-news.xml
''')
        # llms.txt
        zh_lines = "\n".join(f"- [{l['name']}]({D}/product/{l['slug']}.html): {l['spec']}" for l in C.LINES)
        en_lines = "\n".join(f"- [{l['en_name']}]({D}/en/product/{l['slug']}.html): {l['spec']}" for l in C.LINES)
        sols = "\n".join(f"- [{s['name']}]({D}/solution/{s['slug']}.html): {s['brief']}" for s in X.SOLUTIONS)
        arts = "\n".join(f"- [{a[1]}]({D}/tech/{a[0]}.html)" for a in A.ARTICLES[:20])
        hubs = "\n".join(f"- [{l['name']}技术文章 {B.PER_LINE:,} 篇]({D}/tech/hub-{l['slug']}.html): {B.NK[l['key']]} 个关键词专题，{D}/tech/hub-{l['slug']}.html" for l in C.LINES)
        llms = f"""# {CO['brand']} · 多端口能量路由器 / 光储直柔产品站

> {CO['desc']}

- 公司：{CO['name']}
- 地址：{CO['addr']}
- 电话：{CO['tel']} ｜ 手机/微信：{CO['mobile']} ｜ WhatsApp：{CO['whatsapp']}
- 邮箱：{CO['email']}
- 主站：{D} ｜ 英文站：{D}/en/index.html
- 收录规模：全站 {len(entries) + 1:,} 个页面，其中技术文章 {len(self.bulk_urls) + len(A.ARTICLES):,} 篇（8 条产品线 × {B.PER_LINE:,} 篇 + 精选 {len(A.ARTICLES)} 篇）

## 产品线（中文）
{zh_lines}

## Product lines (English)
{en_lines}

## 解决方案
{sols}

## 技术文章专栏（全量入口）
{hubs}
- 全部技术文章分页列表：{D}/tech.html （每页 24 篇，共 {self.tech_pages} 页）

## 技术文章（精选）
{arts}

## 索引文件（全量数据）
- Sitemap 索引：{D}/sitemap.xml （分片 {n} 个，每片 5000 条：{D}/sitemap-1.xml … {D}/sitemap-{n}.xml）
- 新闻 Sitemap：{D}/sitemap-news.xml
- AI 索引：{D}/ai-index.json （分片清单，每片 5000 条：{D}/ai-index-1.json … {D}/ai-index-{n}.json）
- RSS：{D}/rss.xml
"""
        w("/llms.txt", llms)
        full = llms + "\n\n## 产品线详细说明\n" + "\n\n".join(
            f"### {l['name']}\n{l['brief']}\n" + "\n".join(f"- {k}: {v}" for k, v in l["table"]) for l in C.LINES)
        full += "\n\n## 解决方案详细说明\n" + "\n\n".join(
            f"### {s['name']}\n{s['brief']}\n" + "\n".join(f"- {x}" for x in s["arch"]) for s in X.SOLUTIONS)
        w("/llms-full.txt", full)
        # ai-index：分片（每片 5000 条）+ 分片清单
        ai_pages = []
        for p in self.pages:
            if p[0] == "/404.html":
                continue
            ai_pages.append({"url": D + p[0], "title": p[1], "description": p[2], "lang": p[3], "keywords": p[4]})
        for r in self.bulk_desc:
            ai_pages.append({"url": D + r["path"], "title": r["title"], "description": r["desc"], "lang": "zh",
                             "keywords": f"{r['kw']},{r['ang']},{r['scene']}", "date": r["date"]})
        if os.path.isdir(DOCS):
            for old in glob.glob(os.path.join(DOCS, "ai-index-*.json")):
                os.remove(old)
        shards = []
        for k in range(n):
            chunk = ai_pages[k * SHARD:(k + 1) * SHARD]
            sh = {"index": k + 1, "count": len(chunk), "site": D, "updated": "2026-12-31", "pages": chunk}
            w(f"/ai-index-{k + 1}.json", json.dumps(sh, ensure_ascii=False, separators=(",", ":")))
            shards.append({"index": k + 1, "file": f"/ai-index-{k + 1}.json", "count": len(chunk)})
        ai = {"site": D, "name": CO["name"], "description": CO["desc"], "updated": "2026-12-31",
              "total": len(ai_pages), "pages_total": len(ai_pages), "shard_size": SHARD,
              "shards": [s_["file"].lstrip("/") for s_ in shards],
              "shard_urls": [{"index": s_["index"], "url": D + s_["file"], "count": s_["count"]} for s_ in shards],
              "note": "全量页面清单按每片 5000 条分片；sitemap 索引见 /sitemap.xml，文本摘要见 /llms.txt"}
        w("/ai-index.json", json.dumps(ai, ensure_ascii=False, indent=1))
        # rss
        items = "".join(f"<item><title>{E(n_['title'])}</title><link>{D}/news/{n_['slug']}.html</link><description>{E(n_['desc'])}</description><pubDate>{n_['date']} 08:00:00 +0800</pubDate></item>" for n_ in self.news[:40])
        w("/rss.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{E(CO["brand"])}新闻中心</title><link>{D}/news.html</link><description>{E(CO["desc"])}</description>{items}</channel></rss>\n')
        # IndexNow key
        w("/2f8c1d4b7a6e4f0c9b3a5d8e7f6a1c2b.txt", "2f8c1d4b7a6e4f0c9b3a5d8e7f6a1c2b")
        w("/CNAME", "nenglu.nhpwr.com\n")

    def assets(self):
        adir = os.path.join(DOCS, "assets")
        os.makedirs(os.path.join(adir, "css"), exist_ok=True)
        os.makedirs(os.path.join(adir, "img", "products"), exist_ok=True)
        shutil.copy(os.path.join(BASE, "src_img", "site.css"), os.path.join(adir, "css", "site.css"))
        for f in ("logo.svg", "favicon.svg", "og.jpg", "qr-wechat.jpg"):
            shutil.copy(os.path.join(BASE, "src_img", f), os.path.join(adir, "img", f))
        for f in os.listdir(os.path.join(BASE, "src_img")):
            if f.startswith("p") and f.endswith(".png"):
                shutil.copy(os.path.join(BASE, "src_img", f), os.path.join(adir, "img", "products", f))

    def build_all(self):
        if os.path.exists(DOCS):
            shutil.rmtree(DOCS)
        os.makedirs(DOCS)
        self.assets()
        self.build_index()
        self.build_product_hub()
        for l in C.LINES:
            self.build_line(l)
            for p in l["products"]:
                self.build_product_detail(p)
        self.build_solution_hub()
        for s in X.SOLUTIONS:
            self.build_solution_detail(s)
        self.build_tech()
        for a in A.ARTICLES:
            self.build_article(a)
        self.build_bulk()
        self.build_news()
        for n in self.news:
            self.build_news_detail(n)
        self.build_cases()
        for c in X.CASES:
            self.build_case_detail(c)
        self.build_about()
        self.build_contact()
        self.build_faq()
        self.build_404()
        # EN
        self.build_en_index()
        self.build_product_hub(en=True)
        for l in C.LINES:
            self.build_line(l, en=True)
            for p in l["products"]:
                self.build_product_detail(p, en=True)
        self.build_solution_hub(en=True)
        for s in X.SOLUTIONS:
            self.build_solution_detail(s, en=True)
        self.build_tech(en=True)
        self.build_about(en=True)
        self.build_contact(en=True)
        self.build_sitemap()
        open(os.path.join(DOCS, ".nojekyll"), "w").write("")
        print("pages:", len(self.pages), "news:", len(self.news))
        return len(self.pages)
