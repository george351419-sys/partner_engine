# -*- coding: utf-8 -*-
"""群组多人合伙分析入口：analyze_group_partnership(raw) → 确定性 JSON 结果。

五层计算体系（M0）：
  L1 个体命盘（独立、中性单列）
  L2 双人有向网络（A 看 B / B 看 A 分别算，不压成单一边权）
  L3 多人群体结构（五行分布/十神功能/六向覆盖/跨盘三支共现候选/摩擦网络）
  L4 股东会治理沙盘（MWC/阻断联盟/否决玩家/僵局）
  L5 现实验证与决策支持（能力矩阵、留一敏感性、CL3 候选门控）
贯穿：输入可信度 CL、规则版本、证据账本、产品边界声明。

旧双人 analyze_partnership 及其输出完全不动。
"""
from __future__ import annotations

import copy
import hashlib
import json
from itertools import combinations, product

from . import __version__, SPEC_VERSION, PRD_VERSION, constants as K
from .bazi_adapter import RefuseAnalysis, candidate_hours_for
from .coalition import coalition_analysis
from .group_capability import group_capability
from .group_emergence import emergence_stability_snapshot, group_emergence
from .group_evidence import build_group_evidence_ledger
from .group_individual import (
    build_member_chart, build_member_chart_for_hour, compact_candidate_observation,
    profile_from_chart, profile_stability_fields,
)
from .group_models import GroupValidationError, group_input_digest, validate_group_input
from .group_pairwise import (
    build_pair_card, pair_stability_snapshot,
)
from .group_sensitivity import leave_one_out

_CL_ORDER = {"CL1": 0, "CL2": 1, "CL3": 2, "CL4": 3}


class _GroupRefuse(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _combine_cl(levels: list[str]) -> str:
    return max(levels, key=lambda c: _CL_ORDER.get(c, 0)) if levels else "CL1"


def _raw_digest(raw) -> str:
    try:
        payload = json.dumps(raw or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    except Exception:
        payload = str(raw)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _with_digest(result: dict) -> dict:
    payload = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    result["digest_sha256"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return result


def result_digest(result: dict) -> str:
    clone = {k: v for k, v in result.items() if k != "digest_sha256"}
    payload = json.dumps(clone, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _base_meta(normalized: dict) -> dict:
    members = normalized.get("members") or []
    ids = [m["id"] for m in members]
    unknown = [m["id"] for m in members if m["birth"].get("h") is None]
    consent = normalized.get("consent")
    consent_snap = None
    if isinstance(consent, dict) and "birth_data_authorized" in consent:
        consent_snap = {"birth_data_authorized": consent.get("birth_data_authorized")}
    return {
        "engine_version": __version__,
        "group_rule_version": K.GROUP_RULE_VERSION,
        "schema_version": K.GROUP_SCHEMA_VERSION,
        "spec_version": SPEC_VERSION,
        "prd_version": PRD_VERSION,
        "as_of_year": normalized.get("as_of_year", 2026),
        "input_digest_sha256": group_input_digest(normalized),
        "member_ids": ids,
        "member_count": len(ids),
        "hour_unknown_members": unknown,
        "n_pairs": len(list(combinations(ids, 2))),
        "calc_versions": copy.deepcopy(K.GROUP_CALC_VERSIONS),
        "input_warnings": list(normalized.get("input_warnings") or []),
        "input_snapshot": {
            "mode": "business_group",
            "member_ids": ids,
            "member_count": len(ids),
            "hour_unknown_members": unknown,
            "consent": consent_snap,
            "note": "仅保存成员 ID / 可信度 / 摘要；出生原文请由调用方保管并取得授权",
        },
        "governance_notes": normalized.get("governance_notes"),
        "disclaimer": "八字、十神、五行、冲合刑害与跨盘结构均属传统命理视角的关系假设，不是经过科学验证的商业能力或成功概率；商业决策必须以现实能力、合同、治理机制与法律意见为依据。",
        "privacy_note": "出生信息属于个人信息；录入、分析、导出需取得授权，并保留删除机制。",
    }


def _refusal(code: str, reason: str, normalized: dict | None = None, raw=None) -> dict:
    meta = {}
    if normalized is not None:
        meta = _base_meta(normalized)
    else:
        meta = {
            "engine_version": __version__,
            "group_rule_version": K.GROUP_RULE_VERSION,
            "schema_version": K.GROUP_SCHEMA_VERSION,
            "input_digest_sha256": _raw_digest(raw),
        }
    return {
        "ok": False,
        "status": "拒出报告",
        "code": code,
        "reason": reason,
        "meta": meta,
    }


def _dedupe(items: list[str]) -> list[str]:
    out = []
    seen = set()
    for x in items:
        if x and x not in seen:
            out.append(x)
            seen.add(x)
    return out


def _collect_cl_reasons(charts: dict) -> list[str]:
    out: list[str] = []
    for mid in sorted(charts.keys()):
        out.extend(charts[mid].cl_reasons)
    return _dedupe(out)


def _unknown_hour_ids(normalized: dict) -> list[str]:
    return sorted(m["id"] for m in normalized["members"] if m["birth"].get("h") is None)


def _build_charts_and_profiles(normalized: dict):
    """构建已知时辰成员基准盘 + 未知时辰成员的候选盘缓存。失败抛 _GroupRefuse。"""
    as_of = normalized.get("as_of_year", 2026)
    base_charts: dict = {}
    base_profiles: dict = {}
    cand_charts: dict[str, dict[int, object]] = {}
    cand_profiles: dict[str, dict[int, dict]] = {}
    cand_hours: dict[str, list[int]] = {}
    cand_errors: dict[str, list[str]] = {}
    problems: list[str] = []

    for m in normalized["members"]:
        mid = m["id"]
        if m["birth"].get("h") is None:
            hours = sorted(int(h) for h in candidate_hours_for(m))
            if not hours:
                problems.append(f"成员 {mid}：未知时辰且候选时辰 provider 为空")
                continue
            ok_charts = {}
            errs = []
            for h in hours:
                try:
                    ok_charts[h] = build_member_chart_for_hour(m, h, as_of)
                except RefuseAnalysis as exc:
                    errs.append(f"{h}时：{exc.message}")
            if not ok_charts:
                problems.append(f"成员 {mid}：候选时辰均无法排盘（{'；'.join(errs)}）")
                continue
            cand_charts[mid] = ok_charts
            cand_profiles[mid] = {
                h: profile_from_chart(m, ch, hour_override=h) for h, ch in ok_charts.items()
            }
            cand_hours[mid] = sorted(ok_charts.keys())
            cand_errors[mid] = errs
        else:
            try:
                ch = build_member_chart(m, as_of)
            except RefuseAnalysis as exc:
                problems.append(exc.message if mid in exc.message else f"成员 {mid}：{exc.message}")
                continue
            base_charts[mid] = ch
            base_profiles[mid] = profile_from_chart(m, ch)
    if problems:
        raise _GroupRefuse("CL4", "；".join(problems))
    return base_charts, base_profiles, cand_charts, cand_profiles, cand_hours, cand_errors


def _build_cl3_member_profile(member: dict, cand_profiles: dict[int, dict], hours: list[int]) -> dict:
    first = cand_profiles[hours[0]]
    snaps = {h: profile_stability_fields(cand_profiles[h]) for h in hours}
    field_order = list(snaps[hours[0]].keys())
    stable_fields = [k for k in field_order if all(snaps[h].get(k) == snaps[hours[0]].get(k) for h in hours)]
    unstable_fields = [k for k in field_order if k not in stable_fields]
    out = copy.deepcopy(first)
    out["birth"] = {
        "y": member["birth"].get("y"), "m": member["birth"].get("m"), "d": member["birth"].get("d"),
        "h": None, "h_input": None, "minute": member["birth"].get("minute"),
        "city": member["birth"].get("city"), "province": member["birth"].get("province"),
        "timezone": member["birth"].get("timezone", "Asia/Shanghai"),
        "timezone_assumed": bool(member["birth"].get("timezone_assumed", True)),
    }
    out["hour_known"] = False
    out["hour_used"] = None
    out["hour_candidates"] = list(hours)
    out["cl3_range"] = True
    out["stable_fields"] = stable_fields
    out["unstable_fields"] = unstable_fields
    out["cl3_stability"] = {
        "hour_dependent": True,
        "stable": len(unstable_fields) == 0,
        "candidate_count": len(hours),
        "stable_fields": stable_fields,
        "unstable_fields": unstable_fields,
        "policy": "全候选一致才保留；不稳定字段置 null；不取候选平均",
    }
    out["cl"] = "CL3"
    reasons = [f"成员 {member['id']}：出生时辰未知（CL3 候选 {', '.join(str(h) for h in hours)}）"]
    for h in hours:
        reasons.extend(cand_profiles[h].get("cl_reasons") or [])
    out["cl_reasons"] = _dedupe(reasons)

    ch = copy.deepcopy(first["chart"])
    ch["status"] = "CL3_range"
    ch["known_pillars_text"] = (ch.get("pillars_text") or [])[:3]
    ch["stable_fields"] = stable_fields
    ch["unstable_fields"] = unstable_fields

    def gated(field_key: str, ch_key: str, default=None):
        return ch.get(ch_key) if field_key in stable_fields else default

    ch["pillars_text"] = gated("pillars_text", "pillars_text", None)
    ch["pillars"] = gated("pillars", "pillars", None)
    ch["day_master"] = gated("day_master", "day_master", None)
    ch["day_element"] = gated("day_element", "day_element", None)
    ch["yongshen"] = gated("yongshen", "yongshen", None)
    ch["neutral"] = gated("neutral", "neutral", None)
    ch["jishen"] = gated("jishen", "jishen", None)
    ch["jishen_excluding_neutral"] = gated("jishen_excluding_neutral", "jishen_excluding_neutral", None)
    ch["primary_wuxings"] = gated("primary_wuxings", "primary_wuxings", None)
    ch["primary_gan"] = gated("primary_gan", "primary_gan", None)
    ch["wangshuai_tag"] = gated("wangshuai_tag", "wangshuai_tag", None)
    ch["is_strong"] = gated("is_strong", "is_strong", None)
    ch["is_weak"] = gated("is_weak", "is_weak", None)
    ch["ten_god_shares"] = gated("ten_god_shares", "ten_god_shares", None)
    ch["element_stance"] = gated("element_stance", "element_stance", None)
    ch["element_supply"] = gated("element_supply", "element_supply", None)
    ch["birth"] = {
        "y": member["birth"].get("y"), "m": member["birth"].get("m"), "d": member["birth"].get("d"),
        "h": None, "minute": member["birth"].get("minute"),
        "city": member["birth"].get("city"), "province": member["birth"].get("province"),
        "timezone": member["birth"].get("timezone", "Asia/Shanghai"),
    }
    up0 = ch.get("upstream") if isinstance(ch.get("upstream"), dict) else {}
    ch["upstream"] = {
        "geju": up0.get("geju") if "geju" in stable_fields else None,
        "ge_status": up0.get("ge_status") if "ge_status" in stable_fields else None,
        "note": "CL3 候选中不稳定字段不采用单一候选值",
    }
    warns = []
    for h in hours:
        warns.extend((cand_profiles[h].get("chart") or {}).get("warnings") or [])
    ch["warnings"] = sorted(set(warns))
    out["chart"] = ch

    six_stable = ("six_scores" in stable_fields and "six_levels" in stable_fields)
    if six_stable:
        six = copy.deepcopy(first.get("six_directions") or {})
        six["cl3_stability"] = {"stable": True, "fields": ["scores", "levels"]}
        out["six_directions"] = six
    else:
        out["six_directions"] = {
            "status": "CL3_unstable",
            "raw": None,
            "scores": None,
            "levels": None,
            "note": "六向分数/等级随候选时辰变化，不进入稳定结论",
        }

    shares_stable = "ten_god_shares" in stable_fields
    if shares_stable and six_stable:
        out["behavior"] = copy.deepcopy(first.get("behavior"))
    else:
        out["behavior"] = {
            "status": "CL3_unstable",
            "note": "十神占比或六向方向随候选时辰变化，行为倾向假设不进入稳定结论。",
            "items": [],
        }

    # 候选观测去重并保留对应 hours
    groups: dict[str, dict] = {}
    for h in hours:
        obs = compact_candidate_observation(cand_profiles[h], hour_known=False, hour_candidates=[h])
        key = json.dumps({k: v for k, v in obs.items() if k != "hours"}, ensure_ascii=False, sort_keys=True)
        if key in groups:
            groups[key]["hours"].append(h)
        else:
            groups[key] = obs
    out["candidates"] = sorted(groups.values(), key=lambda x: tuple(x.get("hours") or []))
    return out


def _cl3_over_limit(
    normalized: dict, meta: dict, cl3_block: dict,
    base_charts: dict, cand_charts: dict[str, dict[int, object]],
) -> dict:
    members_out = {}
    reasons = []
    for m in normalized["members"]:
        mid = m["id"]
        if mid in cand_charts:
            hours = sorted(cand_charts[mid].keys())
            first_ch = cand_charts[mid][hours[0]]
            known = [p["gan"] + p["zhi"] for p in first_ch.pillars[:3]]
            members_out[mid] = {
                "id": mid,
                "name": m.get("name") or mid,
                "sex": first_ch.sex or "未填",
                "hour_known": False,
                "hour_candidates": hours,
                "hour_used": None,
                "cl": "CL3",
                "cl_reasons": [f"成员 {mid}：出生时辰未知（CL3 候选 {', '.join(str(h) for h in hours)}）；候选组合超限，未评估时辰相关规则"],
                "birth": {
                    "y": m["birth"].get("y"), "m": m["birth"].get("m"), "d": m["birth"].get("d"),
                    "h": None, "h_input": None, "minute": None,
                    "city": m["birth"].get("city"), "province": m["birth"].get("province"),
                    "timezone": m["birth"].get("timezone", "Asia/Shanghai"),
                    "timezone_assumed": bool(m["birth"].get("timezone_assumed", True)),
                },
                "cl3_range": True,
                "chart": None,
                "known_pillars_text": known,
                "day_master": None,
                "day_element": None,
                "six_directions": None,
                "reality": copy.deepcopy(m.get("reality") or {}),
                "stability": {"hour_dependent": True, "stable": False, "evaluated": False},
                "unstable_fields": ["all_hour_dependent_rules_not_evaluated"],
            }
            reasons.append(f"成员 {mid}：出生时辰未知（CL3）")
        else:
            prof = profile_from_chart(m, base_charts[mid])
            prof["cl3_over_limit_note"] = "本成员时辰已知，但群组 CL3 超限：仅治理/能力/个体已排盘信息使用；时辰相关群组规则未评估"
            members_out[mid] = prof
            reasons.extend(base_charts[mid].cl_reasons)
    # 仅评估时辰无关规则
    coal = coalition_analysis(normalized["members"], normalized["decision_rules"])
    cap = group_capability(normalized.get("capability"), normalized["members"], normalized.get("project_type", "P1"))
    reasons.append(
        f"CL3 候选组合 {cl3_block['combo_count']} 超过上限 {K.GROUP_CL3_COMBO_LIMIT}："
        "仅运行非时辰依赖规则（治理/能力/基础成员信息）；双人、群体涌现、留一敏感性标记 not_evaluated"
    )
    result = {
        "ok": True,
        "status": "ok",
        "mode": "business_group",
        "evaluation_status": "CL3_over_limit_partial",
        "cl": "CL3",
        "cl_reasons": _dedupe(reasons),
        "members": members_out,
        "pairs": [],
        "pairs_status": "not_evaluated",
        "emergence": {
            "status": "not_evaluated",
            "reason": "CL3 候选组合超限：时辰相关群体结构规则未评估",
            "element_profile": None, "ten_god_profile": None, "role_coverage": None,
            "branch_patterns": None, "friction": None,
        },
        "coalition": coal,
        "group_capability": cap,
        "sensitivity": {
            "status": "not_evaluated",
            "reason": "CL3 候选组合超限：留一敏感性与时辰相关治理退出模拟未评估",
            "by_member": {},
            "sole_source_dependencies": [],
            "governance_deadlock_on_exit": [],
            "threshold_margins": [],
        },
        "cl3": cl3_block,
        "meta": meta,
    }
    result["evidence_ledger"] = build_group_evidence_ledger(result)
    return _with_digest(result)


def analyze_group_partnership(raw_input: dict) -> dict:
    try:
        normalized = validate_group_input(raw_input)
    except GroupValidationError as exc:
        return _refusal(exc.code, exc.message, None, raw=raw_input)

    meta = _base_meta(normalized)
    unknown_ids = _unknown_hour_ids(normalized)

    try:
        base_charts, base_profiles, cand_charts, cand_profiles, cand_hours, cand_errors = \
            _build_charts_and_profiles(normalized)
    except _GroupRefuse as exc:
        return _refusal(exc.code, exc.message, normalized)

    # 用实际可排盘的候选时辰重新计算组合数（若 provider 返回的个别候选失败，避免误判超限）
    combo_count = 1
    for mid in unknown_ids:
        combo_count *= len(cand_hours[mid])

    cl3_block = {
        "triggered": bool(unknown_ids),
        "evaluated": bool(unknown_ids) and combo_count <= K.GROUP_CL3_COMBO_LIMIT,
        "combo_count": combo_count,
        "combo_limit": K.GROUP_CL3_COMBO_LIMIT,
        "unknown_hour_members": unknown_ids,
        "candidate_hours_by_member": {mid: cand_hours[mid] for mid in unknown_ids},
        "candidate_errors": {mid: errs for mid, errs in cand_errors.items() if errs},
        "policy": "未知时辰按 candidate_hours_for 笛卡尔积评估；全候选一致才保留；不做候选平均；不稳定字段置 null 并列入 unstable_sections/fields；跨盘三支候选排除未知时辰成员的时柱。",
    }

    if unknown_ids and combo_count > K.GROUP_CL3_COMBO_LIMIT:
        cl3_block["unstable_sections"] = ["members", "pairs", "emergence", "sensitivity"]
        return _cl3_over_limit(normalized, meta, cl3_block, base_charts, cand_charts)

    member_ids = sorted(m["id"] for m in normalized["members"])
    coal = coalition_analysis(normalized["members"], normalized["decision_rules"])
    cap = group_capability(normalized.get("capability"), normalized["members"], normalized.get("project_type", "P1"))

    friction_basis = "non_hour" if unknown_ids else "full"
    include_hour_by_member = {mid: (mid not in unknown_ids) for mid in member_ids}

    pair_cache: dict[tuple, dict] = {}

    def pairs_for(profiles: dict, charts: dict) -> list[dict]:
        out = []
        for i, j in combinations(member_ids, 2):
            h_i = profiles[i].get("hour_used")
            h_j = profiles[j].get("hour_used")
            key = (i, j, h_i, h_j)
            card = pair_cache.get(key)
            if card is None:
                card = build_pair_card(
                    i, charts[i], profiles[i], j, charts[j], profiles[j], include_hour=True
                )
                pair_cache[key] = card
            out.append(card)
        out.sort(key=lambda x: x["pair_key"])
        return out

    # ---- 单值正常评估（无未知时辰）----
    if not unknown_ids:
        profiles = {mid: base_profiles[mid] for mid in member_ids}
        charts = {mid: base_charts[mid] for mid in member_ids}
        pairs = pairs_for(profiles, charts)
        em = group_emergence(
            profiles, charts, pairs,
            member_ids=member_ids, include_hour_by_member=include_hour_by_member,
            friction_basis=friction_basis,
        )
        loo = leave_one_out(
            normalized["members"], profiles, pairs, em, coal, friction_basis=friction_basis
        )
        cl = _combine_cl([profiles[mid]["cl"] for mid in member_ids])
        result = {
            "ok": True,
            "status": "ok",
            "mode": "business_group",
            "evaluation_status": "evaluated",
            "cl": cl,
            "cl_reasons": _collect_cl_reasons(charts),
            "members": profiles,
            "pairs": pairs,
            "emergence": em,
            "coalition": coal,
            "group_capability": cap,
            "sensitivity": loo,
            "cl3": cl3_block,
            "meta": meta,
        }
        result["evidence_ledger"] = build_group_evidence_ledger(result)
        return _with_digest(result)

    # ---- CL3：枚举候选时辰组合并门控 ----
    combo_list = list(product(*[cand_hours[mid] for mid in unknown_ids]))
    first = None
    pair_unstable: dict[str, set[str]] = {}
    pair_order_fields: dict[str, list[str]] = {}
    section_keys = ["element_profile", "ten_god_profile", "role_coverage", "branch_patterns", "friction"]
    em_unstable: set[str] = set()
    loo_unstable = False
    first_em_snap = None
    first_loo_key = None
    first_pairs_snaps: dict[str, dict] = {}

    for combo in combo_list:
        hour_map = dict(zip(unknown_ids, combo))
        profiles = {
            mid: (cand_profiles[mid][hour_map[mid]] if mid in unknown_ids else base_profiles[mid])
            for mid in member_ids
        }
        charts = {
            mid: (cand_charts[mid][hour_map[mid]] if mid in unknown_ids else base_charts[mid])
            for mid in member_ids
        }
        pairs = pairs_for(profiles, charts)
        em = group_emergence(
            profiles, charts, pairs,
            member_ids=member_ids, include_hour_by_member=include_hour_by_member,
            friction_basis=friction_basis,
        )
        loo = leave_one_out(
            normalized["members"], profiles, pairs, em, coal, friction_basis=friction_basis
        )
        em_snap = emergence_stability_snapshot(em)
        loo_key = json.dumps(loo, ensure_ascii=False, sort_keys=True, default=str)
        pair_snaps = [(p["pair_key"], pair_stability_snapshot(p)) for p in pairs]
        if first is None:
            first = {"profiles": profiles, "pairs": pairs, "em": em, "loo": loo}
            first_em_snap = em_snap
            first_loo_key = loo_key
            for pk, snap in pair_snaps:
                pair_order_fields[pk] = list(snap.keys())
                pair_unstable[pk] = set()
                first_pairs_snaps[pk] = snap
        else:
            for pk, snap in pair_snaps:
                for k in pair_order_fields.get(pk, []):
                    if snap.get(k) != first_pairs_snaps[pk].get(k):
                        pair_unstable[pk].add(k)
            for k in section_keys:
                if em_snap.get(k) != first_em_snap.get(k):
                    em_unstable.add(k)
            if loo_key != first_loo_key:
                loo_unstable = True

    # 组装 CL3 成员画像（共享同一小时候选集合；独立于组合）
    members_out = {}
    member_unstable: dict[str, list[str]] = {}
    for m in normalized["members"]:
        mid = m["id"]
        if mid in unknown_ids:
            prof = _build_cl3_member_profile(m, cand_profiles[mid], cand_hours[mid])
            members_out[mid] = prof
            member_unstable[mid] = list(prof.get("unstable_fields") or [])
        else:
            prof = copy.deepcopy(base_profiles[mid])
            prof["cl3_stability"] = {
                "hour_dependent": False, "stable": True,
                "candidate_count": len(combo_list),
                "note": "该成员时辰已知，个体命盘不随时辰候选变化",
            }
            members_out[mid] = prof

    # pair 门控
    gated_pairs = []
    pair_unstable_out: dict[str, list[str]] = {}
    for p in first["pairs"]:
        pk = p["pair_key"]
        unstable = sorted(pair_unstable.get(pk, set()))
        gated = copy.deepcopy(p)
        stable_fields = [k for k in pair_order_fields.get(pk, []) if k not in unstable]
        for k in unstable:
            if k in ("d1", "d2", "d5", "d9a"):
                gated.setdefault("symmetric", {})[k] = None
            else:
                gated[k] = None
        gated["relations_non_hour"] = copy.deepcopy(p.get("relations_non_hour"))
        gated["vectors_non_hour"] = copy.deepcopy(p.get("vectors_non_hour"))
        gated["stability"] = {
            "stable": len(unstable) == 0,
            "candidate_count": len(combo_list),
            "stable_fields": stable_fields,
            "unstable_fields": unstable,
            "policy": "全候选取值一致才保留；不稳定字段置 null，不取候选平均",
        }
        gated_pairs.append(gated)
        if unstable:
            pair_unstable_out[pk] = unstable
    gated_pairs.sort(key=lambda x: x["pair_key"])

    # emergence 门控
    em_out = copy.deepcopy(first["em"])
    em_status = {}
    for k in section_keys:
        if k in em_unstable:
            em_out[k] = None
            em_status[k] = "unstable_not_evaluated"
        else:
            em_status[k] = "stable"
    em_out["cl3_section_status"] = em_status
    em_out["cl3_note"] = "仅保留全候选一致字段；不稳定分项为 null，不进入稳定结论。"
    # branch_patterns 由已知三柱与已知时辰成员时柱构成，注明排除未知时辰成员时柱
    if em_out.get("branch_patterns"):
        em_out["branch_patterns"]["cl3_note"] = "未知时辰成员的时柱未纳入跨盘三支候选（不猜时柱）"

    # sensitivity 门控
    if loo_unstable:
        sens_out = {
            "status": "not_evaluated",
            "reason": "CL3 候选间留一结果不一致，不进入稳定结论；不取候选平均",
            "by_member": {},
            "sole_source_dependencies": [],
            "governance_deadlock_on_exit": [],
            "threshold_margins": copy.deepcopy((first["loo"] or {}).get("threshold_margins") or []),
            "notes": [
                "门槛边界分析不依赖时辰，可参考；留一敏感性与六向覆盖相关结论已门控。",
            ],
            "rule_version": K.GROUP_RULE_VERSION,
        }
    else:
        sens_out = copy.deepcopy(first["loo"])
        sens_out["cl3_stability"] = {"stable": True, "candidate_count": len(combo_list)}

    unstable_sections = []
    if any(member_unstable.values()):
        unstable_sections.append("members")
    if pair_unstable_out:
        unstable_sections.append("pairs")
    unstable_sections.extend(sorted(em_unstable))
    if loo_unstable:
        unstable_sections.append("sensitivity.leave_one_out")
    cl3_block.update({
        "evaluated": True,
        "unstable_sections": sorted(set(unstable_sections)),
        "unstable_fields": {"members": member_unstable, "pairs": pair_unstable_out},
        "emergence_section_status": em_status,
        "note": "所有结论均来自全候选一致字段；不稳定字段置 null 并明确列出，不做候选平均。",
    })

    reasons = []
    for mid in unknown_ids:
        reasons.append(f"成员 {mid}：出生时辰未知（CL3）；候选时辰 {', '.join(str(h) for h in cand_hours[mid])}")
    reasons.extend(_collect_cl_reasons({mid: base_charts[mid] for mid in member_ids if mid not in unknown_ids}))
    for mid in unknown_ids:
        for h in cand_hours[mid]:
            reasons.extend(cand_profiles[mid][h].get("cl_reasons") or [])
    reasons = _dedupe(reasons)

    meta["candidate_count"] = len(combo_list)
    result = {
        "ok": True,
        "status": "ok",
        "mode": "business_group",
        "evaluation_status": "CL3_range_evaluated",
        "cl": "CL3",
        "cl_reasons": reasons,
        "members": members_out,
        "pairs": gated_pairs,
        "emergence": em_out,
        "coalition": coal,
        "group_capability": cap,
        "sensitivity": sens_out,
        "cl3": cl3_block,
        "meta": meta,
    }
    result["evidence_ledger"] = build_group_evidence_ledger(result)
    return _with_digest(result)