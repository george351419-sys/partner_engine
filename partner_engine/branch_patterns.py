# -*- coding: utf-8 -*-
"""跨成员地支结构扫描（三合/三会/三刑候选）。

边界：
- 只回答「哪些成员的原局地支凑齐了三支」这一结构事实；
- 不判合化成功，不判吉凶，不进入任何计分；
- 三合/三会候选必须跨至少 2 名成员才允许进入群组主结构（由调用方按 cross_person 过滤）；
- 同支/自刑不在本模块处理：自刑属于同盘关系，跨盘同支由 pair 层按 same_chart=False 处理。
"""
from __future__ import annotations

from .ten_gods import SANHE_GROUPS, SANHUI_GROUPS

_PILLAR_ORDER = {"year": 0, "month": 1, "day": 2, "hour": 3}

# 显式有序分支，保证输出确定性
_SANHE_ORDER = {
    "水": ("申", "子", "辰"),
    "木": ("亥", "卯", "未"),
    "火": ("寅", "午", "戌"),
    "金": ("巳", "酉", "丑"),
}
_SANHUI_ORDER = {
    "木": ("寅", "卯", "辰"),
    "火": ("巳", "午", "未"),
    "金": ("申", "酉", "戌"),
    "水": ("亥", "子", "丑"),
}
_SANXING_ORDER = (
    ("寅", "巳", "申"),
    ("丑", "未", "戌"),
)


def _sorted_contributors(by_branch: dict[str, list[dict]], branches: tuple[str, ...]) -> list[dict]:
    out: list[dict] = []
    for b in branches:
        for occ in by_branch.get(b, []):
            out.append({
                "member": str(occ.get("member")),
                "pillar": str(occ.get("pillar")),
                "branch": b,
            })
    out.sort(key=lambda x: (x["member"], _PILLAR_ORDER.get(x["pillar"], 9), x["branch"]))
    return out


def scan_cross_member_patterns(
    occurrences: list[dict],
    *,
    member_stances: dict[str, dict[str, str]] | None = None,
    include_three_punishment: bool = True,
) -> list[dict]:
    """扫描跨成员三支共现候选。

    occurrences: [{"member": "A", "pillar": "year|month|day|hour", "branch": "子"}]
    member_stances: {member_id: {element: "喜用|中性|忌神|未列"}}，由调用方按 Chart 立场提供。
    返回按 pattern_kind/element/branches 确定性排序的候选列表，含 cross_person 标记。
    """
    by_branch: dict[str, list[dict]] = {}
    for occ in occurrences or []:
        if not isinstance(occ, dict):
            continue
        branch = str(occ.get("branch") or "")
        member = str(occ.get("member") or "")
        pillar = str(occ.get("pillar") or "")
        if not branch or not member:
            continue
        by_branch.setdefault(branch, []).append({"member": member, "pillar": pillar})

    stances = member_stances or {}
    results: list[dict] = []

    def add(kind: str, code: str, branches: tuple[str, ...], element: str = "") -> None:
        if not all(b in by_branch for b in branches):
            return
        # 与 ten_gods 常量互相校验，避免两处表漂移
        if code == "SANHE" and not set(branches) <= SANHE_GROUPS[element][0]:
            return
        if code == "SANHUI" and not set(branches) <= SANHUI_GROUPS[element]:
            return
        contributors = _sorted_contributors(by_branch, branches)
        members = sorted({c["member"] for c in contributors})
        cross_person = len(members) >= 2
        if code == "SANXING":
            member_stance = {}
            label = "跨盘三支共现（三刑候选；未判强度）"
            pid = f"PAT-{code}-{''.join(branches)}"
        else:
            member_stance = {
                m: (stances.get(m) or {}).get(element, "未列") for m in members
            }
            unit = "三合" if code == "SANHE" else "三会"
            label = f"跨盘三支共现（{unit}候选；未判成化）"
            pid = f"PAT-{code}-{element}"
        results.append({
            "pattern_id": pid,
            "pattern_kind": "三合候选" if code == "SANHE" else ("三会候选" if code == "SANHUI" else "三刑候选"),
            "pattern_code": code,
            "element": element,
            "branches": list(branches),
            "contributors": contributors,
            "members": members,
            "cross_person": cross_person,
            "transformation": "未判",
            "member_stances": member_stance,
            "evidence_grade": "low",
            "label": label,
        })

    for el, branches in _SANHE_ORDER.items():
        add("三合", "SANHE", branches, el)
    for el, branches in _SANHUI_ORDER.items():
        add("三会", "SANHUI", branches, el)
    if include_three_punishment:
        for branches in _SANXING_ORDER:
            add("三刑", "SANXING", branches, "")

    results.sort(key=lambda x: (x["pattern_code"], x["element"], "".join(x["branches"])))
    return results