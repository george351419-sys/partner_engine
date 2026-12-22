# -*- coding: utf-8 -*-
"""初筛模式（intro-1.2）：单元与边界回归。"""
from __future__ import annotations

import copy
import json

from partner_engine.intro import analyze_intro, _single_profile, month_chassis, _pair_highlights, DISCLAIMERS
from partner_engine.report import render_intro_markdown
from partner_engine.six_directions import six_direction_scores


def _sample_input():
    raw = json.load(open("examples/sample_input.json", encoding="utf-8"))
    return {
        "mode": "intro",
        "as_of_year": 2026,
        "project_type": "P1",
        "persons": copy.deepcopy(raw["persons"]),
        "consent": {"notices_confirmed": True, "party_a_authorized": True,
                    "party_b_authorized": True, "all_confirmed": True},
    }


def test_intro_sample_basic_and_no_full_diagnosis():
    r = analyze_intro(_sample_input())
    assert r["ok"] is True
    assert r["mode"] == "intro"
    assert r["status"] == "正常"
    sc = r["score"]
    assert 0 <= sc["total"] <= 100
    assert sc["level"] in ("A", "B", "C")
    assert sc["level_name"] and sc["title"] and sc["action"]
    # 极轻量：不输出完整诊断的档位 / 能力 / 否决 / 结构 / 时间轴
    for key in ("grading", "g_flags", "k_capability", "v_constraints", "structure", "p_adj", "timeline",
                "r_dimensions", "c_weighted", "cl3_range"):
        assert key not in r, key
    # 权重和 = 1（D2 不计分）
    wsum = round(sum(v["weight"] for v in sc["breakdown"].values()), 6)
    assert wsum == 1.0
    assert sc["breakdown"]["D2"]["weight"] == 0.0
    # 单人盘不暴露个人分
    for tag in ("A", "B"):
        p = r["single_profiles"][tag]
        assert "carry_score" not in p
        assert "carry_score" not in r["persons"][tag]["profile"]
        assert p["pillars"] and p["strengths"] is not None and p["risks"] is not None
        assert p["verify_items"]
    # 不是成功率 / 不评级
    joined = "；".join(r["disclaimers"])
    assert "不是合作成功率" in joined
    assert "不产生单人评级" in joined
    assert "不排名" in joined or "不做排名" in joined or "不排名" in joined or "不排名" in joined or "排名" in joined
    # 双视角六类
    assert len(r["symmetry"]["rows"]) == 6
    # 证据账本
    assert len(r["evidence_ledger"]) >= 8
    assert all(e["id"].startswith("E-I-") for e in r["evidence_ledger"])
    # 无占位文本
    raw_json = json.dumps(r, ensure_ascii=False, default=str)
    for token in ("None", "True", "False", "match=full", "match=partial"):
        assert token not in raw_json


def test_intro_behavior_tendencies_are_hypotheses_only():
    r = analyze_intro(_sample_input())
    assert r["ok"] is True
    banned = ("人品好", "人品差", "不诚信", "不可靠", "背叛", "成功率", "排名", "淘汰", "录用")
    for tag in ("A", "B"):
        bh = r["single_profiles"][tag]["behavior"]
        assert bh["version"] == "behavior-0.1"
        assert bh["scope"] and bh["disclaimer"]
        assert isinstance(bh["items"], list)
        for item in bh["items"]:
            assert item["code"] and item["category"] and item["label"]
            assert item["evidence"] and item["caution"]
            assert "scope" in item
        payload = json.dumps(bh, ensure_ascii=False)
        for word in banned:
            assert word not in payload, word
    md = render_intro_markdown(r)
    assert "行为倾向假设" in md


def test_intro_deterministic_digest():
    a = analyze_intro(_sample_input())
    b = analyze_intro(_sample_input())
    assert a["digest_sha256"] == b["digest_sha256"]
    assert len(a["digest_sha256"]) == 64


def test_intro_month_chassis_not_day_branch():
    r = analyze_intro(_sample_input())
    rel = r["relationship"]
    assert "month_chassis" in rel
    assert "D5" not in rel  # 日支 D5 不进入初筛
    m = r["month_chassis"]
    assert m["name"] == "月令协作底盘"
    assert m["subtype"] in ("月令互补", "月令中性", "月令张力")
    assert "月柱：A" in m["detail"] and "× B" in m["detail"]
    assert "月支关系" in m["detail"] and "得令" in m["detail"]
    assert any("不使用日支" in n for n in r["notes"])


def test_intro_dynamic_window_three_years():
    r = analyze_intro(_sample_input())
    win = r["window"]
    assert win["years_count"] == 3
    assert [y["year"] for y in win["years"]] == [2026, 2027, 2028]
    assert all(y["ganzhi"] and y["state_A"] in ("旺", "平", "衰") and y["state_B"] in ("旺", "平", "衰")
               for y in win["years"])
    assert win["label"] in ("窗口偏顺", "窗口偏中性" if False else "窗口中性", "窗口偏承压", "错峰窗口")
    assert win["summary"] and win["advice"]
    assert 0 <= win["score"] <= 100


def test_intro_cl3_hour_unknown_range():
    inp = _sample_input()
    inp["persons"]["person_b"]["birth"]["h"] = None
    inp["persons"]["person_b"]["birth"]["minute"] = None
    r = analyze_intro(inp)
    assert r["ok"] is True
    assert r["cl"] == "CL3"
    assert r["status"].startswith("区间初筛")
    rng = r["cl3_range"]
    assert rng["min"] <= rng["max"]
    assert rng["base_level"] in ("A", "B", "C")
    assert len(rng["candidates"]) == 3
    assert "区间初筛" in rng["display_text"]
    assert rng["same_level"] in (True, False)


def test_intro_cl4_and_invalid_hour():
    inp = _sample_input()
    inp["persons"]["person_a"]["birth"]["y"] = None
    r = analyze_intro(inp)
    assert r["ok"] is False and r["code"] == "CL4"
    assert "出生日期" in r["reason"]
    md = render_intro_markdown(r)
    assert "拒出报告" in md

    inp2 = _sample_input()
    inp2["persons"]["person_a"]["birth"]["h"] = 25
    r2 = analyze_intro(inp2)
    assert r2["ok"] is False and r2["code"] == "CL4"


def test_intro_sex_missing_still_works():
    inp = _sample_input()
    inp["persons"]["person_a"]["sex"] = None
    r = analyze_intro(inp)
    assert r["ok"] is True
    assert r["persons"]["A"]["sex"] == "未填"
    assert any("大运" in n for n in r["notes"])
    assert all(y.get("dayun_A") is None for y in r["window"]["years"])
    assert r["window"]["summary"]


def test_single_profile_bijie_jiecai_and_stubborn(make_chart):
    # 甲日主：年干乙=劫财，月干乙=劫财，时干甲=比肩；比劫旺、财弱；格局真破格
    c = make_chart("测试甲", ["乙寅", "乙卯", "甲辰", "甲子"], yongshen=["金"], jishen=["木", "水"],
                   tag="身旺", shares={"比劫": 0.50, "食伤": 0.05, "财": 0.05, "官杀": 0.05, "印": 0.35})
    c.upstream = {"geju": "建禄格", "ge_status": "真破格", "clean_level": "混杂"}
    sdir = six_direction_scores(c)
    p = _single_profile(c, sdir, 2026)
    titles = {s["title"] for s in p["signals"]}
    codes = {s["code"] for s in p["signals"]}
    assert "R-JIECAI" in codes and "R-BIJIE-WANG" in codes and "T-STUBBORN" in codes
    assert any("劫财透干" in t for t in titles)
    assert any("比劫旺而为忌" in t for t in titles)
    assert any("格局真破格" in t for t in titles)
    assert p["verify_items"]


def test_single_profile_high_geju_guiren_signal(make_chart):
    c = make_chart("成格乙", ["丙寅", "戊戌", "甲子", "庚午"], yongshen=["金", "土"], jishen=["木", "水"],
                   tag="中和", shares={"比劫": 0.20, "食伤": 0.20, "财": 0.20, "官杀": 0.20, "印": 0.20})
    c.upstream = {"geju": "食神格", "ge_status": "成格", "clean_level": "清纯"}
    p = _single_profile(c, six_direction_scores(c), 2026)
    s = [x for x in p["strengths"] if x["code"] == "S-GEJU"]
    assert s and "成格且清纯" in s[0]["title"]
    assert "保持长期联系" in s[0]["detail"] or "争取深谈" in s[0]["detail"]


def test_single_profile_expression_gap_and_shishang(make_chart):
    # 甲日主：天干透丙（食神）/丁（伤官），盘内印+官杀占比 ≥35%，食伤占比 <20% → 表里落差
    c = make_chart("落差丙", ["丙寅", "丁未", "甲戌", "壬申"], yongshen=["水"], jishen=["火", "土"],
                   tag="身弱", shares={"比劫": 0.15, "食伤": 0.12, "财": 0.20, "官杀": 0.25, "印": 0.28})
    p = _single_profile(c, six_direction_scores(c), 2026)
    codes = {s["code"] for s in p["signals"]}
    assert "R-EXPR-GAP" in codes
    gap = [s for s in p["risks"] if s["code"] == "R-EXPR-GAP"][0]
    assert "表里" in gap["title"] and gap["verify"]

    # 食伤旺、印弱 → 夸大/承诺需核验高风险
    c2 = make_chart("食伤丁", ["丙寅", "丁未", "甲午", "庚午"], yongshen=["水"], jishen=["火", "土"],
                    tag="身弱", shares={"比劫": 0.10, "食伤": 0.45, "财": 0.20, "官杀": 0.20, "印": 0.05})
    p2 = _single_profile(c2, six_direction_scores(c2), 2026)
    codes2 = {s["code"] for s in p2["signals"]}
    assert "R-SHISHANG" in codes2
    s2 = [s for s in p2["risks"] if s["code"] == "R-SHISHANG"][0]
    assert s2["severity"] == "high" and "承诺" in s2["title"]


def test_month_chassis_unit(make_chart):
    # A 月支 寅（甲木本气）→ 对 B（喜木）为正贡献；B 月支 申 → 对 A（忌金）为负贡献；寅申六冲
    a = make_chart("A", ["庚午", "戊寅", "甲子", "丙寅"], yongshen=["木", "水"], jishen=["金", "火"])
    b = make_chart("B", ["辛酉", "丙申", "乙亥", "己卯"], yongshen=["木", "水"], jishen=["金", "火"])
    m = month_chassis(a, b)
    assert m["month_branch_relation"] == "六冲"
    assert m["month_branch_points"] == -10.0
    assert m["s_AB"] > 0 and m["s_BA"] < 0
    assert m["score"] < 50
    assert m["subtype"] in ("月令张力", "月令中性")


def test_intro_report_sections_and_no_full_tokens():
    r = analyze_intro(_sample_input())
    md = render_intro_markdown(r)
    for heading in ("# 初识期八字初筛报告", "## 1 初筛结论", "## 2 双方命盘摘要", "## 3 单人盘画像与核验提示",
                    "## 4 月令协作底盘", "## 5 双人结构匹配", "## 6 大运流年窗口", "## 7 双视角对照",
                    "## 8 行动清单与现实核验", "## 9 证据账本", "## 10 边界声明与版本"):
        assert heading in md, heading
    for bad in ("最终档位", "G1", "G2", "G3", "G4", "条款清单", "K_Cap", "V_Cap", "None", "True", "False", "match=full", "match=partial"):
        assert bad not in md, bad
    assert "不是合作成功率" in md
    assert "月令" in md and "日支" in md
    # 双视角六类
    for name in ("获得的支持", "承受的消耗", "角色适配", "决策关系", "利益关系", "长期影响"):
        assert name in md
    # 表格列数一致（每张表行首尾都是 |）
    for line in md.splitlines():
        assert not line.strip().startswith("| None") and "| None |" not in line


def test_intro_cl3_report_mentions_range():
    inp = _sample_input()
    inp["persons"]["person_a"]["birth"]["h"] = None
    inp["persons"]["person_a"]["birth"]["minute"] = None
    r = analyze_intro(inp)
    md = render_intro_markdown(r)
    assert "时辰未知区间（CL3）" in md
    assert "区间初筛" in md


def test_intro_disclaimers_constant():
    assert len(DISCLAIMERS) == 4
    assert any("不是合作成功率" in d for d in DISCLAIMERS)

# ---------------------------------------------------------------------------
# v0.4.1 自查补充回归
# ---------------------------------------------------------------------------
def test_intro_as_of_year_safe_parse():
    for bad in ("abc", 1800, 2201, 2026.5, True):
        inp = _sample_input()
        inp["as_of_year"] = bad
        r = analyze_intro(inp)
        assert r["ok"] is False and r["code"] == "CL4", bad
        assert "基准年" in r["reason"]
        md = render_intro_markdown(r)
        assert "请按「原因」修正输入" in md and "补齐后重新提交即可" not in md
    inp = _sample_input()
    inp["as_of_year"] = "2028"
    r = analyze_intro(inp)
    assert r["ok"] is True
    assert [y["year"] for y in r["window"]["years"]] == [2028, 2029, 2030]


def test_intro_malformed_structure_no_crash():
    r0 = analyze_intro(None)
    assert r0["ok"] is False and r0["code"] == "CL4"
    inp = _sample_input()
    inp["consent"] = "yes"
    r = analyze_intro(inp)
    assert r["ok"] is True and r["consent"] is None
    assert any("未提供初筛告知" in n for n in r["notes"])
    inp2 = _sample_input()
    inp2["persons"] = "oops"
    r2 = analyze_intro(inp2)
    assert r2["ok"] is False and r2["code"] == "CL4"
    assert "出生日期" in r2["reason"]
    inp3 = _sample_input()
    inp3["persons"]["person_a"] = "oops"
    assert analyze_intro(inp3)["ok"] is False
    inp4 = _sample_input()
    inp4["persons"]["person_a"]["birth"] = "oops"
    assert analyze_intro(inp4)["ok"] is False


def test_intro_symmetry_cost_uses_own_contribution():
    r = analyze_intro(_sample_input())
    d3 = r["relationship"]["D3"]
    rows = {row["name"]: row for row in r["symmetry"]["rows"]}
    na, nb = r["persons"]["A"]["name"], r["persons"]["B"]["name"]
    # A 视角：获得的支持 = B→A 净贡献；承受的消耗 = A→B（己方的付出）
    assert f"{nb} 五行对{na}净贡献 {d3['c_BA']:+.2f}" in rows["获得的支持"]["a"]
    assert f"{na} 五行对{nb}净贡献 {d3['c_AB']:+.2f}" in rows["承受的消耗"]["a"]
    # B 视角相反
    assert f"{na} 五行对{nb}净贡献 {d3['c_AB']:+.2f}" in rows["获得的支持"]["b"]
    assert f"{nb} 五行对{na}净贡献 {d3['c_BA']:+.2f}" in rows["承受的消耗"]["b"]


def test_intro_month_rel_points_cover_all_branch_relations():
    from partner_engine.constants import INTRO_MONTH_REL_PTS
    from partner_engine.ten_gods import branch_relation
    branches = "子丑寅卯辰巳午未申酉戌亥"
    labels = {branch_relation(a, b)[0] for a in branches for b in branches}
    assert labels <= set(INTRO_MONTH_REL_PTS), labels - set(INTRO_MONTH_REL_PTS)
    assert INTRO_MONTH_REL_PTS["拱合"] == 0.0


def test_single_profile_bijie_stems_multi(make_chart):
    # 甲日主，年干甲 + 时干甲（两个比肩，无劫财）；比劫 25%、财 15% → 高风险“不适合无条件简单合伙”
    c = make_chart("双比肩", ["甲寅", "丙寅", "甲辰", "甲子"], yongshen=["金"], jishen=["木", "水"],
                   tag="身旺", shares={"比劫": 0.25, "食伤": 0.15, "财": 0.15, "官杀": 0.15, "印": 0.30})
    p = _single_profile(c, six_direction_scores(c), 2026)
    sig = {s["code"]: s for s in p["signals"]}
    assert "R-BIJIE-STEM" in sig and "R-JIECAI" not in sig
    assert sig["R-BIJIE-STEM"]["severity"] == "high"
    assert "不适合无条件简单合伙" in sig["R-BIJIE-STEM"]["title"]

    # 比劫低、财不弱 → 中风险提示
    c2 = make_chart("双比肩中", ["甲寅", "丙寅", "甲辰", "甲子"], yongshen=["金"], jishen=["木", "水"],
                    tag="身旺", shares={"比劫": 0.15, "食伤": 0.20, "财": 0.20, "官杀": 0.15, "印": 0.30})
    p2 = _single_profile(c2, six_direction_scores(c2), 2026)
    sig2 = {s["code"]: s for s in p2["signals"]}
    assert sig2["R-BIJIE-STEM"]["severity"] == "med"


def test_single_profile_jiecai_high_stronger_title(make_chart):
    c = make_chart("劫财高", ["乙寅", "乙卯", "甲辰", "甲子"], yongshen=["金"], jishen=["木", "水"],
                   tag="身旺", shares={"比劫": 0.50, "食伤": 0.05, "财": 0.05, "官杀": 0.05, "印": 0.35})
    p = _single_profile(c, six_direction_scores(c), 2026)
    jie = [s for s in p["risks"] if s["code"] == "R-JIECAI"][0]
    assert jie["severity"] == "high"
    assert "不适合无条件简单合伙" in jie["title"]


def test_intro_cl3_keeps_original_birth_and_marks_base_hour():
    inp = _sample_input()
    inp["persons"]["person_b"]["birth"]["h"] = None
    inp["persons"]["person_b"]["birth"]["minute"] = None
    r = analyze_intro(inp)
    b = r["persons"]["B"]
    assert b["birth"]["h"] is None and b["birth"]["minute"] is None
    assert b["hour_unknown"] is True and b["cl"] == "CL3"
    assert b["hour_assumed"] in (8, 12, 20)
    rng = r["cl3_range"]
    assert rng["unknown_sides"] == ["B"] and rng["unknown_names"] == [b["name"]]
    assert rng["base_hours"]["B"] == b["hour_assumed"]
    assert any(c["hours"]["B"] == b["hour_assumed"] and c["total"] == r["score"]["total"] for c in rng["candidates"])
    # 已知时辰的一方不受影响
    assert r["persons"]["A"]["birth"]["h"] is not None and not r["persons"]["A"].get("hour_unknown")
    md = render_intro_markdown(r)
    assert "时柱按候选时辰暂列" in md and "时辰未知（CL3）" in md

    inp2 = _sample_input()
    inp2["persons"]["person_a"]["birth"]["h"] = None
    inp2["persons"]["person_b"]["birth"]["h"] = None
    r2 = analyze_intro(inp2)
    assert len(r2["cl3_range"]["candidates"]) == 9
    assert r2["cl3_range"]["unknown_sides"] == ["A", "B"]


def test_action_steps_guiren_by_tier():
    from partner_engine.intro import _action_steps
    pa = {"name": "甲", "ge_status": "成格"}
    pb = {"name": "乙", "ge_status": ""}
    deep = " ".join(_action_steps("deep_talk", pa, pb, 80.0))
    verify = " ".join(_action_steps("verify_first", pa, pb, 60.0))
    caution = " ".join(_action_steps("caution", pa, pb, 45.0))
    assert "积极推进" in deep and "低绑定" not in deep
    assert "条件谈清后" in verify
    assert "低绑定" in caution and "不错过贵人" in caution


# v0.4.2 自查补充回归
def test_timeline_f_duplicate_names_no_crosstalk(make_chart):
    from partner_engine import timeline
    ca = make_chart("同名", ["庚午", "庚辰", "庚午", "己卯"], yongshen=["土", "金"], jishen=["水", "木", "火"])
    cb = make_chart("同名", ["戊辰", "癸亥", "己卯", "辛未"], yongshen=["火", "土"], jishen=["金", "水", "木"])
    ca.primary_wuxings = ["土"]
    cb.primary_wuxings = ["火"]
    # 旧口径（按姓名查表）同名时会串用对方主用：A 的土本应 +2 却只拿到 +1
    assert timeline._f("土", ca, {"同名": ["火"]}) == 1
    prim = {id(ca): ["土"], id(cb): ["火"]}
    assert timeline._f("土", ca, prim) == 2
    assert timeline._f("火", cb, prim) == 2
    # 名称回退键保持兼容
    assert timeline._f("土", ca, {"同名": ["土"]}) == 2


def test_window_analysis_same_name_scores_identical(make_chart):
    import copy
    from partner_engine.intro import window_analysis
    a = make_chart("甲", ["庚午", "庚辰", "庚午", "己卯"], yongshen=["土", "金"], jishen=["水", "木", "火"],
                   primary_wuxings=["土"], dayun=[{"ganzhi": "戊辰", "start_year": 2020, "end_year": 2030}])
    b = make_chart("乙", ["戊辰", "癸亥", "己卯", "辛未"], yongshen=["火", "土"], jishen=["金", "水", "木"],
                   primary_wuxings=["火"], dayun=[{"ganzhi": "丙寅", "start_year": 2020, "end_year": 2030}])
    w_distinct = window_analysis(a, b, 2028)
    a2, b2 = copy.deepcopy(a), copy.deepcopy(b)
    a2.name = b2.name = "同名"
    w_same = window_analysis(a2, b2, 2028)
    for r1, r2 in zip(w_distinct["years"], w_same["years"]):
        assert r1["score_A"] == r2["score_A"]
        assert r1["score_B"] == r2["score_B"]
    # 2028 戊申：A 主用土 → 流年干 +2；同名串扰时只剩 +1
    assert w_same["years"][0]["ganzhi"] == "戊申"
    assert "A（同名）" in w_same["years"][0]["notes"] or "A（同名）" in w_same["summary"]
    assert "A（同名）" in w_same["summary"] and "B（同名）" in w_same["summary"]


def test_missing_names_refusal_distinct_side_labels():
    inp = _sample_input()
    for t in ("person_a", "person_b"):
        inp["persons"][t].pop("name", None)
        inp["persons"][t]["birth"]["y"] = None
    r = analyze_intro(inp)
    assert r["ok"] is False and r["code"] == "CL4"
    assert "当事人A：出生日期缺失" in r["reason"]
    assert "当事人B：出生日期缺失" in r["reason"]


def test_as_of_early_and_outside_dayun_notes():
    inp = _sample_input()
    inp["as_of_year"] = 1980
    r = analyze_intro(inp)
    assert any("早于至少一方出生年" in n for n in r["notes"])
    inp2 = _sample_input()
    inp2["as_of_year"] = 2200
    r2 = analyze_intro(inp2)
    assert any("不在任何一方大运覆盖范围内" in n for n in r2["notes"])


def test_symmetry_views_use_names_and_role_hint_integer():
    r = analyze_intro(_sample_input())
    na, nb = r["persons"]["A"]["name"], r["persons"]["B"]["name"]
    assert r["symmetry"]["a_view"].startswith(f"{nb}对{na}的意义：")
    assert r["symmetry"]["b_view"].startswith(f"{na}对{nb}的意义：")
    for t in ("A", "B"):
        hint = r["single_profiles"][t]["role_hint"]
        assert ".0）" not in hint, hint


def test_cl3_ledger_marks_conservative_base_and_range():
    inp = _sample_input()
    inp["persons"]["person_b"]["birth"]["h"] = None
    inp["persons"]["person_b"]["birth"]["minute"] = None
    r = analyze_intro(inp)
    rng = r["cl3_range"]
    ev = [e for e in r["evidence_ledger"] if e["id"] == "E-I-SCORE"][0]
    assert "基准·保守端" in ev["claim"]
    assert f"{rng['min']}—{rng['max']}" in ev["claim"]
    assert ev["input_snapshot"]["cl"] == "CL3"
    assert str(rng["min"]) in ev["input_snapshot"]["cl3_range"]
    assert "CL3 候选时辰区间" in ev["four"]["panmian"]
    md = render_intro_markdown(r)
    assert "均按保守端候选时辰盘面展示" in md


def test_intro_report_uses_intro_consent_label():
    md = render_intro_markdown(analyze_intro(_sample_input()))
    assert "初筛前确认记录" in md
    assert "生成前确认记录" not in md


def test_d1_wuhe_scoring(make_chart):
    from partner_engine.dimensions_c import d1_pair
    a = make_chart("A", ["甲子", "乙丑", "甲午", "丙寅"], ["木"], ["金"])
    b_neu = make_chart("B", ["甲子", "乙丑", "己未", "丙寅"], ["水"], ["火"])   # 克方木为中性
    b_use = make_chart("B", ["甲子", "乙丑", "己未", "丙寅"], ["木"], ["火"])
    b_ji = make_chart("B", ["甲子", "乙丑", "己未", "丙寅"], ["水"], ["木"])
    legacy = d1_pair(a, b_neu)
    assert legacy["subtype"] == "相克" and legacy["score"] == 70.0 and "wuhe" not in legacy
    m = d1_pair(a, b_neu, include_wuhe=True)
    assert m["subtype"] == "五合" and m["wuhe"] is True and m["score"] == 72.0
    assert "甲己合土" in m["detail"] and "合中带克" in m["detail"]
    assert d1_pair(a, b_use, include_wuhe=True)["score"] == 82.0
    assert d1_pair(a, b_ji, include_wuhe=True)["score"] == 55.0


def test_month_chassis_handles_stem_wuhe_and_chong(make_chart):
    a = make_chart("A", ["庚午", "甲寅", "甲子", "丙寅"], ["木", "水"], ["金", "火"])
    b_he = make_chart("B", ["辛酉", "己亥", "乙亥", "己卯"], ["木", "水"], ["金", "火"])
    m = month_chassis(a, b_he)
    assert m["month_stem_relation"] == "五合"
    assert m["month_stem_relation_points"] == 5.0
    assert "甲己" in m["month_stem_relation_note"] and "不直接作吉论" in m["month_stem_relation_note"]
    assert "月干关系 五合（+5）" in m["detail"] and "月干关系：五合" in m["plain"]
    b_chong = make_chart("B", ["辛酉", "庚亥", "乙亥", "己卯"], ["木", "水"], ["金", "火"])
    m2 = month_chassis(a, b_chong)
    assert m2["month_stem_relation"] == "相冲"
    assert m2["month_stem_relation_points"] == -4.0


def test_highlights_are_symmetric_with_fallback():
    pa = {"name": "A", "strengths": [],
          "traits": [{"code": "T-A", "kind": "trait", "title": "节奏偏稳", "detail": "做事稳。后续说明"}],
          "risks": []}
    pb = {"name": "B", "strengths": [
        {"code": "S-GEJU", "kind": "strength", "title": "格局成格", "detail": "承载力较强。后续说明"},
        {"code": "S-BAL", "kind": "strength", "title": "旺衰中和", "detail": "节奏稳定。后续说明"}],
          "traits": [], "risks": []}
    pairs = _pair_highlights(pa, pb)
    assert len(pairs) == 2
    assert pairs[0]["a"]["fallback"] is True and pairs[0]["b"]["fallback"] is False
    assert pairs[0]["a"]["title"] == "节奏偏稳"
    assert all(p["a"]["name"] == "A" and p["b"]["name"] == "B" for p in pairs)


def test_intro_score_position_and_plain_language():
    r = analyze_intro(_sample_input())
    pos = r["score"]["position"]
    assert pos["band"].startswith("P") and "–P" in pos["band"]
    assert pos["n"] == 800 and pos["reference_version"] == "intro-ref-2026.1"
    assert 0 <= pos["percentile"] <= 100
    assert "补给" in r["score"]["breakdown"]["D3"]["detail"] or "中性" in r["score"]["breakdown"]["D3"]["detail"]
    assert "Index=" not in r["score"]["breakdown"]["D3"]["detail"]
    md = render_intro_markdown(r)
    assert "**中 · CL2**" in md and "读表说明" in md
    assert "盘面亮点 / 可借力点（双方对照）" in md
    assert "天干五合检查" in md
    assert "参考水位 **P" in md
