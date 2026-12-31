# -*- coding: utf-8 -*-
"""2 万篇技术文章的程序化生成（确定式：同一 gid 永远生成同一篇文章，便于增量构建）。

发文量：8 条产品线 × 2500 篇 = 20,000 篇。
每篇 = 关键词（前缀×核心词，120 个/线）× 角度（14 类）× 场景（10 个/线）的组合，
映射为混合进制一一对应，保证 (关键词, 角度, 场景) 三元组不重复、标题唯一。
"""
import sys, os, datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import content as C  # noqa: E402
import daily_publish as DP  # noqa: E402

PER_LINE = 2500
TOTAL = PER_LINE * 8
ANGLES = DP.ANGLES
NA = len(ANGLES)

KWCFG = {
    "L1": (["10kV", "380V", "750V", "1MW", "500kW", "100kW", "双向", "并网型", "离网型", "模块化",
            "户外型", "机架式", "柜式", "台区型", "园区型", "光储充型", "构网型", "工业级", "储能型", "直流"],
           ["多端口能量路由器", "能量路由器", "多端口能量路由装置", "电能路由器", "多端口电能路由器", "交直流能量路由器"]),
    "L2": (["10kV", "380V", "低压台区", "台区", "配网", "双向", "合环型", "SNOP", "模块化", "户外型",
            "柜式", "柱上型", "兆瓦级", "500kW", "200kW", "光伏消纳型", "老旧小区", "村镇", "城市配网", "工业园区"],
           ["柔性互联装置", "台区柔性互联装置", "柔性多状态开关", "柔性互联设备", "配网柔性互联装置", "低压柔性互联装置"]),
    "L3": (["750V", "375V", "48V", "园区", "建筑", "零碳园区", "办公楼宇", "商业综合体", "数据中心", "工厂",
            "学校", "医院", "并离网", "并网型", "离网型", "储能型", "模块化", "500kW", "1MW", "200kW"],
           ["光储直柔微电网系统", "光储直柔系统", "直流微电网系统", "光储直柔", "直流微电网", "光储直柔配电系统"]),
    "L4": (["12V", "24V", "48V", "96V", "220V", "380V", "750V", "1kW", "5kW", "10kW",
            "30kW", "100kW", "200kW", "多路", "高压", "大功率", "户外型", "工控型", "离网型", "光储型"],
           ["光伏MPPT控制器", "MPPT控制器", "大功率MPPT控制器", "光伏MPPT充电控制器", "多路MPPT控制器", "高压MPPT控制器"]),
    "L5": (["30kW", "50kW", "100kW", "250kW", "500kW", "1MW", "并网型", "离网型", "并离网", "构网型",
            "跟网型", "三相", "工业级", "户外型", "机架式", "柜式", "模块化", "高压", "储能型", "光储充"],
           ["PCS双向逆变器", "储能PCS", "储能变流器", "双向储能变流器", "PCS储能变流器", "柔性双向变换器"]),
    "L6": (["10kW", "30kW", "50kW", "100kW", "200kW", "500kW", "1MW", "三相", "单相", "工频",
            "高频", "纯正弦波", "防潮型", "海岛型", "矿区型", "畜牧型", "基站型", "应急型", "宽温型", "隔离型"],
           ["大功率离网逆变电源", "离网逆变电源", "大功率离网逆变器", "三相离网逆变电源", "工频离网逆变器", "离网逆变器"]),
    "L7": (["10kW", "30kW", "100kW", "250kW", "500kW", "1MW", "风力", "水力", "小水电", "柴油发电机",
            "沼气发电", "余热发电", "低压", "380V", "690V", "10kV", "三相", "宽频", "并网型", "微电网"],
           ["并网逆变电源", "风力发电并网逆变电源", "水力发电并网逆变电源", "发电机并网逆变电源", "风电并网逆变器", "小水电并网逆变器"]),
    "L8": (["5kW", "10kW", "30kW", "50kW", "100kW", "200kW", "500kW", "48V", "96V", "375V",
            "750V", "1500V", "隔离型", "非隔离型", "升降压", "DAB", "移相", "储能型", "光储型", "充电站"],
           ["双向DC/DC变换器", "储能双向DC/DC变换器", "双向DC-DC变换器", "隔离型双向DC/DC", "大功率双向DC/DC", "高压双向DC/DC变换器"]),
}

# 每条产品线在 DP.SC 的 6 个场景基础上再补 4 个，共 10 个
EXTRA_SC = {
    "L1": [("高速公路服务区", "服务区光伏车棚、储能与充电桩并存，需要能量路由器统一调度。"),
           ("港口岸电", "港口岸电与光伏储能互联，能量路由器负责功率分配与谐波治理。"),
           ("军营营区", "营区离网/并网双模式供电，要求快速切换与静音运行。"),
           ("偏远矿区", "矿区负荷波动大，能量路由器协调光伏、储能与柴油发电机。")],
    "L2": [("农业排灌台区", "排灌季负荷集中，柔性互联装置在相邻台区之间临时互济容量。"),
           ("数据中心园区配网", "园区多路电源互为备用，柔性互联装置实现合环与潮流调节。"),
           ("新能源大棚", "棚顶光伏反送严重，柔性互联装置将富余电力转供相邻台区。"),
           ("老旧工业园区", "变压器容量不足且增容困难，柔性互联装置实现容量共享。")],
    "L3": [("零碳示范社区", "社区光伏、储能、直流充电与柔性负荷组成直流微电网。"),
           ("铁路站房", "站房光伏与储能接入直流母线，为照明、空调与充电设施供电。"),
           ("5G基站集群", "多个基站光伏储能经直流母线互联，提升供电可靠性。"),
           ("智慧路灯", "路灯光伏与储能直流供电，光储直柔系统实现削峰与远程调度。")],
    "L4": [("渔光互补", "水上光伏组件遮挡不均，多路 MPPT 分别追踪减少失配损失。"),
           ("光伏车棚", "车棚不同朝向与坡度，MPPT 控制器需宽输入电压范围。"),
           ("别墅户用光伏", "户用屋顶光伏配储能，MPPT 控制器与储能变换器协同。"),
           ("光伏提水灌溉", "偏远地区光伏水泵系统，MPPT 控制器驱动变频水泵。")],
    "L5": [("光储充一体化电站", "光伏、储能与充电桩共用母线，PCS 承担双向变换与功率调节。"),
           ("园区需量管理", "PCS 按需量控制策略放电，降低基本电费。"),
           ("台区储能", "台区侧储能通过 PCS 削峰填谷、治理电压越限。"),
           ("矿山应急电源", "离网矿区 PCS 构网运行，保障提升机与通风负荷。")],
    "L6": [("海岛独立供电", "海岛无市电，离网逆变电源带光伏储能与柴油机供电。"),
           ("牧区定居点", "牧区居民分散，离网逆变电源带照明、加工与取暖负荷。"),
           ("林区防火监控", "林区监控与通信设备由离网逆变电源持续供电。"),
           ("海外无电地区", "一带一路无电村庄，离网逆变电源配光伏储能供电。")],
    "L7": [("风电场并网", "风电机组经并网逆变电源接入集电线路，满足并网电能质量要求。"),
           ("小水电站改造", "退役小水电站加装并网逆变电源，实现自动同期并网。"),
           ("养殖场沼气发电", "沼气发电机经并网逆变电源接入低压配网，余电上网。"),
           ("钢铁厂余热发电", "余热发电机组经并网逆变电源稳定并入厂区电网。")],
    "L8": [("储能簇级管理", "每簇电池经双向 DC/DC 接入直流母线，实现簇级独立管理。"),
           ("直流充电堆", "充电堆功率模块与直流母线经双向 DC/DC 互联，实现功率共享。"),
           ("轨道交通辅助供电", "车载与地面直流母线互联，双向 DC/DC 实现能量回馈。"),
           ("船舶岸电直流系统", "船舶直流配电与岸电直流母线经双向 DC/DC 互联。")],
}

LINES = C.LINES
LINE_BY_KEY = {l["key"]: l for l in LINES}
ORDER = [l["key"] for l in LINES]
NK = {}
SCENES = {}
for _k in ORDER:
    NK[_k] = len(KWCFG[_k][0]) * len(KWCFG[_k][1])
    SCENES[_k] = DP.SC[_k] + EXTRA_SC[_k]

IMG_BY_TAG = {
    "L1": "p17.png", "L2": "p2.png", "L3": "p4.png", "L4": "p22.png",
    "L5": "p21.png", "L6": "p10.png", "L7": "p14.png", "L8": "p23.png",
}

TITLE_TPLS = [
    "{kw}{ang}：{scene}场景下{topic}",
    "{scene}用{kw}：{topic}",
    "{kw}在{scene}中的应用与{ang}",
    "{kw}{ang}指南：{scene}项目的{topic}",
    "如何为{scene}选择{kw}？{topic}",
    "{scene}{kw}{ang}：{topic}",
    "{kw}针对{scene}的{ang}要点",
    "{kw}：{scene}场景{topic}全解析",
    "{kw}如何服务{scene}？{ang}与{topic}",
    "{scene}项目{kw}{ang}：{topic}",
]

DESC_TPLS = [
    "{kw}在{scene}中怎么用？本文围绕{ang}，讲解{scene}场景下{topic}，并给出参数配置与选型参考。",
    "{scene}项目选用{kw}的{ang}要点：{topic}，附典型配置、常见问题与选型建议。",
    "围绕{kw}的{ang}展开：结合{scene}场景说明{topic}，列出关键参数与配置思路，供方案设计参考。",
    "本文介绍{kw}在{scene}中的{ang}方法，涵盖{topic}、设备配置与常见问题，供选型与报价核对。",
]

WRAP = ["", "从工程实践看，", "需要说明的是，", "结合现场条件，", "在方案设计阶段，",
        "根据项目经验，", "在设备选型时，", "在施工与调试中，", "按行业通行做法，", "就运行维护而言，"]

FACTS_CONN = ["具体来说，", "进一步看，", "与此同时，", "在此基础上，", "值得注意的是，", "例如，"]

SUBS = {
    0: ["需求与背景", "配置思路", "实施要点"],
    1: ["需求分析", "选型与配置", "落地建议"],
    2: ["场景适配", "关键参数", "注意事项"],
}


def _line_index(gid):
    """gid 从 1 开始 → (line_key, 线内序号, 线序号)"""
    li = (gid - 1) // PER_LINE
    idx = (gid - 1) % PER_LINE
    return ORDER[li], idx, li


def record(gid):
    lk, idx, li = _line_index(gid)
    L = LINE_BY_KEY[lk]
    pre, cores = KWCFG[lk]
    nk = NK[lk]
    kw_i = idx % nk
    ang_i = (idx // nk) % NA
    sc_i = (idx // (nk * NA)) % len(SCENES[lk])
    pre_i, core_i = kw_i % len(pre), kw_i // len(pre)
    kw = f"{pre[pre_i]}{cores[core_i]}"
    ang_name, ang_topic, ang_paras = ANGLES[ang_i]
    scene, scene_txt = SCENES[lk][sc_i]
    tpl = TITLE_TPLS[(gid * 3 + ang_i) % len(TITLE_TPLS)]
    title = tpl.format(kw=kw, ang=ang_name, scene=scene, topic=ang_topic).replace("指南指南", "指南").replace("方案指南", "方案")
    dtpl = DESC_TPLS[(gid + sc_i) % len(DESC_TPLS)]
    desc = dtpl.format(kw=kw, ang=ang_name, scene=scene, topic=ang_topic)
    if len(desc) < 70:
        desc = desc + "附参数配置、设备选型与常见问题参考。"
    if len(desc) > 150:
        desc = desc[:148] + "。"
    base = datetime.date(2026, 1, 1)
    date = (base + datetime.timedelta(days=(gid * 7) % 365)).isoformat()
    img = IMG_BY_TAG[lk] if gid % 3 else (L["img2"] if L.get("img2") else IMG_BY_TAG[lk])
    return {"gid": gid, "line": lk, "idx": idx, "li": li, "kw": kw, "kw_i": kw_i, "kw_n": kw_i + 1,
            "scene": scene, "scene_txt": scene_txt, "ang": ang_name, "ang_topic": ang_topic,
            "ang_paras": ang_paras, "title": title, "desc": desc, "date": date, "img": img,
            "slug": f"{L['slug']}-{gid:05d}",
            "path": f"/tech/{L['slug']}-{gid:05d}.html",
            "hub": f"/tech/kw-{L['slug']}-{kw_i + 1}.html",
            "line_hub": f"/tech/hub-{L['slug']}.html"}


def iter_records():
    for gid in range(1, TOTAL + 1):
        yield record(gid)


def base_gid(lk):
    return ORDER.index(lk) * PER_LINE + 1


def cluster_gids(rec, n=6):
    """同一关键词下按角度轮转取相关文章（O(1)，不遍历全表）"""
    lk, kw_i = rec["line"], rec["kw_i"]
    nk = NK[lk]
    b = base_gid(lk)
    out = []
    for step in range(1, NA * 2 + 1):
        cand = (rec["idx"] // (nk * NA) if False else 0)
        ang_i = (rec["idx"] // nk + step) % NA
        s_i = rec["idx"] // (nk * NA)
        cidx = s_i * nk * NA + ang_i * nk + kw_i
        if cidx >= PER_LINE:
            cidx = ang_i * nk + kw_i
        g = b + cidx
        if g != rec["gid"] and g not in out:
            out.append(g)
        if len(out) >= n:
            break
    return out


def kw_hub_gids(lk, kw_i, limit=64):
    nk = NK[lk]
    b = base_gid(lk)
    out = []
    for s_i in range(0, 4):
        for ang_i in range(NA):
            cidx = s_i * nk * NA + ang_i * nk + kw_i
            if cidx < PER_LINE:
                out.append(b + cidx)
            if len(out) >= limit:
                return out
    return out


def kw_list(lk):
    pre, cores = KWCFG[lk]
    out = []
    for i in range(NK[lk]):
        out.append({"i": i + 1, "kw": f"{pre[i % len(pre)]}{cores[i // len(pre)]}"})
    return out


def count_for_line(lk):
    return PER_LINE
