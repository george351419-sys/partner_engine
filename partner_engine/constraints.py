# -*- coding: utf-8 -*-
"""否决与封顶约束：V1 结构性否决、V2/V5/V6 可缓解项、V4 三态、V3 时间提示。"""
from __future__ import annotations

from . import constants as K
from .bazi_adapter import Chart
from .ten_gods import KE, KE_BY, SHENG_BY, branch_chong


def _yongshen_set(chart: Chart) -> list[str]:
    """V1 的“用神互忌”按完整 yongshen 集合判定（规格 7.4 / 7.11）。"""
    return list(chart.yongshen)


def _three_bad(chart: Chart) -> bool:
    """财 / 官 / 印 三五行皆不在 yongshen（即皆为 jishen）。"""
    de = chart.day_element
    three = [KE[de], KE_BY[de], SHENG_BY[de]]
    return all(e not in chart.yongshen for e in three)


def evaluate_v(a: Chart, b: Chart, ctx: dict) -> dict:
    eff = ctx.get("eff_values") or {}
    gov = ctx.get("governance") or {}
    v4_in = ctx.get("v4") or {}
    mitigations = ctx.get("mitigations") or {}
    equity_est = ctx.get("equity_established", False)

    items: dict[str, dict] = {}

    # ---- V1 结构性否决 ----
    mutual_jishen = any(e in b.jishen for e in _yongshen_set(a)) and any(e in a.jishen for e in _yongshen_set(b))
    day_chong = branch_chong(a.pillars[2]["zhi"], b.pillars[2]["zhi"])
    v1 = mutual_jishen and day_chong
    items["V1"] = {
        "id": "V1", "name": "结构否决：日支六冲 + 用神互忌", "triggered": v1,
        "detail": f"日支 {a.pillars[2]['zhi']}×{b.pillars[2]['zhi']} {'六冲' if day_chong else '不冲'}；"
                  f"用神互忌（按 yongshen 全集合） {'是' if mutual_jishen else '否'}",
        "effect": "触发 → 直接封顶 G4（结构性否决）" if v1 else "未触发",
    }

    # ---- V2 日主相克 + 身弱 + 克方为忌 ----
    v2_hits = []
    for x, y in ((a, b), (b, a)):
        if x.is_weak and KE[y.day_element] == x.day_element and y.day_element in x.jishen:
            v2_hits.append(f"{x.name}身弱（{x.tag}），{y.name}日主{y.day_element}克之且为{x.name}忌神")
    v2_mit = bool(mitigations.get("V2"))
    items["V2"] = {"id": "V2", "name": "身弱受克且克方为忌", "triggered": bool(v2_hits),
                   "detail": "；".join(v2_hits) or "未触发", "mitigations": v2_mit,
                   "condition": "被克方不做主要出资人、降低股比",
                   "effect": ("触发，已声明满足强制缓解条件 → 不封顶" if v2_mit else "触发，未满足强制缓解条件 → 封顶 G3") if v2_hits else "未触发"}

    # ---- V5 双方官杀旺且无制 ----
    def no_control(c: Chart) -> bool:
        return c.shares["食伤"] < K.SHARE_WEAK and c.shares["印"] < 0.15

    v5 = (a.shares["官杀"] >= K.SHARE_STRONG and b.shares["官杀"] >= K.SHARE_STRONG
          and no_control(a) and no_control(b))
    v5_mit = bool(mitigations.get("V5"))
    items["V5"] = {"id": "V5", "name": "双方官杀旺且无制", "triggered": v5,
                   "detail": f"官杀占比 {a.shares['官杀']:.2f}/{b.shares['官杀']:.2f}；"
                             f"食伤 {a.shares['食伤']:.2f}/{b.shares['食伤']:.2f}，印 {a.shares['印']:.2f}/{b.shares['印']:.2f}",
                   "mitigations": v5_mit, "condition": "设平票裁决人并写入章程",
                   "effect": ("触发，已声明满足强制缓解条件 → 不封顶" if v5_mit else "触发，未满足强制缓解条件 → 封顶 G3") if v5 else "未触发"}

    # ---- V6 双方财弱且双方比劫旺 ----
    v6 = (a.shares["财"] < K.SHARE_WEAK and b.shares["财"] < K.SHARE_WEAK
          and a.shares["比劫"] >= K.SHARE_STRONG and b.shares["比劫"] >= K.SHARE_STRONG)
    v6_mit = bool(mitigations.get("V6"))
    items["V6"] = {"id": "V6", "name": "双方财弱且双方比劫旺", "triggered": v6,
                   "detail": f"财占比 {a.shares['财']:.2f}/{b.shares['财']:.2f}；比劫 {a.shares['比劫']:.2f}/{b.shares['比劫']:.2f}",
                   "mitigations": v6_mit, "condition": "分钱规则前置并公证",
                   "effect": ("触发，已声明满足强制缓解条件 → 不封顶" if v6_mit else "触发，未满足强制缓解条件 → 封顶 G3") if v6 else "未触发"}

    # ---- V4 财官印皆非用神 + 股权关系成立（三态）----
    v4_cond = equity_est and (_three_bad(a) or _three_bad(b))
    status = v4_in.get("status") or "未补充"
    if status not in ("未补充", "已声明", "已核验"):
        status = "未补充"
    clauses = v4_in.get("clauses") or {}
    required = ["equity_decision_aligned", "major_matter_mechanism", "exit_valuation_method", "exit_dispute_mechanism"]
    all_clauses = all(bool(clauses.get(k)) for k in required)
    clause_summary = str(v4_in.get("clause_summary") or "").strip()
    clause_doc = str(v4_in.get("clause_doc") or "").strip()
    doc = clause_summary or clause_doc
    summary_required = ("clause_summary" in v4_in) or ("clause_doc" in v4_in)
    lifecycle = str(v4_in.get("lifecycle") or "已填写").strip()
    if lifecycle not in ("已填写", "已核验", "已签署", "已执行"):
        lifecycle = "已填写"
    eff_status = status
    note4 = ""
    if status == "已核验" and (not all_clauses or (summary_required and not doc)):
        eff_status = "已声明"
        missing = []
        if not all_clauses:
            missing.append("四项条款检查未全部通过")
        if summary_required and not doc:
            missing.append("未提供条款摘要或文件编号")
        note4 = "输入为已核验但" + "、".join(missing) + " → 按已声明处理"
    if not v4_cond:
        v4_cap = None
    elif eff_status == "已核验":
        v4_cap = None
    elif eff_status == "已声明":
        v4_cap = "G2"
    else:
        v4_cap = "G2"
    items["V4"] = {
        "id": "V4", "name": "财官印皆非用神且股权关系成立", "triggered": v4_cond,
        "status": eff_status, "status_raw": status, "clauses_ok": all_clauses,
        "lifecycle": lifecycle, "clause_summary": clause_summary, "clause_doc": clause_doc,
        "lifecycle_note": "系统仅能保证“已填写/已核验”；“已签署/已执行”为用户上传或后续跟踪状态，系统无法验证，不影响档位",
        "detail": ("；".join(x for x in [
            f"{a.name}财官印皆非用神" if _three_bad(a) else "",
            f"{b.name}财官印皆非用神" if _three_bad(b) else "",
            "股权关系成立" if equity_est else "股权关系未成立",
        ] if x)) + (f"；{note4}" if note4 else ""),
        "effect": "未触发" if not v4_cond else ("已核验 → 不封顶" if v4_cap is None else f"{eff_status} → 封顶 {v4_cap}"),
    }

    # ---- V_Cap 汇总 ----
    cap_candidates: list[tuple[str, str]] = []
    if v1:
        cap_candidates.append(("V1", "G4"))
    for vid in ("V2", "V5", "V6"):
        if items[vid]["triggered"] and not items[vid].get("mitigations"):
            cap_candidates.append((vid, "G3"))
    if v4_cap:
        cap_candidates.append(("V4", v4_cap))
    v_cap = None
    for _vid, g in cap_candidates:
        if v_cap is None or K.GRADE_ORD[g] > K.GRADE_ORD[v_cap]:
            v_cap = g
    return {
        "items": items,
        "V_Cap": v_cap,
        "cap_sources": [{"id": vid, "cap": g} for vid, g in cap_candidates],
        "note": "V2/V5/V6 满足强制缓解条件可由 mitigations 声明已缓解（需可举证措施）；V4 触发时需补齐四条款并核验通过，核验后不封顶；V1 直接 G4",
    }


def v3_time_hint(timeline: dict) -> dict:
    """V3 仅时间提示（不进档位）：未来三年内是否存在双方同年「衰」的年份。"""
    years = []
    for row in timeline.get("years", []):
        if row.get("phase") == "未来三年":
            sa, sb = row.get("state_A"), row.get("state_B")
            if sa == "衰" and sb == "衰":
                years.append(row["year"])
    if years:
        return {"id": "V3", "triggered": True,
                "detail": f"未来三年同步承压年份较多（双衰年份 {years}）：提示启动阶段压力集中。可调整启动点、缩短首期合作周期，或增加阶段性复盘。此提示不改变 C、R、档位，不触发任何否决。"}
    return {"id": "V3", "triggered": False,
            "detail": "未来三年无双方同衰年份；此提示不改变 C、R、档位，不触发任何否决。"}