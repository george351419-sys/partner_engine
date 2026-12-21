# -*- coding: utf-8 -*-
"""6.3 L1 规则表：只产出标签与门槛，不产出任何加减分。"""
from __future__ import annotations

from . import constants as K
from .bazi_adapter import Chart
from .ten_gods import KE, KE_BY, SHENG, SHENG_BY

POWERFUL = 0.20


def _cat_elem(chart: Chart, cat: str) -> str:
    de = chart.day_element
    return {"比劫": de, "食伤": SHENG[de], "财": KE[de], "官杀": KE_BY[de], "印": SHENG_BY[de]}[cat]


def l1_labels(chart: Chart) -> list[dict]:
    s = chart.shares
    labels = []

    def add(rid, cond, tag, kind, basis):
        if cond:
            labels.append({"id": rid, "tag": tag, "kind": kind, "basis": basis})

    bi_fav = _cat_elem(chart, "比劫") in chart.yongshen
    bi_bad = _cat_elem(chart, "比劫") in chart.jishen or (s["比劫"] >= K.SHARE_STRONG and s["财"] < K.SHARE_WEAK)
    add("L1-01", bi_fav and s["比劫"] >= POWERFUL, "合伙基因强", "标签", f"比劫为用（{s['比劫']:.2f}）")
    add("L1-02", bi_bad, "合伙基因弱", "标签", f"比劫占比 {s['比劫']:.2f}，财 {s['财']:.2f}")

    three_bad = all(_cat_elem(chart, c) not in chart.yongshen for c in ("财", "官杀", "印"))
    add("L1-03", three_bad, "不宜作股权合伙人", "门槛", "财、官、印三者皆非喜用")

    add("L1-04", chart.is_weak and s["财"] >= K.SHARE_STRONG and s["印"] < K.SHARE_WEAK and s["比劫"] < K.SHARE_WEAK,
        "扛不住大盘（不做大股东）", "标签", f"{chart.tag}，财 {s['财']:.2f}，印比均弱")
    add("L1-05", chart.is_strong and _cat_elem(chart, "财") in chart.jishen and _cat_elem(chart, "官杀") in chart.jishen,
        "有能量无出口（角色导向执行位）", "标签", f"{chart.tag}，财官皆忌")
    add("L1-06", _cat_elem(chart, "食伤") in chart.yongshen and s["食伤"] >= POWERFUL,
        "产品与内容型", "角色画像", f"食伤为用（{s['食伤']:.2f}）")
    add("L1-07", _cat_elem(chart, "财") in chart.yongshen and s["财"] >= POWERFUL,
        "变现与销售型", "角色画像", f"财星为用（{s['财']:.2f}）")
    add("L1-08", _cat_elem(chart, "官杀") in chart.yongshen and (s["食伤"] >= K.SHARE_WEAK or s["印"] >= 0.15),
        "管理与风控型", "角色画像", f"官杀为用且有制（官杀 {s['官杀']:.2f}）")
    add("L1-09", _cat_elem(chart, "印") in chart.yongshen and s["印"] >= POWERFUL,
        "资质与技术型", "角色画像", f"印星为用（{s['印']:.2f}）")
    add("L1-10", _cat_elem(chart, "官杀") in chart.jishen and s["官杀"] >= K.SHARE_STRONG,
        "不宜担法人（生成法人与签字人条件）", "标签", f"官杀为忌且旺（{s['官杀']:.2f}）")
    return labels