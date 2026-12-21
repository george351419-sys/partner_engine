# -*- coding: utf-8 -*-
"""规则单元测试：干支十神、D1—D9a、D6—D8、档位矩阵、结构/模板/权重、K、V。"""
import math

import pytest

from partner_engine import constants as K
from partner_engine.ten_gods import ten_god, branch_relation, stem_relation, dm_relation
from partner_engine import grading
from partner_engine.structure import (
    parse_structure, check_conflict, effective_structure, match_template, compute_weights,
    evaluate_g, evaluate_p_adj, equity_relation_established,
)
from partner_engine.capability import k_capability
from partner_engine.constraints import evaluate_v
from partner_engine import dimensions_c as C
from partner_engine import dimensions_r as R


# ---------------------------------------------------------------------------
# 十神 / 干支
# ---------------------------------------------------------------------------
def test_ten_gods_basic():
    assert ten_god("庚", "甲") == "偏财"
    assert ten_god("庚", "乙") == "正财"
    assert ten_god("庚", "丙") == "七杀"
    assert ten_god("庚", "丁") == "正官"
    assert ten_god("庚", "壬") == "食神"
    assert ten_god("庚", "癸") == "伤官"
    assert ten_god("庚", "戊") == "偏印"
    assert ten_god("庚", "己") == "正印"
    assert ten_god("庚", "庚") == "比肩"
    assert ten_god("庚", "辛") == "劫财"
    assert dm_relation("庚", "壬") == "a生b"
    assert dm_relation("庚", "乙") == "a克b"


def test_branch_and_stem_relations():
    assert branch_relation("子", "午") == ("六冲", -3.0)
    assert branch_relation("卯", "戌") == ("六合", 3.0)
    assert branch_relation("寅", "巳")[0] == "三刑" and branch_relation("寅", "巳")[1] < 0
    assert branch_relation("午", "午") == ("自刑", -1.5)
    assert branch_relation("卯", "未") == ("半合", 1.5)
    assert branch_relation("辰", "卯") == ("六害", -1.5)
    assert branch_relation("午", "卯") == ("相破", -1.0)
    assert branch_relation("申", "子") == ("半合", 1.5)
    assert branch_relation("申", "辰") == ("拱合", 0.0)
    assert branch_relation("子", "辰") == ("半合", 1.5)
    assert stem_relation("甲", "己") == ("五合", 3.0)
    assert stem_relation("甲", "庚") == ("相冲", -1.0)
    assert stem_relation("甲", "戊") == ("相克", -1.0)


# ---------------------------------------------------------------------------
# 档位矩阵 / 计算链
# ---------------------------------------------------------------------------
def test_grade_matrix_three_examples():
    assert grading.matrix_grade(46, 50) == "G4"
    assert grading.matrix_grade(55, 50) == "G3"
    assert grading.matrix_grade(82, 32) == "G1"
    assert grading.matrix_grade(72, 50) == "G2"
    assert grading.matrix_grade(78, 10) == "G1"
    assert grading.matrix_grade(77.9, 10) == "G2"
    assert grading.matrix_grade(65, 40) == "G2"
    assert grading.matrix_grade(65, 64.9) == "G2"
    assert grading.matrix_grade(65, 65) == "G3"
    assert grading.matrix_grade(50, 65) == "G3"
    assert grading.matrix_grade(50, 64.9) == "G3"
    assert grading.matrix_grade(50, 39.9) == "G2"
    assert grading.matrix_grade(50, 80) == "G4"


def test_finalize_chain_and_caps():
    # 例一：matrix(46,50)=G4、matrix(55,50)=G3；K 待核验封顶 G2（序 2）不改变 G4
    f = grading.finalize(46, 50, 0, 50, "待核验", None)
    assert f["matrix_grade"] == "G4" and f["final_grade"] == "G4" and not f["capped"]
    assert f["after_k_grade"] == "G4"
    f = grading.finalize(55, 50, 0, 50, "待核验", None)
    assert f["matrix_grade"] == "G3" and f["final_grade"] == "G3"
    # 例二：matrix(82,32)=G1 被 K 待核验封顶 G2
    f = grading.finalize(82, 50, 0, 32, "待核验", None)
    assert f["matrix_grade"] == "G1" and f["K_Cap"] == "G2" and f["final_grade"] == "G2" and f["capped"]
    # 例三：matrix(72,50)=G2 被 K3 封顶 G3
    f = grading.finalize(72, 50, 0, 50, "K3", None)
    assert f["matrix_grade"] == "G2" and f["final_grade"] == "G3" and f["capped"]
    # K1 不封顶
    f = grading.finalize(82, 50, 0, 32, "K1", None)
    assert f["final_grade"] == "G1" and not f["capped"]
    # V 封顶在 K 之后取最大：K1 无封顶，V=G3 → G3
    f = grading.finalize(82, 50, 0, 32, "K1", "G3")
    assert f["final_grade"] == "G3" and f["caps"][-1]["source"] == "V_Cap"
    # V=G2、K 无封顶、矩阵 G1 → G2
    f = grading.finalize(82, 50, 0, 32, "K1", "G2")
    assert f["final_grade"] == "G2"


def test_d3_penalty_and_c_adj():
    # k=0.8；D3=30 → 惩罚 16；C_weighted=60 → C_pen=44 → C4
    f = grading.finalize(60, 30.0, 0.0, 10.0, "K1", None, k=0.8)
    assert math.isclose(f["D3_penalty"], 16.0)
    assert math.isclose(f["C_pen"], 44.0)
    assert f["C_band"] == "C4"
    # C_adj 封顶 100 / 0
    f = grading.finalize(99, 100.0, 8.0, 10.0, "K1", None)
    assert f["C_adj"] == 100.0
    f = grading.finalize(10, 0.0, -8.0, 10.0, "K1", None)
    assert f["C_adj"] == 0.0


# ---------------------------------------------------------------------------
# 结构 / 模板 / 权重
# ---------------------------------------------------------------------------
def test_structure_parsing_and_worst_case():
    raw = {"funding": "双方出资", "equity": "不确定", "decision": "分域授权", "division": "主内主外", "term": "长期",
           "uncertainty": {"equity": "待补充", "decision": "尚未决定", "division": "描述冲突"}}
    p = parse_structure(raw)
    assert p["status"] == {"funding": "明确", "equity": "待补充", "decision": "尚未决定", "division": "描述冲突", "term": "明确"}
    eff = effective_structure(p)
    assert eff["values"]["funding"] == "双方出资"
    assert eff["values"]["equity"] == "利润分成"
    assert eff["values"]["decision"] == "单方主导"
    assert eff["values"]["division"] == "对等"
    assert "最不利" in eff["basis"]["equity"]


def test_structure_direct_uncertainty_states():
    p = parse_structure({"funding": "待补充", "equity": "尚未决定", "decision": "描述冲突"})
    assert p["status"] == {"funding": "待补充", "equity": "尚未决定", "decision": "描述冲突",
                           "division": "待补充", "term": "待补充"}
    c = check_conflict(parse_structure({
        "decision": "描述冲突",
        "conflict_detail": {"decision": {
            "party_a_statement": "A 主张共同决策", "party_b_statement": "B 主张单方主导",
            "facts_mutually_exclusive": True, "evidence_clue": "章程草案"}}
    }))
    assert c["pending_clarification"] and c["fields"] == ["decision"]


def test_conflict_gates():
    raw = {"decision": "不确定", "uncertainty": {"decision": "描述冲突"},
           "conflict_detail": {"decision": {"party_a_statement": "我说了算", "party_b_statement": "必须双签",
                                             "facts_mutually_exclusive": False, "evidence_clue": False}}}
    c0 = check_conflict(parse_structure(raw))
    assert not c0["pending_clarification"]
    raw["conflict_detail"]["decision"]["facts_mutually_exclusive"] = True
    raw["conflict_detail"]["decision"]["evidence_clue"] = True
    c1 = check_conflict(parse_structure(raw))
    assert c1["pending_clarification"] and c1["fields"] == ["decision"]


def test_template_matching():
    def t(vals):
        return match_template(vals)
    full = t({"funding": "双方出资", "equity": "50:50", "decision": "共同决策", "division": "对等", "term": "长期"})
    assert full["template"] == "T1" and full["match"] == "full" and full["boost"] == {"D2": 1, "D7": 1}
    # 单方出资 + 利润分成（无股权）+ 单方主导 → T6 完全命中
    full6 = t({"funding": "单方出资", "equity": "利润分成", "decision": "单方主导", "division": "对等", "term": "长期"})
    assert full6["template"] == "T6" and full6["match"] == "full"
    # 双方出资 + 60:40 + 共同决策：T1 与 T3 各命中 2，并列取小 id → T1 partial
    partial = t({"funding": "双方出资", "equity": "60:40", "decision": "共同决策", "division": "对等", "term": "长期"})
    assert partial["match"] == "partial" and partial["template"] == "T1"
    none = t({"funding": "分阶段出资", "equity": "收益权让渡", "decision": "分域授权", "division": "对等", "term": "长期"})
    assert none["match"] is None or none["match"] == "none"


def test_weight_boost_and_basis_points():
    t1 = {"template": "T1", "boost": {"D2": 1, "D7": 1}}
    w = compute_weights(t1)
    assert sum(w["C"].values()) == 10000 and sum(w["R"].values()) == 10000
    assert w["C"]["D2"] > 1600 and w["R"]["D7"] > 3500
    # 无模板 → 基础权重
    w0 = compute_weights({"template": None, "boost": {}})
    assert w0["C"] == K.C_BASE_WEIGHTS
    assert w0["R"] == {"D6": 4000, "D7": 3500, "D8": 2500}


def test_g_rules_and_p_adj():
    parsed = parse_structure({"funding": "双方出资", "equity": "50:50", "decision": "共同决策", "division": "主内主外", "term": "长期"})
    eff = effective_structure(parsed)["values"]
    g = evaluate_g(eff, {"major_matters_list": False, "dividend_cap": True, "vesting": True,
                         "non_compete": True, "exit_valuation": True, "approval_limit": True}, parsed)
    ids = [x["id"] for x in g]
    assert "G001" in ids and "G003" not in ids and "G006" not in ids
    assert all(x["delta"] is None and x["status"] == "待定未计分" for x in g)
    # 尚未决定 → 对应 G
    parsed2 = parse_structure({"funding": "双方出资", "equity": "50:50", "decision": "不确定", "division": "主内主外", "term": "长期",
                               "uncertainty": {"decision": "尚未决定"}})
    g2 = evaluate_g(effective_structure(parsed2)["values"], {}, parsed2)
    assert "G001" in [x["id"] for x in g2]
    # 治理项未知（null）不替用户判定为“无约定”，不触发缺失类 G 规则
    parsed3 = parse_structure({"funding": "双方出资", "equity": "50:50", "decision": "共同决策", "division": "主内主外", "term": "长期"})
    g3 = evaluate_g(effective_structure(parsed3)["values"], {}, parsed3)
    ids3 = [x["id"] for x in g3]
    assert {"G001", "G003", "G004", "G005", "G006"}.isdisjoint(ids3)
    # P_adj：P8 + 单项目 → +2，封顶 ±8
    pa = evaluate_p_adj("P8", {"term": "单项目", "decision": "分域授权", "division": "对等", "funding": "无现金出资", "equity": "利润分成"})
    assert pa["delta"] == 2.0 and pa["matched"][0]["id"] == "P-01"
    pa2 = evaluate_p_adj("P8", {}, enabled=False)
    assert pa2["delta"] == 0.0


# ---------------------------------------------------------------------------
# K 能力覆盖
# ---------------------------------------------------------------------------
def test_k_cases():
    # 构造一个 K1：所有必需项有效且全部互补或重叠
    cap = {"A": {"产品研发": {"score": 5, "evidence": "e"}, "市场销售": {"score": 2}, "财务管理": {"score": 4, "evidence": "e"},
                 "运营管理": {"score": 4, "evidence": "e"}, "组织领导": {"score": 4, "evidence": "e"}},
           "B": {"产品研发": {"score": 2}, "市场销售": {"score": 5, "evidence": "e"}, "财务管理": {"score": 2},
                 "运营管理": {"score": 2}, "组织领导": {"score": 4, "evidence": "e"}}}
    k = k_capability(cap, "P1")
    assert k["cov"] == 1.0 and k["q"] == 0.0 and k["level"] == "K1" and k["cap"] is None

    # 构造例三：cov=75%，q=60% → K3（P1 权重 .25/.30/.20/.15/.10）
    cap3 = {"A": {"产品研发": {"score": 3}, "市场销售": {"score": 5, "evidence": "e"}, "财务管理": {"score": 1},
                  "运营管理": {"score": 1}, "组织领导": {"score": 1}},
            "B": {"产品研发": {"score": 5, "evidence": "e"}, "市场销售": {"score": 1}, "财务管理": {"score": 2},
                  "运营管理": {"score": 2}, "组织领导": {"score": 2}}}
    k3 = k_capability(cap3, "P1")
    assert math.isclose(k3["cov"], 0.75, abs_tol=1e-6)
    assert math.isclose(k3["q"], 0.60, abs_tol=1e-6)
    assert k3["level"] == "K3" and k3["cap"] == "G3"

    # 证据缺 → 无效；cov < 50% → 待核验
    cap4 = {"A": {"产品研发": {"score": 5, "evidence": ""}, "市场销售": {"score": 5, "evidence": "e"},
                  "财务管理": {"score": 5, "evidence": "e"}, "运营管理": {"score": 1}, "组织领导": {"score": 1}},
            "B": {"产品研发": {"score": 5, "evidence": "e"}, "市场销售": {"score": 5, "evidence": "e"},
                  "财务管理": {"score": 5, "evidence": "e"}, "运营管理": {"score": 1}, "组织领导": {"score": 1}}}
    k4 = k_capability(cap4, "P1")
    # 产品研发证据缺（.25）无效 → cov=.75；全部重叠/互补 → q=0 但 cov<0.8 → K2
    assert k4["items"][0]["status"] == "证据不足" and k4["level"] == "K2"
    cap5 = {"A": {}, "B": {}}
    assert k_capability(cap5, "P1")["level"] == "待核验"
    # L0-06：仅一方填写，即使另一方评分可补全，也强制 K 待核验，不启用 K 封顶豁免
    one_sided = {"A": cap["A"], "B": {}}
    k_one = k_capability(one_sided, "P1")
    assert k_one["one_sided_incomplete"] is True and k_one["level"] == "待核验"
    assert k_one["cap"] == K.K_CAP["待核验"] and "未启用 K 封顶豁免" in k_one["reason"]
    # score=3 → 中间/无效（P5 三必需项各 1/3；仅市场销售被填）
    k6 = k_capability({"A": {"市场销售": {"score": 3}}, "B": {"市场销售": {"score": 5, "evidence": "e"}}}, "P5")
    assert k6["items"][0]["status"] == "中间" and k6["level"] == "待核验"


# ---------------------------------------------------------------------------
# C 维（合成命盘）
# ---------------------------------------------------------------------------
def test_d1_scores(make_chart):
    a = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["木"], ["火"])
    b = make_chart("B", ["甲子", "乙丑", "庚午", "丁亥"], ["木"], ["火"])
    assert C.d1_pair(a, b)["score"] == 55.0            # 同气比肩
    b2 = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["木"], ["火"])
    assert C.d1_pair(a, b2)["score"] == 65.0          # 庚辛同气劫财
    b3 = make_chart("B", ["甲子", "乙丑", "壬申", "丁亥"], ["木"], ["火"])
    assert C.d1_pair(a, b3)["score"] == 75.0          # 金生水
    b4 = make_chart("B", ["甲子", "乙丑", "乙未", "丁亥"], ["金"], ["火"])
    assert C.d1_pair(a, b4)["score"] == 85.0          # 庚克乙，被克方以金为用神
    b5 = make_chart("B", ["甲子", "乙丑", "乙未", "丁亥"], ["水"], ["金"])
    assert C.d1_pair(a, b5)["score"] == 45.0          # 被克方以金为忌神


def test_d4_pairs_cap_and_flip(make_chart):
    a = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["木"], ["火"])
    b = make_chart("B", ["己丑", "庚寅", "甲子", "壬辰"], ["水"], ["土"])
    d4 = C.d4_relations(a, b)
    day_pair = d4["pairs"][0]
    assert day_pair["pair"] == "日柱×日柱"
    rels = {r["chars"]: r for r in day_pair["relations"]}
    assert rels["午-子"]["type"] == "六冲" and rels["午-子"]["adjusted"] == 3.0 and "翻吉" in rels["午-子"]["flag"]
    for p in d4["pairs"]:
        assert abs(p["points"]) <= K.D4_PAIR_CAP + 1e-9
        for r in p["relations"]:
            assert abs(r["points"]) <= K.D4_SINGLE_RELATION_CAP + 1e-9
    total_w = sum(K.D4_PAIR_WEIGHTS.values())
    exp = max(0.0, min(100.0, 50.0 + sum(p["weight"] * p["points"] for p in d4["pairs"]) / total_w))
    assert abs(d4["score"] - exp) < 0.06


def test_d3_and_d5_formula(make_chart):
    a = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["土", "金"], ["火", "木", "水"])
    b = make_chart("B", ["丙寅", "丁卯", "壬申", "辛亥"], ["木", "水"], ["火", "土", "金"])
    d3 = C.d3_supply_demand(a, b)
    assert math.isclose(d3["score"], round(max(0, min(100, 50 + 25 * (d3["c_BA"] + d3["c_AB"]))), 1), abs_tol=0.15)
    d5 = C.d5_day_branch(a, b)
    assert math.isclose(d5["score"], round(max(0, min(100, 50 + 25 * (d5["s_AB"] + d5["s_BA"]))), 1), abs_tol=0.15)


def test_d9a_formula():
    class Dummy:  # d9a_complement 仅在传入 sda/sdb 时使用
        pass
    sda = {"levels": {"经营与获利": "强", "创意与输出": "强", "决策与管理": "弱", "资源与支持": "弱", "行动与竞争": "中", "风险与承载": "中"}}
    sdb = {"levels": {"经营与获利": "弱", "创意与输出": "弱", "决策与管理": "强", "资源与支持": "强", "行动与竞争": "中", "风险与承载": "中"}}
    d = C.d9a_complement(Dummy(), Dummy(), sda, sdb)
    assert len(d["complement"]) == 4 and len(d["gap"]) == 0 and len(d["overlap"]) == 0
    assert math.isclose(d["score"], round(0.65 * 100 * 4 / 6 + 0.35 * 100, 1), abs_tol=0.05)
    # 双方全弱 → 缺口 6，互补 0 → 0.65*0 + 0.35*0 = 0
    sdw = {"levels": {k: "弱" for k in K.D9A_REQ}}
    d2 = C.d9a_complement(Dummy(), Dummy(), sdw, sdw)
    assert d2["score"] == 0.0 and len(d2["gap"]) == 6


# ---------------------------------------------------------------------------
# R 维（合成命盘 + 显式 shares）
# ---------------------------------------------------------------------------
def _shares(bi=0.2, shi=0.2, cai=0.2, guan=0.2, yin=0.2):
    return {"比劫": bi, "食伤": shi, "财": cai, "官杀": guan, "印": yin}


def test_d6_cases(make_chart):
    a = make_chart("A", ["庚子", "己丑", "庚午", "丁亥"], ["土"], ["金", "水", "木", "火"], shares=_shares(cai=0.05, bi=0.20))
    b = make_chart("B", ["丙子", "丁丑", "辛未", "己亥"], ["土"], ["金", "水", "木", "火"], shares=_shares(cai=0.05, bi=0.20))
    ctx = {"eff_values": {"decision": "共同决策", "funding": "利润分成"}, "governance": {}, "status": {"decision": "明确"}, "income_mode": ""}
    d = R.d6_wealth(a, b, ctx)
    # 双弱 80 + 双方无根 10 = 90；比劫不旺不触发夺财
    assert d["subtype"] == "双弱" and d["score"] == 90.0, d
    # 一强一弱：B 财 .40 → 55；无现金出资不触发 M5
    b2 = make_chart("B", ["丙子", "丁丑", "辛未", "己亥"], ["土"], ["金", "水", "木", "火"], shares=_shares(cai=0.40, bi=0.20))
    d2 = R.d6_wealth(a, b2, ctx)
    assert d2["subtype"] == "一强一弱" and d2["base"] == 55 and d2["score"] == 55.0, d2


def test_d7_cases(make_chart):
    a = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["土"], ["火", "木", "水"], shares=_shares(guan=0.40, shi=0.20, yin=0.20))
    b = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["土"], ["火", "木", "水"], shares=_shares(guan=0.40, shi=0.20, yin=0.20))
    ctx = {"eff_values": {"decision": "分域授权"}, "status": {"decision": "明确"}, "governance": {}}
    d = R.d7_power(a, b, ctx)
    # 双方官杀 0.40 且为忌且旺 → 双旺 80；分域授权无 +10；食伤/印足不无制
    assert d["subtype"] == "双旺" and d["score"] == 80.0, d
    b2 = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["土"], ["火", "木", "水"], shares=_shares(guan=0.05, shi=0.20, yin=0.20))
    d2 = R.d7_power(a, b2, ctx)
    assert d2["subtype"] == "承压型" and d2["base"] == 62, d2
    # 均弱 + 决策未约定 +10 → 76
    a3 = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["土"], ["火"], shares=_shares(guan=0.05))
    ctx2 = {"eff_values": {"decision": "单方主导"}, "status": {"decision": "待补充"}, "governance": {}}
    d3 = R.d7_power(a3, b2, ctx2)
    assert d3["subtype"] == "双弱" and d3["base"] == 66
    assert any("决策机制现状未约定" in m["label"] for m in d3["modifiers"])


def test_d8_cases(make_chart):
    a = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["土"], ["金"], shares=_shares(bi=0.35, cai=0.05))
    b = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["土"], ["金"], shares=_shares(bi=0.35, cai=0.05))
    ctx = {"governance": {"dividend_cap": True, "vesting": True}, "equity_established": True}
    d = R.d8_peer(a, b, ctx)
    assert d["subtype"] == "劫夺型" and d["base"] == 85 and d["score"] == 85.0, d
    # 分红无上限 + 无 vesting + 比劫同气同性（庚/庚？ B day 辛）→ 换 B 同庚
    b_same = make_chart("B", ["甲子", "乙丑", "庚午", "丁亥"], ["土"], ["金"], shares=_shares(bi=0.35, cai=0.05))
    ctx2 = {"governance": {"dividend_cap": False, "vesting": False}, "equity_established": True}
    d2 = R.d8_peer(a, b_same, ctx2)
    assert d2["score"] == 100.0  # 85+10+10+5 封顶 100
    # 共享型
    a3 = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["金", "土"], ["木", "火", "水"], shares=_shares(bi=0.10, cai=0.30))
    b3 = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["金"], ["土"], shares=_shares(bi=0.10, cai=0.30))
    d3 = R.d8_peer(a3, b3, ctx)
    assert d3["subtype"] == "共享型" and d3["score"] == 20.0, d3


# ---------------------------------------------------------------------------
# V 约束
# ---------------------------------------------------------------------------
def test_v1_and_v4_and_caps(make_chart):
    # V1：日支六冲 + 用神互忌 → G4
    a = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["木"], ["水", "火"])
    b = make_chart("B", ["甲子", "乙丑", "甲子", "丁亥"], ["火"], ["木", "金"])
    res = evaluate_v(a, b, {"eff_values": {}, "equity_established": True})
    assert res["items"]["V1"]["triggered"] and res["V_Cap"] == "G4"

    # V4：财官印皆非喜用（庚金日主，财木、官火、印土皆不在 yongshen）→ 未补充封顶 G2
    a2 = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["水"], ["木", "火", "土", "金"])
    b2 = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["水"], ["木", "火", "土", "金"])
    r1 = evaluate_v(a2, b2, {"eff_values": {}, "equity_established": True, "v4": {"status": "未补充"}})
    assert r1["items"]["V4"]["triggered"] and r1["V_Cap"] == "G2"
    r2 = evaluate_v(a2, b2, {"eff_values": {}, "equity_established": True, "v4": {"status": "已声明"}})
    assert r2["V_Cap"] == "G2"
    r3 = evaluate_v(a2, b2, {"eff_values": {}, "equity_established": True,
                             "v4": {"status": "已核验", "clauses": {"equity_decision_aligned": True, "major_matter_mechanism": True,
                                                                     "exit_valuation_method": True, "exit_dispute_mechanism": True}}})
    assert r3["items"]["V4"]["triggered"] and r3["V_Cap"] is None
    r4 = evaluate_v(a2, b2, {"eff_values": {}, "equity_established": True,
                             "v4": {"status": "已核验", "clauses": {"equity_decision_aligned": True}}})
    assert r4["items"]["V4"]["status"] == "已声明" and r4["V_Cap"] == "G2"


def test_v2_v5_v6(make_chart):
    # V2：A 身弱（庚），B 日主火克金且火为 A 忌神
    a = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["土"], ["火"], tag="身弱")
    b = make_chart("B", ["甲子", "乙丑", "丙寅", "丁亥"], ["水"], ["金"])
    res = evaluate_v(a, b, {"eff_values": {}, "equity_established": False})
    assert res["items"]["V2"]["triggered"]
    # 未缓解 → G3；声明已缓解 → 不封顶
    assert res["V_Cap"] == "G3"
    res_m = evaluate_v(a, b, {"eff_values": {}, "equity_established": False, "mitigations": {"V2": True}})
    assert res_m["items"]["V2"]["triggered"] and res_m["V_Cap"] is None

    # V5：双方官杀旺且无制
    a2 = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["土"], ["火"], shares=_shares(guan=0.40, shi=0.10, yin=0.10))
    b2 = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["土"], ["火"], shares=_shares(guan=0.40, shi=0.10, yin=0.10))
    v5 = evaluate_v(a2, b2, {"eff_values": {}, "equity_established": False})
    assert v5["items"]["V5"]["triggered"] and v5["V_Cap"] == "G3"

    # V6：双方财弱且双方比劫旺（金日主：财为木）
    a3 = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["土"], ["木"], shares=_shares(cai=0.05, bi=0.35))
    b3 = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["土"], ["木"], shares=_shares(cai=0.05, bi=0.35))
    v6 = evaluate_v(a3, b3, {"eff_values": {}, "equity_established": False})
    assert v6["items"]["V6"]["triggered"] and v6["V_Cap"] == "G3"

def test_d6_investment_mode_and_d7_decision_status(make_chart):
    a = make_chart("A", ["庚子", "己丑", "庚午", "丁亥"], ["土"], ["金", "水", "木", "火"], shares=_shares(cai=0.05, bi=0.20))
    b = make_chart("B", ["丙子", "丁丑", "辛未", "己亥"], ["土"], ["金", "水", "木", "火"], shares=_shares(cai=0.40, bi=0.20))
    ctx_cash = {"eff_values": {"decision": "共同决策", "funding": "双方出资"}, "governance": {}, "status": {"decision": "明确"}, "investment_mode": "现金为主"}
    ctx_res = {**ctx_cash, "investment_mode": "资源为主"}
    d_cash = R.d6_wealth(a, b, ctx_cash)
    d_res = R.d6_wealth(a, b, ctx_res)
    assert d_cash["score"] == d_res["score"] + 5
    assert any("投入现金为主" in m["label"] for m in d_cash["modifiers"])
    # D7 显式 decision_status=未约定 +10
    a2 = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["土"], ["火"], shares=_shares(guan=0.05))
    b2 = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["土"], ["火"], shares=_shares(guan=0.05))
    ctx0 = {"eff_values": {"decision": "共同决策"}, "status": {"decision": "明确"}, "governance": {}, "decision_status": "双签"}
    ctx1 = {**ctx0, "decision_status": "未约定"}
    d0 = R.d7_power(a2, b2, ctx0)
    d1 = R.d7_power(a2, b2, ctx1)
    assert d1["score"] == d0["score"] + 10
    assert any("决策机制现状未约定" in m["label"] for m in d1["modifiers"])


# ---------------------------------------------------------------------------
# v0.3 规格对照补充测试
# ---------------------------------------------------------------------------
def test_d8_spec_classification(make_chart):
    # 双方比劫旺但为喜用、财不弱 → 应按规格为共享型 20，而不是争利型
    a = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["金", "土"], ["木", "火", "水"],
                   shares=_shares(bi=0.35, cai=0.30, shi=0.10, guan=0.10, yin=0.15))
    b = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["金", "土"], ["木", "火", "水"],
                   shares=_shares(bi=0.35, cai=0.30, shi=0.10, guan=0.10, yin=0.15))
    ctx = {"governance": {"dividend_cap": True, "vesting": True}, "equity_established": True}
    d = R.d8_peer(a, b, ctx)
    assert d["subtype"] == "共享型" and d["base"] == 20, d
    # 双方比劫皆旺且为忌 → 争利型 80
    a2 = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["土"], ["金", "木", "火", "水"],
                    shares=_shares(bi=0.35, cai=0.30, shi=0.10, guan=0.10, yin=0.15))
    b2 = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["土"], ["金", "木", "火", "水"],
                    shares=_shares(bi=0.35, cai=0.30, shi=0.10, guan=0.10, yin=0.15))
    d2 = R.d8_peer(a2, b2, ctx)
    assert d2["subtype"] == "争利型" and d2["base"] == 80, d2
    # 分红无上限 + 无 vesting 归入同一“协议缺位”组，只取最大值 +10
    ctx2 = {"governance": {"dividend_cap": False, "vesting": False}, "equity_established": True}
    d3 = R.d8_peer(a2, b2, ctx2)
    assert d3["score"] == 90.0  # 80 + max(10,10)
    assert all("conflict_group" in m for m in d3["modifiers"])


def test_v1_uses_full_yongshen_not_primary(make_chart):
    a = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["木"], ["水", "火"], primary_wuxings=["水"])
    b = make_chart("B", ["甲子", "乙丑", "甲子", "丁亥"], ["火"], ["木", "金"], primary_wuxings=["金"])
    res = evaluate_v(a, b, {"eff_values": {}, "equity_established": False})
    assert res["items"]["V1"]["triggered"]
    assert "yongshen" in res["items"]["V1"]["detail"]


def test_timeline_f_prioritizes_yongshen(make_chart):
    from partner_engine import timeline as T
    c = make_chart("A", ["甲子", "乙丑", "庚午", "丁亥"], ["土"], ["木", "火"], primary_wuxings=["木"])
    prim = {"A": c.primary_wuxings}
    assert T._f("木", c, prim) == -2   # 主用但落在忌神集合 → 不得加 +2
    assert T._f("土", c, prim) == 1    # 喜用但非主用
    c2 = make_chart("B", ["甲子", "乙丑", "辛未", "丁亥"], ["火"], ["水"], primary_wuxings=["火"])
    assert T._f("火", c2, {"B": c2.primary_wuxings}) == 2


def test_param_registry_six_fields():
    required = ("id", "value", "basis", "evidence_level", "sensitivity", "calibration_status")
    for p in K.PARAM_REGISTRY:
        for key in required:
            assert key in p and p[key] not in (None, ""), (p.get("id"), key)
