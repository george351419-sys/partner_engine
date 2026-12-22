# -*- coding: utf-8 -*-
"""引擎编排：analyze_partnership(input_dict) → 完整结果 dict（可 JSON 序列化、确定性）。"""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

from . import __version__, SPEC_VERSION, PRD_VERSION, constants as K
from .bazi_adapter import Chart, RefuseAnalysis, build_chart, CANDIDATE_HOURS
from .six_directions import six_direction_scores, DIRECTIONS
from .dimensions_c import d1_pair, d2_power, d3_supply_demand, d4_relations, d5_day_branch, d9a_complement
from .dimensions_r import d6_wealth, d7_power, d8_peer
from .capability import k_capability
from .structure import (
    parse_structure, check_conflict, effective_structure, equity_relation_established,
    match_template, compute_weights, evaluate_g, evaluate_p_adj,
)
from .timeline import build_timeline
from .constraints import evaluate_v, v3_time_hint
from .scenario import event_overlays, overlay_header
from .grading import finalize
from .l1_gates import l1_labels
from .symmetry import build_symmetry
from .evidence import build_evidence_ledger
from .full_reference import FULL_SCORE_REFERENCE
from .reference import score_position, score_position_range


# ---------------------------------------------------------------------------
# 辅助
# ---------------------------------------------------------------------------
def _r(x: float, nd: int = 1) -> float:
    return round(float(x) + 0.0, nd)


def chart_summary(c: Chart) -> dict:
    return {
        "name": c.name,
        "sex": c.sex or "未填",
        "birth": c.birth,
        "pillars": [p["gan"] + p["zhi"] for p in c.pillars],
        "day_master": c.day_gan,
        "day_element": c.day_element,
        "yongshen": c.yongshen,
        "jishen": c.jishen,
        "primary_wuxings": c.primary_wuxings,
        "primary_gan": c.primary_gan,
        "wangshuai_tag": c.tag,
        "ten_god_shares": {k: round(v, 4) for k, v in c.shares.items()},
        "six_directions": None,  # 由调用方补
        "da_yun": c.da_yun,
        "cl": c.cl,
        "cl_reasons": c.cl_reasons,
        "upstream": c.upstream,
        "warnings": c.warnings,
    }


def _input_digest(raw: dict) -> str:
    payload = json.dumps(raw or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _hour_missing(p: dict | None) -> bool:
    b = (p or {}).get("birth") or {}
    return b.get("h") is None or b.get("h") == ""


def _merge_decision_status(raw: dict) -> dict:
    """把旧式 decision_status / dominant_person 映射进 structure（若 structure 未给）。"""
    raw = copy.deepcopy(raw or {})
    st = raw.get("structure")
    if st is None:
        st = {}
    if not isinstance(st, dict):
        st = {}
    ds = raw.get("decision_status")
    if ds and not st.get("decision"):
        m = {"未约定": None, "一人拍板": "单方主导", "双签": "共同决策", "按事项分": "分域授权"}
        v = m.get(ds)
        if v:
            st["decision"] = v
        u = st.get("uncertainty") or {}
        if not isinstance(u, dict):
            u = {}
        if ds == "未约定":
            st["decision"] = "不确定"
            u["decision"] = "尚未决定"
            st["uncertainty"] = u
    raw["structure"] = st
    return raw


def _base_meta(raw: dict, as_of_year: int) -> dict:
    return {
        "engine_version": __version__, "rule_version": K.RULE_VERSION,
        "spec_version": SPEC_VERSION, "prd_version": PRD_VERSION,
        "as_of_year": as_of_year,
        "input_digest_sha256": _input_digest(raw),
        "input_snapshot": copy.deepcopy(raw),
        "calc_versions": copy.deepcopy(K.CALC_VERSIONS),
    }


def _pending_person_summary(p: dict | None) -> dict:
    """待澄清 + 时辰未知时不排盘，避免用候选时辰伪造四柱。"""
    p = p or {}
    b = copy.deepcopy(p.get("birth") or {})
    return {
        "name": p.get("name") or "未命名",
        "sex": p.get("sex") or "未填",
        "birth": b,
        "pillars": [],
        "day_master": "",
        "yongshen": [],
        "jishen": [],
        "wangshuai_tag": "",
        "cl": "CL3",
        "cl_reasons": ["时辰未知（CL3）；待澄清状态暂不排盘、不出档位"],
        "warnings": [],
    }


def _pending_result(a: Chart | None, b: Chart | None, raw: dict, as_of_year: int,
                    parsed: dict | None = None, conflict: dict | None = None) -> dict:
    parsed = parsed or parse_structure(raw.get("structure"))
    conflict = conflict or check_conflict(parsed)
    project_type = raw.get("project_type") or "P1"
    if project_type not in K.K_PROJECT_TYPES:
        project_type = "P1"
    persons_raw = raw.get("persons") or raw
    pa_raw = persons_raw.get("person_a") or persons_raw.get("A") or raw.get("person_a") or {}
    pb_raw = persons_raw.get("person_b") or persons_raw.get("B") or raw.get("person_b") or {}
    notes = ["待澄清状态：不出档位，不计算 C/R/K/V 与时间轴"]
    if not raw.get("consent"):
        notes.append("未提供生成前告知/授权确认记录（程序化调用；网页版须逐条确认后方可生成）")
    return {
        "ok": True,
        "status": "待澄清",
        "reason": conflict["reason"],
        "conflict": conflict,
        "meta": _base_meta(raw, as_of_year),
        "structure": {
            "input_status": parsed["status"],
            "conflict": conflict,
            "project_type": project_type,
            "project_name": K.K_PROJECT_NAMES.get(project_type, project_type),
        },
        "persons": {
            "A": chart_summary(a) if a is not None else _pending_person_summary(pa_raw),
            "B": chart_summary(b) if b is not None else _pending_person_summary(pb_raw),
        },
        "timeline": None,
        "grading": None,
        "consent": copy.deepcopy(raw.get("consent")) if raw.get("consent") else None,
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# 单次完整评估（时辰已知时）
# ---------------------------------------------------------------------------
def _evaluate_once(a: Chart, b: Chart, raw: dict, as_of_year: int) -> dict:
    parsed = parse_structure(raw.get("structure"))
    conflict = check_conflict(parsed)
    if conflict["pending_clarification"]:
        return _pending_result(a, b, raw, as_of_year, parsed, conflict)

    eff = effective_structure(parsed)
    values = eff["values"]
    project_type = raw.get("project_type") or "P1"
    if project_type not in K.K_PROJECT_TYPES:
        project_type = "P1"
    governance = raw.get("governance") or {}
    mitigations = raw.get("mitigations") or {}
    v4_in = raw.get("v4") or {}
    eq_est = equity_relation_established(values)
    decision_boss = raw.get("decision_boss") or raw.get("dominant_person")
    if decision_boss not in ("A", "B"):
        decision_boss = None

    # ---- 六向 & C 六维 ----
    sda = six_direction_scores(a)
    sdb = six_direction_scores(b)
    c_scores = {
        "D1": d1_pair(a, b),
        "D2": d2_power(a, b),
        "D3": d3_supply_demand(a, b, include_plain=True),
        "D4": d4_relations(a, b),
        "D5": d5_day_branch(a, b),
        "D9a": d9a_complement(a, b, sda, sdb),
    }
    template = match_template(values)
    weights = compute_weights(template)
    c_weighted = sum(weights["C"][d] * c_scores[d]["score"] for d in weights["C"]) / K.C_WEIGHT_TOTAL

    # ---- R 三维 ----
    ctx = {
        "eff_values": values, "governance": governance, "status": parsed["status"],
        "decision_boss": decision_boss, "equity_established": eq_est,
        "income_mode": raw.get("income_mode") or raw.get("income_settlement") or "",
        "investment_mode": raw.get("investment_mode") or "",
        "decision_status": raw.get("decision_status") or "",
    }
    g_flags = evaluate_g(values, governance, parsed)
    r_scores = {
        "D6": d6_wealth(a, b, ctx),
        "D7": d7_power(a, b, ctx),
        "D8": d8_peer(a, b, ctx),
    }
    r_final = sum(weights["R"][d] * r_scores[d]["score"] for d in weights["R"]) / K.C_WEIGHT_TOTAL

    # ---- K ----
    kcap = k_capability(raw.get("capability"), project_type)
    symmetry = build_symmetry(a, b, c_scores, r_scores, kcap, values, weights)

    # ---- V ----
    vctx = {"eff_values": values, "governance": governance, "v4": v4_in,
            "mitigations": mitigations, "equity_established": eq_est}
    vres = evaluate_v(a, b, vctx)

    # ---- P_adj & 档位 ----
    p_adj = evaluate_p_adj(project_type, values)
    grading = finalize(c_weighted, c_scores["D3"]["score"], p_adj["delta"], r_final,
                       kcap["level"], vres["V_Cap"])
    grading["C_position"] = score_position(grading["C_adj"], FULL_SCORE_REFERENCE["C"], higher_is_better=True)
    grading["R_position"] = score_position(grading["R"], FULL_SCORE_REFERENCE["R"], higher_is_better=False)

    # ---- L3 时间线 ----
    timeline = build_timeline(
        a, b,
        planned_start_year=raw.get("planned_start_year"),
        historical_lookback=raw.get("historical_lookback", 0) or 0,
        extend_window=raw.get("extend_window", 0) or 0,
        planned_events=raw.get("planned_events") or [],
        as_of_year=as_of_year,
    )
    v3 = v3_time_hint(timeline)
    overlays = event_overlays(timeline)

    # ---- L1 ----
    l1 = {"A": l1_labels(a), "B": l1_labels(b)}

    # ---- 计算版本标记（规格 3.3：中间产物可追溯 calc_version）----
    calc_version = f"{__version__}/{K.RULE_VERSION}"
    for _dim in c_scores.values():
        _dim["calc_version"] = calc_version
    for _dim in r_scores.values():
        _dim["calc_version"] = calc_version
    for _obj in (kcap, vres, timeline, symmetry, grading, p_adj):
        if isinstance(_obj, dict):
            _obj["calc_version"] = calc_version

    # ---- 汇总 ----
    sa, sb = chart_summary(a), chart_summary(b)
    sa["six_directions"], sb["six_directions"] = sda, sdb

    # 风险与提示
    notes: list[str] = []
    if conflict["fields"]:
        notes.append("存在未解决分歧，结论基于单方陈述")
    if grading["capped"]:
        notes.append("结论已被封顶：" + "；".join(f"{c['source']} → {c['cap']}（{c['before']}→{c['after']}）" for c in grading["caps"]))
    if any(s in ("待补充", "尚未决定", "描述冲突") for s in parsed["status"].values()):
        pend = [f"{K.STRUCTURE_FIELD_CN[f]}（{st}）" for f, st in parsed["status"].items() if st != "明确"]
        notes.append("结构信息不完整，已按最不利取值试算（参考）：" + "、".join(pend))
    if kcap.get("one_sided_incomplete"):
        notes.append("能力数据不完整（仅一方填写），未启用 K 封顶豁免")
    if symmetry.get("is_asymmetric"):
        notes.append(symmetry.get("alert"))
    if not raw.get("consent"):
        notes.append("未提供生成前告知/授权确认记录（程序化调用；网页版须逐条确认后方可生成）")

    result = {
        "ok": True,
        "status": "正常",
        "meta": _base_meta(raw, as_of_year),
        "calc_versions": copy.deepcopy(K.CALC_VERSIONS),
        "cl": _combine_cl([a.cl, b.cl]),
        "cl_reasons": a.cl_reasons + b.cl_reasons,
        "persons": {"A": sa, "B": sb},
        "structure": {
            "input_status": parsed["status"],
            "effective_values": values,
            "effective_basis": eff["basis"],
            "template": template,
            "equity_established": eq_est,
            "project_type": project_type,
            "project_name": K.K_PROJECT_NAMES.get(project_type, project_type),
            "conflict": conflict,
        },
        "weights": {"C": weights["C"], "R": weights["R"], "template": weights["template"], "boost": weights["boost"]},
        "c_dimensions": {k: {kk: vv for kk, vv in v.items() if kk not in ("A", "B")} for k, v in c_scores.items()},
        "c_weighted": _r(c_weighted),
        "r_dimensions": r_scores,
        "r_final": _r(r_final),
        "k_capability": kcap,
        "v_constraints": {"items": vres["items"], "V_Cap": vres["V_Cap"], "cap_sources": vres["cap_sources"],
                          "V3_timing": v3, "note": vres["note"]},
        "p_adj": p_adj,
        "g_flags": g_flags,
        "grading": grading,
        "timeline": timeline,
        "event_overlays": {"header": overlay_header(), "rows": overlays},
        "l1_labels": l1,
        "symmetry": symmetry,
        "consent": copy.deepcopy(raw.get("consent")) if raw.get("consent") else None,
        "notes": notes,
        "param_registry": K.PARAM_REGISTRY,
    }
    result["evidence_ledger"] = build_evidence_ledger(result)
    return result


def _combine_cl(cls: list[str]) -> str:
    order = {"CL1": 1, "CL2": 2, "CL3": 3, "CL4": 4}
    return max(cls, key=lambda c: order.get(c, 9))


# ---------------------------------------------------------------------------
# 对外主入口
# ---------------------------------------------------------------------------
def analyze_partnership(raw_input: dict) -> dict:
    raw = _merge_decision_status(raw_input or {})
    as_of = int(raw.get("as_of_year") or 2026)
    persons = raw.get("persons") or raw
    pa = persons.get("person_a") or persons.get("A") or raw.get("person_a") or {}
    pb = persons.get("person_b") or persons.get("B") or raw.get("person_b") or {}

    # ---- 先判断股权关系（用于 CL4 性别缺失拒出）----
    parsed0 = parse_structure(raw.get("structure"))
    eff0 = effective_structure(parsed0)["values"]
    eq_est0 = equity_relation_established(eff0)

    reasons_refuse: list[str] = []
    for p in (pa, pb):
        b = (p or {}).get("birth") or {}
        if not (b.get("y") and b.get("m") and b.get("d")):
            reasons_refuse.append(f"{p.get('name', '未命名')}：出生日期缺失")
        if p.get("sex") not in ("male", "female") and eq_est0:
            reasons_refuse.append(f"{p.get('name', '未命名')}：性别缺失且股权关系成立")
    if reasons_refuse:
        return {"ok": False, "status": "拒出报告", "code": "CL4",
                "reason": "；".join(reasons_refuse) + " → 按 CL4 拒绝出报告",
                "meta": _base_meta(raw, as_of)}

    # ---- 时辰未知 → CL3 三候选时辰区间 ----
    hour_unknown = [p for p in (pa, pb) if _hour_missing(p)]
    if hour_unknown:
        return _analyze_cl3_range(pa, pb, raw, as_of)

    # ---- 正常单值评估 ----
    try:
        ca = build_chart(pa, as_of_year=as_of)
        cb = build_chart(pb, as_of_year=as_of)
    except RefuseAnalysis as exc:
        return {"ok": False, "status": "拒出报告", "code": exc.code, "reason": exc.message,
                "meta": _base_meta(raw, as_of)}

    result = _evaluate_once(ca, cb, raw, as_of)
    result["cl"] = _combine_cl([ca.cl, cb.cl])
    result["cl_reasons"] = ca.cl_reasons + cb.cl_reasons
    return _with_digest(result)


def _analyze_cl3_range(pa: dict, pb: dict, raw: dict, as_of: int) -> dict:
    """时辰未知：三候选时辰（辰 08 / 午 12 / 戌 20）各跑完整组合，取最悲观为下限档、最乐观为上限档（禁端点拼接）。"""
    # 待澄清只取决于五维结构，与时辰无关：优先返回待澄清，不进入区间评估、不伪造四柱
    parsed0 = parse_structure(raw.get("structure"))
    conflict0 = check_conflict(parsed0)
    if conflict0.get("pending_clarification"):
        res = _pending_result(None, None, raw, as_of, parsed0, conflict0)
        res["cl"] = "CL3"
        res["cl_reasons"] = ["时辰未知（CL3）；当前状态为待澄清，不出档位、不计算六维/三维/K/V 与时间轴"]
        return _with_digest(res)
    candidates = []
    errors = []
    for ha in CANDIDATE_HOURS:
        for hb in CANDIDATE_HOURS:
            try:
                ca = build_chart(pa, as_of_year=as_of, hour_override=ha)
                cb = build_chart(pb, as_of_year=as_of, hour_override=hb)
            except RefuseAnalysis as exc:
                errors.append(exc.message)
                continue
            res = _evaluate_once(ca, cb, raw, as_of)
            res["cl"] = "CL3"
            g = (res.get("grading") or {}).get("final_grade")
            candidates.append({
                "hours": {"A": ha, "B": hb},
                "final_grade": g,
                "final_name": (res.get("grading") or {}).get("final_name"),
                "C_adj": (res.get("grading") or {}).get("C_adj"),
                "C_band": (res.get("grading") or {}).get("C_band"),
                "R": (res.get("grading") or {}).get("R"),
                "R_band": (res.get("grading") or {}).get("R_band"),
                "k_level": (res.get("k_capability") or {}).get("level"),
                "V_Cap": (res.get("v_constraints") or {}).get("V_Cap"),
                "status": res.get("status"),
                "_result": res,
            })
    if not errors and not candidates:
        return {"ok": False, "status": "拒出报告", "code": "CL4", "reason": "三候选时辰均无法完成评估"}
    if not candidates:
        return {"ok": False, "status": "拒出报告", "code": "CL4", "reason": "；".join(errors)}
    graded = [c for c in candidates if c.get("final_grade")]
    base = max(graded, key=lambda c: (K.GRADE_ORD[c["final_grade"]], c["hours"]["A"], c["hours"]["B"])) if graded else candidates[0]
    best = min(graded, key=lambda c: (K.GRADE_ORD[c["final_grade"]], c["hours"]["A"], c["hours"]["B"])) if graded else candidates[0]
    primary = copy.deepcopy(base["_result"])
    primary["cl"] = "CL3"
    primary["cl_reasons"] = primary.get("cl_reasons", []) + ["时辰未知：按三候选时辰（辰 08:00 / 午 12:00 / 戌 20:00）各出完整组合，取最悲观为下限档、最乐观为上限档"]
    primary["status"] = "区间评估（CL3）"
    gap = K.GRADE_ORD.get(base.get("final_grade"), 1) - K.GRADE_ORD.get(best.get("final_grade"), 1)
    if gap <= 0:
        mode, disp = "same", f"区间评估结果：{base.get('final_grade')}（{base.get('final_name')}），三候选时辰档位一致"
    elif gap == 1:
        mode = "one_grade"
        disp = (f"区间评估结果：{base.get('final_grade')}—{best.get('final_grade')}，跨一档；"
                f"按最悲观档 {base.get('final_grade')}（{base.get('final_name')}）作为基准评价，上限档仅作参考")
    else:
        mode = "multi_grade"
        disp = (f"区间评估结果：{base.get('final_grade')}—{best.get('final_grade')}，跨 {gap} 档；"
                f"取最悲观档 {base.get('final_grade')}（{base.get('final_name')}）作为基准评价，建议先补齐出生时辰再作决策")
    dim_ranges: dict[str, dict] = {}
    for section_key, result_key in (("c_dimensions", ("D1", "D2", "D3", "D4", "D5", "D9a")),
                                    ("r_dimensions", ("D6", "D7", "D8"))):
        for k in result_key:
            vals, nm = [], k
            for c in candidates:
                d = (c["_result"].get(section_key) or {}).get(k) or {}
                if d.get("score") is not None:
                    vals.append(float(d["score"]))
                    nm = d.get("name") or nm
            if vals:
                dim_ranges[k] = {"name": nm, "min": round(min(vals), 1),
                                 "max": round(max(vals), 1), "fixed": abs(max(vals) - min(vals)) < 1e-6}

    v_uncertainty: dict[str, dict] = {}
    for vid in ("V1", "V2", "V4", "V5", "V6"):
        flags = []
        for c in candidates:
            it = ((c["_result"].get("v_constraints") or {}).get("items") or {}).get(vid) or {}
            flags.append(bool(it.get("triggered")))
        cnt = sum(1 for x in flags if x)
        if cnt == 0:
            vstatus = "不触发"
        elif cnt == len(flags):
            vstatus = "确定触发"
        else:
            vstatus = "可能触发"
        sample, any_name = {}, ""
        for c in candidates:
            hit = ((c["_result"].get("v_constraints") or {}).get("items") or {}).get(vid) or {}
            if hit.get("name"):
                any_name = hit["name"]
            if hit.get("triggered") and not sample:
                sample = hit
        v_uncertainty[vid] = {
            "name": sample.get("name") or any_name or vid, "status": vstatus,
            "triggered_count": cnt, "total": len(flags),
            "effect": sample.get("effect") or "",
            "detail": sample.get("detail") or "所有候选组合均未触发",
        }
    any_possible_v = any(v["status"] == "可能触发" for v in v_uncertainty.values())
    fixed_list = [f"{k} {v['name']}" for k, v in dim_ranges.items() if v["fixed"]]
    affected_list = [f"{k} {v['name']}" for k, v in dim_ranges.items() if not v["fixed"]]
    fixed_list.append("K 能力覆盖")
    affected_list.append("V1/V2/V4/V5/V6（按候选组合逐项标注确定触发/可能触发/不触发）")
    affected_list.append("L3 未来时间轴（逐年状态与风险分）")

    c_vals = [float(c["C_adj"]) for c in candidates if c.get("C_adj") is not None]
    r_vals = [float(c["R"]) for c in candidates if c.get("R") is not None]
    c_bands = sorted({c.get("C_band") for c in candidates if c.get("C_band")})
    r_bands = sorted({c.get("R_band") for c in candidates if c.get("R_band")})

    primary["cl3_range"] = {
        "candidate_hours": list(CANDIDATE_HOURS),
        "base_grade": base.get("final_grade"),
        "base_name": base.get("final_name"),
        "base_case_hours": base.get("hours"),
        "ceiling_grade": best.get("final_grade"),
        "ceiling_name": best.get("final_name"),
        "ceiling_case_hours": best.get("hours"),
        "grade_gap": gap,
        "display_mode": mode,
        "display_text": disp,
        "c_range": {"min": round(min(c_vals), 1), "max": round(max(c_vals), 1), "bands": c_bands} if c_vals else None,
        "r_range": {"min": round(min(r_vals), 1), "max": round(max(r_vals), 1), "bands": r_bands} if r_vals else None,
        "c_position_range": score_position_range(min(c_vals), max(c_vals), FULL_SCORE_REFERENCE["C"], higher_is_better=True) if c_vals else None,
        "r_position_range": score_position_range(min(r_vals), max(r_vals), FULL_SCORE_REFERENCE["R"], higher_is_better=False) if r_vals else None,
        "dimension_ranges": dim_ranges,
        "v_uncertainty": v_uncertainty,
        "protective_note": ("存在可能触发的否决/封顶项，按保护性判断以最悲观完整候选组合为基准，并明确标注为可能触发；补时辰后重算。"
                            if any_possible_v else "各候选组合的否决项触发状态一致，无“可能触发”的不确定性。"),
        "affected_dimensions": {"fixed": fixed_list, "affected": affected_list},
        "candidates": [{k: v for k, v in c.items() if k != "_result"} for c in candidates],
        "note": "区间只由完整候选结果给出，禁止端点拼接；展示规则：同档只展示一个档位；跨一档取最悲观档为基准并显示上限；跨两档及以上取最悲观档并加警示",
    }
    if best is not base:
        primary["cl3_range"]["ceiling_summary"] = {
            "C_adj": best.get("C_adj"), "R": best.get("R"), "k_level": best.get("k_level"), "V_Cap": best.get("V_Cap"),
        }
    return _with_digest(primary)


def _with_digest(result: dict) -> dict:
    """内容摘要：同输入同版本逐字节同输出（不含时间戳）。"""
    payload = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    result["digest_sha256"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return result


def result_digest(result: dict) -> str:
    clone = {k: v for k, v in result.items() if k != "digest_sha256"}
    payload = json.dumps(clone, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()