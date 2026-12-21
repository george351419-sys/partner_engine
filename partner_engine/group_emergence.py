# -*- coding: utf-8 -*-
"""L3 多人群体结构：五行分布、十神功能画像、六向角色覆盖、跨盘三支共现、摩擦网络。

边界：
- 五行/十神只作命理结构象义，不是能力、资源、职位结论；
- 不把多人关系压成未经校准的单一边权/总分；
- 三合/三会只输出跨盘三支共现候选，不判合化成功，不进分数；
- 摩擦网络只做原始关系计数与探索性 friction_cut，不是验证过的组织学断层线。
"""
from __future__ import annotations

import copy
from itertools import combinations

from . import constants as K
from .branch_patterns import scan_cross_member_patterns
from .dimensions_c import chart_char_weights, chart_element_stance
from .six_directions import DIRECTIONS
from .ten_gods import CATEGORIES, ELEMENTS, TG_CATEGORY

PILLAR_NAMES = ("year", "month", "day", "hour")


def element_profile(profiles: dict[str, dict], charts: dict) -> dict:
    ids = sorted(profiles.keys())
    supply: dict[str, dict[str, float]] = {}
    for mid in ids:
        chars = chart_char_weights(charts[mid])
        total = sum(w for _, _, w in chars) or 1.0
        acc = {el: 0.0 for el in ELEMENTS}
        for _, el, w in chars:
            if el in acc:
                acc[el] += w
        supply[mid] = {el: acc[el] / total for el in ELEMENTS}
    elements_out = []
    for el in ELEMENTS:
        vals = [supply[mid][el] for mid in ids]
        stance_members = {"喜用": [], "中性": [], "忌神": [], "未列": []}
        member_stance = {}
        for mid in ids:
            st = chart_element_stance(charts[mid], el)
            member_stance[mid] = st
            stance_members.setdefault(st, []).append(mid)
        mean = round(sum(vals) / len(vals), 4) if vals else 0.0
        elements_out.append({
            "element": el,
            "member_supply": {mid: round(supply[mid][el], 4) for mid in ids},
            "supply_mean_aux": mean,
            "supply_min": round(min(vals), 4) if vals else 0.0,
            "supply_max": round(max(vals), 4) if vals else 0.0,
            "supply_spread": round(max(vals) - min(vals), 4) if vals else 0.0,
            "member_stance": member_stance,
            "stance_counts": {k: len(v) for k, v in stance_members.items()},
            "stance_members": stance_members,
        })
    return {
        "member_ids": ids,
        "elements": elements_out,
        "notes": [
            "五行仅作命理结构特征与关系象义，不是可转移资源、团队能力或科学验证的互补。",
            "中性单列（chart_element_stance：喜用优先、其次中性、其次忌神、否则未列）。",
            "均值仅为辅助；成员分布、极差与逐人明细优先于均值。",
        ],
    }


def ten_god_profile(profiles: dict[str, dict]) -> dict:
    ids = sorted(profiles.keys())
    member_cat: dict[str, dict[str, float]] = {}
    for mid in ids:
        shares = (profiles[mid].get("chart") or {}).get("ten_god_shares") or {}
        acc = {c: 0.0 for c in CATEGORIES}
        for god, v in shares.items():
            cat = TG_CATEGORY.get(god, god if god in acc else None)
            if cat in acc:
                acc[cat] += float(v)
        member_cat[mid] = {c: round(acc[c], 4) for c in CATEGORIES}
    dominant = {}
    for mid in ids:
        cats = member_cat[mid]
        dominant[mid] = max(CATEGORIES, key=lambda c: (cats.get(c, 0.0), -CATEGORIES.index(c)))
    hypotheses = [
        {"category": "官杀", "hypothesis": "对规则、责任、约束和压力的象义关注", "forbidden_inference": "天生适合 CEO/管理者"},
        {"category": "财", "hypothesis": "对资源、交换、经营议题的象义关注", "forbidden_inference": "一定会赚钱、擅长销售"},
        {"category": "印", "hypothesis": "对学习、知识、支持、制度资源的象义关注", "forbidden_inference": "一定有学历、善于培养人"},
        {"category": "食伤", "hypothesis": "对表达、产出、创意、方法的象义关注", "forbidden_inference": "一定有创造力或执行力"},
        {"category": "比劫", "hypothesis": "对同类协作、竞争、边界与资源分配的象义关注", "forbidden_inference": "一定争权、一定不适合合伙"},
    ]
    return {
        "member_ids": ids,
        "categories": list(CATEGORIES),
        "member_category_shares": member_cat,
        "dominant_category_by_member": dominant,
        "interview_hypotheses": hypotheses,
        "notes": [
            "十神占比只用于形成访谈/试岗假设，不是能力评估或职位任命依据。",
            "实际角色覆盖以履历、作品、试岗、绩效和团队反馈为准。",
        ],
    }


def role_coverage(profiles: dict[str, dict], member_ids: list[str] | None = None) -> dict:
    ids = sorted(member_ids if member_ids is not None else profiles.keys())
    directions_out = []
    counts = {"single_source": 0, "multi_source": 0, "gap": 0, "mixed_or_unverified": 0}
    for d in DIRECTIONS:
        levels = {}
        for mid in ids:
            lv = ((profiles.get(mid) or {}).get("six_directions") or {}).get("levels", {}).get(d)
            levels[mid] = lv if lv in ("强", "中间", "弱") else "未知"
        strong = [m for m in ids if levels[m] == "强"]
        middle = [m for m in ids if levels[m] == "中间"]
        weak = [m for m in ids if levels[m] == "弱"]
        unknown = [m for m in ids if levels[m] == "未知"]
        if len(strong) >= 2:
            state = "multi_source"
        elif len(strong) == 1:
            state = "single_source"
        elif not strong and weak and len(weak) == len(ids):
            state = "gap"
        else:
            state = "mixed_or_unverified"
        counts[state] += 1
        directions_out.append({
            "direction": d,
            "levels": levels,
            "strong_members": strong,
            "middle_members": middle,
            "weak_members": weak,
            "unknown_members": unknown,
            "state": state,
            "reality_evidence_status": "未核验",
            "current_owner": None,
            "backup": None,
            "current_owner_note": "M0 不将现实职位/命理信号自动映射为六向能力；请结合 group_capability 人工核验",
        })
    return {
        "member_ids": ids,
        "directions": directions_out,
        "state_counts": counts,
        "notes": [
            "六向为既有六向口径（强/中间/弱），本模块只做盘面候选信号覆盖，不代表现实能力。",
            "state：single_source 单人强信号 / multi_source 多人强信号 / gap 全员弱信号 / mixed_or_unverified 无强信号但非全弱。",
            "现实能力证据状态、主责与备份人需结合 L5 履历、试岗与绩效另行确认。",
        ],
    }


def build_cross_branch_patterns(
    profiles: dict[str, dict], charts: dict,
    include_hour_by_member: dict[str, bool] | None = None,
) -> dict:
    ids = sorted(profiles.keys())
    inc_map = {mid: bool((include_hour_by_member or {}).get(mid, True)) for mid in ids}
    occurrences = []
    for mid in ids:
        chart = charts[mid]
        for idx, pname in enumerate(PILLAR_NAMES):
            if pname == "hour" and not inc_map.get(mid, True):
                continue
            occurrences.append({"member": mid, "pillar": pname, "branch": chart.pillars[idx]["zhi"]})
    stances = {
        mid: {e: chart_element_stance(charts[mid], e) for e in ELEMENTS}
        for mid in ids
    }
    allp = scan_cross_member_patterns(occurrences, member_stances=stances, include_three_punishment=True)
    cross = [p for p in allp if p.get("cross_person")]
    excluded = [p for p in allp if not p.get("cross_person")]
    return {
        "patterns": cross,
        "excluded_single_person_count": len(excluded),
        "excluded_single_person_pattern_ids": sorted(p["pattern_id"] for p in excluded),
        "hour_pillars_included": inc_map,
        "notes": [
            "三合/三会成为候选必须跨至少 2 名成员；单人原局成局不进入群组主结构。",
            "只称跨盘三支共现候选，不判合化成功；transformation 固定为「未判」。",
            "三刑只作三支共现候选；同支/自刑不在跨盘处理，子卯刑留在双人 pair 关系层。",
            "跨盘三支候选不进入任何 0—100 分数。",
        ],
        "rule_version": K.GROUP_RULE_VERSION,
    }


def friction_summary(pairs: list[dict], member_ids: list[str], *, basis: str = "full") -> dict:
    ids = sorted(member_ids)
    vec_key = "vectors" if basis == "full" else "vectors_non_hour"
    edges = []
    incident = {m: 0 for m in ids}
    total = 0
    for pair in sorted(pairs, key=lambda x: x.get("pair_key", "")):
        v = pair.get(vec_key) or {}
        tt = int(v.get("tension_total") or 0)
        a, b = sorted(pair.get("pair") or [])
        edges.append({
            "pair": [a, b],
            "tension_total": tt,
            "tension_counts": copy.deepcopy(v.get("tension_counts") or {}),
            "complement_total": int(v.get("complement_total") or 0),
            "complement_counts": copy.deepcopy(v.get("complement_counts") or {}),
        })
        incident[a] = incident.get(a, 0) + tt
        incident[b] = incident.get(b, 0) + tt
        total += tt
    n_pairs = len(edges)
    density = round(total / n_pairs, 4) if n_pairs else 0.0
    cut = _exploratory_friction_cut(ids, edges, total)
    return {
        "basis": basis,
        "member_ids": ids,
        "pair_count": n_pairs,
        "total_tension": total,
        "tension_density": density,
        "edges": edges,
        "incident_tension": incident,
        "friction_cut": cut,
        "notes": [
            "张力边 = 原始负性关系条数（六冲/局部刑/子卯刑/六害/相破/天干相冲相克等），不按权重相加、未校准。",
            "不生成「高/中/低冲突」确定性结论；张力求数仅作探索性可视化。",
            "friction_cut 为工程探索指标，不是经验证的组织学断层线（faultline）指标。",
        ],
        "rule_version": K.GROUP_RULE_VERSION,
    }


def _exploratory_friction_cut(ids: list[str], edges: list[dict], total: int) -> dict:
    n = len(ids)
    base = {
        "metric": "exploratory_friction_cut",
        "method": "exhaustive_canonical_bipartition_N_le_8",
        "partition": None,
        "cross_tension": 0,
        "within_tension": 0,
        "cross_minus_within": 0,
        "normalized_score": 0.0,
        "has_singleton": False,
        "threshold_status": "uncalibrated_exploratory",
        "note": "跨组摩擦计数高、组内低的探索性二分；不是成熟断层线指标，不做高/中/低确定性判断。",
    }
    if n < 2 or total <= 0:
        base["status"] = "无可用张力边"
        return base
    first = ids[0]
    rest = ids[1:]
    best = None
    # 固定 first 在左组，消除镜像重复
    for mask in range(1 << len(rest)):
        left = [first] + [rest[i] for i in range(len(rest)) if (mask >> i) & 1]
        left_set = set(left)
        right = [m for m in ids if m not in left_set]
        if not right:
            continue
        cross = 0
        for e in edges:
            a, b = e["pair"]
            if (a in left_set) != (b in left_set):
                cross += e["tension_total"]
        within = total - cross
        diff = cross - within
        key = (-diff, -cross, tuple(left), tuple(right))
        if best is None or key < best[0]:
            best = (key, sorted(left), sorted(right), cross, within, diff)
    if best is None:
        base["status"] = "无可用二分"
        return base
    _, left, right, cross, within, diff = best
    base.update({
        "status": "ok",
        "partition": [left, right],
        "cross_tension": cross,
        "within_tension": within,
        "cross_minus_within": diff,
        "normalized_score": round(diff / total, 4),
        "has_singleton": len(left) == 1 or len(right) == 1,
    })
    return base


def group_emergence(
    profiles: dict[str, dict],
    charts: dict,
    pairs: list[dict],
    *,
    member_ids: list[str] | None = None,
    include_hour_by_member: dict[str, bool] | None = None,
    friction_basis: str = "full",
) -> dict:
    ids = sorted(member_ids if member_ids is not None else profiles.keys())
    sub_profiles = {mid: profiles[mid] for mid in ids}
    sub_charts = {mid: charts[mid] for mid in ids}
    return {
        "element_profile": element_profile(sub_profiles, sub_charts),
        "ten_god_profile": ten_god_profile(sub_profiles),
        "role_coverage": role_coverage(sub_profiles, ids),
        "branch_patterns": build_cross_branch_patterns(
            sub_profiles, sub_charts, include_hour_by_member=include_hour_by_member
        ),
        "friction": friction_summary(pairs, ids, basis=friction_basis),
    }


# 供敏感性/CL3 使用的稳定性快照
def emergence_stability_snapshot(em: dict) -> dict:
    ec = em.get("element_profile") or {}
    rc = em.get("role_coverage") or {}
    bp = em.get("branch_patterns") or {}
    fr = em.get("friction") or {}
    return {
        "element_profile": copy.deepcopy(ec),
        "ten_god_profile": copy.deepcopy(em.get("ten_god_profile")),
        "role_coverage": copy.deepcopy(rc),
        "branch_patterns": copy.deepcopy(bp),
        "friction": copy.deepcopy(fr),
    }