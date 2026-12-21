# -*- coding: utf-8 -*-
"""结构安排模块（2.3 五维、模板 T1—T8、7.12 权重、7.13 G 规则、8.2 P_adj、15.6 待澄清）。

本模块负责：
  parse_structure(raw)      → 五维状态（明确 / 待补充 / 尚未决定 / 描述冲突）+ 待澄清判断
  effective_structure(...)  → 试算用有效值（待补充→最不利取值；尚未决定→最不利试算 + 触发 G）
  match_template(...)       → T1—T8 匹配结果
  compute_weights(...)      → C/R 整数基点权重（10000 制，含模板上调与余数调整）
  evaluate_g(...)           → G001—G007 触发清单（待定未计分）
  evaluate_p_adj(...)       → P_adj 匹配
"""
from __future__ import annotations

from . import constants as K


# ---------------------------------------------------------------------------
# 1. 解析与待澄清
# ---------------------------------------------------------------------------
def parse_structure(raw: dict | None) -> dict:
    raw = raw or {}
    values, status = {}, {}
    uncertainty = raw.get("uncertainty") or {}
    if not isinstance(uncertainty, dict):
        uncertainty = {}
    UNC_STATES = ("待补充", "尚未决定", "描述冲突")
    for f in K.STRUCTURE_FIELDS:
        v = raw.get(f)
        if isinstance(v, dict):
            v = v.get("value")
        if isinstance(v, str):
            v = v.strip()
        if v in ("", "不确定", *UNC_STATES):
            values[f] = None
            status[f] = "待补充" if v in ("", "不确定", "待补充") else v
        elif v in K.STRUCTURE_ENUMS[f]:
            values[f] = v
            status[f] = "明确"
        else:
            values[f] = None
            status[f] = "待补充"
        u = uncertainty.get(f) or uncertainty.get(K.STRUCTURE_FIELD_CN.get(f, ""))
        if u in UNC_STATES:
            status[f] = u
            if u != "描述冲突":
                values[f] = None
    return {"values": values, "status": status, "raw": raw, "uncertainty": uncertainty}


def check_conflict(parsed: dict) -> dict:
    """15.6 四门槛：单字段 / 双方各自陈述 / 事实互斥 / 有凭证线索。满足→待澄清。"""
    st = parsed["status"]
    fields = [f for f in K.STRUCTURE_FIELDS if st.get(f) == "描述冲突"]
    if not fields:
        return {"pending_clarification": False, "fields": [], "reason": ""}
    raw = parsed["raw"]
    detail = raw.get("conflict_detail") or raw.get("conflict_check") or {}
    if len(fields) > 1:
        return {"pending_clarification": False, "fields": fields,
                "reason": "存在多个字段描述冲突，超过单一字段门槛，按 15.6 照常出档并标注'存在未解决分歧，结论基于单方陈述'"}
    f = fields[0]
    d = detail.get(f) if isinstance(detail, dict) and f in detail else detail
    if not isinstance(d, dict):
        return {"pending_clarification": False, "fields": fields,
                "reason": "描述冲突缺少双方陈述与事实互斥/凭证线索信息，未满足 15.6 四门槛，照常出档并提示'存在未解决分歧，结论基于单方陈述'"}
    a_stmt = d.get("party_a_statement") or d.get("a")
    b_stmt = d.get("party_b_statement") or d.get("b")
    mutex = bool(d.get("facts_mutually_exclusive"))
    clue = bool(d.get("evidence_clue"))
    ok = bool(a_stmt) and bool(b_stmt) and mutex and clue
    if ok:
        return {"pending_clarification": True, "fields": [f],
                "reason": f"字段「{K.STRUCTURE_FIELD_CN[f]}」满足 15.6 四门槛（单字段、双方陈述、事实互斥、有凭证线索）→ 待澄清，不出档位",
                "detail": d}
    return {"pending_clarification": False, "fields": [f],
            "reason": "描述冲突未满足 15.6 四门槛 → 照常出档，并标注'存在未解决分歧，结论基于单方陈述'"}


# ---------------------------------------------------------------------------
# 2. 有效值（试算口径）
# ---------------------------------------------------------------------------
def effective_structure(parsed: dict) -> dict:
    eff, basis = {}, {}
    for f in K.STRUCTURE_FIELDS:
        st, v = parsed["status"][f], parsed["values"][f]
        if st == "明确" and v:
            eff[f] = v
            basis[f] = "明确"
        elif st == "描述冲突":
            eff[f] = K.WORST_CASE_VALUE[f]
            basis[f] = "描述冲突→按最不利取值试算（参考）"
        elif st == "尚未决定":
            eff[f] = K.WORST_CASE_VALUE[f]
            basis[f] = "尚未决定→结构缺失触发 G，按最不利取值试算（参考）"
        else:
            eff[f] = K.WORST_CASE_VALUE[f]
            basis[f] = "待补充→按最不利取值试算（参考）"
    return {"values": eff, "basis": basis}


def equity_relation_established(eff_values: dict) -> bool:
    return eff_values.get("equity") in K.EQUITY_RELATION_VALUES


# ---------------------------------------------------------------------------
# 3. 模板匹配
# ---------------------------------------------------------------------------
def _equity_class(v: str | None) -> str:
    if v in K.EQUITY_RELATION_VALUES:
        return v
    return "无股权"


def match_template(eff_values: dict) -> dict:
    f, e, d = eff_values.get("funding"), eff_values.get("equity"), eff_values.get("decision")
    exact, partials = [], []
    for t in K.TEMPLATES:
        hit = sum([
            t["funding"] == f,
            t["equity"] == _equity_class(e),
            t["decision"] == d,
        ])
        if hit == 3:
            exact.append(t)
        elif hit == 2:
            partials.append((hit, t))
    if exact:
        t = exact[0]
        return {"template": t["id"], "match": "full", "boost": dict(t["boost"]), "hits": 3,
                "note": f"完全命中模板 {t['id']}"}
    if partials:
        partials.sort(key=lambda x: (-x[0], int(x[1]["id"][1:])))
        t = partials[0][1]
        return {"template": t["id"], "match": "partial", "boost": dict(t["boost"]), "hits": 2,
                "note": f"未完全命中，相似度最高（3 维中命中 2 维，并列取小 id）→ 模板 {t['id']}（部分匹配）"}
    return {"template": None, "match": "none", "boost": {}, "hits": 0, "note": "未命中模板：使用基础权重"}


# ---------------------------------------------------------------------------
# 4. 权重计算（整数基点 10000）
# ---------------------------------------------------------------------------
def _to_basis_points(base: dict[str, float], boost: dict[str, int], multiplier: float, dims: list[str]) -> dict[str, int]:
    mult = {d: multiplier if boost.get(d) else 1.0 for d in dims}
    raw = {d: float(base[d]) * mult[d] for d in dims}
    total = sum(raw.values())
    scaled = {d: raw[d] / total * K.C_WEIGHT_TOTAL for d in dims}
    ints = {d: int(scaled[d]) for d in dims}  # floor
    remainder = K.C_WEIGHT_TOTAL - sum(ints.values())
    if remainder > 0:
        # 取整余数补到最大项
        biggest = max(dims, key=lambda d: (scaled[d], -dims.index(d)))
        ints[biggest] += remainder
    elif remainder < 0:
        biggest = max(dims, key=lambda d: ints[d])
        ints[biggest] += remainder
    return ints


def compute_weights(template: dict, p_adj_enabled: bool = K.P_ADJ_ENABLED) -> dict:
    boost = template.get("boost") or {}
    c_dims = ["D1", "D2", "D3", "D4", "D5", "D9a"]
    r_dims = ["D6", "D7", "D8"]
    c_boost = {d: 1 for d in boost if d in c_dims}
    r_boost = {d: 1 for d in boost if d in r_dims}
    c_w = _to_basis_points({d: K.C_BASE_WEIGHTS[d] for d in c_dims}, c_boost, K.TEMPLATE_C_MULTIPLIER, c_dims)
    r_w = _to_basis_points({d: K.R_BASE_WEIGHTS[d] for d in r_dims}, r_boost, K.TEMPLATE_R_MULTIPLIER, r_dims)
    return {
        "C": c_w, "R": r_w,
        "template": template.get("template"), "boost": boost,
        "C_multiplier": K.TEMPLATE_C_MULTIPLIER, "R_multiplier": K.TEMPLATE_R_MULTIPLIER,
        "note": "w'=w×m 后按 10000 归一取整，余数补最大项",
    }


# ---------------------------------------------------------------------------
# 5. G001—G007：结构修正标记（修正值待定，不计分）
# ---------------------------------------------------------------------------
def evaluate_g(eff_values: dict, governance: dict | None, parsed: dict) -> list[dict]:
    gov = governance or {}
    flags: list[dict] = []
    seen: set[str] = set()

    def add(gid: str, source: str, detail: str):
        rule = next(r for r in K.G_RULES if r["id"] == gid)
        if gid in seen:
            # 已存在：追加来源
            for f in flags:
                if f["id"] == gid and source not in f["sources"]:
                    f["sources"].append(source)
                    f["detail"] += "；" + detail
            return
        seen.add(gid)
        flags.append({
            "id": gid, "trigger": rule["condition"], "dims": rule["dims"], "group": rule["group"],
            "delta": None, "status": "待定未计分", "sources": [source], "detail": detail,
            "note": "修正值待产品确认：触发即记账，不进 R 维总分",
        })

    decision = eff_values.get("decision")
    equity = eff_values.get("equity")
    funding = eff_values.get("funding")

    # 尚未决定 → 对应 G 规则（映射假设：decision→G001, equity→G003, funding→G005, division→G006）
    for f, st in parsed["status"].items():
        if st == "尚未决定" and f in K.UNDECIDED_TO_G:
            add(K.UNDECIDED_TO_G[f], "尚未决定", f"「{K.STRUCTURE_FIELD_CN[f]}」尚未决定")

    # G001 无重大事项清单（仅显式“无约定”触发；未知保持待澄清，不替用户判定为缺失）
    if decision in ("共同决策", "分域授权") and gov.get("major_matters_list") is False:
        add("G001", "治理约定缺失", "无重大事项清单")
    # G002 无单方授权范围说明
    if decision == "分域授权" and gov.get("single_authority_scope") is False:
        add("G002", "治理约定缺失", "分域授权但无单方授权范围说明")
    # G003 无分红上限或利润分配约定
    if equity in (K.EQUITY_RELATION_VALUES | {"利润分成"}) and gov.get("dividend_cap") is False:
        add("G003", "治理约定缺失", "无分红上限或利润分配约定")
    # G004 无退出估值方法
    if equity in K.EQUITY_RELATION_VALUES and gov.get("exit_valuation") is False:
        add("G004", "治理约定缺失", "股权关系成立但无退出估值方法")
    # G005 单笔支出无审批权限
    if funding in ("双方出资", "单方出资", "分阶段出资") and gov.get("approval_limit") is False:
        add("G005", "治理约定缺失", "有现金出资但单笔支出无审批权限")
    # G006 无竞业与保密约定
    if gov.get("non_compete") is False:
        add("G006", "治理约定缺失", "无竞业与保密约定")
    # G007 裁决人由出资方兼任
    if gov.get("veto_person_is_funder") is True and decision == "共同决策":
        add("G007", "治理约定", "共同决策但裁决人由出资方兼任")
    return flags


# ---------------------------------------------------------------------------
# 6. P_adj
# ---------------------------------------------------------------------------
def evaluate_p_adj(project_type: str, eff_values: dict, enabled: bool = K.P_ADJ_ENABLED) -> dict:
    if not enabled:
        return {"enabled": False, "delta": 0.0, "matched": [], "note": "P_adj 已关闭"}
    matched = []
    total = 0.0
    for rule in K.P_ADJ_RULES:
        w = rule["when"]
        ok = True
        if "project" in w and w["project"] != project_type:
            ok = False
        if ok and "term" in w and w["term"] != eff_values.get("term"):
            ok = False
        if ok and "decision" in w and w["decision"] != eff_values.get("decision"):
            ok = False
        if ok and "division" in w and w["division"] != eff_values.get("division"):
            ok = False
        if ok and "funding" in w and w["funding"] != eff_values.get("funding"):
            ok = False
        if ok and "equity_in" in w and eff_values.get("equity") not in w["equity_in"]:
            ok = False
        if ok:
            matched.append({"id": rule["id"], "delta": rule["delta"], "why": rule["why"]})
            total += rule["delta"]
    delta = max(-K.P_ADJ_MAX, min(K.P_ADJ_MAX, total))
    return {"enabled": True, "delta": delta, "matched": matched,
            "note": "P_adj 规则表为 v0.1 候选（规格未给规则表），封顶 ±8"}