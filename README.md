# 能华 · 多端口能量路由器 / 光储直柔产品站

静态双语官网（中文根目录 + `/en` 英文站），GitHub Pages 发布。模板版式参照 www.njyxdq.com（白底导航 + 蓝渐变首屏 + 侧栏分类 + 黑色页脚 + 右侧客服飘窗）。

## 结构
- `bulk.py` 批量技术文章生成器：8 条产品线 × 2500 篇 = **20,000 篇**（关键词前缀×核心词 120 个/线 × 14 类角度 × 10 个场景；`gid` 确定式生成，重建结果一致）
- `content.py` 8 条产品线 + 16 个产品；`extras.py` 12 个解决方案 / 6 个案例 / 6 条初始新闻；`articles.py` 40 篇技术文章
- `gen.py` 生成器，`build.py` 一键重建到 `docs/`
- `docs/` 发布目录（约 21,940 个页面）：20,000 篇技术文章 `/tech/{线}-{gid}.html`、960 个关键词专题页 `/tech/kw-{线}-{n}.html`、8 个产品线技术文章 hub `/tech/hub-{线}.html`、技术文章分页 `/tech/page-N.html`；`sitemap.xml` 为分片索引（`sitemap-1..5.xml` 每片 5000 条）；`ai-index.json` 为分片清单（`ai-index-1..5.json` 每片 5000 条）
- 其他目录：首页、/product、/solution、/tech、/news、/case、/about、/contact、/faq，以及 `/en` 英文镜像；`sitemap.xml`、`sitemap-news.xml`、`robots.txt`、`llms.txt`、`llms-full.txt`、`ai-index.json`、`rss.xml`
- `tools/daily_publish.py` 每日 10 篇新闻（GitHub Actions `daily-news.yml`，00:20 北京时间）
- `tools/daily_backlink.py` 每日免登录目录站外链 + IndexNow 推送（`daily-backlink.yml`）
- `tools/indexnow_full.py` 全量 IndexNow 推送（读 sitemap 分片，每批 5000 条，`full-index-push.yml` 每周日 09:40）
- `tools/seo_audit.py` SEO/GEO/AI 自检（`seo-audit.yml`）；`https-check.yml` 每周 HTTPS 证书巡检
- `src_img/site.css` 样式源文件，图片素材 `src_img/p*.png`

## 本地构建
```
python3 build.py
cd docs && python3 -m http.server 8899
```

## 部署
- 仓库：`https://github.com/nenghuadianyuan888/nhpwr-nenglu`（main 分支 `/docs` 目录，GitHub Pages）
- 自定义域名：`docs/CNAME` = `nenglu.nhpwr.com`；`nhpwr.com` 的 DNS 托管在 Cloudflare（NS：dara/robert.ns.cloudflare.com），已添加 `nenglu` CNAME → `nenghuadianyuan888.github.io`（仅 DNS、不代理）。西部数码面板的解析因域名 DNS 不在其服务器而不生效
- 询盘表单：Web3Forms（access_key 写在 `gen.py` contact_form 中），提交后发送到 18766446695@163.com
- IndexNow key：`2f8c1d4b7a6e4f0c9b3a5d8e7f6a1c2b`（docs 根目录同名 txt；仓库 Actions 变量 INDEXNOW_KEY 可选覆盖）
