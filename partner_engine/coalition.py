# -*- coding: utf-8 -*-
"""L4 股东会治理沙盘：加权投票、MWC、阻断联盟、否决玩家（N≤8 精确穷举）。

M0 边界：
- 只支持股东会（body=shareholders）；董事会/类别股/关联回避未实现；
- 二元赞成/反对模型，不建模弃权与法定人数；
- 权重用整数基点，门槛用 fractions.Fraction 精确比较；
- 输出结构性权力，不输出 Banzhaf / Shapley–Shubik，不表示个人能力或价值。
"""
from __future__ import annotations

from fractions import Fraction
from itertools import combinations
from typing import Iterable


def _coalition_sort_key(s: tuple[str, ...]) -> tuple:
    return (len(s), s)


def _subset_list(ids: list[str], r: int) -> list[tuple[str, ...]]:
    return [tuple(sorted(c)) for c in combinations(ids, r)]


def analyze_weighted_rule(
    member_ids: Iterable[str],
    weights_bp: dict[str, int],
    threshold_num: int,
    threshold_den: int,
    threshold_operator: str = "gte",
    veto_members: Iterable[str] | None = None,
    *,
    total_weight_bp: int | None = None,
) -> dict:
    ids = sorted({str(x) for x in member_ids})
    if not ids:
        raise ValueError("member_ids 不能为空")
    if set(weights_bp.keys()) != set(ids):
        raise ValueError("weights_bp 必须覆盖且仅覆盖全部 member_ids")
    for mid in ids:
        w = weights_bp[mid]
        if isinstance(w, bool) or not isinstance(w, int) or w < 0:
            raise ValueError(f"成员 {mid} 权重须为非负整数基点")
    veto = sorted({str(x) for x in (veto_members or [])})
    unknown = [x for x in veto if x not in ids]
    if unknown:
        raise ValueError(f"veto_members 含未知成员：{unknown}")
    if threshold_den <= 0 or threshold_num <= 0 or threshold_num > threshold_den:
        raise ValueError("门槛须满足 0 < num ≤ den")
    if threshold_operator not in ("gt", "gte"):
        raise ValueError("threshold_operator 仅支持 gt/gte")
    natural_total = sum(weights_bp[m] for m in ids)
    total = int(total_weight_bp) if total_weight_bp is not None else natural_total
    if total <= 0:
        raise ValueError("总权重须为正整数")
    threshold = Fraction(int(threshold_num), int(threshold_den))
    veto_set = set(veto)

    def ratio_of(subset: tuple[str, ...] | frozenset[str]) -> Fraction:
        return Fraction(sum(weights_bp[m] for m in subset), total)

    def is_winning(subset: Iterable[str]) -> bool:
        ss = set(subset)
        if not veto_set.issubset(ss):
            return False
        r = ratio_of(ss)
        return r > threshold if threshold_operator == "gt" else r >= threshold

    n = len(ids)
    all_set = set(ids)
    winning: list[tuple[str, ...]] = []
    blocking: list[tuple[str, ...]] = []
    for r in range(1, n + 1):
        for subset in _subset_list(ids, r):
            if is_winning(subset):
                winning.append(subset)
            comp = all_set - set(subset)
            if not is_winning(comp):
                blocking.append(subset)

    mwc: list[tuple[str, ...]] = []
    for subset in winning:
        ss = set(subset)
        minimal = True
        for m in subset:
            if is_winning(ss - {m}):
                minimal = False
                break
        if minimal:
            mwc.append(subset)

    minimal_blocking: list[tuple[str, ...]] = []
    blocking_set = set(blocking)
    for subset in blocking:
        proper_subsets = []
        for r in range(1, len(subset)):
            proper_subsets.extend(combinations(subset, r))
        if not any(tuple(sorted(ps)) in blocking_set for ps in proper_subsets):
            minimal_blocking.append(subset)

    winning.sort(key=_coalition_sort_key)
    blocking.sort(key=_coalition_sort_key)
    mwc.sort(key=_coalition_sort_key)
    minimal_blocking.sort(key=_coalition_sort_key)

    veto_players = [m for m in ids if not is_winning(all_set - {m})]
    mwc_membership = {m: sum(1 for s in mwc if m in s) for m in ids}
    blocking_membership = {m: sum(1 for s in minimal_blocking if m in s) for m in ids}
    deadlock = len(winning) == 0
    effective_unanimity = (not deadlock) and len(mwc) == 1 and len(mwc[0]) == n

    return {
        "member_ids": ids,
        "weights_bp": {m: int(weights_bp[m]) for m in ids},
        "total_weight_bp": total,
        "threshold": {"num": int(threshold_num), "den": int(threshold_den), "operator": threshold_operator},
        "veto_members": veto,
        "winning_coalitions": [list(s) for s in winning],
        "minimal_winning_coalitions": [list(s) for s in mwc],
        "blocking_coalitions": [list(s) for s in blocking],
        "minimal_blocking_coalitions": [list(s) for s in minimal_blocking],
        "veto_players": veto_players,
        "mwc_membership_count": mwc_membership,
        "minimal_blocking_membership_count": blocking_membership,
        "deadlock": deadlock,
        "effective_unanimity": effective_unanimity,
        "model": "二元赞成/反对；未投赞成者不进入赞成联盟；M0 不建模弃权与法定人数",
        "evidence": {
            "winning_count": len(winning),
            "mwc_count": len(mwc),
            "blocking_count": len(blocking),
            "minimal_blocking_count": len(minimal_blocking),
            "veto_rule": "成员 i 是结构性否决玩家 ⇔ 去掉 i 后的全体成员联盟仍不能获胜",
        },
    }


def coalition_analysis(members: list[dict], rules: list[dict]) -> dict:
    ids = sorted(m["id"] for m in members)
    if not rules:
        return {
            "status": "未提供",
            "member_ids": ids,
            "rules": [],
            "notes": [
                "未提供 decision_rules：不计算获胜联盟、阻断联盟或否决玩家。",
                "治理结构需由章程/协议约定；本模块只做结构性推演，不替代法律意见。",
            ],
        }
    out_rules: list[dict] = []
    by_id = {m["id"]: m for m in members}
    for rule in rules:
        field = rule.get("weight_source", "voting_bp")
        weights = {}
        for mid in ids:
            val = (by_id[mid].get("reality") or {}).get(field)
            if val is None:
                raise ValueError(f"决策规则 {rule.get('id')} 缺少成员 {mid} 的 {field}")
            weights[mid] = int(val)
        res = analyze_weighted_rule(
            ids,
            weights,
            rule["threshold_num"],
            rule["threshold_den"],
            rule.get("threshold_operator", "gte"),
            rule.get("veto_members") or [],
        )
        res.update({
            "rule_id": rule.get("id"),
            "topic": rule.get("topic"),
            "body": rule.get("body", "shareholders"),
            "weight_source": field,
        })
        out_rules.append(res)
    return {
        "status": "ok",
        "member_ids": ids,
        "rules": out_rules,
        "power_indices": {"banzhaf": "not_implemented_M0", "shapley_shubik": "not_implemented_M0"},
        "notes": [
            "MWC/阻断联盟/否决玩家是特定表决规则下的结构性权力，不是个人能力、贡献或价值判断。",
            "本模型只覆盖股东会加权表决；董事会席位、类别股、关联回避、弃权与法定人数需独立扩展。",
            "比例为基点整数，门槛按有理数精确比较（如 2/3 不写成 66.7%）。",
        ],
    }