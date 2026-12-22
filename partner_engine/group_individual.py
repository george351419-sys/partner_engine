# -*- coding: utf-8 -*-
"""L1 个体命盘节点：独立排盘、喜忌立场、六向与时辰候选观测。

边界：群组模式不输出 l1_labels（不宜作股权合伙人/法人等双人门槛标签），
不计算大运，不把现实职位/股权输入命盘算法。
"""
from __future__ import annotations

import copy
from typing import Any

from .bazi_adapter import Chart, build_chart, chart_for_hour
from .behavior_profile import behavior_tendencies
from .dimensions_c import chart_element_stance
from .six_directions import six_direction_scores
from .ten_gods import ELEMENTS


def member_person(member: dict) -> dict:
    birth = copy.deepcopy(member.get("birth") or {})
    # 归一化元字段不传入排盘 core
    for k in ("timezone", "timezone_assumed"):
        birth.pop(k, None)
    return {
        "name": member.get("name") or member.get("id"),
        "sex": member.get("sex"),
        "birth": birth,
    }


def build_member_chart(member: dict, as_of_year: int = 2026, hour_override: int | None = None) -> Chart:
    return build_chart(
        member_person(member),
        as_of_year=as_of_year,
        hour_override=hour_override,
        skip_dayun=True,
        require_sex=False,
    )


def build_member_chart_for_hour(member: dict, hour: int, as_of_year: int = 2026) -> Chart:
    return chart_for_hour(
        member_person(member),
        hour,
        as_of_year=as_of_year,
        skip_dayun=True,
        require_sex=False,
    )


def profile_from_chart(member: dict, chart: Chart, *, hour_override: int | None = None) -> dict:
    six = six_direction_scores(chart)
    behavior = behavior_tendencies(chart, six)
    jishen_excl_neutral = [e for e in chart.jishen if e not in chart.neutral]
    birth_meta = {
        "y": member["birth"].get("y"), "m": member["birth"].get("m"), "d": member["birth"].get("d"),
        "h": (chart.birth.get("h") if hour_override is None else hour_override),
        "h_input": member["birth"].get("h"), "minute": member["birth"].get("minute"),
        "city": member["birth"].get("city"), "province": member["birth"].get("province"),
        "timezone": member["birth"].get("timezone", "Asia/Shanghai"),
        "timezone_assumed": bool(member["birth"].get("timezone_assumed", True)),
    }
    return {
        "id": member["id"],
        "name": member.get("name") or member["id"],
        "sex": chart.sex or "未填",
        "birth": birth_meta,
        "hour_known": member["birth"].get("h") is not None,
        "hour_used": chart.birth.get("h") if hour_override is None else hour_override,
        "cl3_range": False,
        "chart": {
            "pillars": [dict(p) for p in chart.pillars],
            "pillars_text": [p["gan"] + p["zhi"] for p in chart.pillars],
            "day_master": chart.day_gan,
            "day_element": chart.day_element,
            "yongshen": list(chart.yongshen),
            "neutral": list(chart.neutral),
            # 保留上游 jishen 口径（disliked ∪ neutral），群组新规则请用 jishen_excluding_neutral / chart_element_stance
            "jishen": list(chart.jishen),
            "jishen_excluding_neutral": jishen_excl_neutral,
            "primary_wuxings": list(chart.primary_wuxings),
            "primary_gan": chart.primary_gan,
            "wangshuai_tag": chart.tag,
            "is_strong": bool(chart.is_strong),
            "is_weak": bool(chart.is_weak),
            "ten_god_shares": {k: round(v, 4) for k, v in chart.shares.items()},
            "element_stance": {e: chart_element_stance(chart, e) for e in ELEMENTS},
            "element_supply": _element_supply(chart),
            "birth": dict(chart.birth),
            "upstream": copy.deepcopy(chart.upstream),
            "warnings": list(chart.warnings),
        },
        "six_directions": copy.deepcopy(six),
        "behavior": behavior,
        "reality": copy.deepcopy(member.get("reality") or {}),
        "cl": chart.cl,
        "cl_reasons": list(chart.cl_reasons),
    }


def _element_supply(chart: Chart) -> dict:
    from .dimensions_c import chart_char_weights
    from .ten_gods import ELEMENTS
    chars = chart_char_weights(chart)
    total = sum(w for _, _, w in chars) or 1.0
    acc = {e: 0.0 for e in ELEMENTS}
    for _, el, w in chars:
        if el in acc:
            acc[el] += w
    return {e: round(acc[e] / total, 4) for e in ELEMENTS}


def profile_stability_fields(profile: dict) -> dict:
    """CL3 候选间比较字段（不包含现实字段与时辰元数据）。"""
    ch = profile.get("chart") or {}
    six = profile.get("six_directions") or {}
    up = ch.get("upstream") or {}
    return {
        "pillars": ch.get("pillars"),
        "pillars_text": ch.get("pillars_text"),
        "day_master": ch.get("day_master"),
        "day_element": ch.get("day_element"),
        "yongshen": ch.get("yongshen"),
        "neutral": ch.get("neutral"),
        "jishen": ch.get("jishen"),
        "jishen_excluding_neutral": ch.get("jishen_excluding_neutral"),
        "primary_wuxings": ch.get("primary_wuxings"),
        "primary_gan": ch.get("primary_gan"),
        "wangshuai_tag": ch.get("wangshuai_tag"),
        "is_strong": ch.get("is_strong"),
        "is_weak": ch.get("is_weak"),
        "ten_god_shares": ch.get("ten_god_shares"),
        "element_stance": ch.get("element_stance"),
        "element_supply": ch.get("element_supply"),
        "six_scores": six.get("scores"),
        "six_levels": six.get("levels"),
        "geju": up.get("geju"),
        "ge_status": up.get("ge_status"),
    }


def compact_candidate_observation(profile: dict, *, hour_known: bool, hour_candidates: list[int]) -> dict:
    ch = profile.get("chart") or {}
    obs = {
        "hours": sorted(hour_candidates),
        "pillars_text": ch.get("pillars_text"),
        "yongshen": ch.get("yongshen"),
        "neutral": ch.get("neutral"),
        "jishen_excluding_neutral": ch.get("jishen_excluding_neutral"),
        "element_stance": ch.get("element_stance"),
        "wangshuai_tag": ch.get("wangshuai_tag"),
        "ten_god_shares": ch.get("ten_god_shares"),
        "six_scores": (profile.get("six_directions") or {}).get("scores"),
        "six_levels": (profile.get("six_directions") or {}).get("levels"),
        "cl": profile.get("cl"),
        "cl_reasons": profile.get("cl_reasons"),
    }
    return copy.deepcopy(obs)