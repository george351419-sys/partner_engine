# -*- coding: utf-8 -*-
"""13 / 12.6 第 11 章证据账本：每条结论携带 rule_id、规则版本、输入快照、四类证据分列。

四类证据：
  ① 盘面事实：来自 bazixiyong 排盘 / 喜用 / 旺衰与双方柱位关系；
  ② 规则事实：来自规格 v1.7 的规则 ID、阈值、命中项；
  ③ 解释结论：规则计算结果如何组合成结论；
  ④ 治理建议：标注为建议，必须结合实际业务、财务与法律意见判断。
"""
from __future__ import annotations

from . import constants as K


def _snap(result: dict) -> dict:
    st = result.get("structure") or {}
    return {
        "as_of_year": (result.get("meta") or {}).get("as_of_year"),
        "project_type": st.get("project_type"),
        "template": (st.get("template") or {}).get("template"),
        "structure_effective": st.get("effective_values"),
        "cl": result.get("cl"),
        "input_digest": (result.get("meta") or {}).get("input_digest_sha256"),
    }



def _k_advice(kc: dict, k_items: list[dict]) -> str:
    level = kc.get("level")
    uncounted = [i["item"] for i in k_items if not i.get("counted")]
    unc_txt = f"未计入项（{'、'.join(uncounted)}）暂不参与覆盖率与缺口度计算，如需纳入请补齐评分与举证；" if uncounted else ""
    if level == "K1":
        return "建议：当前 K1 能力覆盖达标，无需因能力项触发外部补位；" + unc_txt + "双方同强项标注重叠，仅在职责/授权重叠时提示角色争夺。"
    if level == "K2":
        return "建议：针对缺口/弱项安排外部补位（招聘/外聘/顾问）或调整分工与业务权重；" + unc_txt + "双方同强项仅作重叠标注，关注职责/授权重叠。"
    if level == "K3":
        return "建议：高缺口项需外部补位（招聘/外聘/顾问）或降低该环节业务权重后重评；" + unc_txt + "双方同强项仅作重叠标注。"
    return "建议：先补齐能力评分、举证与关键项信息，再判定 K 等级；" + unc_txt + "不把未核验项直接当作缺口或优势。"


def build_evidence_ledger(result: dict) -> list[dict]:
    rows: list[dict] = []
    pa = (result.get("persons") or {}).get("A") or {}
    pb = (result.get("persons") or {}).get("B") or {}
    st = result.get("structure") or {}
    vals = st.get("effective_values") or {}
    snap = _snap(result)

    def add(eid, rule_id, claim, panmian, rule_fact, interp, advice):
        rows.append({
            "id": eid,
            "claim_id": eid,
            "claim_text": claim,
            "rule_id": rule_id,
            "rule_version": K.RULE_VERSION,
            "claim": claim,
            "input_snapshot": snap,
            "four": {
                "panmian": panmian,
                "rule": rule_fact,
                "interpretation": interp,
                "advice": advice,
            },
        })

    p_name = f"A={pa.get('name', 'A')} 四柱 {' '.join(pa.get('pillars') or [])}，喜用 {'/'.join(pa.get('yongshen') or [])}，忌神 {'/'.join(pa.get('jishen') or [])}；" \
             f"B={pb.get('name', 'B')} 四柱 {' '.join(pb.get('pillars') or [])}，喜用 {'/'.join(pb.get('yongshen') or [])}，忌神 {'/'.join(pb.get('jishen') or [])}"

    c_dims = result.get("c_dimensions") or {}
    c_rule = {
        "D1": ("L2-D1", "日主关系：同气/相生/相克 + 喜忌修正", "日主关系无绝对吉凶，重点看治理边界与角色分工。"),
        "D2": ("L2-D2", "十神权力矩阵：共生/金字塔/依附/散沙/双头（五型分值为实现自定）", "按权力类型配套决策机制与授权边界，避免职责重叠。"),
        "D3": ("L2-D3", "五行供需：喜用/忌神取 final_xiyong，五行能量取 climate_energy_raw，按 20% 中性基准算 c(B→A)、c(A→B)，D3=50+50×均值", "D3<50 时以缩短现金承诺、明确资源投入边界、设置阶段复盘替代命理判断。"),
        "D4": ("L2-D4", "刑冲合害：六合/三合/半合/六冲/三刑/自刑/六害/相破 + 喜忌修正", "负关系集中时把沟通、争议解决与退出条款前置。"),
        "D5": ("L2-D5", "日支十神：50+25×(s_AB+s_BA)（实现自定公式）", "日支关系用于观察日常协作体感，不替代现实履约记录。"),
        "D9a": ("L2-D9a", "六向互补：65%×互补度 + 35%×(100−缺口度)", "互补项写入分工，共同缺口用外部招聘/顾问补位或降低业务权重。"),
    }
    for k in ("D1", "D2", "D3", "D4", "D5", "D9a"):
        d = c_dims.get(k) or {}
        rid, rtext, adv = c_rule[k]
        add(f"E-C-{k}", rid, f"{d.get('name', k)}：{d.get('label', '')}（{d.get('score', '—')} 分）",
            p_name, rtext, d.get("detail", ""), "建议：" + adv)

    r_dims = result.get("r_dimensions") or {}
    r_rule = {
        "D6": ("L2-D6", "财星协同：正财×正财35 / 偏财×偏财65 / 正财×偏财20 / 双弱80 / 一强一弱55 + 修正组取大、跨组累加封顶+30", "明确资金审批权、收益分配与分红上限，避免财星为忌旺者单方掌钱。"),
        "D7": ("L2-D7", "官杀权力：双旺80 / 双弱66 / 一旺一弱28 / 承压型62 + 修正组取大、跨组累加封顶+30", "把最终决策人、否决范围、单方授权边界与重大事项清单写进协议。"),
        "D8": ("L2-D8", "比劫分配：共享型20 / 单损型50 / 争利型80 / 劫夺型85 + 修正封顶+30", "约定 vesting、分红上限与退出估值方法，减少争夺与搭便车。"),
    }
    for k in ("D6", "D7", "D8"):
        d = r_dims.get(k) or {}
        rid, rtext, adv = r_rule[k]
        add(f"E-R-{k}", rid, f"{d.get('name', k)}：{d.get('subtype', '')}（{d.get('score', '—')} 分）",
            p_name, rtext, d.get("detail", ""), "建议：" + adv)

    # K
    kc = result.get("k_capability") or {}
    k_items = kc.get("items") or []
    k_pan = "；".join(f"{i['item']}：A={i['A'] if i['A'] is not None else '未填'}/B={i['B'] if i['B'] is not None else '未填'}（{i['status']}·{i['class']}）" for i in k_items)
    k_pending = kc.get("level") == "待核验"
    k_interp = ("覆盖率、缺口度、互补度待核验：当前未形成能力结论；补齐双方评分与行为举证后再纳入判定。"
                if k_pending else
                f"覆盖率 cov={kc.get('cov', 0):.1%}，缺口度 q={kc.get('q', 0):.1%}，"
                f"互补度 comp={kc.get('comp', 0):.1%}，K_Cap={kc.get('cap') or '无'}")
    add("E-K", "L2-K", f"能力覆盖：{kc.get('level')}（{kc.get('reason', '')}）",
        k_pan or "能力项未填写", "7.7.3：有效项（≥4需举证，≤2为弱，3为中间不可计）；cov / q 阈值判定 K1/K2/K3/待核验",
        k_interp, _k_advice(kc, k_items))

    # V
    vres = result.get("v_constraints") or {}
    for vid in ("V1", "V2", "V3", "V4", "V5", "V6"):
        it = (vres.get("items") or {}).get(vid)
        if vid == "V3":
            it = vres.get("V3_timing")
        if not it or not it.get("triggered"):
            continue
        add(f"E-{vid}", f"L1-{vid}", f"{it.get('name', vid)} 触发" if vid != "V3" else "V3 启动时点风险提示",
            p_name, f"L1-{vid}：" + str(it.get("detail", "")),
            str(it.get("effect") or it.get("detail", "")),
            "建议：按 V 约束与条款清单整改；V2/V5/V6 的缓解声明需有可举证措施，V4 已核验需提供条款摘要/文件。")

    # G
    for g in result.get("g_flags") or []:
        add(f"E-{g['id']}", f"L3-{g['id']}", f"{g['id']}：{g['trigger']}（{g['status']}）",
            p_name, f"L3-7.13 {g['id']}（{g['group']}，影响维度 {'/'.join(g.get('dims') or [])}）",
            g.get("detail", ""), "建议：在协议中补齐该项治理约定；当前修正值待定未计分，仅记账并在条款清单中列为必写项。")

    # P_adj
    padj = result.get("p_adj") or {}
    if padj.get("matched"):
        add("E-PADJ", "L2-P_adj", f"商业情境修正 P_adj：{padj.get('delta', 0):+.1f}",
            f"项目类型 {st.get('project_name')}（{st.get('project_type')}）",
            "8.2 情境规则（候选规则表，上限 ±8）",
            "；".join(f"{m['id']} {m['delta']:+.1f}（{m['why']}）" for m in padj["matched"]),
            "建议：P_adj 规则表为 v0.1 候选，需结合真实项目阶段复核，不作为单独决策依据。")

    # 时间轴
    tl = result.get("timeline") or {}
    if tl.get("years"):
        yrs = tl["years"]
        red = [str(y["year"]) for y in yrs if y.get("risk_level") == "红"]
        yellow = [str(y["year"]) for y in yrs if y.get("risk_level") == "黄"]
        ft_txt = "、".join(str(y) for y in (tl.get("future_three") or [])) or "—"
        add("E-TL", "L3-9", f"合作压力日历：未来三年 {ft_txt}；红年 {len(red)} 个 / 黄年 {len(yellow)} 个",
            f"A 大运 {'/'.join(str(x.get('ganzhi')) for x in (pa.get('da_yun') or [])[:4])}；B 大运 {'/'.join(str(x.get('ganzhi')) for x in (pb.get('da_yun') or [])[:4])}",
            "9.1—9.7：四态 + S1—S7 信号加权（S1/S7 同组取大），红>4、黄≥2；10 年窗口 + 最长回溯 3 年",
            tl.get("formula_note", "仅观察流年状态与互动关系，历史回溯仅作校验，不作预测"),
            "建议：红年避免不可逆重投入与长期绑定，把复盘节点排在黄年之前；V3 时间提示不改变档位。")

    # 13.1 结构化证据模型（保留上述扁平字段以兼容旧调用方）
    weights = result.get("weights") or {}
    for row in rows:
        four = row["four"]
        row["evidence"] = {
            "panmian": {"type": "盘面事实", "content": four["panmian"], "recomputable": True},
            "rule": {"type": "规则事实", "rule_id": row["rule_id"], "rule_version": row["rule_version"],
                     "content": four["rule"], "input_snapshot": row["input_snapshot"]},
            "interpretation": {"type": "解释结论", "content": four["interpretation"], "reviewable": True},
            "advice": {"type": "治理建议", "content": four["advice"], "nature": "管理方案，非必然结果"},
        }
        eid = row["id"]
        impact = {"dimension": "", "delta": None, "weight_effective": None}
        if eid.startswith("E-C-"):
            k = eid.split("-")[-1]
            d = c_dims.get(k) or {}
            w = (weights.get("C") or {}).get(k)
            impact = {"dimension": k, "score": d.get("score"), "weight_effective": w,
                      "contribution": round(float(d.get("score") or 0) * float(w or 0) / 10000.0, 2)}
        elif eid.startswith("E-R-"):
            k = eid.split("-")[-1]
            d = r_dims.get(k) or {}
            w = (weights.get("R") or {}).get(k)
            impact = {"dimension": k, "score": d.get("score"), "weight_effective": w,
                      "contribution": round(float(d.get("score") or 0) * float(w or 0) / 10000.0, 2)}
        elif eid == "E-K":
            impact = {"dimension": "K", "level": kc.get("level"), "cap": kc.get("cap")}
        elif eid.startswith("E-V"):
            impact = {"dimension": eid.split("-", 1)[1], "cap": result.get("v_constraints", {}).get("V_Cap")}
        elif eid.startswith("E-G"):
            impact = {"dimension": "G", "status": "待定未计分", "delta": None}
        elif eid == "E-PADJ":
            impact = {"dimension": "C_adj", "delta": padj.get("delta", 0.0)}
        elif eid == "E-TL":
            impact = {"dimension": "L3 时间轴", "delta": None, "weight_effective": None}
        row["impact"] = impact
        row["calc_version"] = f"{K.ENGINE_VERSION}/{K.RULE_VERSION}"

    return rows
