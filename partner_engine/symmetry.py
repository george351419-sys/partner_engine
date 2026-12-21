# -*- coding: utf-8 -*-
"""7.11 / 12.7 对称性：每维双视角 {a_perspective, b_perspective}、六类双栏与不对称度。

规格要点：
- 每维同时保存 a_perspective / b_perspective 两字段，禁止只存共用值；
- 不对称度 = |C_a - C_b|；> 25 时结论卡强制提示“本报告对双方不对称，请双方分别确认”；
- 第 3—7 章尾部固定输出“对 A 的意义 / 对 B 的意义”两栏。

口径说明（规格未给 C_a/C_b 公式，本实现记为假设）：
- C_a 为从 A 视角计算的 C 六维加权分：方向性维度用“对方对己”的贡献（D3 用 c(B→A)，D5 用 s_BA），
  非方向维度沿用双方共用分；C_b 对称地使用 c(A→B) 与 s_AB。
"""
from __future__ import annotations

from . import constants as K
from .ten_gods import dm_relation


def _clamp(x: float) -> float:
    return max(0.0, min(100.0, x))


def _strong_weak(share: float) -> str:
    if share >= K.SHARE_STRONG:
        return "强"
    if share < K.SHARE_WEAK:
        return "弱"
    return "中"


def build_symmetry(a, b, c_scores: dict, r_scores: dict, kcap: dict, values: dict, weights: dict) -> dict:
    d1, d2, d3, d4, d5, d9 = (c_scores[k] for k in ("D1", "D2", "D3", "D4", "D5", "D9a"))
    d6, d7, d8 = (r_scores[k] for k in ("D6", "D7", "D8"))
    sda = d9["A"]["levels"]
    sdb = d9["B"]["levels"]

    # ---- 每维双视角 ----
    rel = dm_relation(a.day_gan, b.day_gan)
    if rel == "a生b":
        d1_a = f"日主{a.day_gan}生{b.day_gan}：A 输出支持 B，A 处于给予方"
        d1_b = f"日主{b.day_gan}受{a.day_gan}生：B 获得支持，处于受益方"
    elif rel == "b生a":
        d1_a = f"日主{a.day_gan}受{b.day_gan}生：A 获得支持，处于受益方"
        d1_b = f"日主{b.day_gan}生{a.day_gan}：B 输出支持 A，B 处于给予方"
    elif rel == "a克b":
        d1_a = f"日主{a.day_gan}克{b.day_gan}：A 为克方，需注意控制方式"
        d1_b = f"日主{b.day_gan}被{a.day_gan}克：B 为被克方，关注自主空间"
    elif rel == "b克a":
        d1_a = f"日主{a.day_gan}被{b.day_gan}克：A 为被克方，关注自主空间"
        d1_b = f"日主{b.day_gan}克{a.day_gan}：B 为克方，需注意控制方式"
    else:
        d1_a = f"日主同气（{d1['subtype']}）：A 与 B 五行相同，竞争/协作并存"
        d1_b = f"日主同气（{d1['subtype']}）：B 与 A 五行相同，竞争/协作并存"

    d2_a = f"权力结构「{d2['subtype']}」；A 官杀占比 {a.shares['官杀']:.2f}，财占比 {a.shares['财']:.2f}"
    d2_b = f"权力结构「{d2['subtype']}」；B 官杀占比 {b.shares['官杀']:.2f}，财占比 {b.shares['财']:.2f}"

    cba, cab = d3["c_BA"], d3["c_AB"]
    d3_a = f"B→A 净贡献 {cba:+.3f}（{'得 B 五行补益' if cba > 0.03 else ('受 B 五行耗泄' if cba < -0.03 else '影响中性')}）；A→B 净贡献 {cab:+.3f}"
    d3_b = f"A→B 净贡献 {cab:+.3f}（{'得 A 五行补益' if cab > 0.03 else ('受 A 五行耗泄' if cab < -0.03 else '影响中性')}）；B→A 净贡献 {cba:+.3f}"

    d4_a = f"刑冲合害综合 {d4['score']}（{d4['subtype']}）：{d4['detail']}"
    d4_b = f"刑冲合害综合 {d4['score']}（{d4['subtype']}）：{d4['detail']}（互动关系对双方同权，注意各自体感差异）"

    sab, sba = d5["s_AB"], d5["s_BA"]
    d5_a = f"B 日支藏干对 A 日主净利 {sba:+.2f}（{'受益' if sba > 0.05 else ('受损' if sba < -0.05 else '中性')}）；A 日支对 B 净利 {sab:+.2f}"
    d5_b = f"A 日支藏干对 B 日主净利 {sab:+.2f}（{'受益' if sab > 0.05 else ('受损' if sab < -0.05 else '中性')}）；B 日支对 A 净利 {sba:+.2f}"

    comp = d9.get("complement", [])
    gap = d9.get("gap", [])
    overlap = d9.get("overlap", [])
    a_gets, b_gets = [], []
    for d in K.D9A_REQ:
        la, lb = sda.get(d), sdb.get(d)
        if la == "弱" and lb == "强":
            a_gets.append(d)
        elif lb == "弱" and la == "强":
            b_gets.append(d)
    d9_a = (f"B 补 A：{('、'.join(a_gets) or '无')}；A 补 B：{('、'.join(b_gets) or '无')}；"
            f"共同缺口：{('、'.join(gap) or '无')}；重叠：{('、'.join(overlap) or '无')}")
    d9_b = d9_a

    la6, lb6 = _strong_weak(a.shares["财"]), _strong_weak(b.shares["财"])
    d6_a = f"A 财星{la6}（{d6['typeA']}）；B 财星{lb6}（{d6['typeB']}）；「{d6['subtype']}」{d6['score']} 分"
    d6_b = f"B 财星{lb6}（{d6['typeB']}）；A 财星{la6}（{d6['typeA']}）；「{d6['subtype']}」{d6['score']} 分"

    la7, lb7 = _strong_weak(a.shares["官杀"]), _strong_weak(b.shares["官杀"])
    d7_a = f"A 官杀{la7}，B 官杀{lb7}；结构「{d7['subtype']}」{d7['score']} 分"
    d7_b = f"B 官杀{lb7}，A 官杀{la7}；结构「{d7['subtype']}」{d7['score']} 分"

    ba8, bb8 = _strong_weak(a.shares["比劫"]), _strong_weak(b.shares["比劫"])
    d8_a = f"A 比劫{ba8}（占比 {a.shares['比劫']:.2f}）；B 比劫{bb8}（占比 {b.shares['比劫']:.2f}）；「{d8['subtype']}」{d8['score']} 分"
    d8_b = f"B 比劫{bb8}（占比 {b.shares['比劫']:.2f}）；A 比劫{ba8}（占比 {a.shares['比劫']:.2f}）；「{d8['subtype']}」{d8['score']} 分"

    dims = {
        "D1": {"a_perspective": d1_a, "b_perspective": d1_b},
        "D2": {"a_perspective": d2_a, "b_perspective": d2_b},
        "D3": {"a_perspective": d3_a, "b_perspective": d3_b},
        "D4": {"a_perspective": d4_a, "b_perspective": d4_b},
        "D5": {"a_perspective": d5_a, "b_perspective": d5_b},
        "D9a": {"a_perspective": d9_a, "b_perspective": d9_b},
        "D6": {"a_perspective": d6_a, "b_perspective": d6_b},
        "D7": {"a_perspective": d7_a, "b_perspective": d7_b},
        "D8": {"a_perspective": d8_a, "b_perspective": d8_b},
    }

    # ---- 七类不对称度 C_a / C_b ----
    d3a = _clamp(50.0 + 50.0 * cba)
    d3b = _clamp(50.0 + 50.0 * cab)
    d5a = _clamp(50.0 + 50.0 * sba)
    d5b = _clamp(50.0 + 50.0 * sab)
    wc = weights["C"]
    ca_vals = {"D1": d1["score"], "D2": d2["score"], "D3": d3a, "D4": d4["score"],
               "D5": d5a, "D9a": d9["score"]}
    cb_vals = {"D1": d1["score"], "D2": d2["score"], "D3": d3b, "D4": d4["score"],
               "D5": d5b, "D9a": d9["score"]}
    c_a = sum(wc[k] * ca_vals[k] for k in wc) / K.C_WEIGHT_TOTAL
    c_b = sum(wc[k] * cb_vals[k] for k in wc) / K.C_WEIGHT_TOTAL
    asym = abs(c_a - c_b)
    asymmetric = asym > 25.0

    # ---- 规格 7.11 六类双栏（获得的支持 / 承受的消耗 / 角色适配 / 决策关系 / 利益关系 / 长期影响）----
    def consume_text(dst, src_c, src_gets):
        if src_c < -0.03:
            return f"对方五行多落己方忌神，净耗 {abs(src_c):.3f}；需限制对方对核心资源的直接支配"
        if src_c > 0.03:
            return f"对方五行总体补益己方，消耗有限（净贡献 {src_c:+.3f}）；注意资源投入节奏"
        return "双方五行净影响中性，消耗主要取决于实际投入与现金安排"
    k_items = kcap.get("items", [])
    a_supplies = [i["item"] for i in k_items if i["counted"] and i["class"] == "互补" and (i["A"] or 0) > (i["B"] or 0)]
    b_supplies = [i["item"] for i in k_items if i["counted"] and i["class"] == "互补" and (i["B"] or 0) > (i["A"] or 0)]
    cap_gap = [i["item"] for i in k_items if i["counted"] and i["class"] == "缺口"]
    cap_invalid = [i["item"] for i in k_items if not i["counted"]]
    six_rows = [
        {"name": "获得的支持",
         "a": f"B→A 净贡献 {cba:+.3f}；B 日支对 A 净利 {sba:+.2f}；B 补 A 的方向：{('、'.join(a_gets) or '无')}",
         "b": f"A→B 净贡献 {cab:+.3f}；A 日支对 B 净利 {sab:+.2f}；A 补 B 的方向：{('、'.join(b_gets) or '无')}"},
        {"name": "承受的消耗",
         "a": consume_text(a, cba, b_gets),
         "b": consume_text(b, cab, a_gets)},
        {"name": "角色适配",
         "a": f"互补 {len(comp)} 项 / 共同缺口 {len(gap)} 项 / 重叠 {len(overlap)} 项；B 可补 A：{('、'.join(a_gets) or '无')}",
         "b": f"互补 {len(comp)} 项 / 共同缺口 {len(gap)} 项 / 重叠 {len(overlap)} 项；A 可补 B：{('、'.join(b_gets) or '无')}"},
        {"name": "决策关系",
         "a": f"D2「{d2['subtype']}」；A 官杀{la7}；结构决策权「{values.get('decision') or '待补充'}」",
         "b": f"D2「{d2['subtype']}」；B 官杀{lb7}；结构决策权「{values.get('decision') or '待补充'}」"},
        {"name": "利益关系",
         "a": f"D6「{d6['subtype']}」{d6['score']} 分；A 财星{la6}；D8「{d8['subtype']}」{d8['score']} 分",
         "b": f"D6「{d6['subtype']}」{d6['score']} 分；B 财星{lb6}；D8「{d8['subtype']}」{d8['score']} 分"},
        {"name": "长期影响",
         "a": ("A 身弱，长期需控制输出与现金承诺" if a.is_weak else "A 非身弱，长期承压主要看官杀与分配规则")
              + f"；K 覆盖 {kcap.get('level')}（{kcap.get('reason', '')}）",
         "b": ("B 身弱，长期需控制输出与现金承诺" if b.is_weak else "B 非身弱，长期承压主要看官杀与分配规则")
              + f"；K 覆盖 {kcap.get('level')}（{kcap.get('reason', '')}）"},
    ]

    # ---- 报告第 3—7 章尾部的五类双栏 ----
    perspectives = {
        "core_interest": {
            "title": "核心利益（D1 日主关系 + D4 刑冲合害）",
            "a": d1_a + "；" + d4_a,
            "b": d1_b + "；" + d4_b,
        },
        "power": {
            "title": "权责（D2 十神权力 + D7 官杀权力）",
            "a": d2_a + "；" + d7_a,
            "b": d2_b + "；" + d7_b,
        },
        "benefit": {
            "title": "利益（D6 财星协同 + D8 比劫分配）",
            "a": d6_a + "；" + d8_a,
            "b": d6_b + "；" + d8_b,
        },
        "complement": {
            "title": "互补（D3 五行供需 + D5 日支十神 + D9a 六向互补）",
            "a": d3_a + "；" + d5_a + "；" + d9_a,
            "b": d3_b + "；" + d5_b + "；" + d9_b,
        },
        "capability": {
            "title": "现实能力（K 能力覆盖）",
            "a": f"K={kcap.get('level')}（封顶 {kcap.get('cap') or '无'}）；A 可补 B：{('、'.join(a_supplies) or '无')}；B 可补 A：{('、'.join(b_supplies) or '无')}；共同缺口：{('、'.join(cap_gap) or '无')}；未计入：{('、'.join(cap_invalid) or '无')}",
            "b": f"K={kcap.get('level')}（封顶 {kcap.get('cap') or '无'}）；B 可补 A：{('、'.join(b_supplies) or '无')}；A 可补 B：{('、'.join(a_supplies) or '无')}；共同缺口：{('、'.join(cap_gap) or '无')}；未计入：{('、'.join(cap_invalid) or '无')}",
        },
    }

    return {
        "dimensions": dims,
        "six_rows": six_rows,
        "perspectives": perspectives,
        "C_a": round(c_a, 1),
        "C_b": round(c_b, 1),
        "asymmetry": round(asym, 1),
        "is_asymmetric": asymmetric,
        "alert": ("本报告对双方不对称（|C_a − C_b| = %.1f > 25），请双方分别确认。" % asym) if asymmetric else "",
        "note": "C_a/C_b 口径为本实现假设：方向性维度分别用对方对己的贡献，非方向维度共用；不对称度 > 25 时结论卡强制提示。",
    }
