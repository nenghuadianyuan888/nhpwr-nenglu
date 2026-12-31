# -*- coding: utf-8 -*-
"""每日自动发文（GitHub Actions 调用）
用法: python3 tools/daily_publish.py [--count 10] [--date 2026-12-31] [--dry-run]
流程: 按 产品线/产品 × 场景 × 角度 合成选题 → 写入 tools/extra_news.json → 全站重建(build.py)
      → IndexNow 推送新 URL → 提交并推送仓库
"""
import os, sys, json, hashlib, datetime, urllib.request, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
DOMAIN = "https://nenglu.nhpwr.com"
HOST = "nenglu.nhpwr.com"

sys.path.insert(0, ROOT)
import content as _content  # noqa: E402

IMGS = ["p17.png", "p4.png", "p21.png", "p2.png", "p22.png", "p14.png", "p3.png", "p19.png", "p20.png", "p23.png",
        "p10.png", "p13.png", "p24.png", "p26.png", "p6.png", "p9.png", "p5.png", "p7.png", "p12.png", "p18.png"]

SUBJECTS = []  # (名称, 规格, 简介, 产品线key)
for _l in _content.LINES:
    SUBJECTS.append((_l["name"], _l["spec"], _l["brief"], _l["key"]))
    for _p in _l["products"]:
        SUBJECTS.append((_p["name"], _p["spec"], _p["brief"], _l["key"]))

ANGLES = [
    ("选型指南", "容量、电压与端口数怎么确定",
     ["先定接入对象：市电、光伏、储能、充电桩与负荷各占几个端口，预留几路备用。",
      "再定电压与功率：低压 380V/750V 适合单体 1MW 以下，10kV 中压适合兆瓦级与台区互济；单端口功率按最大负荷上浮 20% 取档。",
      "最后核对运行模式与通信：是否需要并网/离网切换、多机并联、源网荷储协同，以及与 EMS 的通信接口（RS485、CAN、Modbus TCP、IEC 104）。"]),
    ("安装调试", "从就位到带载的检查清单",
     ["开箱核对铭牌、随机资料、附件与备件，检查柜体有无运输碰伤，母排与端子有无松动。",
      "就位后先做绝缘检查与接地电阻测量，确认相序、直流极性与电池组电压等级匹配后再接线。",
      "空载上电检查自检、风扇、采样与告警，再按 25%、50%、75%、100% 分级带载，记录温升、效率与均流情况。"]),
    ("运维巡检", "日常巡检该看的 6 项数据",
     ["各端口电压、电流与功率方向，确认能量流向与调度策略一致。",
      "柜内温度、风扇运行与滤网积灰，环境温度过高时关注降额运行。",
      "绝缘监测与接地告警记录、直流母线电压纹波、电池 SOC 与充放电倍率。",
      "通信状态与历史告警日志，定期导出运行报表用于效率评估。"]),
    ("故障处理", "常见告警与排查思路",
     ["通信中断：检查通信线、终端电阻、地址与协议配置，再用备用端口交叉验证。",
      "过流/过载保护：核对负载启动冲击与限流设定，检查是否有多台设备同时启动。",
      "直流母线欠压或过压：检查电池簇、光伏组串与并网侧电压，确认功率调度限值。",
      "过温降额：清理风道与滤网，检查机房通风或水冷系统。"]),
    ("对比分析", "与传统方案对比：效率、占地与扩展性",
     ["传统方案多台独立设备加配电柜，环节多、线损大、占地大；一体化方案减少中间变换环节，系统效率可提升数个点。",
      "扩展性：模块化与多端口设计可按需扩容，不必整站更换。",
      "运维：统一监控与调度减少现场值守，故障定位更快。"]),
    ("节能测算", "效率提升与收益测算方法",
     ["测算方法：年节电量 = 负载功率 × 运行小时 ×（1/原系统效率 − 1/新系统效率）。",
      "以 500kW 负荷、日运行 8 小时、系统效率提升 3 个点计算，年节电约 4.4 万度，按 0.7 元/度约 3 万元。",
      "若叠加光伏就地消纳与削峰填谷，收益还需计入峰谷价差与需量电费下降。"]),
    ("改造方案", "存量项目改造与割接步骤",
     ["先评估：盘点负荷、光伏、储能与配电回路，确定改造边界与停电窗口。",
      "再新增：在旁路或新母线段安装设备，先空载调试与并网测试。",
      "后割接：按回路分区切换，每区观察 24 小时无告警再进入下一区，保留原回路作为临时备用。"]),
    ("标准与规范", "设计与验收要核对哪些依据",
     ["并网设备核对并网技术要求、防孤岛保护、电能质量与低电压穿越相关标准。",
      "储能系统核对电池管理、消防与电气安全规范；直流系统核对绝缘监测与接地要求。",
      "采购时要求厂家提供型式试验报告、出厂检验记录与关键参数测试数据。"]),
    ("成本预算", "价格构成与预算编制思路",
     ["设备成本主要由功率器件、磁性元件、结构件与控制板构成，功率越大、电压等级越高单位成本越高。",
      "预算除设备本体外，还要计入配电柜、电缆母排、电池、EMS、安装调试与备件。",
      "建议按 N+1 或预留端口编制预算，避免后期扩容重复投入。"]),
    ("验收测试", "出厂与到货验收项目清单",
     ["出厂验收：核对型号、参数设定、保护动作、绝缘耐压与老化记录。",
      "到货验收：外观、铭牌、随机资料、附件与序列号核对。",
      "现场验收：空载、带载、并/离网切换、并联均流、通信与远程告警逐项测试并留存记录。"]),
    ("维护保养", "周期与备件清单",
     ["每季度清理滤网与风道，检查风扇转速与轴承噪声。",
      "每半年校对采样精度与保护定值，紧固母排与端子螺栓。",
      "常备备件：风扇、控制板、功率模块、熔断器与通信模块，关键项目建议备 1 套功率模块。"]),
    ("应用场景", "典型配置与选型思路",
     ["按场景确定电压等级与容量：建筑与园区多为 380V/750V，台区互济与兆瓦级项目可用 10kV。",
      "现场环境（温度、粉尘、腐蚀、海拔）决定冷却方式、防护等级与降额系数。",
      "与既有配电、光伏、储能和充电桩的接口与协议在方案阶段确认。"]),
    ("采购避坑", "常见误区与核验方法",
     ["只看功率不看端口与电压：端口数量、单端口电压电流范围比总功率更影响可用性。",
      "只看价格不看效率与保护：效率、纹波、保护动作时间要在同一测试条件下比较。",
      "要求厂家提供参数表、型式试验报告与同场景配置清单，并先打样或现场考察。"]),
    ("技术原理", "拓扑结构与关键器件",
     ["主回路：多端口功率单元共享直流母线或高频母线，各端口经隔离变换与控制单元接入。",
      "关键器件：IGBT/SiC 功率模块、高频变压器、直流支撑电容与滤波单元。",
      "控制：数字控制实现功率双向流动、端口间功率分配与并离网切换，通过 EMS 接受调度指令。"]),
]

SC = {
    "L1": [("零碳园区", "园区内有光伏、储能、充电桩、负荷与市电多个端口，需要统一路由与调度。"),
           ("配电台区", "台区之间存在负载不均，需要能量路由器实现台区间功率互济。"),
           ("光储充一体站", "光伏、储能、充电桩一体，需按充电负荷动态分配功率。"),
           ("数据中心", "数据中心要求高可靠供电，需并网/离网快速切换与冗余。"),
           ("海岛离网", "无市电地区由光伏+储能+发电机供电，能量路由器协调多源。"),
           ("工业园区", "工业负荷冲击大，需限流与源网荷储协调。")],
    "L2": [("配电台区", "台区之间通过柔性互联装置合环运行，实现容量互济与光伏就地消纳。"),
           ("老旧小区改造", "配电容量不足，通过柔性互联装置互济相邻台区容量。"),
           ("村镇配网", "分布式光伏高渗透，需要柔性互联避免反向过载与电压越限。"),
           ("工业园区配网", "多台区负荷波动大，互联后降低变压器重载风险。"),
           ("光储台区", "台区加装储能与光伏，通过柔性互联提升消纳。"),
           ("城市配网升级", "线路走廊紧张，柔性互联可代替新建线路扩容。")],
    "L3": [("办公楼宇", "建筑内空调、照明、充电桩与光伏储能，采用直流母线组网。"),
           ("商业综合体", "负荷多样，需要光储直柔系统降低用电成本。"),
           ("工业园区厂房", "厂房屋顶光伏+储能+直流负荷，构建园区级直流微电网。"),
           ("学校医院", "对供电可靠性要求高，光储直柔可并离网运行。"),
           ("数据中心园区", "园区光伏储能直供数据中心，减少变换环节。"),
           ("村镇社区", "分布式光伏就地消纳，提升自给率。")],
    "L4": [("分布式光伏电站", "组串式光伏需要多路 MPPT 提升阴影遮挡下的发电量。"),
           ("工商业屋顶", "彩钢瓦屋顶朝向不同，需多路独立追踪。"),
           ("光储充站", "光伏经 MPPT 控制器接入直流母线，与储能协同。"),
           ("农光互补", "组串布置分散，需宽电压范围 MPPT 控制器。"),
           ("通信基站", "小型光伏供电，MPPT 控制器需宽温运行。"),
           ("离网村落", "离网光伏系统，MPPT 控制器与储能和逆变器配合。")],
    "L5": [("工商业储能", "储能系统需要 PCS 完成电池与电网之间的双向变换。"),
           ("光储电站", "光伏+储能联合运行，PCS 需支持并网/离网与构网。"),
           ("充电站", "大功率充电负荷需 PCS 支撑母线电压与功率调节。"),
           ("微电网", "微电网中 PCS 作为核心变流设备，参与多机并联。"),
           ("台区储能", "台区侧储能通过 PCS 实现削峰填谷与电压支撑。"),
           ("备用电源", "离网模式下 PCS 作为构网电源保证重要负荷。")],
    "L6": [("偏远地区", "无市电地区由离网逆变电源为居民与生产供电。"),
           ("牧区海岛", "柴油机+光伏+储能系统，离网逆变电源承担负荷供电。"),
           ("工地临时用电", "施工现场需要三相 380V 稳定供电。"),
           ("通信基站", "离网基站需要高效率、宽温的逆变电源。"),
           ("农业灌溉", "电机类负载启动冲击大，需按启动电流选型。"),
           ("应急供电", "重要负荷需要工频隔离、低失真的逆变电源。")],
    "L7": [("风力发电", "风电并网需要并网逆变电源实现最大功率跟踪与并网保护。"),
           ("小水电", "小水电并网改造，需并网逆变电源满足电能质量要求。"),
           ("柴油发电机", "柴油发电与光伏储能混合系统，需并网逆变电源协调。"),
           ("余热余压发电", "工业余能发电并网，需稳定并网接口。"),
           ("微电网", "多能源并网在微电网内协调运行。"),
           ("农光水互补", "农村地区风、光、水多能互补并网。")],
    "L8": [("储能系统", "电池簇与直流母线之间需要双向 DC/DC 变换器升压/降压。"),
           ("直流微电网", "不同电压等级的直流母线通过双向 DC/DC 互联。"),
           ("光储直柔", "光伏与储能接入 750V 直流母线，需要双向 DC/DC。"),
           ("充电站", "充电桩与直流母线之间需要双向 DC/DC 变换器。"),
           ("数据中心", "直流供电系统内不同电压等级互联。"),
           ("特种车辆", "车载或特种电源系统需要隔离型双向 DC/DC。")],
}


def scenes_for(lk):
    return SC.get(lk, SC["L1"])


def synth(used):
    out = []
    for s_name, s_spec, s_brief, lk in SUBJECTS:
        for sc_name, sc_txt in scenes_for(lk):
            for a_name, a_topic, a_paras in ANGLES:
                key = f"{s_name}|{sc_name}|{a_name}"
                slug = "auto-" + hashlib.md5(key.encode()).hexdigest()[:10]
                if slug in used:
                    continue
                h = int(hashlib.md5(slug.encode()).hexdigest(), 16) % 900 + 100
                title = f"{s_name}{a_name}：{sc_name}场景下{a_topic}"
                desc = f"结合{sc_name}场景，围绕{s_name}（{s_spec.replace('｜', ' / ')}）说明{a_topic}，给出可执行的配置与选型建议。"
                body = [["场景说明", f"{sc_txt}本文围绕{s_name}在{sc_name}中的应用展开。{s_brief}"]]
                for i, p in enumerate(a_paras):
                    body.append([f"{a_name}要点{i + 1}", p])
                body.append(["配置参考", f"{s_name}常用规格：{s_spec}。具体容量、电压等级与接口要求以技术协议与现场实测为准（配置编号 NH-{h}）。"])
                out.append({"slug": slug, "title": title, "desc": desc, "cat": "技术文章",
                            "img": IMGS[int(hashlib.md5(slug.encode()).hexdigest()[:4], 16) % len(IMGS)],
                            "body": body, "line": lk})
    return out


def load(name, default=None):
    p = os.path.join(TOOLS, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def save(name, obj):
    json.dump(obj, open(os.path.join(TOOLS, name), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def indexnow_push(key, urls):
    if not key:
        return
    try:
        data = json.dumps({"host": HOST, "key": key, "keyLocation": f"{DOMAIN}/{key}.txt", "urlList": urls}).encode()
        req = urllib.request.Request("https://api.indexnow.org/indexnow", data=data,
                                     headers={"Content-Type": "application/json; charset=utf-8"})
        print("indexnow:", urllib.request.urlopen(req, timeout=20).status, flush=True)
    except Exception as e:
        print("indexnow fail:", e, flush=True)


def main():
    args = sys.argv[1:]
    count = 10
    date = datetime.date.today().strftime("%Y-%m-%d")
    dry = "--dry-run" in args
    for i, a in enumerate(args):
        if a == "--count":
            count = int(args[i + 1])
        if a == "--date":
            date = args[i + 1]
    state = load("state.json", {"published": [], "dates": []})
    used = set(state.get("published", []))
    extra = load("extra_news.json", [])
    used |= {e["slug"] for e in extra}
    queue = load("topics.json", [])
    picked = []
    for q in queue:
        if len(picked) >= count:
            break
        if q["slug"] in used:
            continue
        picked.append(q)
    if len(picked) < count:
        for s in synth(used | {p["slug"] for p in picked}):
            picked.append(s)
            if len(picked) >= count:
                break
    if not picked:
        print("no topics")
        return
    new_items = []
    for i, q in enumerate(picked):
        item = dict(q)
        item.setdefault("date", date)
        item.setdefault("cat", "技术文章")
        item.setdefault("img", IMGS[i % len(IMGS)])
        new_items.append(item)
    if dry:
        for it in new_items:
            print(it["date"], it["slug"], it["title"])
        return
    extra.extend(new_items)
    save("extra_news.json", extra)
    state["published"] = sorted(used | {x["slug"] for x in new_items})
    state["dates"] = (state.get("dates", []) + [{"date": date, "count": len(new_items)}])[-120:]
    save("state.json", state)
    subprocess.check_call([sys.executable, os.path.join(ROOT, "build.py")], cwd=ROOT)
    urls = [f"{DOMAIN}/news/{x['slug']}.html" for x in new_items]
    print("published", len(new_items), "news")
    cfg = load("indexnow.json", {})
    key = os.environ.get("INDEXNOW_KEY") or cfg.get("key", "")
    indexnow_push(key, urls + [DOMAIN + "/news.html", DOMAIN + "/sitemap.xml", DOMAIN + "/sitemap-news.xml"])
    open(os.path.join(TOOLS, "new_urls.txt"), "w").write("\n".join(urls))
    if os.path.isdir(os.path.join(ROOT, ".git")):
        subprocess.call(["git", "add", "-A"], cwd=ROOT)
        subprocess.call(["git", "-c", "user.name=nh-bot", "-c", "user.email=bot@nhpwr.com", "commit", "-m", f"daily news {date} x{len(new_items)}"], cwd=ROOT)
        subprocess.call(["git", "push", "origin", "HEAD:main"], cwd=ROOT)


if __name__ == "__main__":
    main()
