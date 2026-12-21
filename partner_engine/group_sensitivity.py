# -*- coding: utf-8 -*-
"""敏感性分析：留一模拟、治理退出/僵局变化、摩擦切分变化、门槛边界。

边界：只提示单点依赖与备份缺口，不写「某成员不可替代」「可裁掉」等价值判断。
"""
from __future__ import annotations

import copy
from fractions import Fraction
from itertools import combinations

from . import constants as K
from .coalition import analyze_weighted_rule
from .group_emergence import friction_summary, role_coverage


def _frac_dict(f: Fraction) -> dict:
    return {"num": f.numerator, "den": f.denominator, "value": round(float(f), 6)}


def _threshold_margins(rule: dict) -> dict:
    ids = rule.get("member_ids") or []
    weights = rule.get("weights_bp") or {}
    total = int(rule.get("total_weight_bp") or sum(weights.values()) or 1)
    winning = {tuple(sorted(s)) for s in rule.get("winning_coalitions") or []}
    win_fracs = []
    lose_fracs = []
    for r in range(1, len(ids) + 1):
        for sub in combinations(ids, r):
            f = Fraction(sum(weights[m] for m in sub), total)
            if tuple(sorted(sub)) in winning:
                win_fracs.append(f)
            else:
                lose_fracs.append(f)
    return {
        "threshold": rule.get("threshold"),
        "min_winning_ratio": _frac_dict(min(win_fracs)) if win_fracs else None,
        "max_losing_ratio": _frac_dict(max(lose_fracs)) if lose_fracs else None,
        "winning_coalition_count": len(win_fracs),
        "losing_nonempty_subset_count": len(lose_fracs),
        "note": "门槛边界只展示该规则下的最小获胜比例与最大未获胜比例；不改变规则本身。",
    }


def _pattern_survives_without(pattern: dict, removed: str) -> bool:
    """移除成员后，剩余成员是否仍能覆盖该跨盘候选的全部三支（且仍为跨人结构）。"""
    branch_members: dict[str, set[str]] = {}
    for c in pattern.get("contributors") or []:
        mid = c.get("member")
        if mid == removed or mid is None:
            continue
        branch_members.setdefault(c.get("branch"), set()).add(mid)
    branches = set(pattern.get("branches") or [])
    if not branches <= set(branch_members):
        return False
    remain_members: set[str] = set()
    for mids in branch_members.values():
        remain_members |= mids
    return len(remain_members) >= 2


def leave_one_out(
    members: list[dict],
    profiles: dict[str, dict],
    pairs: list[dict],
    emergence: dict,
    coalition: dict,
    *,
    friction_basis: str = "full",
) -> dict:
    ids = sorted(m["id"] for m in members)
    patterns = copy.deepcopy((emergence.get("branch_patterns") or {}).get("patterns") or [])
    role_before = (emergence.get("role_coverage") or {})
    before_by_dir = {d["direction"]: d for d in role_before.get("directions") or []}
    rules = (coalition or {}).get("rules") or []
    by_member: dict[str, dict] = {}
    sole_source_summary: list[dict] = []
    deadlock_summary: list[dict] = []

    for removed in ids:
        remaining = [m for m in ids if m != removed]
        role_after = role_coverage(profiles, remaining)
        after_by_dir = {d["direction"]: d for d in role_after.get("directions") or []}
        sole_source_dirs = []
        newly_gap = []
        newly_single = []
        for dname, before in before_by_dir.items():
            after = after_by_dir.get(dname) or {}
            if removed in (before.get("strong_members") or []) and after.get("state") == "gap":
                sole_source_dirs.append(dname)
                sole_source_summary.append({"member": removed, "direction": dname})
            if before.get("state") != "gap" and after.get("state") == "gap":
                newly_gap.append(dname)
            if before.get("state") == "multi_source" and after.get("state") == "single_source":
                newly_single.append(dname)
        remaining_pairs = [p for p in pairs if set(p.get("pair") or []) <= set(remaining)]
        friction_after = friction_summary(remaining_pairs, remaining, basis=friction_basis)
        patterns_lost = [
            {"pattern_id": p.get("pattern_id"), "members": p.get("members"), "label": p.get("label")}
            for p in patterns
            if removed in (p.get("members") or []) and not _pattern_survives_without(p, removed)
        ]
        gov_after = []
        for rule in rules:
            w_sub = {m: rule["weights_bp"][m] for m in remaining}
            veto_sub = [m for m in (rule.get("veto_members") or []) if m in remaining]
            after = analyze_weighted_rule(
                remaining,
                w_sub,
                rule["threshold"]["num"],
                rule["threshold"]["den"],
                rule["threshold"]["operator"],
                veto_sub,
                total_weight_bp=rule.get("total_weight_bp", 10000),
            )
            becomes_deadlock = (not rule.get("deadlock")) and after["deadlock"]
            gov_after.append({
                "rule_id": rule.get("rule_id"),
                "topic": rule.get("topic"),
                "was_deadlock": bool(rule.get("deadlock")),
                "after_deadlock": after["deadlock"],
                "decision_becomes_deadlock": becomes_deadlock,
                "winning_coalitions_after_count": len(after["winning_coalitions"]),
                "minimal_winning_coalitions_after": after["minimal_winning_coalitions"],
                "veto_players_after": after["veto_players"],
                "removed_member_was_veto_player": removed in (rule.get("veto_players") or []),
                "model_note": "不重分配权重、不调整门槛或章程；移除者不再参与表决且其显性否决权同时移除",
            })
            if becomes_deadlock:
                deadlock_summary.append({"member": removed, "rule_id": rule.get("rule_id"), "topic": rule.get("topic")})
        single_after = [
            {"direction": d["direction"], "strong_member": (d.get("strong_members") or [None])[0]}
            for d in role_after.get("directions") or [] if d.get("state") == "single_source"
        ]
        by_member[removed] = {
            "removed_member": removed,
            "remaining_members": remaining,
            "remaining_pair_count": len(remaining_pairs),
            "patterns_lost": patterns_lost,
            "patterns_lost_count": len(patterns_lost),
            "single_source_directions_after": single_after,
            "sole_source_dependencies": sole_source_dirs,
            "newly_gap_directions": newly_gap,
            "newly_single_source_directions": newly_single,
            "role_coverage_after": role_after,
            "friction_after": friction_after,
            "governance_after": gov_after,
            "note": "留一模拟仅提示单点/备份缺口；不表示成员可裁掉、可替代或价值排序。",
        }

    threshold_margins = []
    for rule in rules:
        threshold_margins.append({
            "rule_id": rule.get("rule_id"), "topic": rule.get("topic"),
            **_threshold_margins(rule),
        })

    return {
        "member_ids": ids,
        "by_member": by_member,
        "sole_source_dependencies": sole_source_summary,
        "governance_deadlock_on_exit": deadlock_summary,
        "threshold_margins": threshold_margins,
        "notes": [
            "留一重算六向覆盖、跨盘三支候选、摩擦切分与治理联盟；结果只用于识别单点依赖与备份缺口。",
            "治理退出模拟保持原权重与门槛不变，不模拟股权回购、转让、重新分配或章程修订。",
            "不把成员描述为唯一不可缺少；人员决策需结合现实能力、合同与治理程序。",
        ],
        "rule_version": K.GROUP_RULE_VERSION,
    }