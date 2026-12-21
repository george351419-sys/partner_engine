# -*- coding: utf-8 -*-
"""6.2 六向能力信号（规格未给公式：UNSPECIFIED；v0.1 工程近似，参数待校准）。

输入：命盘十神五类占比 + 旺衰 ratio（ratio_share_f_exact）。
输出：六个方向 0—100 分（强 ≥65 / 弱 ≤49 / 中间 其余）。
"""
from __future__ import annotations

from . import constants as K
from .bazi_adapter import Chart

DIRECTIONS = list(K.SIX_DIRECTION_BASELINE.keys())


def six_direction_raw(chart: Chart) -> dict[str, float]:
    s = chart.shares
    pf = chart.wangshuai_meta.get("ratio_share_f_exact")
    pf = float(pf) if isinstance(pf, (int, float)) else 0.5
    pf = max(0.0, min(1.0, pf))
    return {
        "经营与获利": 0.65 * s["财"] + 0.35 * s["食伤"],
        "创意与输出": s["食伤"],
        "决策与管理": 0.60 * s["官杀"] + 0.40 * s["印"],
        "资源与支持": 0.65 * s["印"] + 0.35 * s["比劫"],
        "行动与竞争": 0.60 * s["比劫"] + 0.40 * s["食伤"],
        "风险与承载": 0.45 * pf + 0.35 * (1 - min(1.0, s["官杀"] / 0.40)) + 0.20 * (1 - min(1.0, s["财"] / 0.40)),
    }


def six_direction_scores(chart: Chart) -> dict:
    raw = six_direction_raw(chart)
    scores: dict[str, float] = {}
    levels: dict[str, str] = {}
    for d in DIRECTIONS:
        base = K.SIX_DIRECTION_BASELINE[d]
        slope = K.SIX_DIRECTION_SLOPE[d]
        v = 50.0 + slope * (raw[d] - base)
        v = max(0.0, min(100.0, v))
        score = float(round(v))  # 整数化（四舍五入）
        scores[d] = score
        levels[d] = "强" if score >= K.D9A_STRONG_GE else ("弱" if score <= K.D9A_WEAK_LE else "中间")
    return {
        "raw": {k: round(v, 4) for k, v in raw.items()},
        "scores": scores,
        "levels": levels,
        "note": "六向为 v0.1 工程近似（基线/斜率未校准）",
    }