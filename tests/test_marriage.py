# -*- coding: utf-8 -*-
"""婚恋合盘模式（marriage-2.1 / 规格 v1.5）测试。

覆盖：五维规则向量、跨维独立性、A/B 对称、未来 5 年议题活跃度/同步度、
CL3 静态门控 + 12 时辰变形回归 + 补时辰 diff、依据账本 v2、报告与 CLI。
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

import partner_engine
from partner_engine import constants as K
from partner_engine.bazi_adapter import build_chart
from partner_engine.marriage_dimensions import (
    ACTIVITY_THRESHOLDS, ACTIVITY_WEIGHTS, CL3_FORBIDDEN_DEPS, CL3_RULE_GATE,
    RULE_INPUT_DEPS, SUPPLY_EPS, _activity_level, _year_signals, branch_relations_v2,
    branch_score_v2, day_dimension_v2, day_pillar_narrative, friction_dimension_v2, global_branch_patterns,
    marriage_activity_couple, marriage_activity_single, month_struct_dimension_v2,
    rule_allowed_in_cl3, spouse_palace, stem_relation_v2, supply_dimension_v2,
    score_zone, ten_god_stance, tone_dimension_v2,
)
from partner_engine.behavior_profile import behavior_tendencies
from partner_engine.marriage_engine import SCORE_BANDS, _score_band, analyze_marriage, marriage_cl3_diff
from partner_engine.marriage_profiles import (
    BANNED_WORDS, DISCLAIMERS, MARRIAGE_PARAM_REGISTRY, MARRIAGE_RULE_REGISTRY, PAIR_TOPIC,
)
from partner_engine.report import _marriage_behavior_lines, render_marriage_markdown


def _chart(day_gan="甲", day_zhi="子", **kw):
    pillars = kw.pop("pillars", [
        {"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "子"},
        {"gan": day_gan, "zhi": day_zhi}, {"gan": "甲", "zhi": "子"},
    ])
    ch = SimpleNamespace(
        day_gan=day_gan, day_element={"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
                                      "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}[day_gan],
        pillars=pillars, yongshen=["火"], jishen=["水"], shares={}, da_yun=[], name="测试")
    for k, v in kw.items():
        setattr(ch, k, v)
    return ch


def _couple_input():
    return json.load(open("examples/sample_marriage_couple_input.json", encoding="utf-8"))


def _self_input():
    return json.load(open("examples/sample_marriage_self_input.json", encoding="utf-8"))


def _cl1_couple_input():
    inp = _couple_input()
    for tag, (y, m, d, h) in (("person_a", (1990, 6, 15, 10)), ("person_b", (1991, 8, 20, 9))):
        b = inp["persons"][tag]["birth"]
        b.pop("city", None)
        b.update({"calendar": "公历", "y": y, "m": m, "d": d, "h": h, "minute": 30, "lon": 117.3, "truesun": True})
    return inp


def _assert_no_banned(text: str):
    hits = [w for w in BANNED_WORDS if w in text]
    assert not hits, f"banned words: {hits}"


def _strip_disclaimers(md: str) -> str:
    keep = []
    for line in md.splitlines():
        if any(line.startswith(p) for p in ("- 本报告是", "- 五维观察", "- 报告不写", "- 报告不提供")):
            continue
        if line.startswith("| M-CONSENT") or line.startswith("| M-COMPARE"):
            continue
        keep.append(line)
    return "\n".join(keep)


# ---------------------------------------------------------------------------
# 1. DAY：日支全量多重关系 + 截断 ±22 + 完整三合/三刑不进入 pair 分
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("a,b,expected", [
    ("子", "丑", 70.0), ("申", "子", 62.0), ("申", "辰", 54.0), ("子", "午", 30.0),
    ("子", "卯", 34.0), ("寅", "巳", 28.0), ("寅", "亥", 62.0), ("巳", "申", 52.0),
    ("辰", "辰", 38.0), ("子", "子", 50.0), ("辰", "午", 50.0), ("寅", "申", 28.0),
    ("子", "未", 38.0), ("丑", "午", 38.0), ("卯", "辰", 38.0), ("申", "亥", 38.0), ("酉", "戌", 38.0),
    ("子", "酉", 42.0), ("卯", "午", 42.0), ("辰", "丑", 42.0), ("未", "戌", 32.0),
    ("丑", "戌", 40.0), ("丑", "未", 28.0), ("午", "午", 38.0), ("酉", "酉", 38.0), ("亥", "亥", 38.0),
    ("子", "辰", 62.0), ("巳", "酉", 62.0), ("酉", "丑", 62.0), ("寅", "午", 62.0),
    ("午", "戌", 62.0), ("亥", "卯", 62.0), ("亥", "未", 54.0), ("寅", "戌", 54.0), ("巳", "丑", 54.0),
])
def test_branch_vectors(a, b, expected):
    r = branch_score_v2(a, b)
    assert r["score"] == pytest.approx(expected)
    assert -22.0 <= r["offset"] <= 22.0


def test_branch_multi_relations_and_pair_cap():
    r = branch_score_v2("寅", "申")
    types = [x["type"] for x in r["relations"]]
    assert types == ["六冲", "局部刑"]
    assert r["raw_offset"] == -30.0 and r["offset"] == -22.0 and r["score"] == 28.0
    r2 = branch_score_v2("寅", "亥")
    assert [x["type"] for x in r2["relations"]] == ["六合", "相破"]
    assert r2["raw_offset"] == 12.0 and r2["score"] == 62.0


def test_global_branch_patterns_narrative_only():
    gp = global_branch_patterns(["申", "子", "辰", "午", "寅", "巳"])
    assert any(x["type"] == "完整三合" for x in gp) and any(x["type"] == "完整三刑" for x in gp)
    # 跨盘完整结构不改变日支 pair 分
    a = _chart("甲", "申", pillars=[{"gan": "甲", "zhi": "申"}, {"gan": "甲", "zhi": "子"},
                                    {"gan": "甲", "zhi": "申"}, {"gan": "甲", "zhi": "午"}])
    b = _chart("己", "辰", pillars=[{"gan": "己", "zhi": "辰"}, {"gan": "戊", "zhi": "寅"},
                                    {"gan": "己", "zhi": "辰"}, {"gan": "己", "zhi": "巳"}])
    d = day_dimension_v2(a, b)
    assert d["score"] == 54.0 and d["relation_names"] == ["拱合"]


# ---------------------------------------------------------------------------
# 2. TONE：天干映射、相冲可配置、对称
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("a,b,expected", [("甲", "己", 78.0), ("甲", "丙", 70.0), ("甲", "甲", 60.0),
                                          ("甲", "戊", 42.0), ("甲", "庚", 36.0),
                                          ("乙", "辛", 36.0), ("丙", "壬", 36.0), ("丁", "癸", 36.0)])
def test_tone_vectors(a, b, expected):
    ca, cb = _chart(a), _chart(b)
    d = tone_dimension_v2(ca, cb)
    assert d["score"] == expected
    assert tone_dimension_v2(cb, ca)["score"] == expected  # A/B 对称


def test_tone_chong_switch():
    d = tone_dimension_v2(_chart("甲"), _chart("庚"), chong_enabled=False)
    assert d["stem_relation"] == "相克" and d["score"] == 42.0
    assert stem_relation_v2("甲", "庚", chong_enabled=True)["type"] == "相冲"
    for x, y in (("乙", "辛"), ("丙", "壬"), ("丁", "癸")):
        off = stem_relation_v2(x, y, chong_enabled=False)
        assert off["type"] == "相克" and off["score"] == 42.0
        on = stem_relation_v2(x, y, chong_enabled=True)
        assert on["type"] == "相冲" and on["score"] == 36.0


# ---------------------------------------------------------------------------
# 3. SUPPLY：唯一读喜忌；权重归一；c∈[-1,1]；象限 eps；极值
# ---------------------------------------------------------------------------
def test_supply_constants_and_deps():
    assert SUPPLY_EPS == 0.03
    assert RULE_INPUT_DEPS["SUPPLY"] == ("pillars_all", "hour_gan", "hour_zhi", "hour_present", "yongshen_full")
    assert all("yongshen_full" not in v and "hour_present" not in v for k, v in RULE_INPUT_DEPS.items() if k not in ("SUPPLY", "FRICTION", "ACTIVITY", "SHARES", "STAR"))
    assert CL3_FORBIDDEN_DEPS == {"hour_gan", "hour_zhi", "hour_present", "yongshen_full", "dayun"}
    for k, deps in RULE_INPUT_DEPS.items():
        assert rule_allowed_in_cl3(k) == (not (set(deps) & CL3_FORBIDDEN_DEPS)), k
        assert CL3_RULE_GATE[k] == rule_allowed_in_cl3(k)


def test_supply_weights_and_example(monkeypatch):
    from partner_engine import marriage_dimensions as md
    a = _chart("甲", "子", yongshen=["火"], jishen=["水"])
    b = _chart("己", "丑", yongshen=["水"], jishen=["火"])
    w = {"木": 0.0, "火": 0.55, "土": 0.0, "金": 0.0, "水": 0.45}
    monkeypatch.setattr(md, "_elements_weights", lambda c: dict(w))
    d = supply_dimension_v2(a, b)
    assert sum(d["W_A"].values()) == pytest.approx(1.0)
    assert -1.0 <= d["c_AB"] <= 1.0 and -1.0 <= d["c_BA"] <= 1.0
    assert d["c_AB"] == pytest.approx(-0.10) and d["c_BA"] == pytest.approx(0.10)
    assert d["score"] == 50.0 and d["subtype"] == "单方得利（B 旺 A）"
    assert d["contradicting_signals"]  # 单方得利属于并存 / 反向信号


def test_supply_extremes_and_eps(monkeypatch):
    from partner_engine import marriage_dimensions as md
    a = _chart("甲", "子", yongshen=["水"], jishen=["火"])
    b = _chart("己", "丑", yongshen=["水"], jishen=["火"])
    monkeypatch.setattr(md, "_elements_weights", lambda c: {"木": 0.0, "火": 0.0, "土": 0.0, "金": 0.0, "水": 1.0})
    d1 = supply_dimension_v2(a, b)
    assert d1["score"] == 100.0 and d1["subtype"] == "双向互益"
    a2 = _chart("甲", "子", yongshen=["火"], jishen=["水"])
    b2 = _chart("己", "丑", yongshen=["火"], jishen=["水"])
    d0 = supply_dimension_v2(a2, b2)
    assert d0["score"] == 0.0 and d0["subtype"] == "双向消耗"
    # eps 边界：恰好 0.03 不算严格大于，归中性；0.031 才双向互益
    w_edge = {"木": 0.0, "火": 0.515, "土": 0.0, "金": 0.0, "水": 0.485}
    monkeypatch.setattr(md, "_elements_weights", lambda c: dict(w_edge))
    d_edge = supply_dimension_v2(a2, b2)
    assert d_edge["c_AB"] == pytest.approx(0.03, abs=1e-4)
    assert d_edge["subtype"] == "中性"
    w_more = {"木": 0.0, "火": 0.516, "土": 0.0, "金": 0.0, "水": 0.484}
    monkeypatch.setattr(md, "_elements_weights", lambda c: dict(w_more))
    assert supply_dimension_v2(a2, b2)["subtype"] == "双向互益"


def test_supply_yongshen_jishen_overlap_raises():
    a = _chart("甲", "子", yongshen=["火", "水"], jishen=["水"])
    with pytest.raises(ValueError, match="CL4"):
        supply_dimension_v2(a, _chart("己", "丑"))


# ---------------------------------------------------------------------------
# 4. FRICTION：四组柱对 + 权重 + 截断 + 混合信号 + 不随喜忌变化
# ---------------------------------------------------------------------------
def test_friction_pairs_weights_and_contra():
    a = _chart("甲", "寅", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "丙", "zhi": "寅"},
                                    {"gan": "甲", "zhi": "寅"}, {"gan": "庚", "zhi": "申"}])
    b = _chart("己", "申", pillars=[{"gan": "己", "zhi": "丑"}, {"gan": "壬", "zhi": "申"},
                                    {"gan": "己", "zhi": "申"}, {"gan": "甲", "zhi": "午"}])
    d = friction_dimension_v2(a, b)
    pairs = {p["code"]: p for p in d["pairs"]}
    assert set(pairs) == {"YY", "HH"}
    assert [pairs[k]["weight"] for k in ("YY", "HH")] == [0.50, 0.50]
    for p in pairs.values():
        assert -22.0 <= p["offset"] <= 22.0
        assert p["score"] == pytest.approx(50.0 + p["offset"])
        assert len(p["relations"]) >= 1
    # 年×年 与 时×时 等权对称（交换 A/B 后总分一致）
    d2 = friction_dimension_v2(b, a)
    assert d2["score"] == d["score"]
    # 仅保留两组同类柱对，不再包含日×月 / 月×日跨柱对
    assert all(p["code"] in {"YY", "HH"} for p in d["pairs"])
    # 修改喜忌不改变 FRICTION
    a_sw = copy.copy(a); a_sw.yongshen = ["水"]; a_sw.jishen = ["火"]
    b_sw = copy.copy(b); b_sw.yongshen = ["木"]; b_sw.jishen = ["金"]
    assert friction_dimension_v2(a_sw, b_sw)["score"] == d["score"]
    assert friction_dimension_v2(a_sw, b_sw)["pairs"] == d["pairs"]


def test_friction_scope_ignores_day_month_and_pair_topic_cleanup():
    # 日干、日支、月干、月支变化都不应影响外围摩擦；只有年柱 / 时柱进入 FRICTION。
    a = _chart("甲", "子", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "丙", "zhi": "寅"},
                                    {"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "子"}])
    b = _chart("己", "丑", pillars=[{"gan": "己", "zhi": "卯"}, {"gan": "丁", "zhi": "卯"},
                                    {"gan": "己", "zhi": "丑"}, {"gan": "己", "zhi": "丑"}])
    base = friction_dimension_v2(a, b)["score"]
    for idx, part, val in [(2, "gan", "丙"), (2, "zhi", "午"), (1, "gan", "庚"), (1, "zhi", "申")]:
        a2 = copy.copy(a); a2.pillars = [dict(p) for p in a.pillars]; a2.pillars[idx][part] = val
        if idx == 2 and part == "gan":
            a2.day_gan = val
        assert friction_dimension_v2(a2, b)["score"] == base
    # 年干变化应进入 FRICTION
    a3 = copy.copy(a); a3.pillars = [dict(p) for p in a.pillars]; a3.pillars[0]["gan"] = "丙"
    assert friction_dimension_v2(a3, b)["score"] != base
    # 已移除的跨柱对主题不得继续留在对外映射表中
    assert set(PAIR_TOPIC) == {"年柱×年柱", "月柱×月柱", "时柱×时柱"}
    assert "日柱×月柱" not in PAIR_TOPIC and "月柱×日柱" not in PAIR_TOPIC


def test_friction_contradicting_mixed_pair():
    # 年柱×年柱：天干五合（+28）与地支六冲（−20）并存 → 柱对净 +8，同柱对正负混合
    a = _chart("甲", "子", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "子"},
                                    {"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "子"}])
    b = _chart("己", "午", pillars=[{"gan": "己", "zhi": "午"}, {"gan": "己", "zhi": "子"},
                                    {"gan": "己", "zhi": "子"}, {"gan": "己", "zhi": "子"}])
    d = friction_dimension_v2(a, b)
    yy = d["pairs"][0]
    assert yy["code"] == "YY" and yy["offset"] == 8.0 and yy["score"] == 58.0
    assert any(x["signal_id"] == "SIG-FR-YY" for x in d["contradicting_signals"])


@pytest.mark.parametrize("code,column", [("YY", 0), ("HH", 3)])
def test_friction_two_pairs_independent_source(code, column):
    a = _chart("甲", "子", pillars=[{"gan": "甲", "zhi": "子"}] * 4)
    b_pillars = [{"gan": "甲", "zhi": "子"}] * 4
    b_pillars[column] = {"gan": "甲", "zhi": "午"}
    b = _chart("甲", "子", pillars=b_pillars)
    d = friction_dimension_v2(a, b)
    pairs = {p["code"]: p for p in d["pairs"]}
    assert pairs[code]["branch_offset"] == -20.0
    for other in ("YY", "HH"):
        if other != code:
            assert pairs[other]["branch_offset"] == 0.0
    assert [p["weight"] for p in d["pairs"]] == [0.50, 0.50]


# ---------------------------------------------------------------------------
# 5. MONTH_STRUCT：0.7 月支 + 0.3 月干
# ---------------------------------------------------------------------------
def test_month_struct_formula_and_symmetry():
    a = _chart("甲", "子", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "丙", "zhi": "寅"},
                                    {"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "子"}])
    b = _chart("己", "丑", pillars=[{"gan": "己", "zhi": "午"}, {"gan": "壬", "zhi": "申"},
                                    {"gan": "己", "zhi": "丑"}, {"gan": "己", "zhi": "午"}])
    d = month_struct_dimension_v2(a, b)
    exp = round(0.7 * d["month_branch_score"] + 0.3 * d["month_stem_score"], 1)
    assert d["score"] == pytest.approx(exp)
    assert d["month_branch_relations"] and d["month_stem_relation"]
    d2 = month_struct_dimension_v2(b, a)
    assert d2["score"] == d["score"]


def test_month_struct_multiple_relations_and_hour_isolation():
    a = _chart("甲", "子", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "寅"},
                                    {"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "子"}])
    b = _chart("甲", "巳", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "巳"},
                                    {"gan": "甲", "zhi": "巳"}, {"gan": "甲", "zhi": "子"}])
    d = month_struct_dimension_v2(a, b)
    assert [x["type"] for x in d["month_branch_relations"]] == ["六害", "局部刑"]
    assert d["month_stem_relation"] == "同气"
    expected = round(0.7 * d["month_branch_score"] + 0.3 * d["month_stem_score"], 1)
    assert d["score"] == pytest.approx(expected)

    a2 = copy.copy(a); a2.pillars = [dict(p) for p in a.pillars]
    a2.pillars[3] = {"gan": "丙", "zhi": "午"}
    b2 = copy.copy(b); b2.pillars = [dict(p) for p in b.pillars]
    b2.pillars[3] = {"gan": "丁", "zhi": "未"}
    d2 = month_struct_dimension_v2(a2, b2)
    assert d2["score"] == d["score"] and d2["month_branch_relations"] == d["month_branch_relations"]


# ---------------------------------------------------------------------------
# 6. 跨维独立性 + A/B 对称 + 改时柱不影响 DAY/TONE/MONTH
# ---------------------------------------------------------------------------
def _five_dims(a, b, chong=True):
    return {
        "DAY": day_dimension_v2(a, b)["score"],
        "SUPPLY": supply_dimension_v2(a, b)["score"],
        "TONE": tone_dimension_v2(a, b, chong)["score"],
        "FRICTION": friction_dimension_v2(a, b, chong)["score"],
        "MONTH_STRUCT": month_struct_dimension_v2(a, b, chong)["score"],
    }


def test_swap_yongshen_jishen_only_changes_supply():
    raw = _cl1_couple_input()
    a = build_chart(raw["persons"]["person_a"], as_of_year=2026)
    b = build_chart(raw["persons"]["person_b"], as_of_year=2026)
    base = _five_dims(a, b)
    b2 = copy.copy(b)
    b2.yongshen, b2.jishen = list(b.jishen), list(b.yongshen)
    changed = _five_dims(a, b2)
    for k in ("DAY", "TONE", "FRICTION", "MONTH_STRUCT"):
        assert changed[k] == base[k]
    assert changed["SUPPLY"] != base["SUPPLY"]


def test_ab_swap_scores_and_activity_invariant():
    raw = _cl1_couple_input()
    a = build_chart(raw["persons"]["person_a"], as_of_year=2026)
    b = build_chart(raw["persons"]["person_b"], as_of_year=2026)
    ab, ba = _five_dims(a, b), _five_dims(b, a)
    assert ab == ba
    act_ab = marriage_activity_couple(a, b, 2026)
    act_ba = marriage_activity_couple(b, a, 2026)
    for r1, r2 in zip(act_ab["years"], act_ba["years"]):
        assert r1["total_points"] == r2["total_points"]
        assert r1["level"] == r2["level"]
        assert r1["sync"] == r2["sync"]
        assert r1["points_A"] == r2["points_B"] and r1["points_B"] == r2["points_A"]


def test_change_hour_not_change_day_tone_month():
    raw = _cl1_couple_input()
    r1 = analyze_marriage(raw)
    raw2 = copy.deepcopy(raw)
    raw2["persons"]["person_b"]["birth"]["h"] = (raw2["persons"]["person_b"]["birth"]["h"] + 3) % 24
    r2 = analyze_marriage(raw2)
    for k in ("DAY", "TONE", "MONTH_STRUCT"):
        assert r1["dimensions"][k]["score"] == r2["dimensions"][k]["score"]
    assert r1["persons"]["B"]["pillars"][2] == r2["persons"]["B"]["pillars"][2]
    assert r1["persons"]["B"]["pillars"][3] != r2["persons"]["B"]["pillars"][3]
    # 时柱变化时，FRICTION 的时×时柱对随之变化，且 DAY/TONE/MONTH 不变
    assert r1["dimensions"]["FRICTION"]["pairs"][1]["chars"] != r2["dimensions"]["FRICTION"]["pairs"][1]["chars"]


# ---------------------------------------------------------------------------
# 7. 未来 5 年关系议题观察：权重 / 多关系分别计数 / 去重 / 不跨年累积 / 阈值 / 同步度
# ---------------------------------------------------------------------------
def test_activity_weights_and_thresholds():
    assert ACTIVITY_WEIGHTS["六冲"] == 3
    assert ACTIVITY_WEIGHTS["子卯刑"] == 2 and ACTIVITY_WEIGHTS["局部刑"] == 2
    assert ACTIVITY_WEIGHTS["自刑"] == 2 and ACTIVITY_WEIGHTS["六害"] == 2
    assert ACTIVITY_WEIGHTS["相破"] == 1 and ACTIVITY_WEIGHTS["六合"] == 1
    assert ACTIVITY_WEIGHTS["半合"] == 1 and ACTIVITY_WEIGHTS["拱合"] == 1
    assert ACTIVITY_WEIGHTS["DAYUN_CHANGE"] == 2
    assert _activity_level(0)[0] == "低" and _activity_level(1)[0] == "低"
    assert _activity_level(2)[0] == "中" and _activity_level(4)[0] == "中"
    assert _activity_level(5)[0] == "高"
    assert ACTIVITY_THRESHOLDS == {"low_max": 1, "medium_max": 4}


def test_activity_multiple_relations_counted_separately():
    # 夫妻宫寅，流年支申：六冲 3 + 局部刑 2 = 5（高），两关系分别计数
    c = _chart("甲", "寅", da_yun=[])
    s = _year_signals(c, "A", 2026, "申", include_dayun=False)
    rel_types = sorted(x["relation_type"] for x in s["signals"])
    assert rel_types == ["六冲", "局部刑"]
    assert s["points"] == 5
    # 同支 / 无明显关系不计分
    assert _year_signals(c, "A", 2026, "寅", include_dayun=False)["points"] == 0


def test_activity_dedupe_and_no_cross_year_accumulation(monkeypatch):
    from partner_engine import marriage_dimensions as md
    seq = {2026: ("甲", "午"), 2027: ("乙", "未"), 2028: ("丙", "申"), 2029: ("丁", "酉"), 2030: ("戊", "巳")}
    monkeypatch.setattr(md, "_year_ganzhi", lambda y: seq[y])
    a = _chart("甲", "子", da_yun=[])
    b = _chart("己", "午", da_yun=[])
    act = marriage_activity_couple(a, b, 2026)
    rows = {r["year"]: r for r in act["years"]}
    assert len(rows) == 5
    # 2026 午：子午六冲 3；午午自刑 2 → 5（高），双方同时活跃
    assert rows[2026]["points_A"] == 3 and rows[2026]["points_B"] == 2
    assert rows[2026]["total_points"] == 5 and rows[2026]["level"] == "高"
    assert rows[2026]["sync"] == "both" and rows[2026]["sync_label"] == "双方同时活跃"
    # 2027 未 与 子 六害 2，与 午 六合 1 → 3（中），双方同时活跃
    assert rows[2027]["total_points"] == 3 and rows[2027]["sync"] == "both"
    # 2028 申 与 子 半合 1，与 午 无明显 → 单方活跃（低）
    assert rows[2028]["points_A"] == 1 and rows[2028]["points_B"] == 0
    assert rows[2028]["level"] == "低" and rows[2028]["sync"] == "single"
    # 2029 酉 与 子 相破 1，与 午 相破 1 → both；2030 巳 与 子/午 均无明显 → none
    assert rows[2030]["total_points"] == 0 and rows[2030]["sync"] == "none"
    # 不跨年累积：每年点数只来自当年
    assert all(r["total_points"] == r["points_A"] + r["points_B"] for r in act["years"])
    # 同步度三值覆盖
    assert {r["sync"] for r in act["years"]} == {"none", "single", "both"}


def test_activity_dayun_change_signal(monkeypatch):
    from partner_engine import marriage_dimensions as md
    seq = {2026: ("甲", "寅"), 2027: ("乙", "卯"), 2028: ("丙", "辰"), 2029: ("丁", "巳"), 2030: ("戊", "午")}
    monkeypatch.setattr(md, "_year_ganzhi", lambda y: seq[y])
    c = _chart("甲", "子", da_yun=[{"start_year": 2028, "end_year": 2037, "ganzhi": "戊申"}])
    s = _year_signals(c, "A", 2028, "辰", include_dayun=True)
    assert any(x["rule_id"] == "DAYUN_CHANGE" and x["weight"] == 2 for x in s["signals"])
    assert s["points"] >= 2
    single = marriage_activity_single(c, 2026)
    assert len(single["years"]) == 5


# ---------------------------------------------------------------------------
# 8. 双人 / 单人正常路径与前端兼容输出
# ---------------------------------------------------------------------------
def test_couple_sample_basic_v2():
    r = analyze_marriage(_couple_input())
    assert r["ok"] is True and r["mode"] == "marriage" and r["entry"] == "couple"
    assert r["status"] == "完成" and r["cl"] == "CL2"
    assert r["score_suppressed"] is False
    sc = r["score"]
    assert sc["label"] == "合盘倾向分" and sc["max"] == 100
    assert sc["total"] == r["internal_index"]["total"]
    assert sc["plan"] == "A" and sc["weights"] == K.MARRIAGE_WEIGHTS
    assert sc["band"] and sc["summary"] and "不是婚姻成功率" in sc["note"]
    pos = sc["position"]
    assert pos["band"] == "P80–P90" and pos["percentile"] == 88.0 and pos["n"] == 800
    assert pos["direction"] == "higher_better" and pos["reference_version"] == "marriage-ref-2026.4"
    idx = r["internal_index"]
    assert idx["plan"] == "A" and idx["weights"] == K.MARRIAGE_WEIGHTS
    assert idx["weights"] == {"DAY": 0.20, "SUPPLY": 0.23, "TONE": 0.26, "FRICTION": 0.17, "MONTH_STRUCT": 0.14}
    assert 0 <= idx["total"] <= 100
    assert set(r["dimensions"]) == {"DAY", "SUPPLY", "TONE", "FRICTION", "MONTH_STRUCT"}
    for d in r["dimensions"].values():
        assert d["available"] is True and isinstance(d["score"], float)
    assert set(r["persons"]) == {"A", "B"}
    assert r["persons"]["A"]["pillars"] == ["庚午", "庚辰", "庚午", "己卯"]
    assert r["persons"]["B"]["pillars"] == ["戊辰", "癸亥", "己卯", "辛未"]
    assert r["persons"]["A"]["day_pillar"] == "庚午" and r["persons"]["B"]["day_pillar"] == "己卯"
    assert r["relationship_activity"]["key"] == "ACTIVITY" and len(r["relationship_activity"]["years"]) == 5
    assert r["spouse_palaces"]["A"]["main_ten_god"] and r["spouse_palaces"]["B"]["main_ten_god"]
    assert r["cl3"] is None
    # 观察卡：最多 3 条线索 / 3 条议题 / 1—3 个问题
    card = r["observation_card"]
    assert len(card["complementary"]) <= 3 and len(card["topics"]) <= 3
    assert 1 <= len(card["questions"]) <= 3
    assert card["limited"] == (len(card["complementary"]) == 0)
    if card["limited"]:
        assert "当前可识别的线索有限" in card["limited_text"]
    assert r["highlights"] == card["complementary"] and r["cautions"] == card["topics"]
    assert r["advice"] and r["verify"]


def test_couple_behavior_hypotheses_are_hypotheses_only():
    banned = ("人品好", "人品差", "不诚信", "不可靠", "背叛", "成功率", "排名", "淘汰", "录用", "托付",
              "出资", "分红", "退出", "回款", "定价", "现金流", "商业化", "违约")
    r = analyze_marriage(_couple_input())
    assert r["meta"]["calc_versions"]["behavior"]["version"] == "behavior-0.1"
    assert r["meta"]["calc_versions"]["behavior"]["label"] == "相处倾向假设"
    for tag in ("A", "B"):
        bh = r["persons"][tag]["behavior"]
        assert bh["version"] == "behavior-0.1"
        assert isinstance(bh["items"], list)
        payload = json.dumps(bh, ensure_ascii=False)
        for word in banned:
            assert word not in payload, word
        work_words = ("职责", "权限", "方案讨论", "成果", "平台", "现金流", "定价", "回款", "分红", "竞争意识")
        for work_word in work_words:
            assert work_word not in payload, work_word
        for not_marriage in ("信用", "履约", "得分", "六向", "承压底色", "长期兑现", "承诺兑现", "推进慢", "对照记录",
                             "顺逆境", "补位", "压力边界", "能做到的条件"):
            assert not_marriage not in payload, not_marriage
        assert "相处倾向" in bh["scope"] and "忠诚度" in bh["scope"]
        assert "相处观察" in bh["disclaimer"]
        if bh["top_direction"]:
            assert bh["top_direction"] not in ("经营与获利", "创意与输出", "决策与管理", "资源与支持", "行动与竞争", "风险与承载")
        for legacy_category in ("承载力倾向", "做事风格", "利益边界", "承诺兑现倾向", "变现倾向"):
            assert legacy_category not in payload, legacy_category
        for item in bh["items"]:
            assert item["code"] and item["category"] and item["label"]
            assert item["evidence"] and item["caution"] and item["scope"]
            if item["code"].startswith("BH-GEJU-"):
                assert item["category"] == "关系底色"
            item_text = json.dumps(item, ensure_ascii=False)
            for old_direction in ("经营与获利", "创意与输出", "决策与管理", "资源与支持", "行动与竞争", "风险与承载"):
                assert old_direction not in item_text, old_direction
    md = render_marriage_markdown(r)
    assert "### A · 相处倾向假设" in md and "### B · 相处倾向假设" in md
    assert "行为倾向假设" not in md
    assert "传统命理视角的相处倾向假设" in md
    assert "相处倾向 behavior-0.1" in md
    assert "天干比劫：比肩×2" in md and "比肩、比肩" not in md
    assert "具体相处事例" in md and "现实案例" not in md
    assert "现实能力评级" not in md and "现实能力判断" in md


def test_future_observation_default_closed_and_opt_in():
    raw = _couple_input()
    raw.pop("rules", None)
    closed = analyze_marriage(raw)
    assert closed["future_enabled"] is False and closed["relationship_activity"] is None
    assert any("未开启大运 / 未来议题观察" in n for n in closed["notes"])

    raw["rules"] = {"include_future": False}
    off = analyze_marriage(raw)
    assert off["future_enabled"] is False and off["relationship_activity"] is None

    raw["rules"] = {"include_future": True}
    on = analyze_marriage(raw)
    assert on["future_enabled"] is True and on["relationship_activity"] is not None
    assert len(on["relationship_activity"]["years"]) == 5

    s_raw = _self_input()
    s_raw.pop("rules", None)
    s_closed = analyze_marriage(s_raw)
    assert s_closed["future_enabled"] is False and s_closed["self_profile"]["activity"] is None
    s_raw["rules"] = {"include_future": True}
    s_on = analyze_marriage(s_raw)
    assert s_on["future_enabled"] is True and s_on["self_profile"]["activity"] is not None


def test_future_flag_parsing_and_disabled_report_wording():
    raw = _couple_input()
    for val in ("false", "0", "off", "no", 0):
        raw["rules"] = {"include_future": val}
        assert analyze_marriage(raw)["future_enabled"] is False, val
    for val in ("true", "1", "on", "yes", 1, 2, True):
        raw["rules"] = {"include_future": val}
        assert analyze_marriage(raw)["future_enabled"] is True, val
    # rules 内的显式值优先于顶层旧兼容字段
    raw["rules"] = {"include_future": False}
    raw["future_observation"] = True
    assert analyze_marriage(raw)["future_enabled"] is False
    raw.pop("rules", None)
    assert analyze_marriage(raw)["future_enabled"] is True
    raw.pop("future_observation")
    raw["include_dayun"] = "false"
    assert analyze_marriage(raw)["future_enabled"] is False
    raw["include_dayun"] = True
    assert analyze_marriage(raw)["future_enabled"] is True
    raw.pop("include_dayun")
    raw["rules"] = "not-a-dict"
    assert analyze_marriage(raw)["future_enabled"] is False

    off_raw = _couple_input()
    off_raw["rules"] = {"include_future": False}
    off = analyze_marriage(off_raw)
    md = render_marriage_markdown(off)
    assert "未开启大运 / 未来议题观察：本次输入未开启该项" in md
    assert "补时辰后再看" not in md
    assert "五维结构观察 + 未来议题观察" not in md
    assert "五维结构观察 + 现实确认问题" in md

    self_off_raw = _self_input()
    self_off_raw["rules"] = {"include_future": False}
    self_off = analyze_marriage(self_off_raw)
    self_md = render_marriage_markdown(self_off)
    assert "未开启大运 / 未来议题观察：本次输入未开启该项" in self_md
    assert "补时辰后再看" not in self_md
    assert "只呈现夫妻宫与十神结构与未来 5 年" not in self_md
    assert any("只呈现夫妻宫与十神结构。" == n.split("；")[-1] for n in self_off["notes"])

    # 开关开启时关注项不加“未开启”；关闭时明确标注
    focus_off = copy.deepcopy(off_raw); focus_off["focus"] = ["timing"]
    assert "（本次未开启）" in render_marriage_markdown(analyze_marriage(focus_off))
    focus_on = copy.deepcopy(focus_off); focus_on["rules"] = {"include_future": True}
    assert "（本次未开启）" not in render_marriage_markdown(analyze_marriage(focus_on))

    # CL3 仍使用“时辰未知”文案，不受未来观察开关影响
    cl3_raw = _couple_input(); cl3_raw["persons"]["person_b"]["birth"].pop("h", None)
    cl3_raw["rules"] = {"include_future": True}
    cl3_md = render_marriage_markdown(analyze_marriage(cl3_raw))
    assert "时辰未知（CL3）：大运与完整四柱不可用" in cl3_md
    assert "本次输入未开启该项" not in cl3_md


def test_couple_internal_index_formula():
    r = analyze_marriage(_couple_input())
    dims = r["dimensions"]
    expected = round(0.20 * dims["DAY"]["score"] + 0.23 * dims["SUPPLY"]["score"] +
                     0.26 * dims["TONE"]["score"] + 0.17 * dims["FRICTION"]["score"] +
                     0.14 * dims["MONTH_STRUCT"]["score"] + 1e-9, 1)
    assert r["internal_index"]["total"] == pytest.approx(expected, abs=0.05)
    # 三套权重方案登记：A/B/C 各自和为 1
    for plan, w in K.MARRIAGE_WEIGHT_PLANS.items():
        assert sum(w.values()) == pytest.approx(1.0)
        assert set(w) == {"DAY", "SUPPLY", "TONE", "FRICTION", "MONTH_STRUCT"}


def test_couple_deterministic_digest():
    r1 = analyze_marriage(_couple_input())
    r2 = analyze_marriage(_couple_input())
    assert r1["digest_sha256"] == r2["digest_sha256"]
    assert json.dumps(r1, ensure_ascii=False, sort_keys=True) == json.dumps(r2, ensure_ascii=False, sort_keys=True)


def test_note_does_not_participate_in_calculation():
    raw = _cl1_couple_input(); a = analyze_marriage(raw)
    raw["note"] = "这是一段完全不同的备注，中文与 English 123"
    b = analyze_marriage(raw)
    assert b["note"] == raw["note"] and b["digest_sha256"] != a["digest_sha256"]
    for k in ("DAY", "SUPPLY", "TONE", "FRICTION", "MONTH_STRUCT"):
        assert a["dimensions"][k]["score"] == b["dimensions"][k]["score"]


def test_stage_rel_type_focus_defaults():
    raw = _couple_input()
    raw.pop("relationship_stage", None); raw.pop("relationship_type", None)
    raw["focus"] = ["compat", "invalid", "conflict", "needs", "timing", "window", "self", "compat"]
    r = analyze_marriage(raw)
    assert r["stage"] == "dating" and r["relationship_type"] == "unspecified"
    assert r["star_enabled"] is False
    assert "不限定 / 不说明" in r["rel_type_label"]
    assert r["focus"]["keys"] == ["compat", "conflict", "needs", "timing", "window", "self"]
    assert len(r["focus"]["hints"]) == 6

    invalid = {**_couple_input(), "relationship_type": "spirit_partner"}
    r_invalid = analyze_marriage(invalid)
    assert r_invalid["relationship_type"] == "unspecified"
    assert r_invalid["star_enabled"] is False

    r2 = analyze_marriage({**_self_input(), "relationship_stage": "single", "focus": "window"})
    assert r2["focus"]["keys"] == ["window"]


def test_consent_optional_and_recorded():
    raw = _cl1_couple_input(); raw.pop("consent", None)
    r = analyze_marriage(raw)
    assert r["ok"] is True
    raw["consent"] = {"notices_confirmed": True, "notice_items": [True, True, True]}
    r2 = analyze_marriage(raw)
    assert "边界告知：已确认（3/3 项）" in render_marriage_markdown(r2)


def test_entry_default_and_mode_override():
    r = analyze_marriage({"persons": {"person_a": _couple_input()["persons"]["person_a"],
                                      "person_b": _couple_input()["persons"]["person_b"]}})
    assert r["entry"] == "couple" and r["ok"] is True
    r2 = analyze_marriage({"mode": "partnership", "persons": {"person_a": _couple_input()["persons"]["person_a"],
                                                              "person_b": _couple_input()["persons"]["person_b"]}})
    assert r2["mode"] == "marriage" and r2["entry"] == "couple"
    raw = _couple_input(); raw["entry"] = "couple"; raw["persons"].pop("person_b")
    r3 = analyze_marriage(raw)
    assert r3["entry"] == "couple" and r3["ok"] is False and r3["code"] == "CL4"


def test_spouse_star_enabled_and_disabled():
    r = analyze_marriage(_couple_input())
    assert r["star_enabled"] is True
    assert r["spouse_stars"]["A"]["category"] == "财"
    assert r["spouse_stars"]["B"]["category"] == "官杀"
    raw = _cl1_couple_input(); raw["relationship_type"] = "same"
    r2 = analyze_marriage(raw)
    assert r2["star_enabled"] is False and r2["spouse_stars"] == {"A": None, "B": None}
    assert "未启用" in r2["star_note"]
    raw2 = _cl1_couple_input(); raw2["persons"]["person_a"].pop("sex")
    r3 = analyze_marriage(raw2)
    assert r3["star_enabled"] is False and r3["spouse_stars"]["A"] is None


def test_ten_god_stance_and_palace_direction():
    a, b = _chart("庚"), _chart("己")
    s = ten_god_stance(a, b)
    assert s["A_sees_B"]["ten_god"] == "正印" and s["B_sees_A"]["ten_god"] == "伤官"
    assert "A 看 B" in s["detail"] and "B 看 A" in s["detail"]
    # 寅申多重关系：夫妻宫本气 / 已知三柱
    p = spouse_palace(_chart("甲", "寅", pillars=[{"gan": "甲", "zhi": "寅"}, {"gan": "甲", "zhi": "申"},
                                                   {"gan": "甲", "zhi": "寅"}, {"gan": "甲", "zhi": "申"}]), include_hour=False, hour_unknown=True)
    assert p["own_relations_scope"] == "year_month_only"
    assert "（已知三柱内：年 / 月支；日支为本宫）" in p["own_relations_text"] and "时支未知未纳入" in p["own_relations_text"]
    assert all(x["pos"] in ("年支", "月支") for x in p["own_relations"])


# ---------------------------------------------------------------------------
# 9. 我的婚姻底色（单人）
# ---------------------------------------------------------------------------
def test_self_sample_basic():
    r = analyze_marriage(_self_input())
    assert r["ok"] is True and r["entry"] == "self" and r["status"] == "完成"
    assert r["score"] is None and r["internal_index"] is None and r["score_suppressed"] is True
    assert r["dimensions"] == {} and r["relationship_activity"] is None
    prof = r["self_profile"]
    assert set(prof["keywords"]) == {"强吸引与担当", "自主与空间感", "先沟通再决定"}
    assert prof["spouse_palace"]["key"] == "SPOUSE_PALACE"
    assert prof["star_enabled"] is True and prof["spouse_star"]["category"] == "官杀"
    assert prof["share_signals"] and prof["element_top"]
    assert prof["activity"]["key"] == "ACTIVITY_SELF" and len(prof["activity"]["years"]) == 5
    assert prof["advice"] and prof["verify"]
    assert r["observation_card"]["limited"] is True


def test_self_behavior_hypotheses_are_hypotheses_only():
    banned = ("人品好", "人品差", "不诚信", "不可靠", "背叛", "成功率", "排名", "淘汰", "录用", "托付",
              "出资", "分红", "退出", "回款", "定价", "现金流", "商业化", "违约")
    r = analyze_marriage(_self_input())
    assert r["meta"]["calc_versions"]["behavior"]["version"] == "behavior-0.1"
    assert r["meta"]["calc_versions"]["behavior"]["label"] == "相处倾向假设"
    bh = r["self_profile"]["behavior"]
    assert bh["version"] == "behavior-0.1"
    assert isinstance(bh["items"], list)
    payload = json.dumps(bh, ensure_ascii=False)
    for word in banned:
        assert word not in payload, word
    for work_word in ("职责", "权限", "方案讨论", "成果", "平台", "现金流", "定价", "回款", "分红", "竞争意识"):
        assert work_word not in payload, work_word
    for not_marriage in ("信用", "履约", "得分", "六向", "承压底色", "长期兑现", "承诺兑现", "推进慢", "对照记录"):
        assert not_marriage not in payload, not_marriage
    assert "相处倾向" in bh["scope"] and "忠诚度" in bh["scope"]
    assert "相处观察" in bh["disclaimer"]
    if bh["top_direction"]:
        assert bh["top_direction"] not in ("经营与获利", "创意与输出", "决策与管理", "资源与支持", "行动与竞争", "风险与承载")
    for legacy_category in ("承载力倾向", "做事风格", "利益边界", "承诺兑现倾向", "变现倾向"):
        assert legacy_category not in payload, legacy_category
    for item in bh["items"]:
        assert item["code"] and item["category"] and item["label"]
        assert item["evidence"] and item["caution"] and item["scope"]
        if item["code"].startswith("BH-GEJU-"):
            assert item["category"] == "关系底色"
        item_text = json.dumps(item, ensure_ascii=False)
        for old_direction in ("经营与获利", "创意与输出", "决策与管理", "资源与支持", "行动与竞争", "风险与承载"):
            assert old_direction not in item_text, old_direction
    md = render_marriage_markdown(r)
    assert "### 我的 · 相处倾向假设" in md
    assert "行为倾向假设" not in md
    assert "传统命理视角的相处倾向假设" in md
    assert "相处倾向 behavior-0.1" in md


def test_marriage_behavior_branch_wording_is_relationship_context():
    ch = _chart(
        shares={"比劫": 0.10, "食伤": 0.05, "财": 0.05, "官杀": 0.10, "印": 0.70},
        upstream={"geju": "测试格", "ge_status": "真破格", "clean_level": ""},
        tag="身弱无根",
    )
    bh = behavior_tendencies(ch, None, mode="marriage")
    payload = json.dumps(bh, ensure_ascii=False)
    codes = {item["code"] for item in bh["items"]}
    assert {"BH-GEJU-BROKEN", "BH-STYLE-CAUTIOUS-SLOW", "BH-CAI-WEAK"}.issubset(codes)
    for word in ("信用", "履约", "得分", "六向", "承压底色", "长期兑现", "承诺兑现", "推进慢", "对照记录"):
        assert word not in payload, word
    assert "长期稳定与承诺落实需核验" in payload
    assert "回应偏慢" in payload
    for word in ("顺逆境", "补位", "压力边界", "能做到的条件"):
        assert word not in payload, word

    ch2 = _chart(
        shares={"比劫": 0.10, "食伤": 0.60, "财": 0.10, "官杀": 0.10, "印": 0.10},
        upstream={"geju": "", "ge_status": "", "clean_level": ""},
        tag="中和",
    )
    bh2 = behavior_tendencies(ch2, None, mode="marriage")
    payload2 = json.dumps(bh2, ensure_ascii=False)
    assert "BH-COMMITMENT-CHECK" in {item["code"] for item in bh2["items"]}
    assert "承诺落实需核验" in payload2
    assert "结合日常表现核验" in payload2
    for word in ("承诺兑现", "对照记录", "实际可兑现条件", "交付能力", "能做到的条件"):
        assert word not in payload2, word
    assert "超出实际能办到的范围" in payload2

    ch3 = _chart(
        shares={"比劫": 0.10, "食伤": 0.10, "财": 0.20, "官杀": 0.50, "印": 0.10},
        upstream={"geju": "", "ge_status": "", "clean_level": ""},
        tag="中和",
    )
    bh3 = behavior_tendencies(ch3, None, mode="marriage")
    payload3 = json.dumps(bh3, ensure_ascii=False)
    assert "BH-STYLE-DRIVEN" in {item["code"] for item in bh3["items"]}
    assert "压力反应" in payload3 and "压力边界" not in payload3


def test_marriage_behavior_report_handles_empty_items_and_registers_version():
    lines = _marriage_behavior_lines(
        {"behavior": {"summary": "盘面信号不足，可结合日常相处与现实经历继续观察",
                      "disclaimer": "传统命理视角的相处倾向假设，不证明人品、忠诚度、现实能力或可靠性。",
                      "items": []}},
        "A",
    )
    assert lines[0] == "### A · 相处倾向假设"
    assert any("暂未形成足够的相处倾向线索" in x for x in lines)
    assert any("传统命理视角的相处倾向假设" in x for x in lines)
    assert _marriage_behavior_lines({}, "A") == []


def test_self_star_disabled_same_or_missing_sex():
    raw = _self_input(); raw["relationship_type"] = "same"
    r = analyze_marriage(raw)
    assert r["star_enabled"] is False and r["self_profile"]["spouse_star"] is None
    raw2 = _self_input(); raw2["persons"]["person_a"].pop("sex")
    r2 = analyze_marriage(raw2)
    assert r2["star_enabled"] is False


def test_self_deterministic_and_note_not_affect():
    a = analyze_marriage(_self_input())
    b = analyze_marriage(_self_input())
    assert a["digest_sha256"] == b["digest_sha256"]
    raw = _self_input(); raw["note"] = "不同备注"
    c = analyze_marriage(raw)
    assert c["self_profile"]["share_signals"] == a["self_profile"]["share_signals"]


# ---------------------------------------------------------------------------
# 10. 报告：章节 / 无总分 / 无禁用词 / 无 Python 字面量
# ---------------------------------------------------------------------------
def test_v21_zone_labels_and_band_partitions():
    """v2.1：维度内 5 档分区 + 总分 7 档分区；只改标签，不改公式。"""
    from partner_engine import constants as KK
    assert KK.MARRIAGE_WEIGHTS == {"DAY": 0.20, "SUPPLY": 0.23, "TONE": 0.26, "FRICTION": 0.17, "MONTH_STRUCT": 0.14}
    # 维度分区边界：结构维 65/55/45/35；TONE 65/55/45/40；SUPPLY 65/55/45/35
    assert score_zone(65, "structure") == ("strong_positive", "明显偏合")
    assert score_zone(64.9, "structure") == ("mild_positive", "偏合")
    assert score_zone(55, "structure") == ("mild_positive", "偏合")
    assert score_zone(54.9, "structure") == ("neutral", "混合或中性")
    assert score_zone(45, "structure") == ("neutral", "混合或中性")
    assert score_zone(44.9, "structure") == ("mild_negative", "偏冲")
    assert score_zone(35, "structure") == ("mild_negative", "偏冲")
    assert score_zone(34.9, "structure") == ("strong_negative", "明显偏冲")
    assert score_zone(42, "tone") == ("mild_negative", "偏冲")
    assert score_zone(36, "tone") == ("strong_negative", "明显偏冲")
    assert score_zone(60, "tone") == ("mild_positive", "偏合")
    assert score_zone(50, "supply") == ("neutral", "中性")
    assert score_zone(66, "supply") == ("strong_positive", "明显互益")
    assert score_zone(34, "supply") == ("strong_negative", "明显偏耗")
    # 总分 7 档边界
    assert [b[1] for b in SCORE_BANDS] == ["high", "lean_high", "slight_high", "balanced", "slight_low", "lean_low", "low"]
    cases = [(62, "high"), (61.9, "lean_high"), (58, "lean_high"), (57.9, "slight_high"),
             (55, "slight_high"), (54.9, "balanced"), (52, "balanced"), (51.9, "slight_low"),
             (49, "slight_low"), (48.9, "lean_low"), (45, "lean_low"), (44.9, "low")]
    for total, key in cases:
        assert _score_band(total)["key"] == key, (total, key)
    # 维度结果与报告展示分区标签/新权重
    r = analyze_marriage(_couple_input())
    for k, d in r["dimensions"].items():
        assert d.get("zone_key") and d.get("zone_label"), k
    md = render_marriage_markdown(r)
    assert "分区" in md and "五维权重" in md
    assert "夫妻宫 20% / 五行供需 23% / 日主互动 26% / 外围摩擦 17% / 月柱互助 14%" in md
    assert "78 / 70 / 60 / 42 / 36" in md and "78 / 70 / 60 / 50 / 40" not in md


def test_v21_friction_month_separate_relation_label_and_zone():
    """外围摩擦 / 月柱互助同时保留关系方向标签与分区标签；报告第 6、7 章同步。"""
    r = analyze_marriage(_couple_input())
    for key in ("FRICTION", "MONTH_STRUCT"):
        d = r["dimensions"][key]
        assert d["label"] in {"合类信号为主", "冲刑类信号为主", "合与磨并存", "无明显合冲"}, (key, d["label"])
        assert d["zone_key"] and d["zone_label"], key
    md = render_marriage_markdown(r)
    chapter3 = md.split("## 3 日主互动基调（TONE）")[1].split("## 4 夫妻宫互动")[0]
    assert "分区" in chapter3
    chapter6 = md.split("## 6 外围摩擦")[1].split("## 7 月柱互助")[0]
    chapter7 = md.split("## 7 月柱互助")[1].split("## 8 各自的婚姻底色")[0]
    assert "分区" in chapter6 and "分区" in chapter7
    supply = r["dimensions"]["SUPPLY"]
    assert "来源方成熟五行能量" in supply["formula"] and "目标方 P" in supply["formula"]
    claims = {e["id"]: e["claim"] for e in r["evidence_ledger"]}
    for trigger_id, dim_key in (("E-M-DAY-TRIGGER", "DAY"), ("E-M-SUPPLY-TRIGGER", "SUPPLY"),
                                ("E-M-FRICTION-TRIGGER", "FRICTION"), ("E-M-MONTH-TRIGGER", "MONTH_STRUCT")):
        zone = r["dimensions"][dim_key]["zone_label"]
        assert zone in claims[trigger_id], (trigger_id, claims[trigger_id])


def test_couple_report_sections_and_no_banned_words():
    r = analyze_marriage(_couple_input())
    md = render_marriage_markdown(r)
    for sec in ("## 1 合盘速览", "**关系观察卡**", "## 3 日主互动基调（TONE）",
                "## 4 夫妻宫互动（DAY）", "## 5 五行供需（SUPPLY）", "## 6 外围摩擦（FRICTION）",
                "## 7 月柱互助（MONTH_STRUCT）", "## 9 未来 5 年关系议题观察（活跃度 + 双方同步度）",
                "## 11 相处建议与核验清单", "## 12 方法与边界", "## 13 附录：依据账本"):
        assert sec in md, sec
    assert "marriage-2.1" in md
    assert all("marriage-1.0" not in line or "M-LEGACY" in line for line in md.splitlines())
    assert "综合倾向分" not in md and "上等婚" not in md
    _assert_no_banned(_strip_disclaimers(md))
    assert "None" not in md and "{'" not in md and "True" not in md


def test_couple_report_conclusion_first_and_footnote():
    r = analyze_marriage(_couple_input())
    md = render_marriage_markdown(r)
    sec1 = md.split("## 2 双方命盘摘要")[0]
    assert "**合盘倾向分**：**60.6 / 100**" in sec1
    assert sec1.index("合盘倾向分") < sec1.index("关系观察卡") < sec1.index("置信度")
    for old in ("- **模型**", "- **对外边界**", "- **它不是**", "**关系观察卡（不是关系评分）**"):
        assert old not in sec1, old
    assert "> 口径：" in sec1 and "不是结婚成功率" in sec1
    # 置信度细节从开头移到方法与边界
    assert "置信度说明" in md and "出生地按城市" in md


def test_self_report_sections_and_no_banned_words():
    r = analyze_marriage(_self_input())
    md = render_marriage_markdown(r)
    for sec in ("## 1 婚姻底色速览", "## 3 夫妻宫：我在亲密关系里需要什么",
                "## 4 十神结构与关系模式", "## 5 伴侣星与吸引线索",
                "## 6 未来 5 年关系议题观察", "## 7 自我观察卡：现实确认问题",
                "## 9 方法与边界", "## 10 附录：依据账本"):
        assert sec in md, sec
    assert "marriage-2.1" in md
    assert all("marriage-1.0" not in line or "M-LEGACY" in line for line in md.splitlines())
    _assert_no_banned(_strip_disclaimers(md))
    assert "None" not in md and "{'" not in md


# ---------------------------------------------------------------------------
# 11. CL3：静态依赖门控 / 12 时辰变形回归 / 补时辰 diff
# ---------------------------------------------------------------------------
def test_cl3_static_gate_and_12_hour_invariance():
    raw = _couple_input(); raw["persons"]["person_b"]["birth"].pop("h")
    r = analyze_marriage(raw)
    assert r["ok"] is True and r["cl"] == "CL3" and "时辰未知" in r["status"]
    assert r["score"] is None and r["internal_index"] is None and r["score_suppressed"] is True
    avail = {k: v["available"] for k, v in r["dimensions"].items()}
    assert avail == {"DAY": True, "SUPPLY": False, "TONE": True, "FRICTION": False, "MONTH_STRUCT": True}
    for k in ("DAY", "SUPPLY", "TONE", "FRICTION", "MONTH_STRUCT"):
        assert r["dimensions"][k]["score"] is None
    for k in ("DAY", "TONE", "MONTH_STRUCT"):
        d = r["dimensions"][k]
        assert d["available"] is True
        assert not ({"offset", "raw_offset", "stem_offset", "month_branch_score", "month_stem_score"} & set(d))
        assert "zone_key" not in d and "zone_label" not in d
        assert all("offset" not in x for x in (d.get("relations") or []) + (d.get("month_branch_relations") or []))
    assert r["persons"]["B"]["pillars"][3] == "时柱未知"
    assert r["persons"]["B"]["wangshuai_tag"] is None and r["persons"]["B"]["yongshen"] == [] and r["persons"]["B"]["jishen"] == []
    assert "behavior" not in r["persons"]["A"] and "behavior" not in r["persons"]["B"]
    assert "behavior" not in r["meta"]["calc_versions"]
    assert "相处倾向 behavior" not in render_marriage_markdown(r)
    assert r["relationship_activity"] is None and r["spouse_stars"] == {"A": None, "B": None}
    assert r["spouse_palaces"]["B"]["own_relations_scope"] == "year_month_only"
    assert "（已知三柱内：年 / 月支；日支为本宫）" in r["spouse_palaces"]["B"]["own_relations_text"] and "时支未知未纳入" in r["spouse_palaces"]["B"]["own_relations_text"]
    assert r["cl3"]["candidate_count"] == 12  # 只有 B 未知：12 时辰变形测试
    assert r["cl3"]["invariance_test"] == {"passed": True, "candidates_tested": 12, "scope": "all_public_structural_fields"}
    assert set(r["cl3"]["suppressed_fields"]) >= {"SUPPLY 五行供需", "FRICTION 外围摩擦", "关系议题观察"}
    # 账本只保留 hour_dependency == none
    assert r["evidence_ledger"] and all(e["hour_dependency"] == "none" for e in r["evidence_ledger"])
    trigger_claims = [e["claim"] for e in r["evidence_ledger"] if e["id"].startswith("E-M-") and "TRIGGER" in e["id"]]
    assert trigger_claims and not any("· —" in c for c in trigger_claims)
    assert not any(
        (label or "") in c
        for k in ("DAY", "TONE", "MONTH_STRUCT")
        for c in trigger_claims
        for label in [r["dimensions"][k].get("zone_label")]
        if label
    )
    # 不展示任何候选分数
    md = render_marriage_markdown(r)
    assert "时辰未知（CL3）" in md and "不展示候选分数" in md


def test_cl3_both_unknown_and_self():
    raw = _couple_input()
    for tag in ("person_a", "person_b"):
        raw["persons"][tag]["birth"].pop("h")
    r = analyze_marriage(raw)
    assert r["cl"] == "CL3" and r["cl3"]["candidate_count"] == 144 and r["cl3"]["invariance_test"]["passed"]
    rs = _self_input(); rs["persons"]["person_a"]["birth"].pop("h")
    s = analyze_marriage(rs)
    assert s["cl"] == "CL3" and s["self_profile"]["activity"] is None
    assert s["self_profile"]["share_signals"] == [] and s["self_profile"]["spouse_star"] is None
    assert s["cl3"]["candidate_count"] == 12 and s["cl3"]["invariance_test"]["passed"]
    assert s["score"] is None and s["internal_index"] is None
    assert all(e["hour_dependency"] == "none" for e in s["evidence_ledger"])


def test_cl3_supplement_diff_not_silent():
    raw = _couple_input()
    raw_cl3 = copy.deepcopy(raw); raw_cl3["persons"]["person_b"]["birth"].pop("h")
    prev = analyze_marriage(raw_cl3)
    curr = analyze_marriage(raw)
    diff = marriage_cl3_diff(prev, curr)
    assert diff is not None
    assert diff["kept"] and diff["added"]
    added_ids = {x["id"] for x in diff["added"]}
    assert {"SUPPLY", "FRICTION", "ACTIVITY"} <= added_ids
    changed_ids = {x["id"] for x in diff["changed"]}
    assert "PALACE_B_OWN" in changed_ids
    ch = next(x for x in diff["changed"] if x["id"] == "PALACE_B_OWN")
    assert ch["before"] != ch["after"] and "时支" in ch["reason"] and "补充时辰" in ch["reason"]
    # A 侧时辰原本已知，但 CL3 统一只展示年 / 月支；恢复时支引动也显式列为 changed，不静默覆盖
    ch_a = next(x for x in diff["changed"] if x["id"] == "PALACE_A_OWN")
    assert "恢复时支原局引动" in ch_a["reason"]
    assert {"TONE", "DAY", "MONTH_STRUCT", "PALACE_A", "PALACE_B"} <= {x["id"] for x in diff["kept"]}
    assert diff["removed"] == []
    # 非 CL3 结果不生成 diff
    assert marriage_cl3_diff(curr, curr) is None


# ---------------------------------------------------------------------------
# 12. 依据账本 v2
# ---------------------------------------------------------------------------
def test_evidence_ledger_v2_fields_and_enums():
    r = analyze_marriage(_couple_input())
    ledger = r["evidence_ledger"]
    assert ledger
    assert {e["claim_type"] for e in ledger} == {
        "chart_fact", "rule_trigger", "rule_interpretation", "interaction_hypothesis", "reality_question"}
    assert {e["layer"] for e in ledger} == {"calculation", "hypothesis", "verification"}
    assert "time_window" in {e["certainty_scope"] for e in ledger}
    assert "reality_prompt" in {e["certainty_scope"] for e in ledger}
    assert "full_chart_supply" in {e["certainty_scope"] for e in ledger}
    for e in ledger:
        for f in ("layer", "claim_type", "certainty_scope", "limitations", "contradicting_signals",
                  "evidence_status", "validation_level", "source_signal_ids", "hour_dependency",
                  "four", "input_snapshot"):
            assert f in e, (e.get("id"), f)
        assert e["validation_level"] == "rule_only_not_empirical"
        assert e["hour_independent"] is (e["hour_dependency"] == "none")
        assert set(e["four"]) == {"panmian", "rule", "interpretation", "advice"}
        assert all(isinstance(e["four"][k], str) and e["four"][k] for k in e["four"])
        assert e["evidence_status"] in ("complete_rule_trace", "partial_hour_missing", "rule_coverage_partial")
    # 各维度都有 L1 rule_trigger 与 L2 分条
    by_rule = {}
    for e in ledger:
        by_rule.setdefault(e["rule_id"], set()).add(e["claim_type"])
    for rid in ("M-DAY-01", "M-TONE-01", "M-SUPPLY-01", "M-FRICTION-01", "M-MONTH-01", "M-ACTIVITY-01"):
        assert {"rule_trigger", "interaction_hypothesis"} <= by_rule[rid] or "rule_interpretation" in by_rule[rid], rid
    assert "M-CARD-01" in by_rule and by_rule["M-CARD-01"] == {"reality_question"}


def test_self_evidence_ledger_and_question_types():
    r = analyze_marriage(_self_input())
    ledger = r["evidence_ledger"]
    assert {e["claim_type"] for e in ledger} == {
        "chart_fact", "rule_trigger", "rule_interpretation", "interaction_hypothesis", "reality_question"}
    assert all(e["input_snapshot"]["entry"] == "self" for e in ledger)


# ---------------------------------------------------------------------------
# 13. 版本 / 参数 / CL4 / 拒出 / CLI
# ---------------------------------------------------------------------------
def test_versions_and_registry():
    assert partner_engine.__version__ == "0.8.2"
    assert K.ENGINE_VERSION == "0.8.2"
    assert K.MARRIAGE_VERSION == "marriage-2.1" == partner_engine.MARRIAGE_VERSION
    assert K.MARRIAGE_SPEC_VERSION == "v1.5"
    assert len(MARRIAGE_PARAM_REGISTRY) == 15
    assert len(DISCLAIMERS) == 6
    r = analyze_marriage(_cl1_couple_input())
    assert r["meta"]["engine_version"] == "0.8.2" and r["meta"]["marriage_version"] == "marriage-2.1"
    assert r["meta"]["marriage_spec_version"] == "v1.5"
    assert len(r["param_registry"]) == 15 and len(r["disclaimers"]) == 6
    assert len(r["rule_registry"]) == len(MARRIAGE_RULE_REGISTRY) == 21
    for rule in r["rule_registry"]:
        for f in ("rule_id", "effective_version", "calculation_enabled", "input_deps", "parameters"):
            assert f in rule, f
    assert {x["effective_version"] for x in r["rule_registry"]} == {"marriage-2.1", "marriage-1.0"}
    assert {x["rule_id"] for x in r["rule_registry"] if not x["calculation_enabled"]} == {
        "M-LEGACY-D1", "M-LEGACY-D4", "M-LEGACY-D5", "M-LEGACY-D6", "M-LEGACY-WINDOW", "M-LEGACY-SUPERSTAR"}
    assert {p["id"] for p in r["param_registry"]} >= {
        "M-W", "M-DAY-01", "M-SUPPLY-01", "M-TONE-01", "M-STEM-CHONG", "M-FRICTION-01",
        "M-MONTH-01", "M-ZONE-01", "M-ACTIVITY-01", "M-ACTIVITY-Y", "M-STAR", "M-CL3", "M-CONSENT", "M-COMPARE", "M-MININFO"}


def test_cl4_missing_birth_and_invalid_year():
    raw = _couple_input(); raw["persons"]["person_b"]["birth"].pop("d")
    r = analyze_marriage(raw)
    assert r["ok"] is False and r["code"] == "CL4" and "出生日期缺失" in r["reason"]
    md = render_marriage_markdown(r)
    assert "拒出报告" in md and "CL4" in md
    for bad in (1800, 2201, 2026.5, "abc", True):
        raw2 = _couple_input(); raw2["as_of_year"] = bad
        r2 = analyze_marriage(raw2)
        assert r2["ok"] is False and r2["code"] == "CL4" and "分析基准年" in r2["reason"]


def test_self_missing_birth_date_cl4():
    raw = _self_input(); raw["persons"]["person_a"]["birth"].pop("m")
    r = analyze_marriage(raw)
    assert r["ok"] is False and r["code"] == "CL4" and "我的婚姻底色" in r["reason"]


def test_cli_marriage_subcommand(tmp_path):
    out_j, out_m = tmp_path / "o.json", tmp_path / "o.md"
    p = subprocess.run([sys.executable, "-m", "partner_engine.cli", "marriage",
                        "-i", "examples/sample_marriage_couple_input.json", "-j", str(out_j), "-m", str(out_m)],
                       capture_output=True, text=True, check=False)
    assert p.returncode == 0, p.stderr
    assert "marriage=marriage-2.1" in p.stdout and "合盘倾向分" in p.stdout
    data = json.loads(out_j.read_text(encoding="utf-8"))
    assert data["ok"] is True and data["score"]["total"] == 60.6
    assert "## 1 合盘速览" in out_m.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 14. 规格 v1.4 §8.1 / §8.2 硬验收向量补充
# ---------------------------------------------------------------------------
def test_day_relation_full_matrix_and_no_third_branch():
    cases = {
        "同支": ("子", "子"), "六合": ("子", "丑"), "半合": ("寅", "午"), "拱合": ("申", "辰"),
        "六冲": ("子", "午"), "子卯刑": ("子", "卯"), "局部刑": ("寅", "巳"),
        "自刑": ("午", "午"), "六害": ("申", "亥"), "相破": ("卯", "午"),
        "无明显关系": ("子", "寅"),
    }
    for rel, (a, b) in cases.items():
        types = [x["type"] for x in branch_score_v2(a, b)["relations"]]
        assert rel in types, (rel, types)
    # 无第三支时不得出现完整三合 / 三刑；三支齐全时仅生成叙事，不改变 DAY 分
    assert global_branch_patterns(["申", "子", "丑", "寅", "午"]) == []
    gp = global_branch_patterns(["申", "子", "辰"])
    assert any(x["type"] == "完整三合" for x in gp)


def test_supply_c_extremes_single_direction_and_eps_1e4(monkeypatch):
    from partner_engine import marriage_dimensions as md
    a = _chart("甲", "子", yongshen=["木"], jishen=["金"])
    b = _chart("己", "丑", yongshen=["木"], jishen=["金"])

    def run(wa, wb, ya, ja, yb, jb):
        a.yongshen, a.jishen = list(ya), list(ja)
        b.yongshen, b.jishen = list(yb), list(jb)
        monkeypatch.setattr(md, "_elements_weights", lambda c: dict(wa if c is a else wb))
        return supply_dimension_v2(a, b)

    pure_water = {"木": 0, "火": 0, "土": 0, "金": 0, "水": 1}
    pure_fire = {"木": 0, "火": 1, "土": 0, "金": 0, "水": 0}
    # c = +1 / −1 / 0 与理论极值
    d = run(pure_water, pure_water, ["水"], [], ["水"], [])
    assert d["c_AB"] == 1 and d["c_BA"] == 1 and d["score"] == 100.0 and d["subtype"] == "双向互益"
    d = run(pure_water, pure_water, ["火"], ["水"], ["火"], ["水"])
    assert d["c_AB"] == -1 and d["c_BA"] == -1 and d["score"] == 0.0 and d["subtype"] == "双向消耗"
    d = run(pure_water, pure_water, ["木"], ["金"], ["木"], ["金"])
    assert d["c_AB"] == 0 and d["c_BA"] == 0 and d["score"] == 50.0 and d["subtype"] == "中性"
    # 单向得利双向覆盖：A 旺 B 与 B 旺 A
    d_ab = run(pure_water, pure_fire, ["金"], ["木"], ["水"], ["火"])
    assert d_ab["c_AB"] == 1 and d_ab["c_BA"] == 0 and d_ab["subtype"] == "单方得利（A 旺 B）" and d_ab["score"] == 75.0
    # 单方得利：来源方 A 在 B 喜用（木）上恰为 20% 中性基准 → c_AB=0；B 纯火对 A 喜用（火）→ c_BA=1
    w_neutral = {"木": 0.2, "火": 0.8, "土": 0, "金": 0, "水": 0}
    d_ba = run(w_neutral, pure_fire, ["火"], [], ["木"], [])
    assert d_ba["c_AB"] == 0 and d_ba["c_BA"] == 1 and d_ba["subtype"] == "单方得利（B 旺 A）" and d_ba["score"] == 75.0
    # 新的中性基准口径：来源方完全不含目标方喜用且无真正忌神时，喜用占比为 0 落在负端
    d_neg = run(pure_water, pure_fire, ["火"], [], ["木"], [])
    assert d_neg["c_AB"] == -1 and d_neg["c_BA"] == 1 and d_neg["score"] == 50.0
    # 正负抵消：c_AB=+0.5, c_BA=−0.5 → 中性 + 并存反向信号
    w_pos = {"木": 0, "火": 0.75, "土": 0, "金": 0, "水": 0.25}
    w_neg = {"木": 0, "火": 0, "土": 0, "金": 0, "水": 1}
    # A: 水 W，B 喜水忌火 → c_AB=+0.75...；换用显式权重构造 ±0.5
    w_a = {"木": 0, "火": 0.5, "土": 0, "金": 0, "水": 0.5}
    w_b = {"木": 0, "火": 0.5, "土": 0, "金": 0, "水": 0.5}
    d_cancel = run(w_a, w_b, ["水"], ["火"], ["火"], ["水"])
    assert d_cancel["c_AB"] == 0.0 and d_cancel["c_BA"] == 0.0 and d_cancel["score"] == 50.0
    # eps ±0.0001：0.0301 判互益，0.0299 判中性
    w_plus = {"木": 0, "火": 0.51505, "土": 0, "金": 0, "水": 0.48495}
    a.yongshen, a.jishen = ["火"], ["水"]; b.yongshen, b.jishen = ["火"], ["水"]
    monkeypatch.setattr(md, "_elements_weights", lambda c: dict(w_plus))
    d_plus = supply_dimension_v2(a, b)
    assert d_plus["c_AB"] == pytest.approx(0.0301, abs=1e-5) and d_plus["subtype"] == "双向互益"
    w_minus = {"木": 0, "火": 0.51495, "土": 0, "金": 0, "水": 0.48505}
    monkeypatch.setattr(md, "_elements_weights", lambda c: dict(w_minus))
    d_minus = supply_dimension_v2(a, b)
    assert d_minus["c_AB"] == pytest.approx(0.0299, abs=2e-5) and d_minus["subtype"] == "中性"


def test_friction_clamp_all_pairs_and_mixed_contra():
    # 四组柱对分别触发；单对 ±22 截断；同柱对正负混合列 contra
    a = _chart("甲", "寅", pillars=[
        {"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "子"},
        {"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "寅"}])
    b = _chart("己", "午", pillars=[
        {"gan": "己", "zhi": "丑"}, {"gan": "己", "zhi": "申"},
        {"gan": "己", "zhi": "巳"}, {"gan": "己", "zhi": "申"}])
    d = friction_dimension_v2(a, b)
    pairs = {p["code"]: p for p in d["pairs"]}
    assert set(pairs) == {"YY", "HH"}
    assert all(-22.0 <= p["offset"] <= 22.0 for p in pairs.values())
    assert all(p["offset"] != 0 for p in pairs.values())
    # 年×年：甲己五合 +28 与 子丑六合 +20 合计 +48 → 截断 +22
    assert pairs["YY"]["offset"] == 22.0 and pairs["YY"]["score"] == 72.0
    # 时×时：甲己五合 +28；寅申地支全量求和后单对截断 −22 → 柱对 +6
    assert pairs["HH"]["offset"] == 6.0 and pairs["HH"]["score"] == 56.0
    # 手动按公式复算总分
    exp = round(50 + 0.5 * pairs["YY"]["offset"] + 0.5 * pairs["HH"]["offset"], 1)
    assert d["score"] == pytest.approx(exp, abs=0.05)


def test_month_struct_same_vs_opposite_direction():
    a = _chart("甲", "子", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "寅"},
                                    {"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "子"}])
    b_same = _chart("己", "丑", pillars=[{"gan": "己", "zhi": "丑"}, {"gan": "己", "zhi": "亥"},
                                         {"gan": "己", "zhi": "丑"}, {"gan": "己", "zhi": "丑"}])
    same = month_struct_dimension_v2(a, b_same)
    assert same["month_stem_relation"] == "五合" and same["month_stem_score"] == 78.0
    assert same["month_branch_relations"][0]["type"] == "六合" and same["month_branch_score"] == 62.0
    assert same["score"] == pytest.approx(0.7 * 62 + 0.3 * 78, abs=0.05)
    a_opp = _chart("甲", "子", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "丙", "zhi": "寅"},
                                         {"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "子"}])
    b_opp = _chart("辛", "申", pillars=[{"gan": "辛", "zhi": "申"}, {"gan": "辛", "zhi": "申"},
                                        {"gan": "辛", "zhi": "申"}, {"gan": "辛", "zhi": "申"}])
    opp = month_struct_dimension_v2(a_opp, b_opp)
    assert opp["month_stem_relation"] == "五合" and opp["month_branch_score"] == 28.0
    assert opp["score"] == pytest.approx(0.7 * 28 + 0.3 * 78, abs=0.05)
    # 只改时支不影响 MONTH_STRUCT
    a2 = copy.copy(a); a2.pillars = [dict(p) for p in a.pillars]; a2.pillars[3]["zhi"] = "午"
    assert month_struct_dimension_v2(a2, b_same)["score"] == same["score"]


def test_input_deps_mutation_matrix_exact():
    raw = _cl1_couple_input()
    a = build_chart(raw["persons"]["person_a"], as_of_year=2026)
    b = build_chart(raw["persons"]["person_b"], as_of_year=2026)
    def all_dims(x, y):
        return {
            "DAY": day_dimension_v2(x, y)["score"],
            "SUPPLY": supply_dimension_v2(x, y)["score"],
            "TONE": tone_dimension_v2(x, y)["score"],
            "FRICTION": friction_dimension_v2(x, y)["score"],
            "MONTH_STRUCT": month_struct_dimension_v2(x, y)["score"],
        }
    base = all_dims(a, b)
    # 五行供需已改为读取适配层的成熟喜用与 climate_energy_raw，不再直接重算四柱 chars；
    # 柱变更本身只影响结构类维度，SUPPLY 的依赖由下方单独断言。
    mutations = [
        ("day_gan", 2, "gan", "丙", {"TONE"}),
        ("day_zhi", 2, "zhi", "寅", {"DAY"}),
        ("month_gan", 1, "gan", "丙", {"MONTH_STRUCT"}),
        ("month_zhi", 1, "zhi", "子", {"MONTH_STRUCT"}),
        ("year_zhi", 0, "zhi", "子", {"FRICTION"}),
        ("hour_zhi", 3, "zhi", "子", {"FRICTION"}),
    ]
    for name, idx, part, val, expected in mutations:
        a2 = copy.copy(a); a2.pillars = [dict(p) for p in a.pillars]
        a2.pillars[idx][part] = val
        if name == "day_gan":
            a2.day_gan = val
        changed = {k for k, v in all_dims(a2, b).items() if v != base[k]}
        assert changed == expected, (name, changed, expected)
    # SUPPLY 依赖上游成熟五行能量占比与喜用；改任一输入应改变 SUPPLY
    a3 = copy.copy(a)
    a3.element_shares = {"木": 0.6, "火": 0.1, "土": 0.1, "金": 0.1, "水": 0.1}
    assert supply_dimension_v2(a3, b)["score"] != base["SUPPLY"]
    a4 = copy.copy(a); a4.yongshen = ["金"]; a4.jishen = ["木"]
    assert supply_dimension_v2(a4, b)["score"] != base["SUPPLY"]


def test_cl3_no_placeholder_leak_and_diff_integration():
    raw = _couple_input()
    raw_cl3 = copy.deepcopy(raw); raw_cl3["persons"]["person_b"]["birth"].pop("h")
    prev = analyze_marriage(raw_cl3)
    assert prev["cl3"]["dependency_gate"] == CL3_RULE_GATE
    assert prev["cl3_supplement_diff"] is None
    # 占位时辰不得泄漏到人员摘要 / 报告 / 账本
    pb = prev["persons"]["B"]
    assert pb["pillars"][3] == "时柱未知"
    assert pb["wangshuai_tag"] is None and pb["yongshen"] == [] and pb["jishen"] == []
    md_prev = render_marriage_markdown(prev)
    assert "时柱按候选时辰" not in md_prev and "时柱未知" in md_prev and "不展示候选分数" in md_prev
    assert all("时柱未知" not in p["pillars"] or p["pillars"][3] == "时柱未知" for p in (prev["persons"]["A"], prev["persons"]["B"]))
    for e in prev["evidence_ledger"]:
        assert e["hour_dependency"] == "none"
        assert "None" not in json.dumps(e, ensure_ascii=False)
    # 补时辰：经 analyze_marriage(previous_result=...) 注入 diff，digest 同步重算且与直接分析不同
    full = analyze_marriage(raw)
    with_diff = analyze_marriage(raw, previous_result=prev)
    assert with_diff["cl3_supplement_diff"] is not None
    assert with_diff["cl3_supplement_diff"]["summary"].startswith("补时辰后：")
    assert all({"id", "label", "rule_id", "before", "after", "reason"} <= set(x) for x in with_diff["cl3_supplement_diff"]["changed"])
    assert with_diff["digest_sha256"] != full["digest_sha256"]
    # 重新计算 digest 幂等
    from partner_engine.marriage_engine import _with_digest
    assert _with_digest(with_diff)["digest_sha256"] == with_diff["digest_sha256"]
    # 非 CL3 上次结果、entry 不一致都不生成 diff
    assert analyze_marriage(raw, previous_result=full).get("cl3_supplement_diff") is None
    rs = _self_input()
    assert analyze_marriage(rs, previous_result=prev).get("cl3_supplement_diff") is None
    # 单人 diff 自单模式：CL3 只含夫妻宫，补时辰后生成 diff
    rs_cl3 = copy.deepcopy(rs); rs_cl3["persons"]["person_a"]["birth"].pop("h")
    ps = analyze_marriage(rs_cl3)
    fs = analyze_marriage(rs, previous_result=ps)
    assert fs["cl3_supplement_diff"] is not None
    assert fs["cl3_supplement_diff"]["changed"][0]["id"] == "PALACE_A_OWN"


def test_rule_registry_matches_gate_and_registry_shape():
    reg = {r["rule_id"]: r for r in MARRIAGE_RULE_REGISTRY}
    assert len(reg) == 21
    for rid, r in reg.items():
        assert isinstance(r["calculation_enabled"], bool)
        assert isinstance(r["input_deps"], list) and r["input_deps"]
        assert isinstance(r["parameters"], list)
        if r["effective_version"] == "marriage-1.0":
            assert r["calculation_enabled"] is False and rid.startswith("M-LEGACY")
        else:
            assert r["effective_version"] == "marriage-2.1" and r["calculation_enabled"] is True
    active = {rid for rid, r in reg.items() if r["calculation_enabled"]}
    assert active == {
        "M-DAY-01", "M-SUPPLY-01", "M-TONE-01", "M-FRICTION-01", "M-MONTH-01",
        "M-ACTIVITY-01", "M-ACTIVITY-SELF", "M-SPOUSE-01", "M-DAY-NARRATIVE",
        "M-STAR-01", "M-SHARE-01", "M-CARD-01", "M-CARD-SELF", "M-CL3", "M-W"}


def test_cl3_known_side_preserved_and_public_fields_no_numeric_leak():
    """CL3 仅遮蔽时辰未知方；已知方保留真实四柱 / 旺衰 / 喜忌；全部公开字段不泄漏分量数值。"""
    raw_full = _couple_input()
    raw_cl3 = copy.deepcopy(raw_full)
    raw_cl3["persons"]["person_b"]["birth"].pop("h")
    full = analyze_marriage(raw_full)
    r = analyze_marriage(raw_cl3)
    a, b = r["persons"]["A"], r["persons"]["B"]
    assert a["hour_unknown"] is False and b["hour_unknown"] is True
    assert a["pillars"] == full["persons"]["A"]["pillars"] and a["pillars"][3] != "时柱未知"
    assert a["wangshuai_tag"] == full["persons"]["A"]["wangshuai_tag"]
    assert a["yongshen"] == full["persons"]["A"]["yongshen"]
    assert a["cl"] == full["persons"]["A"]["cl"] and b["cl"] == "CL3"
    assert a["cl_reasons"] == full["persons"]["A"]["cl_reasons"]
    assert "时柱双解" not in " ".join(b["cl_reasons"])
    assert "时辰未知（CL3）" in " ".join(b["cl_reasons"])
    # CL3 统一夫妻宫规则范围只到年 / 月支：已知方不谎称“时支未知”，但明确“时支未纳入”
    txt_a = r["spouse_palaces"]["A"]["own_relations_text"]
    txt_b = r["spouse_palaces"]["B"]["own_relations_text"]
    assert "CL3 仅展示已知三柱内" in txt_a and "时支未纳入" in txt_a and "时支未知" not in txt_a
    assert "已知三柱内" in txt_b and "时支未知未纳入" in txt_b
    ledger = {e["id"]: e for e in r["evidence_ledger"]}
    lim_a = ledger["E-M-PALACE-A"]["limitations"]
    lim_b = ledger["E-M-PALACE-B"]["limitations"]
    assert "时支未知" not in " ".join(lim_a)
    assert any("时支未纳入" in x for x in lim_a)
    assert any("时支未知未纳入" in x for x in lim_b)
    for side in ("A", "B"):
        sp = r["spouse_palaces"][side]
        assert all("raw" not in x for x in sp["own_relations"])
        assert all("weight" not in x for x in sp["hidden"])
    narr = r["relationship"]["DAY_NARRATIVE"]
    assert "（+" not in narr["detail"] and "（-" not in narr["detail"]
    assert narr["day_branch_detail"] in ("相破", "六害", "六冲", "子卯刑", "局部刑", "自刑", "六合", "半合", "拱合", "无明显关系")
    # 补时辰后 diff：B 侧有变化且原因正确，A 侧因 CL3 统一范围解除也显式披露
    diff = r["cl3_supplement_diff"] if r["cl3_supplement_diff"] else analyze_marriage(raw_full, previous_result=r)["cl3_supplement_diff"]
    ch_a = next(x for x in diff["changed"] if x["id"] == "PALACE_A_OWN")
    assert "CL3 统一仅展示已知三柱内" in ch_a["reason"]
    # 正关系（午未六合）的 CL3 观察卡 / 报告也不得出现 +20 等内部数值
    raw_pos = _couple_input()
    raw_pos["persons"]["person_b"]["birth"]["d"] = 12
    raw_pos["persons"]["person_b"]["birth"].pop("h", None)
    rp = analyze_marriage(raw_pos)
    assert rp["cl"] == "CL3" and "六合" in rp["dimensions"]["DAY"]["detail"]
    assert all("+20" not in c and "（+" not in c for c in rp["observation_card"]["complementary"])
    md = render_marriage_markdown(rp)
    narr_line = next(line for line in md.splitlines() if "日柱组合叙事标签" in line)
    assert "六合" in narr_line and "+20" not in narr_line and "（+" not in narr_line
    assert all(e["evidence_status"] == "partial_hour_missing" for e in rp["evidence_ledger"])
    assert all(e["hour_dependency"] == "none" for e in rp["evidence_ledger"])


def test_month_coexisting_signals_and_narrative_label():
    a = _chart("甲", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "甲", "zhi": "寅"},
                              {"gan": "甲", "zhi": "寅"}, {"gan": "甲", "zhi": "子"}])
    b = _chart("庚", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "庚", "zhi": "亥"},
                              {"gan": "庚", "zhi": "亥"}, {"gan": "甲", "zhi": "子"}])
    m = month_struct_dimension_v2(a, b)
    ids = {x["signal_id"] for x in m["contradicting_signals"]}
    # 月支 寅亥 = 六合 +20 与相破 −8 并存；月干 甲庚相冲 −10 与月支净 +12 方向相反
    assert {"SIG-MONTH-BR-六合", "SIG-MONTH-BR-相破", "SIG-MONTH-STEM-BR"} <= ids
    assert {r["type"] for r in m["month_branch_relations"]} == {"六合", "相破"}
    # 五合 + 地支既合又磨：叙事标签必须体现并存，不能只写“天地合”
    b_he = _chart("己", pillars=[{"gan": "甲", "zhi": "子"}, {"gan": "己", "zhi": "亥"},
                                 {"gan": "己", "zhi": "亥"}, {"gan": "甲", "zhi": "子"}])
    n = day_pillar_narrative(a, b_he)
    assert n["label"] == "合中有磨"


def test_narrative_counts_arch_harmony_and_future_disabled_skips_dayun(monkeypatch):
    # 甲己五合 + 寅戌拱合（两支均非旺支）：拱合属于合类，叙事不得退化为“天干合”
    a = _chart("甲", "寅")
    b = _chart("己", "戌")
    assert {r["type"] for r in day_dimension_v2(a, b)["relations"]} == {"拱合"}
    assert day_pillar_narrative(a, b)["label"] == "天地合"

    import partner_engine.marriage_engine as me
    calls = []
    orig = me.build_chart
    def spy(person, **kw):
        calls.append(kw.get("skip_dayun"))
        return orig(person, **kw)
    monkeypatch.setattr(me, "build_chart", spy)
    raw = _couple_input(); raw["rules"] = {"include_future": False}
    off = me.analyze_marriage(raw)
    assert off["future_enabled"] is False and calls and all(x is True for x in calls)
    calls.clear()
    on = me.analyze_marriage(_couple_input())
    assert on["future_enabled"] is True and calls and all(x is False for x in calls)
    # CL3 不展示大运 / 议题观察：排盘时同样跳过计算大运
    raw_cl3 = copy.deepcopy(_couple_input())
    raw_cl3["persons"]["person_b"]["birth"].pop("h")
    calls.clear()
    off3 = me.analyze_marriage(raw_cl3)
    assert off3["cl"] == "CL3" and calls and all(x is True for x in calls)


def test_malformed_enums_and_birth_inputs_do_not_crash():
    raw = _couple_input(); raw["relationship_stage"] = {"bad": 1}; raw["relationship_type"] = ["bad"]
    r = analyze_marriage(raw)
    assert r["ok"] and r["stage"] == "dating" and r["relationship_type"] == "unspecified"

    # 不支持的 future 开关对象不得被误当 true
    raw = _couple_input(); raw["rules"] = {"include_future": {"bad": 1}}
    r = analyze_marriage(raw)
    assert r["ok"] and r["future_enabled"] is False

    # null 排盘开关回落到默认 true
    raw = _couple_input(); raw["stem_chong_enabled"] = None
    r = analyze_marriage(raw)
    assert r["ok"] and r["stem_chong_enabled"] is True

    # 非整数 / bool / 非法真实日期 / 非法闰月 → CL4 拒出，不得抛异常或静默归一
    bad_dates = [
        ("y", "abc", "出生日期非法"), ("y", True, "出生日期非法"), ("m", 13, "出生日期非法"),
    ]
    for field, val, needle in bad_dates:
        raw = _couple_input(); raw["persons"]["person_a"]["birth"][field] = val
        r = analyze_marriage(raw)
        assert r["ok"] is False and r["code"] == "CL4" and needle in r["reason"], (field, val, r)
    for md in ((2, 31), (4, 31)):
        raw = _couple_input(); raw["persons"]["person_a"]["birth"].update({"y": 1990, "m": md[0], "d": md[1]})
        r = analyze_marriage(raw)
        assert r["ok"] is False and r["code"] == "CL4" and "真实存在的公历日期" in r["reason"]
    raw = _couple_input(); raw["persons"]["person_a"]["birth"].update({"y": 2021, "m": 4, "d": 15, "calendar": "农历", "leap": True})
    r = analyze_marriage(raw)
    assert r["ok"] is False and r["code"] == "CL4" and "真实存在的农历日期" in r["reason"]
    for field, val, needle in [("h", True, "出生时辰非法"), ("h", 12.5, "出生时辰非法"),
                               ("minute", False, "出生分钟非法"), ("minute", 30.5, "出生分钟非法")]:
        raw = _couple_input(); raw["persons"]["person_a"]["birth"][field] = val
        r = analyze_marriage(raw)
        assert r["ok"] is False and r["code"] == "CL4" and needle in r["reason"]

    # 字符串布尔：leap="false" / truesun="false" 不得被当作 true
    base = _couple_input()
    b = base["persons"]["person_a"]["birth"]
    b.update({"calendar": "农历", "y": 2020, "m": 4, "d": 15, "leap": False})
    r_bool_false = analyze_marriage(base)
    b["leap"] = "false"
    r_str_false = analyze_marriage(base)
    assert r_str_false["ok"] and r_str_false["persons"]["A"]["pillars"] == r_bool_false["persons"]["A"]["pillars"]
    base2 = _couple_input(); base2["persons"]["person_a"]["birth"]["truesun"] = False
    r_false = analyze_marriage(base2)
    base2["persons"]["person_a"]["birth"]["truesun"] = "false"
    r_str = analyze_marriage(base2)
    assert r_str["ok"] and r_str["persons"]["A"]["birth"]["truesun"] is False
    assert r_str["persons"]["A"]["pillars"] == r_false["persons"]["A"]["pillars"]


# ---------------------------------------------------------------------------
# 15. 报告分支覆盖：CL3 / 补时辰 diff / 伴侣星未启用 / 无授权 / 受限观察卡
# ---------------------------------------------------------------------------
def test_reports_cl3_diff_and_optional_branches():
    raw = _couple_input()
    raw_cl3 = copy.deepcopy(raw); raw_cl3["persons"]["person_b"]["birth"].pop("h")
    cl3 = analyze_marriage(raw_cl3)
    md_cl3 = render_marriage_markdown(cl3)
    assert "时辰未知（CL3）" in md_cl3 and "不展示候选分数" in md_cl3
    assert "已知三柱内" in md_cl3 and "时支未知未纳入" in md_cl3
    _assert_no_banned(_strip_disclaimers(md_cl3))
    # 补时辰 diff 报告段落（含“已更新”与规则号）
    full = analyze_marriage(raw, previous_result=cl3)
    md_diff = render_marriage_markdown(full)
    assert "补时辰差异" in md_diff and "**已更新**" in md_diff and "M-SPOUSE-01" in md_diff
    assert "**保持不变**" in md_diff and "**新增**" in md_diff
    # 无聚焦 / 无 consent / 伴侣星未启用（同类型关系）
    raw_no_focus = copy.deepcopy(raw); raw_no_focus.pop("focus", None); raw_no_focus.pop("consent", None)
    r_nf = analyze_marriage(raw_no_focus)
    md_nf = render_marriage_markdown(r_nf)
    assert "未随输入提供" in md_nf
    raw_same = copy.deepcopy(raw); raw_same["relationship_type"] = "same"
    r_same = analyze_marriage(raw_same)
    md_same = render_marriage_markdown(r_same)
    assert "未启用" in md_same
    # 受限观察卡（互补线索为 0）
    r_lim = copy.deepcopy(full); r_lim["observation_card"]["complementary"] = []
    r_lim["observation_card"]["limited"] = True; r_lim["observation_card"]["limited_text"] = "当前可识别的线索有限，不为了凑数而降低触发门槛。"
    md_lim = render_marriage_markdown(r_lim)
    assert "当前可识别的线索有限" in md_lim
    # 自我模式 CL3 / diff / 伴侣星未启用
    rs = _self_input(); rs_cl3 = copy.deepcopy(rs); rs_cl3["persons"]["person_a"]["birth"].pop("h")
    s_cl3 = analyze_marriage(rs_cl3)
    md_scl3 = render_marriage_markdown(s_cl3)
    assert "时辰未知（CL3）" in md_scl3 and "时支未知未纳入" in md_scl3
    assert "behavior" not in s_cl3["self_profile"]
    assert "behavior" not in s_cl3["meta"]["calc_versions"]
    s_diff = analyze_marriage(rs, previous_result=s_cl3)
    md_sdiff = render_marriage_markdown(s_diff)
    assert "补时辰差异" in md_sdiff and "**已更新**" in md_sdiff
    rs_same = copy.deepcopy(rs); rs_same["relationship_type"] = "same"
    md_ssame = render_marriage_markdown(analyze_marriage(rs_same))
    assert "未启用" in md_ssame

def test_marriage_report_shows_readable_input_summary():
    """婚恋报告第 2 章需展示人类可读的输入摘要，而不是只留 digest。"""
    raw = _couple_input()
    r = analyze_marriage(raw)
    md = render_marriage_markdown(r)
    sec2 = md.split("## 2 双方命盘摘要", 1)[1].split("## 3 ", 1)[0]
    assert "### 输入摘要" in sec2
    assert "**关系阶段 / 类型**：" in sec2 and "**本次关注**：" in sec2 and "**未来 5 年议题**：" in sec2
    assert "**A · 林川（男）**：" in sec2 and "**B · 苏禾（女）**：" in sec2
    assert "公历 1990-05-05 08:00" in sec2 and "徐州" in sec2
    assert "真太阳时：开启" in sec2
    assert "**备注（用户填写，仅展示，不参与计算）**：" in sec2
    assert "｜输入摘要 `" not in md  # 版本登记不再把哈希叫“输入摘要”
    assert "输入快照指纹 `" in md and "报告内容指纹（digest）" in md
    assert "可读输入摘要见第 2 章" in md
    assert "外围摩擦（FRICTION）" in md and "月柱互助（MONTH_STRUCT）" in md
    assert "日×月 / 月×日交叉无直接经典依据，已移除" in md
    assert "日干×日干归入第 3 章日主互动基调（TONE）" in md
    assert "日支×日支归入第 4 章夫妻宫互动（DAY）" in md
    assert "亲密关系与家庭日常的衔接" not in md and "产品交叉观察" not in md
    assert "传统四柱合婚的同类柱相配" in md
    rs = analyze_marriage(_self_input())
    md_s = render_marriage_markdown(rs)
    sec2s = md_s.split("## 2 我的命盘摘要", 1)[1].split("## 3 ", 1)[0]
    assert "### 输入摘要" in sec2s and "**A · 苏禾（女）**：" in sec2s
    assert "**B · " not in sec2s

def test_v21_parameter_registry_wording_clean():
    """A-121：参数登记避免 markdown 表格转义与旧版本文案残留。"""
    reg = {x["id"]: x for x in MARRIAGE_PARAM_REGISTRY}
    assert "|" not in reg["M-W"]["value"] and "最大相关系数≈0.03" in reg["M-W"]["value"]
    assert "DAY 20% / SUPPLY 23% / TONE 26% / FRICTION 17% / MONTH_STRUCT 14%" in reg["M-W"]["value"]
    assert "相克 42 / 相冲 36" in reg["M-TONE-01"]["value"]
    assert "v1.5" in reg["M-TONE-01"]["basis"]
    assert "相克（42）" in reg["M-STEM-CHONG"]["value"]
    assert "六合+20 / 半合+12 / 拱合+4 / 同支0 / 六冲−20 / 六害−12" in reg["M-DAY-01"]["value"]

