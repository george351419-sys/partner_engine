# -*- coding: utf-8 -*-
"""参考分位工具：把 0—100 的盘面分换算成 P0—P100 参考水位。

口径与初筛 intro-ref 一致：固定种子随机构造样本、工程参照，不是人群统计，
不是成功率，也不构成对任何人的评价。R 这类“越低越好”的指标按有利方向
折算（P 越高 = 风险越低），前端 / 报告需注明方向。
"""
from __future__ import annotations


def _quantile_points(ref: dict) -> list[tuple[float, float]]:
    q = (ref or {}).get("quantiles") or {}
    pts = [(float(q[f"P{p}"]), float(p)) for p in range(0, 101, 10) if f"P{p}" in q]
    return pts


def _raw_percentile(value: float, ref: dict) -> float:
    pts = _quantile_points(ref)
    if not pts:
        return 50.0
    value = float(value)
    if value <= pts[0][0]:
        return 0.0
    if value >= pts[-1][0]:
        return 100.0
    for (s0, p0), (s1, p1) in zip(pts, pts[1:]):
        if s0 <= value <= s1:
            return p0 if s1 == s0 else p0 + (p1 - p0) * (value - s0) / (s1 - s0)
    return 50.0


def _band(pct: float) -> tuple[str, int, int]:
    lo = min(90, int(pct // 10) * 10)
    hi = lo + 10
    return f"P{lo}–P{hi}", lo, hi


def score_label(pct: float) -> str:
    if pct >= 80:
        return "相对靠前"
    if pct >= 60:
        return "中等偏上"
    if pct >= 40:
        return "中等"
    if pct >= 20:
        return "中等偏下"
    return "相对靠后"


def score_position(value: float, ref: dict | None, *, higher_is_better: bool = True) -> dict:
    """返回单个分数的参考分位水位；higher_is_better=False 时按有利方向折算。"""
    if not ref or not _quantile_points(ref):
        return {"band": "—", "percentile": None, "label": "参考分布未加载",
                "reference_version": "", "note": "参考分位表缺失"}
    raw_pct = _raw_percentile(float(value), ref)
    pct = raw_pct if higher_is_better else (100.0 - raw_pct)
    pct = round(max(0.0, min(100.0, pct)), 1)
    band, _, _ = _band(pct)
    return {
        "band": band,
        "percentile": pct,
        "label": score_label(pct),
        "direction": "higher_better" if higher_is_better else "lower_better",
        "raw_percentile": round(raw_pct, 1),
        "reference_version": ref.get("version", ""),
        "n": ref.get("n"),
        "mean": ref.get("mean"),
        "sd": ref.get("sd"),
        "note": "参考分位来自固定种子的随机构造样本（工程参照，不是人群统计，也不作结果预测）",
    }


def score_position_range(lo_value: float, hi_value: float, ref: dict | None, *,
                         higher_is_better: bool = True) -> dict:
    """区间分数的参考分位范围（CL3 使用）；两个端点分别换算后取 P 区间。"""
    p1 = score_position(lo_value, ref, higher_is_better=higher_is_better)
    p2 = score_position(hi_value, ref, higher_is_better=higher_is_better)
    if p1.get("percentile") is None or p2.get("percentile") is None:
        return {"band": "—", "percentile_min": None, "percentile_max": None,
                "reference_version": "", "note": "参考分位表缺失"}
    pmin = min(float(p1["percentile"]), float(p2["percentile"]))
    pmax = max(float(p1["percentile"]), float(p2["percentile"]))
    lo_b = min(90, int(pmin // 10) * 10)
    hi_b = min(100, max(lo_b + 10, int(pmax // 10) * 10 + 10))
    return {
        "band": f"P{lo_b}–P{hi_b}",
        "percentile_min": round(pmin, 1),
        "percentile_max": round(pmax, 1),
        "direction": "higher_better" if higher_is_better else "lower_better",
        "reference_version": (ref or {}).get("version", ""),
        "n": (ref or {}).get("n"),
        "note": "参考分位来自固定种子的随机构造样本（工程参照，不是人群统计，也不作结果预测）",
    }
