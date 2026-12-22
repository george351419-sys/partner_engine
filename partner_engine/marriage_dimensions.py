# -*- coding: utf-8 -*-
"""婚恋合盘模式（marriage-2.1）核心维度。

对应《marriage-2.1 五维算法规则规格书（评审稿 v1.5）》：
  - DAY：夫妻宫互动（日支两支全部结构关系，求和后单对截断 ±22）
  - SUPPLY：五行供需（唯一读取 yongshen / jishen 的维度）
  - TONE：日主互动（日干结构，唯一关系 + 分值；相克与中性分离）
  - FRICTION：外围摩擦（年×年 / 时×时 两组同类柱相配，纯结构、无喜忌）
  - MONTH_STRUCT：月柱互助（事业与生活；0.7 月支 + 0.3 月干）
另含：双向十神、夫妻宫、伴侣星（叙事不计分）、五行占比、十神占比、未来 5 年关系议题观察（活跃度+同步度）。
"""
from __future__ import annotations

import math

from . import constants as K
from .bazi_adapter import Chart
from .dimensions_c import chart_element_share_source, chart_element_shares, supply_component
from .marriage_profiles import (
    CAI_WEAK_SIGNAL, CAI_WEAK_THRESHOLD, MARRIAGE_VERSION, SHARE_SIGNALS,
    SPOUSE_PALACE_TEN_GOD, TEN_GOD_STANCE,
)
from .ten_gods import (
    BRANCH_ELEMENT, GAN_CHONG, GAN_WUHE, HIDDEN_STEMS, KE, LIUCHONG, LIUHAI, LIUHE,
    LIUPO, SANHE_GROUPS, SANXING_PAIRS, SHENG, STEM_ELEMENT, TG_CATEGORY, ZIXING, ten_god,
)
from .timeline import _dayun_for, _year_ganzhi


def _r1(x: float) -> float:
    """四舍五入到 1 位小数（half-up，避免银行家舍入歧义）。"""
    return math.floor(float(x) * 10.0 + 0.5 + 1e-9) / 10.0


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def _pct(x: float) -> str:
    return f"{round(float(x) * 100):d}%"


# ---------------------------------------------------------------------------
# 2.0 规则常量
# ---------------------------------------------------------------------------
STEM_OFFSETS = {"五合": 28.0, "相生": 20.0, "同气": 10.0, "相克": -8.0, "相冲": -14.0}
BRANCH_OFFSETS = {
    "六冲": -20.0, "六合": 20.0, "六害": -12.0, "相破": -8.0,
    "子卯刑": -16.0, "局部刑": -10.0, "自刑": -12.0, "同支": 0.0,
    "半合": 12.0, "拱合": 4.0, "无明显关系": 0.0,
}
BRANCH_PAIR_CAP = 22.0
FRICTION_PAIR_WEIGHTS = {"YY": 0.50, "HH": 0.50}
ACTIVITY_YEARS = 5
ACTIVITY_WEIGHTS = {
    "六冲": 3, "子卯刑": 2, "局部刑": 2, "自刑": 2, "六害": 2,
    "相破": 1, "六合": 1, "半合": 1, "拱合": 1, "DAYUN_CHANGE": 2,
}
ACTIVITY_THRESHOLDS = {"low_max": 1, "medium_max": 4}
SUPPLY_EPS = 0.03

# 维度内 5 档分区：保留旧版 35 / 65 两端，拆分中间段；TONE 因是离散关系值单独设 40 分界。
# 分区只影响标签/报告解释，不改变各维得分公式。
ZONE_KIND_BY_DIM = {
    "DAY": "structure", "FRICTION": "structure", "MONTH_STRUCT": "structure",
    "TONE": "tone", "SUPPLY": "supply",
}
ZONE_THRESHOLDS = {
    "structure": (65.0, 55.0, 45.0, 35.0),
    "tone": (65.0, 55.0, 45.0, 40.0),
    "supply": (65.0, 55.0, 45.0, 35.0),
}
ZONE_LABELS = {
    "structure": {
        "strong_positive": "明显偏合", "mild_positive": "偏合", "neutral": "混合或中性",
        "mild_negative": "偏冲", "strong_negative": "明显偏冲",
    },
    "tone": {
        "strong_positive": "明显偏合", "mild_positive": "偏合", "neutral": "中性",
        "mild_negative": "偏冲", "strong_negative": "明显偏冲",
    },
    "supply": {
        "strong_positive": "明显互益", "mild_positive": "轻度互益", "neutral": "中性",
        "mild_negative": "轻度偏耗", "strong_negative": "明显偏耗",
    },
}


def score_zone(score: float, kind: str = "structure") -> tuple[str, str]:
    """维度内 5 档分区标签（不改变得分，只细化解释粒度）。"""
    s = float(score)
    t1, t2, t3, t4 = ZONE_THRESHOLDS[kind]
    if s >= t1:
        key = "strong_positive"
    elif s >= t2:
        key = "mild_positive"
    elif s >= t3:
        key = "neutral"
    elif s >= t4:
        key = "mild_negative"
    else:
        key = "strong_negative"
    return key, ZONE_LABELS[kind][key]

# 显式依赖声明（供 CL3 静态门控与审计；token 口径见规格 v1.4 §2.2 / §5.2）
RULE_INPUT_DEPS = {
    "TONE": ("day_gan",),
    "DAY": ("day_zhi",),
    "MONTH_STRUCT": ("month_gan", "month_zhi"),
    "SUPPLY": ("pillars_all", "hour_gan", "hour_zhi", "hour_present", "yongshen_full"),
    "FRICTION": ("year_ganzhi", "hour_gan", "hour_zhi", "hour_present"),
    "ACTIVITY": ("year_ganzhi", "day_zhi", "dayun"),
    "SHARES": ("pillars_all", "hour_gan", "hour_zhi", "hour_present"),
    "STAR": ("pillars_all", "hour_gan", "hour_zhi", "hour_present"),
    "PALACE_OWN_KNOWN3": ("year_zhi", "month_zhi", "day_zhi"),
    "DAY_NARRATIVE": ("day_gan", "day_zhi"),
}
# 规格 §5.2：命中任一禁用依赖的规则，CL3 一律不得调用（fail-closed）
CL3_FORBIDDEN_DEPS = frozenset({"hour_gan", "hour_zhi", "hour_present", "yongshen_full", "dayun"})


def rule_allowed_in_cl3(key: str) -> bool:
    """CL3 静态依赖门控：只按 RULE_INPUT_DEPS 判定，未登记规则默认不允许。"""
    deps = RULE_INPUT_DEPS.get(key)
    if deps is None:
        return False
    return not (set(deps) & CL3_FORBIDDEN_DEPS)


CL3_RULE_GATE = {key: rule_allowed_in_cl3(key) for key in RULE_INPUT_DEPS}


# ---------------------------------------------------------------------------
# 双向十神（叙事）
# ---------------------------------------------------------------------------
def ten_god_stance(a: Chart, b: Chart) -> dict:
    def one(src: Chart, dst: Chart) -> dict:
        tg = ten_god(src.day_gan, dst.day_gan)
        meta = TEN_GOD_STANCE.get(tg, {"keyword": "", "detail": ""})
        return {"ten_god": tg, "category": TG_CATEGORY.get(tg, ""), "keyword": meta["keyword"],
                "detail": meta["detail"], "other_day_gan": dst.day_gan}

    ab = one(a, b)
    ba = one(b, a)
    return {
        "key": "TONE_TG", "A_sees_B": ab, "B_sees_A": ba,
        "detail": f"A 看 B：{b.day_gan} 为 A 的{ab['ten_god']}；B 看 A：{a.day_gan} 为 B 的{ba['ten_god']}",
    }


# ---------------------------------------------------------------------------
# 2.0 天干结构关系
# ---------------------------------------------------------------------------
def stem_relation_v2(x: str, y: str, chong_enabled: bool = True) -> dict:
    ex, ey = STEM_ELEMENT[x], STEM_ELEMENT[y]
    if x == y or ex == ey:
        rel = "同气"
    elif frozenset((x, y)) in GAN_WUHE:
        rel = "五合"
    elif chong_enabled and frozenset((x, y)) in GAN_CHONG:
        rel = "相冲"
    elif SHENG[ex] == ey or SHENG[ey] == ex:
        rel = "相生"
    else:
        rel = "相克"
    off = STEM_OFFSETS[rel]
    return {
        "type": rel, "offset": off, "score": 50.0 + off,
        "chars": f"{x}-{y}", "chong_enabled": bool(chong_enabled),
        "note": ("天干相冲为可配置口径；关闭时甲庚等四组归入相克" if frozenset((x, y)) in GAN_CHONG else ""),
    }


# ---------------------------------------------------------------------------
# 2.0 地支结构关系（全量识别，不做固定优先级删除）
# ---------------------------------------------------------------------------
def branch_relations_v2(a: str, b: str) -> list[dict]:
    out: list[dict] = []

    def add(rel: str):
        out.append({"type": rel, "offset": BRANCH_OFFSETS[rel], "chars": f"{a}-{b}"})

    if a == b:
        if a in ZIXING:
            add("自刑")
        else:
            add("同支")
        return out
    pair = frozenset((a, b))
    if pair in LIUCHONG:
        add("六冲")
    if pair in LIUHE:
        add("六合")
    if pair in LIUHAI:
        add("六害")
    if pair in LIUPO:
        add("相破")
    if pair == frozenset(("子", "卯")):
        add("子卯刑")
    elif pair in SANXING_PAIRS:
        add("局部刑")
    for _g, (members, wang) in SANHE_GROUPS.items():
        if a in members and b in members:
            if a == wang or b == wang:
                add("半合")
            else:
                add("拱合")
            break
    if not out:
        add("无明显关系")
    return out


def branch_offsets(relations: list[dict]) -> tuple[float, float]:
    raw = sum(float(r["offset"]) for r in relations)
    return raw, _clamp(raw, -BRANCH_PAIR_CAP, BRANCH_PAIR_CAP)


def branch_score_v2(a: str, b: str) -> dict:
    rels = branch_relations_v2(a, b)
    raw, capped = branch_offsets(rels)
    return {
        "chars": f"{a}—{b}", "relations": rels, "raw_offset": raw,
        "offset": capped, "score": _clamp(50.0 + capped, 0.0, 100.0),
    }


def global_branch_patterns(branches: list[str]) -> list[dict]:
    """跨盘八支完整三合 / 完整三刑检测；仅叙事，不计入五维。"""
    s = set(branches)
    out = []
    for name, (members, _wang) in SANHE_GROUPS.items():
        if members.issubset(s):
            out.append({"type": "完整三合", "group": name, "branches": "、".join(sorted(members))})
    for grp in ({"寅", "巳", "申"}, {"丑", "未", "戌"}):
        if grp.issubset(s):
            out.append({"type": "完整三刑", "group": "、".join(sorted(grp)), "branches": "、".join(sorted(grp))})
    return out


# ---------------------------------------------------------------------------
# D1 / DAY：夫妻宫互动（纯日支结构）
# ---------------------------------------------------------------------------
def day_dimension_v2(a: Chart, b: Chart) -> dict:
    za, zb = a.pillars[2]["zhi"], b.pillars[2]["zhi"]
    info = branch_score_v2(za, zb)
    rels = info["relations"]
    pos = [r for r in rels if r["offset"] > 0]
    neg = [r for r in rels if r["offset"] < 0]
    if pos and neg:
        label = "合与磨并存"
    elif pos:
        label = "合类信号为主"
    elif neg:
        label = "冲刑类信号为主"
    else:
        label = "无明显合冲"
    details = []
    for r in rels:
        if r["type"] == "无明显关系":
            details.append(f"{za}—{zb}：无明显关系")
        else:
            details.append(f"{r['type']}（{r['offset']:+g}）")
    z_key, z_label = score_zone(info["score"], "structure")
    return {
        "key": "DAY", "name": "夫妻宫互动", "score": _r1(info["score"]),
        "label": label, "subtype": label, "zone_key": z_key, "zone_label": z_label,
        "day_branches": {"A": za, "B": zb}, "chars": info["chars"],
        "relations": rels, "raw_offset": info["raw_offset"], "offset": info["offset"],
        "relation_names": [r["type"] for r in rels],
        "detail": "；".join(details),
        "formula": "DAY = clamp(50 + clamp(Σ branch_offset, −22, +22), 0, 100)",
        "contradicting_signals": ([
            {"signal_id": f"SIG-DAY-{r['type']}", "rule_id": "M-DAY-01", "summary": f"日支 {r['type']}", "offset": r["offset"]}
            for r in rels if r["type"] != "无明显关系"
        ] if pos and neg else []),
        "rule_id": "M-DAY-01", "rule_version": MARRIAGE_VERSION,
    }


# ---------------------------------------------------------------------------
# D3 / SUPPLY：五行供需（唯一读取喜忌的维度）
# ---------------------------------------------------------------------------
def _elements_weights(c: Chart) -> dict:
    """成熟五行能量占比：优先取上游 climate_energy_raw 归一化，旧 Chart 回退 legacy 权重。"""
    return chart_element_shares(c)


def _preference_map(c: Chart) -> dict:
    y = set(c.yongshen or [])
    j = set(c.jishen or [])
    if y & j:
        raise ValueError(f"配置错误 CL4：喜用与忌神重叠 {sorted(y & j)}")
    return {e: (1 if e in y else (-1 if e in j else 0)) for e in ("木", "火", "土", "金", "水")}


def supply_dimension_v2(a: Chart, b: Chart) -> dict:
    wa, wb = _elements_weights(a), _elements_weights(b)
    pa, pb = _preference_map(a), _preference_map(b)
    view_ab = supply_component(wa, b, source_name="A", target_name="B")
    view_ba = supply_component(wb, a, source_name="B", target_name="A")
    c_ab, c_ba = view_ab["c"], view_ba["c"]
    s = (c_ab + c_ba) / 2.0
    score = _clamp(50.0 + 50.0 * s, 0.0, 100.0)
    eps = SUPPLY_EPS
    # 先用 6 位小数消除浮点边界误差（如 0.515−0.485 可能得到 0.030000000000000027）
    cab = round(c_ab, 6)
    cba = round(c_ba, 6)
    if cab > eps and cba > eps:
        quad = "双向互益"
    elif cab < -eps and cba < -eps:
        quad = "双向消耗"
    elif cba > eps and cab <= eps:
        quad = "单方得利（B 旺 A）"
    elif cab > eps and cba <= eps:
        quad = "单方得利（A 旺 B）"
    else:
        quad = "中性"
    contra = []
    if c_ab * c_ba < 0:
        contra.append({"signal_id": "SIG-SUPPLY-AB", "rule_id": "M-SUPPLY-01",
                       "summary": f"A 对 B 净贡献 {c_ab:+.3f}", "offset": round(c_ab, 4)})
        contra.append({"signal_id": "SIG-SUPPLY-BA", "rule_id": "M-SUPPLY-01",
                       "summary": f"B 对 A 净贡献 {c_ba:+.3f}", "offset": round(c_ba, 4)})
    z_key, z_label = score_zone(score, "supply")
    return {
        "key": "SUPPLY", "name": "五行供需", "score": _r1(score),
        "label": quad, "subtype": quad, "zone_key": z_key, "zone_label": z_label,
        "W_A": {e: round(v, 4) for e, v in wa.items()},
        "W_B": {e: round(v, 4) for e, v in wb.items()},
        "W_source": {"A": chart_element_share_source(a), "B": chart_element_share_source(b)},
        "P_A": pa, "P_B": pb,
        "c_AB": round(c_ab, 4), "c_BA": round(c_ba, 4), "S": round(s, 4),
        "views": {"A_to_B": view_ab, "B_to_A": view_ba},
        "detail": f"c(A→B)={c_ab:+.3f}，c(B→A)={c_ba:+.3f}，S={s:+.3f}，象限：{quad}",
        "formula": "W=来源方成熟五行能量占比（climate_energy_raw 归一，ΣW=1）；目标方 P∈{+1,0,−1}（喜用/中性/忌神）；以每行 20% 为中性基准，c(X→Y)=(W_X,喜用−W_X,忌神−基准差) 归一化；SUPPLY=50+50×(c_AB+c_BA)/2",
        "contradicting_signals": contra,
        "rule_id": "M-SUPPLY-01", "rule_version": MARRIAGE_VERSION,
    }


# ---------------------------------------------------------------------------
# D3 / TONE：日主互动基调（纯日干结构）
# ---------------------------------------------------------------------------
def tone_dimension_v2(a: Chart, b: Chart, chong_enabled: bool = True) -> dict:
    ga, gb = a.day_gan, b.day_gan
    rel = stem_relation_v2(ga, gb, chong_enabled=chong_enabled)
    score = _clamp(rel["score"], 0.0, 100.0)
    z_key, z_label = score_zone(score, "tone")
    return {
        "key": "TONE", "name": "日主互动基调", "score": _r1(score),
        "label": rel["type"], "subtype": rel["type"], "zone_key": z_key, "zone_label": z_label,
        "day_masters": {"A": f"{ga}{a.day_element}", "B": f"{gb}{b.day_element}"},
        "stem_relation": rel["type"], "stem_offset": rel["offset"],
        "chars": rel["chars"], "chong_enabled": bool(chong_enabled),
        "detail": f"{ga}—{gb}：{rel['type']}（{rel['offset']:+g}）→ {score:.1f}",
        "formula": "TONE = 50 + stem_offset(stem_rel(A.day_gan, B.day_gan))",
        "contradicting_signals": [],
        "rule_id": "M-TONE-01", "rule_version": MARRIAGE_VERSION,
    }


# ---------------------------------------------------------------------------
# D4 / FRICTION：外围摩擦（年×年 + 时×时 两组同类柱对，纯结构，无喜忌）
# ---------------------------------------------------------------------------
_FR_PAIRS = [
    ("YY", "年柱×年柱", 0, 0, FRICTION_PAIR_WEIGHTS["YY"], "原生家庭、成长背景与长辈意见"),
    ("HH", "时柱×时柱", 3, 3, FRICTION_PAIR_WEIGHTS["HH"], "未来规划、子女议题与私人空间"),
]


def friction_dimension_v2(a: Chart, b: Chart, chong_enabled: bool = True) -> dict:
    pairs = []
    weighted_shift = 0.0
    for code, name, ia, ib, w, topic in _FR_PAIRS:
        pa, pb = a.pillars[ia], b.pillars[ib]
        sr = stem_relation_v2(pa["gan"], pb["gan"], chong_enabled=chong_enabled)
        br = branch_score_v2(pa["zhi"], pb["zhi"])
        pair_o = _clamp(sr["offset"] + br["offset"], -BRANCH_PAIR_CAP, BRANCH_PAIR_CAP)
        pair_score = 50.0 + pair_o
        weighted_shift += w * pair_o
        rels = [{"type": sr["type"], "kind": "stem", "chars": f"{pa['gan']}-{pb['gan']}", "offset": sr["offset"]}]
        for r in br["relations"]:
            rels.append({"type": r["type"], "kind": "branch", "chars": r["chars"], "offset": r["offset"]})
        pairs.append({
            "code": code, "pair": name, "chars": f"{pa['gan']}{pa['zhi']}×{pb['gan']}{pb['zhi']}",
            "weight": w, "topic": topic,
            "stem_relation": sr["type"], "stem_offset": sr["offset"],
            "branch_relations": br["relations"], "branch_offset": br["offset"],
            "offset": pair_o, "score": _r1(pair_score), "relations": rels,
        })
    score = _clamp(50.0 + weighted_shift, 0.0, 100.0)
    zone_key, zone_label = score_zone(score, "structure")
    detail = "；".join(f"{p['pair']} {p['offset']:+g}（权重 {p['weight']:.0%}）" for p in pairs)
    pair_signs = [rel["offset"] for p in pairs for rel in p["relations"]]
    pos = [x for x in pair_signs if x > 0]
    neg = [x for x in pair_signs if x < 0]
    if pos and neg:
        rel_label = "合与磨并存"
    elif pos:
        rel_label = "合类信号为主"
    elif neg:
        rel_label = "冲刑类信号为主"
    else:
        rel_label = "无明显合冲"
    contra = []
    for p in pairs:
        pos = [r for r in p["relations"] if r["offset"] > 0]
        neg = [r for r in p["relations"] if r["offset"] < 0]
        if pos and neg:
            contra.append({"signal_id": f"SIG-FR-{p['code']}", "rule_id": "M-FRICTION-01",
                           "summary": f"{p['pair']} 同时有合类与冲刑类关系", "offset": p["offset"]})
    return {
        "key": "FRICTION", "name": "外围摩擦", "score": _r1(score),
        "label": rel_label, "subtype": rel_label, "zone_key": zone_key, "zone_label": zone_label,
        "pairs": pairs, "weighted_shift": round(weighted_shift, 4),
        "detail": detail,
        "formula": "FRICTION = clamp(50 + 0.50×o(年,年) + 0.50×o(时,时), 0, 100)",
        "contradicting_signals": contra,
        "note": "传统四柱合婚为同类柱相配（年×年、月×月、日×日、时×时）；日干×日干归入日主互动（TONE）、日支×日支归入夫妻宫互动（DAY），月×月单列月柱互助（MONTH_STRUCT），本维度只保留年×年（原生家庭、成长背景）与时×时（未来规划、私人空间），不重复计分；日×月 / 月×日交叉无直接经典依据，已移除。不读取喜用 / 忌神 / 旺衰。",
        "rule_id": "M-FRICTION-01", "rule_version": MARRIAGE_VERSION,
    }


# ---------------------------------------------------------------------------
# D5 / MONTH_STRUCT：月柱互助（事业与生活）
# ---------------------------------------------------------------------------
def month_struct_dimension_v2(a: Chart, b: Chart, chong_enabled: bool = True) -> dict:
    ma, mb = a.pillars[1], b.pillars[1]
    br = branch_score_v2(ma["zhi"], mb["zhi"])
    sr = stem_relation_v2(ma["gan"], mb["gan"], chong_enabled=chong_enabled)
    branch_score = _clamp(br["score"], 0.0, 100.0)
    stem_score = _clamp(sr["score"], 0.0, 100.0)
    score = 0.7 * branch_score + 0.3 * stem_score
    zone_key, zone_label = score_zone(score, "structure")
    month_signs = [br["offset"], sr["offset"]]
    pos = [x for x in month_signs if x > 0]
    neg = [x for x in month_signs if x < 0]
    if pos and neg:
        rel_label = "合与磨并存"
    elif pos:
        rel_label = "合类信号为主"
    elif neg:
        rel_label = "冲刑类信号为主"
    else:
        rel_label = "无明显合冲"
    contra = []
    pos_b = [r for r in br["relations"] if r["offset"] > 0]
    neg_b = [r for r in br["relations"] if r["offset"] < 0]
    if pos_b and neg_b:
        for r in br["relations"]:
            if r["offset"] != 0:
                contra.append({"signal_id": f"SIG-MONTH-BR-{r['type']}", "rule_id": "M-MONTH-01",
                               "summary": f"月支同时出现 {r['type']}（{r['offset']:+g}）与相反方向关系",
                               "offset": r["offset"]})
    if (br["offset"] > 0 and sr["offset"] < 0) or (br["offset"] < 0 and sr["offset"] > 0):
        contra.append({"signal_id": "SIG-MONTH-STEM-BR", "rule_id": "M-MONTH-01",
                       "summary": "月干与月支结构净方向相反", "offset": round(score - 50.0, 4)})
    return {
        "key": "MONTH_STRUCT", "name": "月柱互助（事业与生活）", "score": _r1(score),
        "label": rel_label, "subtype": rel_label, "zone_key": zone_key, "zone_label": zone_label,
        "month_pillars": {"A": f"{ma['gan']}{ma['zhi']}", "B": f"{mb['gan']}{mb['zhi']}"},
        "month_branch_score": _r1(branch_score), "month_stem_score": _r1(stem_score),
        "month_branch_relations": br["relations"], "month_stem_relation": sr["type"],
        "detail": f"月支 {ma['zhi']}—{mb['zhi']}：{br['offset']:+g} → {branch_score:.1f}；月干 {ma['gan']}—{mb['gan']}：{sr['type']}（{sr['offset']:+g}）→ {stem_score:.1f}；0.7×{branch_score:.1f}+0.3×{stem_score:.1f}={score:.1f}",
        "formula": "MONTH_STRUCT = 0.7 × month_branch_score + 0.3 × month_stem_score",
        "contradicting_signals": contra,
        "note": "月柱×月柱是传统四柱合婚的同类柱相配；现代转译为事业节奏、资源协作与家庭生活安排的互助线索，不代表现实事业能力、收入或必然旺夫 / 旺妻。月支 / 月干复用日支 / 日干结构映射仅为工程统一赋值，不代表理论上与日柱等价。",
        "rule_id": "M-MONTH-01", "rule_version": MARRIAGE_VERSION,
    }


def day_pillar_narrative(a: Chart, b: Chart, chong_enabled: bool = True) -> dict:
    """旧版“日柱天地关系”仅保留组合叙事标签，不进入任何计分。"""
    tone = tone_dimension_v2(a, b, chong_enabled)
    day = day_dimension_v2(a, b)
    names = day["relation_names"]
    stem_kind = tone["stem_relation"]
    he = any(x in names for x in ("六合", "半合", "拱合"))
    neg = any(x in names for x in ("六冲", "局部刑", "子卯刑", "自刑", "六害", "相破"))
    if stem_kind == "五合" and he and neg:
        label = "合中有磨"
    elif stem_kind == "五合" and he:
        label = "天地合"
    elif stem_kind == "五合" and neg:
        label = "合中有磨"
    elif stem_kind == "相生" and neg:
        label = "生中有磨"
    elif stem_kind == "相生" and he:
        label = "生合"
    elif stem_kind in ("相克", "相冲") and "六冲" in names:
        label = "天克地冲"
    elif stem_kind in ("相克", "相冲") and he:
        label = "冲中有合"
    elif stem_kind == "同气" and he:
        label = "比和带合"
    elif stem_kind == "同气" and neg:
        label = "同气相磨"
    elif stem_kind == "五合":
        label = "天干合"
    elif stem_kind == "相生":
        label = "相生"
    elif stem_kind == "同气":
        label = "同气"
    elif stem_kind == "相克":
        label = "天干克"
    else:
        label = "天干相冲"
    return {
        "label": label,
        "detail": f"A {a.day_gan}{a.pillars[2]['zhi']} × B {b.day_gan}{b.pillars[2]['zhi']}：日干{stem_kind}；日支 {day['detail']}",
        "stem_relation": stem_kind, "day_branch_detail": day["detail"],
        "rule_id": "M-DAY-NARRATIVE", "rule_version": MARRIAGE_VERSION,
        "note": "组合标签仅作叙事，不进入五维计分。",
    }


# ---------------------------------------------------------------------------
# 夫妻宫（日支）
# ---------------------------------------------------------------------------
def spouse_palace(c: Chart, include_hour: bool = True, hour_unknown: bool = False) -> dict:
    zhi = c.pillars[2]["zhi"]
    hs = HIDDEN_STEMS[zhi]
    weights = [K.D3_HIDDEN_WEIGHTS[i] if i < len(K.D3_HIDDEN_WEIGHTS) else 0.3 for i in range(len(hs))]
    items = []
    for i, h in enumerate(hs):
        tg = ten_god(c.day_gan, h)
        item = {"gan": h, "element": STEM_ELEMENT[h], "ten_god": tg,
                "category": TG_CATEGORY[tg], "is_main": i == 0}
        if include_hour:
            item["weight"] = round(weights[i], 2)
        items.append(item)
    main = items[0]
    main_meta = SPOUSE_PALACE_TEN_GOD.get(main["ten_god"], {"keyword": "", "need": "", "verify": ""})
    secondary = []
    for it in items[1:]:
        if it["ten_god"] != main["ten_god"] and it["ten_god"] not in secondary:
            secondary.append(it["ten_god"])
    pos_map = {0: "年支", 1: "月支"}
    if include_hour:
        pos_map[3] = "时支"
    own_rels = []
    for pos, cn in pos_map.items():
        rels = branch_relations_v2(zhi, c.pillars[pos]["zhi"])
        for rel in rels:
            if rel["type"] in ("无明显关系", "同支"):
                continue
            rec = {"pos": cn, "branch": c.pillars[pos]["zhi"], "relation": rel["type"]}
            if include_hour:
                rec["raw"] = rel["offset"]
            own_rels.append(rec)
    if own_rels:
        rel_txt = "、".join(f"与{d['pos']}{d['branch']}{d['relation']}" for d in own_rels)
    else:
        rel_txt = "原局无明显合冲刑害"
    if not include_hour:
        if hour_unknown:
            rel_txt = "（已知三柱内：年 / 月支；日支为本宫）" + rel_txt + "；时支未知未纳入"
        else:
            rel_txt = "（CL3 仅展示已知三柱内：年 / 月支；日支为本宫）" + rel_txt + "；时支未纳入"
    summary = (f"日支（夫妻宫）{zhi}，本气藏干 {main['gan']} 为{main['ten_god']}："
               f"{main_meta['keyword']}；{main_meta['need']}")
    return {
        "key": "SPOUSE_PALACE", "day_branch": zhi, "hidden": items,
        "main_ten_god": main["ten_god"], "main_category": main["category"],
        "main_keyword": main_meta["keyword"], "main_need": main_meta["need"],
        "main_verify": main_meta["verify"], "secondary": secondary,
        "own_relations": own_rels, "own_relations_text": rel_txt,
        "own_relations_scope": "year_month_only" if not include_hour else "year_month_hour",
        "summary": summary, "hour_dependency": "partial_own_relations" if include_hour else "none",
        "rule_id": "M-SPOUSE-01", "rule_version": MARRIAGE_VERSION,
    }


# ---------------------------------------------------------------------------
# 伴侣星（仅明确异性 + 性别齐全时启用；辅助，不计分）
# ---------------------------------------------------------------------------
def spouse_star_category(c: Chart) -> str | None:
    if c.sex == "male":
        return "财"
    if c.sex == "female":
        return "官杀"
    return None


def spouse_star(c: Chart) -> dict | None:
    cat = spouse_star_category(c)
    if cat is None:
        return None
    stems_hit = []
    for pos, idx in (("年干", 0), ("月干", 1), ("时干", 3)):
        g = c.pillars[idx]["gan"]
        if TG_CATEGORY[ten_god(c.day_gan, g)] == cat:
            stems_hit.append({"pos": pos, "char": g, "ten_god": ten_god(c.day_gan, g)})
    hidden_hit = []
    day_main_hit = False
    for pos, idx in (("年支", 0), ("月支", 1), ("日支", 2), ("时支", 3)):
        z = c.pillars[idx]["zhi"]
        for i, h in enumerate(HIDDEN_STEMS[z]):
            tg = ten_god(c.day_gan, h)
            if TG_CATEGORY[tg] == cat:
                hidden_hit.append({"pos": pos, "char": h, "ten_god": tg, "is_main": i == 0,
                                   "day_branch": pos == "日支"})
                if pos == "日支" and i == 0:
                    day_main_hit = True
    share = c.shares.get(cat, 0.0)
    label = "财星（正财 / 偏财）" if cat == "财" else "官杀（正官 / 七杀）"
    bits = [f"{'男' if c.sex == 'male' else '女'}命以{cat}星为伴侣星（传统参考）：占比 {_pct(share)}"]
    if stems_hit:
        bits.append("天干透出 " + "、".join(f"{x['pos']}{x['char']}（{x['ten_god']}）" for x in stems_hit))
    else:
        bits.append("天干未透出")
    if hidden_hit:
        bits.append(f"藏于 {len(hidden_hit)} 处" + ("，且坐夫妻宫" if any(x["day_branch"] for x in hidden_hit) else ""))
    else:
        bits.append("地支藏干未见")
    return {
        "key": "SPOUSE_STAR", "enabled": True, "category": cat, "label": label, "share": round(share, 4),
        "transparent": bool(stems_hit), "in_day_branch": any(x["day_branch"] for x in hidden_hit),
        "in_day_branch_main": day_main_hit, "stems_hit": stems_hit, "hidden_hit": hidden_hit,
        "summary": "；".join(bits) + "。",
        "note": "传统命理以男命财星、女命官杀为伴侣星；仅作 L2 辅助叙事，不计分、不进入关系议题观察，不判断对方人品或具体长相。",
        "hour_independent": False,
    }


# ---------------------------------------------------------------------------
# 五行占比 / 十神占比
# ---------------------------------------------------------------------------
def element_shares(c: Chart) -> dict:
    out = {e: round(v, 4) for e, v in _elements_weights(c).items()}
    ordered = sorted(out.items(), key=lambda x: (-x[1], x[0]))
    return {"shares": out, "top": [{"element": e, "share": v} for e, v in ordered[:2]]}


def share_signals(c: Chart) -> list[dict]:
    out = []
    for cat in ("比劫", "食伤", "官杀", "印", "财"):
        meta = SHARE_SIGNALS[cat]
        share = c.shares.get(cat, 0.0)
        if share >= meta["threshold"]:
            out.append({"category": cat, "share": round(share, 4), "title": meta["title"],
                        "detail": meta["detail"].format(pct=_pct(share)), "advice": meta["advice"]})
    cai = c.shares.get("财", 0.0)
    if cai < CAI_WEAK_THRESHOLD:
        out.append({"category": "财", "share": round(cai, 4), "title": CAI_WEAK_SIGNAL["title"],
                    "detail": CAI_WEAK_SIGNAL["detail"].format(pct=_pct(cai)), "advice": CAI_WEAK_SIGNAL["advice"]})
    return out


def single_relationship_profile(c: Chart) -> dict:
    palace = spouse_palace(c)
    shares = share_signals(c)
    keywords = []
    for k in (palace["main_keyword"],):
        if k and k not in keywords:
            keywords.append(k)
    if shares:
        top = max(shares, key=lambda x: x["share"])
        kw = top["title"].replace("较高", "").replace("较强", "").replace("很重要", "")
        if kw and kw not in keywords:
            keywords.append(kw)
    if len(keywords) < 3:
        for kw in ("先沟通再决定", "尊重节奏差"):
            if kw not in keywords:
                keywords.append(kw)
    return {"keywords": keywords[:3], "spouse_palace": palace, "share_signals": shares}


# ---------------------------------------------------------------------------
# 未来 5 年关系议题观察（活跃度 + 同步度；不读喜忌 / 配偶星）
# ---------------------------------------------------------------------------
_HE_TYPES = {"六合", "半合", "拱合"}
_NEG_TYPES = {"六冲", "子卯刑", "局部刑", "自刑", "六害", "相破"}


def _activity_level(points: int) -> tuple[str, str]:
    if points <= ACTIVITY_THRESHOLDS["low_max"]:
        return "低", "低"
    if points <= ACTIVITY_THRESHOLDS["medium_max"]:
        return "中", "中"
    return "高", "高"


def _year_signals(c: Chart, side: str, y: int, yz: str, include_dayun: bool = True) -> dict:
    dz = c.pillars[2]["zhi"]
    rels = branch_relations_v2(dz, yz)
    seen = set()
    signals = []
    for r in rels:
        if r["type"] in ("无明显关系", "同支"):
            continue
        key = ("YEAR_REL", r["type"])
        if key in seen:
            continue
        seen.add(key)
        w = ACTIVITY_WEIGHTS.get(r["type"], 1)
        signals.append({"side": side, "rule_id": "YEAR_REL", "relation_type": r["type"],
                        "weight": w, "chars": f"{dz}—{yz}",
                        "text": f"流年支 {yz} 与夫妻宫 {dz}：{r['type']}"})
    d = _dayun_for(c, y) if include_dayun else None
    if d and d.get("start_year") == y:
        signals.append({"side": side, "rule_id": "DAYUN_CHANGE", "relation_type": "DAYUN_CHANGE",
                        "weight": ACTIVITY_WEIGHTS["DAYUN_CHANGE"], "chars": d.get("ganzhi") or "",
                        "text": f"换大运（{d.get('ganzhi', '—')}）"})
    return {"signals": signals, "points": sum(s["weight"] for s in signals),
            "dayun": d.get("ganzhi") if d else None, "dayun_change": bool(d and d.get("start_year") == y)}


def _topics_from_relations(rel_types: list[str]) -> list[str]:
    topics = []
    if any(r in _HE_TYPES for r in rel_types):
        topics.append("关系协同与共同安排")
    if any(r in _NEG_TYPES for r in rel_types):
        topics.append("变化、边界与沟通安排")
    if "DAYUN_CHANGE" in rel_types:
        topics.append("阶段环境变化")
    return topics or ["平稳，无明显结构性引动"]


def marriage_activity_couple(a: Chart, b: Chart, as_of: int) -> dict:
    rows = []
    for y in range(as_of, as_of + ACTIVITY_YEARS):
        yg, yz = _year_ganzhi(y)
        sa = _year_signals(a, "A", y, yz)
        sb = _year_signals(b, "B", y, yz)
        total = sa["points"] + sb["points"]
        lvl, lvl_cn = _activity_level(total)
        if sa["points"] == 0 and sb["points"] == 0:
            sync, sync_cn = "none", "无明显引动"
        elif sa["points"] > 0 and sb["points"] > 0:
            sync, sync_cn = "both", "双方同时活跃"
        else:
            sync, sync_cn = "single", "单方活跃"
        types = [s["relation_type"] for s in sa["signals"] + sb["signals"]]
        rows.append({
            "year": y, "ganzhi": yg + yz,
            "points_A": sa["points"], "points_B": sb["points"], "total_points": total,
            "level": lvl, "level_label": lvl_cn + "活跃度",
            "sync": sync, "sync_label": sync_cn,
            "signals_A": sa["signals"], "signals_B": sb["signals"],
            "topics": _topics_from_relations(types),
            "dayun_A": sa["dayun"], "dayun_B": sb["dayun"],
        })
    summary = "；".join(f"{r['year']} {r['level']}活跃 / {r['sync_label']}" for r in rows)
    return {
        "key": "ACTIVITY", "name": "未来 5 年关系议题观察", "years": rows,
        "summary": summary,
        "thresholds": dict(ACTIVITY_THRESHOLDS), "weights": dict(ACTIVITY_WEIGHTS),
        "note": "只做结构性议题活跃度与双方同步度观察，不评分、不预测结婚 / 分手，不使用配偶星与喜忌计分。",
        "rule_id": "M-ACTIVITY-01", "rule_version": MARRIAGE_VERSION,
    }


def marriage_activity_single(c: Chart, as_of: int) -> dict:
    rows = []
    for y in range(as_of, as_of + ACTIVITY_YEARS):
        yg, yz = _year_ganzhi(y)
        s = _year_signals(c, "A", y, yz)
        lvl, lvl_cn = _activity_level(s["points"])
        types = [x["relation_type"] for x in s["signals"]]
        rows.append({
            "year": y, "ganzhi": yg + yz, "points": s["points"], "level": lvl,
            "level_label": lvl_cn + "活跃度", "signals": s["signals"],
            "topics": _topics_from_relations(types), "dayun": s["dayun"],
        })
    return {
        "key": "ACTIVITY_SELF", "name": "未来 5 年关系议题观察", "years": rows,
        "summary": "；".join(f"{r['year']} {r['level']}活跃" for r in rows),
        "thresholds": dict(ACTIVITY_THRESHOLDS), "weights": dict(ACTIVITY_WEIGHTS),
        "note": "单人结构性观察，不评分、不预测是否结婚 / 遇正缘。",
        "rule_id": "M-ACTIVITY-SELF", "rule_version": MARRIAGE_VERSION,
    }