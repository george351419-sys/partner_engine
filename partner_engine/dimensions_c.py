# -*- coding: utf-8 -*-
"""C 六维：D1 日主关系、D2 十神权力矩阵、D3 五行供需、D4 刑冲合害、D5 日支十神、D9a 六向互补。"""
from __future__ import annotations

from . import constants as K
from .bazi_adapter import Chart, compute_shares
from .ten_gods import (
    HIDDEN_STEMS, STEM_ELEMENT, BRANCH_ELEMENT, SHENG, KE, KE_BY, ELEMENTS,
    dm_relation, branch_relation, stem_relation, tg_cat, GAN_WUHE,
)
from .six_directions import six_direction_scores, DIRECTIONS


def _r1(x: float) -> float:
    return round(float(x) + 0.0, 1)


# ---------------------------------------------------------------------------
# D1 日主关系
# ---------------------------------------------------------------------------
def d1_pair(a: Chart, b: Chart, *, neutral_separate: bool = False, include_wuhe: bool = False) -> dict:
    ga, gb = a.day_gan, b.day_gan
    ea, eb = a.day_element, b.day_element
    rel = dm_relation(ga, gb)
    wuhe = bool(include_wuhe and ga != gb and frozenset((ga, gb)) in GAN_WUHE)
    wuhe_el = {"甲己": "土", "乙庚": "金", "丙辛": "水", "丁壬": "木", "戊癸": "火"}.get("".join(
        x for x in "甲乙丙丁戊己庚辛壬癸" if x in (ga, gb)), "")
    if rel == "同气":
        sub = "同气_比肩" if ga == gb else "同气_劫财"
        s = K.D1_SCORES[sub]
        desc = "同气（比肩）" if ga == gb else "同气（劫财）"
    elif rel in ("a生b", "b生a"):
        sub = "相生"
        s = K.D1_SCORES["相生"]
        desc = f"相生（{ga}→{gb}）" if rel == "a生b" else f"相生（{gb}→{ga}）"
    else:
        sub = "五合" if wuhe else "相克"
        if rel == "a克b":       # A 克 B，B 为被克方，克方 A
            victim, controller = b, a
            desc = (f"日主五合（{ga}{gb}合{wuhe_el}，合中带克；{gb}为被克方）" if wuhe
                    else f"相克（{ga}克{gb}，{gb}为被克方）")
        else:
            victim, controller = a, b
            desc = (f"日主五合（{gb}{ga}合{wuhe_el}，合中带克；{ga}为被克方）" if wuhe
                    else f"相克（{gb}克{ga}，{ga}为被克方）")
        ce = controller.day_element
        if ce in victim.yongshen:
            s = K.D1_WUHE_YONGSHEN_SCORE if wuhe else K.D1_KE_YONGSHEN_SCORE
            desc += f"；被克方以克方{ce}为用神"
        elif neutral_separate and ce in victim.neutral:
            # 群组口径：中性单列，不并入忌神；旧双人调用保持 default False 兼容
            s = K.D1_WUHE_SCORE if wuhe else K.D1_SCORES["相克"]
            desc += f"；被克方以克方{ce}为中性（单列，不并入忌神）"
        elif ce in victim.jishen:
            s = K.D1_WUHE_JISHEN_SCORE if wuhe else K.D1_KE_JISHEN_SCORE
            desc += f"；被克方以克方{ce}为忌神"
        else:
            s = K.D1_WUHE_SCORE if wuhe else K.D1_SCORES["相克"]
    out = {"key": "D1", "name": "日主关系", "score": _r1(s), "subtype": sub,
           "detail": desc, "label": "日主"}
    if include_wuhe:
        out["wuhe"] = wuhe
    return out


# ---------------------------------------------------------------------------
# D2 十神权力矩阵
# ---------------------------------------------------------------------------
D2_GOVERNANCE = {
    "共生": "建议：明确共同决策事项与各自分工边界，避免职责重叠；重大分歧预设裁决路径。",
    "金字塔": "建议：制度化的授权与汇报关系写进协议，明确最终决策人与否决范围。",
    "依附": "建议：明确依附方的基本权益与退出保障，避免依附关系被任意变更。",
    "散沙": "建议：先补共同目标与分工机制，再谈合伙；可先以短周期小范围试合作。",
    "双头": "建议：设置清晰的最终决策人或一致同意事项清单，避免双重主导。",
}


def d2_power(a: Chart, b: Chart) -> dict:
    """规格 7.3 五型。双头/共生无法仅由日干五行单向生克得到，按原局三柱（年/月/日，
    不含时柱）的主导十神占比近似判定；因此 D2 不随时辰候选变化（符合 9.8 影响矩阵）。"""
    th = K.D2_DOMINANT_THRESHOLD
    sa = compute_shares(a.pillars[:3], a.day_gan)
    sb = compute_shares(b.pillars[:3], b.day_gan)
    if sa["官杀"] >= th and sb["官杀"] >= th:
        typ = "双头"
        why = f"原局三柱官杀占比均 ≥ {th:.0%}（{sa['官杀']:.2f} / {sb['官杀']:.2f}）"
    elif sa["财"] >= th and sb["财"] >= th:
        typ = "共生"
        why = f"原局三柱财占比均 ≥ {th:.0%}（{sa['财']:.2f} / {sb['财']:.2f}）"
    else:
        rel = dm_relation(a.day_gan, b.day_gan)
        if rel in ("a克b", "b克a"):
            typ, why = "金字塔", f"日主相克（{a.day_gan}—{b.day_gan}）→ 金字塔"
        elif rel in ("a生b", "b生a"):
            typ, why = "依附", f"日主相生（{a.day_gan}—{b.day_gan}）→ 依附"
        else:
            typ, why = "散沙", f"日主同气（{a.day_gan}—{b.day_gan}）→ 散沙"
    return {
        "key": "D2", "name": "十神权力矩阵", "score": float(K.D2_SCORES[typ]), "subtype": typ,
        "detail": why, "label": typ, "governance": D2_GOVERNANCE[typ],
        "note": "D2 五型分值为实现自定（规格未给分值）；双头/共生按原局三柱主导十神近似",
    }


# ---------------------------------------------------------------------------
# D3 五行供需
# ---------------------------------------------------------------------------
def _chart_char_weights(chart: Chart) -> list[tuple[str, str, float]]:
    """返回 [(位置, 五行, 权重)]，权重已按 D3 位置权重与藏干 0.6/0.3/0.1 折入。"""
    P = chart.pillars
    out: list[tuple[str, str, float]] = []
    layout = [
        ("year_gan", P[0]["gan"], 0), ("year_zhi", P[0]["zhi"], 1),
        ("month_gan", P[1]["gan"], 0), ("month_zhi", P[1]["zhi"], 1),
        ("day_gan", P[2]["gan"], 0), ("day_zhi", P[2]["zhi"], 1),
        ("hour_gan", P[3]["gan"], 0), ("hour_zhi", P[3]["zhi"], 1),
    ]
    for pos, ch, is_zhi in layout:
        pw = K.D3_POSITION_WEIGHTS[pos]
        if not is_zhi:
            out.append((pos, STEM_ELEMENT[ch], pw))
        else:
            hs = HIDDEN_STEMS[ch]
            for k, hgan in enumerate(hs):
                out.append((pos, STEM_ELEMENT[hgan], pw * K.D3_HIDDEN_WEIGHTS[k]))
    return out


def chart_char_weights(chart: Chart) -> list[tuple[str, str, float]]:
    """公开位置权重明细：[(位置, 五行, 权重)]，供群组逐元素明细复用。"""
    return _chart_char_weights(chart)


ELEMENT_BASELINE = 0.2  # 五行均匀分布的中性基准：每行 20%


def chart_element_shares(chart: Chart) -> dict[str, float]:
    """五行能量占比（和=1）。

    优先读取适配层写入的上游成熟结果 `wangshuai.climate_energy_raw` 归一化占比；
    仅在旧缓存 / 测试手工 Chart 没有该字段时，回退到历史位置权重 + 藏干折重（legacy）。
    """
    raw = getattr(chart, "element_shares", None) or {}
    vals: dict[str, float] = {}
    for e in ELEMENTS:
        try:
            vals[e] = max(0.0, float(raw.get(e, 0.0) or 0.0))
        except (TypeError, ValueError):
            vals[e] = 0.0
    total = sum(vals.values())
    if total > 0:
        return {e: vals[e] / total for e in ELEMENTS}
    chars = _chart_char_weights(chart)
    total = sum(w for _, _, w in chars) or 1.0
    acc = {e: 0.0 for e in ELEMENTS}
    for _, el, w in chars:
        if el in acc:
            acc[el] += w
    return {e: acc[e] / total for e in ELEMENTS}


def chart_element_share_source(chart: Chart) -> str:
    raw = getattr(chart, "element_shares", None) or {}
    try:
        total = sum(max(0.0, float(raw.get(e, 0.0) or 0.0)) for e in ELEMENTS)
    except (TypeError, ValueError):
        total = 0.0
    return "upstream_climate_energy" if total > 0 else "legacy_char_weights"


def chart_element_stance(chart: Chart, element: str) -> str:
    """逐元素喜忌立场（喜用 / 忌神 / 中性 / 未列；中性不再并入忌神）。"""
    if element in (chart.yongshen or []):
        return "喜用"
    if element in (chart.jishen or []):
        return "忌神"
    if element in (chart.neutral or []) or element in ELEMENTS:
        return "中性"
    return "未列"


def element_contributions(src: Chart, dst: Chart) -> list[dict]:
    """src 的成熟五行能量占比相对 dst 的逐元素立场明细（不压成单值）。"""
    shares = chart_element_shares(src)
    return [
        {
            "element": el,
            "source_share": round(shares[el], 4),
            "target_stance": chart_element_stance(dst, el),
        }
        for el in ELEMENTS
    ]


def supply_component(weights: dict[str, float], target: Chart, *,
                     source_name: str = "", target_name: str = "") -> dict:
    """目标方视角的五行供需净分量 c(X→Y) ∈ [-1, 1]。

    口径：先取目标方喜用 / 忌神；再看来源方成熟五行能量在该组五行上的占比
    相对「每行 20%」中性基准是偏多还是偏少。中性五行不进入加减。
    """
    y = [e for e in ELEMENTS if e in set(getattr(target, "yongshen", None) or [])]
    j = [e for e in ELEMENTS if e in set(getattr(target, "jishen", None) or [])]
    overlap = set(y) & set(j)
    if overlap:
        raise ValueError(f"配置错误 CL4：喜用与忌神重叠 {sorted(overlap)}")
    yset, jset = set(y), set(j)
    w = {e: max(0.0, float(weights.get(e, 0.0) or 0.0)) for e in ELEMENTS}
    total = sum(w.values()) or 1.0
    w = {e: w[e] / total for e in ELEMENTS}
    wy = sum(w[e] for e in yset)
    wj = sum(w[e] for e in jset)
    base_y, base_j = ELEMENT_BASELINE * len(y), ELEMENT_BASELINE * len(j)
    offset = base_y - base_j
    raw = wy - wj - offset
    if raw >= 0:
        scale = 1.0 - offset
    else:
        # 无真正忌神时，最负端是「来源方完全不含目标方喜用五行」
        scale = (1.0 + offset) if j else base_y
    c = max(-1.0, min(1.0, raw / scale)) if scale > 1e-12 else 0.0
    return {
        "source_name": source_name,
        "target_name": target_name or getattr(target, "name", ""),
        "yongshen": y,
        "jishen": j,
        "favored_share": round(wy, 4),
        "favored_baseline": round(base_y, 4),
        "favored_excess": round(wy - base_y, 4),
        "jishen_share": round(wj, 4),
        "jishen_baseline": round(base_j, 4),
        "jishen_excess": round(wj - base_j, 4),
        "c": round(c, 4),
        "elements": [
            {
                "element": e,
                "source_share": round(w[e], 4),
                "baseline_share": ELEMENT_BASELINE,
                "excess": round(w[e] - ELEMENT_BASELINE, 4),
                "target_stance": ("喜用" if e in yset else ("忌神" if e in jset else "中性")),
            }
            for e in ELEMENTS
        ],
    }


def _stance_energies(target: Chart) -> tuple[list[str], list[str]]:
    y = [e for e in ELEMENTS if e in set(getattr(target, "yongshen", None) or [])]
    j = [e for e in ELEMENTS if e in set(getattr(target, "jishen", None) or [])]
    return y, j


def d3_supply_demand(a: Chart, b: Chart, *, include_plain: bool = False) -> dict:
    wa, wb = chart_element_shares(a), chart_element_shares(b)
    view_ba = supply_component(wb, a, source_name="B", target_name="A")   # B 对 A
    view_ab = supply_component(wa, b, source_name="A", target_name="B")   # A 对 B
    c_ba, c_ab = view_ba["c"], view_ab["c"]
    index = 10.0 * (c_ba + c_ab) / 2.0
    raw = 50.0 + 5.0 * index
    score = max(0.0, min(100.0, raw))
    eps = 0.03
    if c_ba > eps and c_ab > eps:
        quad = "互旺"
    elif c_ba < -eps and c_ab < -eps:
        quad = "互耗"
    elif c_ba > eps and c_ab <= eps:
        quad = "单方得利（B 旺 A）"
    elif c_ab > eps and c_ba <= eps:
        quad = "单方得利（A 旺 B）"
    else:
        quad = "中性"

    def feed_phrase(v: float, src: str, dst: str) -> str:
        if v > 0.35:
            return f"{src} 的五行对 {dst} 是明显补给"
        if v > eps:
            return f"{src} 的五行对 {dst} 是轻微补给"
        if v < -0.35:
            return f"{src} 的五行对 {dst} 是明显消耗"
        if v < -eps:
            return f"{src} 的五行对 {dst} 是轻微消耗"
        return f"{src} 的五行对 {dst} 基本中性"

    def view_phrase(view: dict, src: str, dst: str) -> str:
        ys = "、".join(view["yongshen"]) or "—"
        share = round(view["favored_share"] * 100)
        base = round(view["favored_baseline"] * 100)
        diff = round(view["favored_excess"] * 100)
        tilt = "持平"
        if diff > 0:
            tilt = f"偏多 {diff} 个百分点"
        elif diff < 0:
            tilt = f"偏少 {abs(diff)} 个百分点"
        txt = f"{dst} 喜用 {ys}，{src} 在该组五行上合计 {share}%（中性基准 {base}%，{tilt}）→ {feed_phrase(view['c'], src, dst)}"
        if view["jishen"]:
            js = "、".join(view["jishen"])
            txt += f"；忌神 {js} 合计 {round(view['jishen_share'] * 100)}%（基准 {round(view['jishen_baseline'] * 100)}%）"
        return txt

    quad_plain = {
        "互旺": "双方盘面都更容易落在对方喜用上，协作时互相省力。",
        "互耗": "双方盘面都更容易落在对方忌神上，协作更费劲，需要更清晰的边界与机制。",
        "单方得利（B 旺 A）": "整体看，B 的盘面对 A 更有补益，A 更容易从 B 获得支持；反向补给偏弱，注意投入与权责对等。",
        "单方得利（A 旺 B）": "整体看，A 的盘面对 B 更有补益，B 更容易从 A 获得支持；反向补给偏弱，注意投入与权责对等。",
        "中性": "整体互补 / 消耗幅度都不大，关系更依赖现实能力、分工与规则。",
    }.get(quad, "")
    plain = f"从五行喜忌看（以各自喜用对照对方成熟五行能量，中性基准每行 20%）：{view_phrase(view_ba, 'B', 'A')}；{view_phrase(view_ab, 'A', 'B')}。{quad_plain}"
    out = {
        "key": "D3", "name": "五行供需", "score": _r1(score), "subtype": quad,
        "c_BA": round(c_ba, 4), "c_AB": round(c_ab, 4), "index": round(index, 4),
        "detail": f"c(B→A)={c_ba:+.3f}，c(A→B)={c_ab:+.3f}，Index={index:+.2f}，供需象限：{quad}",
        "formula": "W 取 bazixiyong 气候能量（climate_energy_raw）归一化；P 为目标方喜用 +1 / 忌神 −1 / 中性 0；按相对每行 20% 中性基准的净超额计算 c(X→Y)；D3=50+50×(c_BA+c_AB)/2",
        "views": {"A_to_B": view_ab, "B_to_A": view_ba},
        "element_source": {
            "A": chart_element_share_source(a),
            "B": chart_element_share_source(b),
        },
        "label": quad,
    }
    if include_plain:
        out["plain"] = plain
    return out


# ---------------------------------------------------------------------------
# D4 刑冲合害
# ---------------------------------------------------------------------------
_PAIR_ORDER = [("day", "day"), ("month", "month"), ("day", "month"), ("month", "day"), ("year", "year"), ("hour", "hour")]
_IDX = {"year": 0, "month": 1, "day": 2, "hour": 3}
_CN = {"year": "年", "month": "月", "day": "日", "hour": "时"}


def _flip_relation(score: float, chart_x: Chart, elem_x: str, chart_y: Chart, elem_y: str) -> tuple[float, str]:
    """喜忌修正：负关系若恰有一方被作用五行属其本盘 jishen → 翻正；正合恰有一方属其本盘 yongshen → 翻负。"""
    if score < 0:
        cx = elem_x in chart_x.jishen
        cy = elem_y in chart_y.jishen
        if cx != cy:
            return -score, "喜忌修正：冲克忌神翻吉"
    elif score > 0:
        cx = elem_x in chart_x.yongshen
        cy = elem_y in chart_y.yongshen
        if cx != cy:
            return -score, "喜忌修正：合绊用神翻凶"
    return score, ""


def d4_relations(a: Chart, b: Chart) -> dict:
    per_pair = []
    total_weight = sum(w for _, w in K.D4_PAIR_WEIGHTS.items())
    acc = 0.0
    for (pa, pb) in _PAIR_ORDER:
        w = K.D4_PAIR_WEIGHTS[(pa, pb)]
        A, B = a.pillars[_IDX[pa]], b.pillars[_IDX[pb]]
        # 天干
        s_rel, s_raw = stem_relation(A["gan"], B["gan"])
        s_adj, s_flag = _flip_relation(s_raw, a, STEM_ELEMENT[A["gan"]], b, STEM_ELEMENT[B["gan"]]) if s_raw else (0.0, "")
        # 地支
        b_rel, b_raw = branch_relation(A["zhi"], B["zhi"])
        b_adj, b_flag = _flip_relation(b_raw, a, BRANCH_ELEMENT[A["zhi"]], b, BRANCH_ELEMENT[B["zhi"]]) if b_raw else (0.0, "")

        # 单关系对 D4 总分摆动上限 ±8（raw×8 后截断）
        stem_pts = max(-K.D4_SINGLE_RELATION_CAP, min(K.D4_SINGLE_RELATION_CAP, K.D4_SCALE * s_adj))
        branch_pts = max(-K.D4_SINGLE_RELATION_CAP, min(K.D4_SINGLE_RELATION_CAP, K.D4_SCALE * b_adj))
        pair_pts = max(-K.D4_PAIR_CAP, min(K.D4_PAIR_CAP, stem_pts + branch_pts))
        acc += w * pair_pts
        rels = []
        if s_rel != "无":
            rels.append({"type": s_rel, "raw": s_raw, "adjusted": s_adj, "flag": s_flag,
                         "chars": f"{A['gan']}-{B['gan']}", "points": round(stem_pts, 1)})
        if b_rel != "无":
            rels.append({"type": b_rel, "raw": b_raw, "adjusted": b_adj, "flag": b_flag,
                         "chars": f"{A['zhi']}-{B['zhi']}", "points": round(branch_pts, 1)})
        per_pair.append({
            "pair": f"{_CN[pa]}柱×{_CN[pb]}柱", "chars": f"{A['gan']}{A['zhi']}×{B['gan']}{B['zhi']}",
            "weight": w, "relations": rels, "points": round(pair_pts, 1),
        })
    weighted = acc / total_weight if total_weight else 0.0
    raw_score = 50.0 + weighted
    score = max(0.0, min(100.0, raw_score))
    pos = sum(1 for p in per_pair for r in p["relations"] if r["adjusted"] > 0)
    neg = sum(1 for p in per_pair for r in p["relations"] if r["adjusted"] < 0)
    if score >= 65:
        lab = "偏合"
    elif score <= 35:
        lab = "偏冲"
    else:
        lab = "中性"
    return {
        "key": "D4", "name": "刑冲合害", "score": _r1(score), "subtype": lab,
        "detail": f"加权合计 {weighted:+.1f}（正关系 {pos} 条 / 负关系 {neg} 条），D4={score:.1f}",
        "label": lab, "pairs": per_pair,
        "note": "D4 柱对权重和 1.15，按权重和归一；喜忌修正与单柱对上限为 v0.1 口径",
    }


# ---------------------------------------------------------------------------
# D5 日支十神
# ---------------------------------------------------------------------------
def _day_branch_to_other(src: Chart, dst: Chart) -> float:
    hs = HIDDEN_STEMS[src.pillars[2]["zhi"]]
    weights = [K.D3_HIDDEN_WEIGHTS[i] for i in range(len(hs))]
    tot = sum(weights)
    acc = 0.0
    for h, w in zip(hs, weights):
        el = STEM_ELEMENT[h]
        if el in dst.yongshen:
            acc += w / tot
        elif el in dst.jishen:
            acc -= w / tot
    return acc


def d5_day_branch(a: Chart, b: Chart) -> dict:
    s_ba = _day_branch_to_other(b, a)
    s_ab = _day_branch_to_other(a, b)
    score = max(0.0, min(100.0, 50.0 + 25.0 * (s_ab + s_ba)))
    lab = "日支相济" if score >= 65 else ("日支相损" if score <= 35 else "中性")
    return {
        "key": "D5", "name": "日支十神", "score": _r1(score), "subtype": lab,
        "s_AB": round(s_ab, 4), "s_BA": round(s_ba, 4),
        "detail": f"A日支藏干对B日主净利 {s_ab:+.2f}，B日支藏干对A日主净利 {s_ba:+.2f}",
        "label": lab,
        "note": "D5 公式（50+25×(s_AB+s_BA)）为 v0.1 自定，规格未给公式",
    }


# ---------------------------------------------------------------------------
# D9a 六向互补
# ---------------------------------------------------------------------------
def d9a_complement(a: Chart, b: Chart, sda: dict | None = None, sdb: dict | None = None) -> dict:
    sda = sda or six_direction_scores(a)
    sdb = sdb or six_direction_scores(b)
    comp, weak_both, overlap, middle = [], [], [], []
    for d in DIRECTIONS:
        la, lb = sda["levels"][d], sdb["levels"][d]
        pair = frozenset((la, lb))
        if pair == {"强", "弱"}:
            comp.append(d)
        elif la == "弱" and lb == "弱":
            weak_both.append(d)
        elif la == "强" and lb == "强":
            overlap.append(d)
        else:
            middle.append(d)
    n = K.D9A_N_REQ
    comp_deg = 100.0 * len(comp) / n
    gap_deg = 100.0 * len(weak_both) / n
    score = K.D9A_COMPLEMENT_WEIGHT * comp_deg + K.D9A_WEAK_WEIGHT * (100.0 - gap_deg)
    labels = {"互补": [], "缺口": [], "重叠": [], "中间": []}
    for d in comp:
        labels["互补"].append(d)
    for d in weak_both:
        labels["缺口"].append(d)
    for d in overlap:
        labels["重叠"].append(d)
    for d in middle:
        labels["中间"].append(d)
    return {
        "key": "D9a", "name": "六向互补", "score": _r1(score), "subtype": f"互补{len(comp)}/缺口{len(weak_both)}/重叠{len(overlap)}",
        "complement": comp, "gap": weak_both, "overlap": overlap, "middle": middle,
        "groups": labels,
        "A": sda, "B": sdb,
        "detail": f"互补 {len(comp)}/6（{('、'.join(comp) or '无')}）；缺口 {len(weak_both)}/6（{('、'.join(weak_both) or '无')}）；"
                  f"重叠 {len(overlap)}/6（{('、'.join(overlap) or '无')}）→ D9a={score:.1f}",
        "label": "六向互补",
        "note": "D9a 按六向全量 n_req=6 计算（待决 #15：req 六向映射表未定）",
    }