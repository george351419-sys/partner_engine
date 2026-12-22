# -*- coding: utf-8 -*-
"""引擎集成测试：示例输入、确定性、CL3/CL4、待澄清、K 封顶、窗口扩展。"""
import copy
import json
from pathlib import Path

from partner_engine import constants as K
from partner_engine.engine import analyze_partnership, result_digest
from partner_engine.report import render_markdown, build_clauses

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = json.loads((ROOT / "examples" / "sample_input.json").read_text(encoding="utf-8"))


def _run():
    return analyze_partnership(copy.deepcopy(SAMPLE))


def test_sample_runs_and_is_deterministic():
    r1 = _run()
    r2 = _run()
    assert r1["ok"] and r1["status"] == "正常"
    assert r1["grading"]["final_grade"] in K.GRADE_NAMES
    assert r1["grading"]["final_grade"] == (K.GRADE_ORD_TO_CODE[max(
        K.GRADE_ORD[r1["grading"]["matrix_grade"]],
        K.GRADE_ORD[r1["grading"]["K_Cap"]] if r1["grading"]["K_Cap"] else 1,
        K.GRADE_ORD[r1["grading"]["V_Cap"]] if r1["grading"]["V_Cap"] else 1)])
    s1 = json.dumps(r1, ensure_ascii=False, sort_keys=True)
    s2 = json.dumps(r2, ensure_ascii=False, sort_keys=True)
    assert s1 == s2
    assert result_digest(r1) == r1["digest_sha256"]
    # 四柱来自 bazixiyong
    assert r1["persons"]["A"]["pillars"] == ["庚午", "庚辰", "庚午", "己卯"]
    assert r1["persons"]["A"]["wangshuai_tag"] == "身弱无根"
    assert r1["persons"]["A"]["yongshen"] == ["木", "火", "土"]
    assert r1["persons"]["A"]["jishen"] == []
    assert r1["persons"]["B"]["yongshen"] == ["火", "木", "金"]
    # 大运来自 lunar_python
    assert any(d["ganzhi"] == "甲申" and d["start_year"] == 2020 for d in r1["persons"]["A"]["da_yun"])


def test_full_percentile_positions_on_top_scores_and_reports():
    r = _run()
    g = r["grading"]
    cp, rp = g["C_position"], g["R_position"]
    assert cp["band"] == "P40–P50" and cp["direction"] == "higher_better" and cp["n"] == 800
    assert cp["reference_version"] == "full-ref-2026.2"
    assert rp["band"] == "P80–P90" and rp["direction"] == "lower_better"
    assert rp["raw_percentile"] < 20 and rp["percentile"] > 80  # R 按越低越可控折算
    md = render_markdown(r)
    head = md.split("## 2 输入摘要与置信度", 1)[0]
    assert "参考 P40–P50" in head and "参考 P80–P90" in head
    assert "R 按越低越可控折算" in head


def test_full_cl3_percentile_range_on_grading_summary():
    inp = copy.deepcopy(SAMPLE)
    inp["persons"]["person_a"]["birth"].pop("h")
    r = analyze_partnership(inp)
    cl3 = r["cl3_range"]
    assert cl3["c_position_range"]["band"].startswith("P") and cl3["c_position_range"]["n"] == 800
    assert cl3["r_position_range"]["direction"] == "lower_better"
    md = render_markdown(r)
    head = md.split("## 2 输入摘要与置信度", 1)[0]
    assert "基准" in head and "参考 P" in head


def test_report_rendering():
    r = _run()
    clauses = build_clauses(r)
    assert 3 <= len(clauses) <= 5
    md = render_markdown(r)
    remed = md.split("优先整改触发项对应的治理条款")[1].split("。")[0]
    assert "无重大事项清单" in remed and "竞业保密" not in remed
    for sec in ("结论卡", "双方命盘摘要", "C 六维明细", "R 三维明细", "K 能力覆盖", "V 否决与封顶约束",
                "G 结构修正标记", "档位计算链", "合作压力日历", "事件-压力叠加提示"):
        assert sec in md, sec
    if r["grading"]["final_grade"] != "G1":
        assert "结构整改路径" in md and "① 问题" in md and "② 验证条件" in md and "③ 重新评估" in md
    assert "不判断事件可行性" in md
    # 被拒报告也能渲染
    ref = {"ok": False, "status": "拒出报告", "code": "CL4", "reason": "测试"}
    assert "拒出报告" in render_markdown(ref)


def test_cl4_date_missing_refused():
    inp = copy.deepcopy(SAMPLE)
    inp["persons"]["person_a"]["birth"].pop("d")
    r = analyze_partnership(inp)
    assert not r["ok"] and r["status"] == "拒出报告" and r["code"] == "CL4"


def test_cl4_sex_missing_with_equity_refused_but_not_without():
    inp = copy.deepcopy(SAMPLE)
    inp["persons"]["person_b"]["sex"] = None
    r = analyze_partnership(inp)  # structure.equity = 50:50 → 股权关系成立
    assert not r["ok"] and r["code"] == "CL4" and "性别缺失且股权关系成立" in r["reason"]

    inp2 = copy.deepcopy(SAMPLE)
    inp2["persons"]["person_b"]["sex"] = None
    inp2["structure"]["equity"] = "利润分成"
    r2 = analyze_partnership(inp2)
    assert r2["ok"] is True and r2["status"] == "正常"
    assert r2["persons"]["B"]["da_yun"] == []  # 无性别不推大运


def test_cl3_hour_unknown_range():
    inp = copy.deepcopy(SAMPLE)
    inp["persons"]["person_a"]["birth"].pop("h")
    r = analyze_partnership(inp)
    assert r["ok"] and r["cl"] == "CL3" and r["status"] == "区间评估（CL3）"
    rng = r["cl3_range"]
    assert len(rng["candidates"]) == 9
    assert K.GRADE_ORD[rng["base_grade"]] >= K.GRADE_ORD[rng["ceiling_grade"]]
    assert r["grading"]["final_grade"] == rng["base_grade"]
    md = render_markdown(r)
    assert "CL3 时辰未知区间评估" in md


def test_empty_and_invalid_hour_boundaries():
    empty = copy.deepcopy(SAMPLE)
    empty["persons"]["person_a"]["birth"]["h"] = ""
    r_empty = analyze_partnership(empty)
    assert r_empty["ok"] and r_empty["cl"] == "CL3" and r_empty["status"] == "区间评估（CL3）"

    invalid = copy.deepcopy(SAMPLE)
    invalid["persons"]["person_a"]["birth"]["h"] = "25"
    r_invalid = analyze_partnership(invalid)
    assert not r_invalid["ok"] and r_invalid["code"] == "CL4" and "时辰非法" in r_invalid["reason"]


def test_pending_direct_conflict_without_uncertainty():
    inp = copy.deepcopy(SAMPLE)
    inp["structure"] = {
        "decision": "描述冲突",
        "conflict_detail": {"decision": {
            "party_a_statement": "由我单独决定", "party_b_statement": "必须双方签字",
            "facts_mutually_exclusive": True, "evidence_clue": True}}
    }
    r = analyze_partnership(inp)
    assert r["ok"] and r["status"] == "待澄清" and r["grading"] is None


def test_pending_clarification():
    inp = copy.deepcopy(SAMPLE)
    inp["structure"]["decision"] = "不确定"
    inp["structure"]["uncertainty"] = {"decision": "描述冲突"}
    inp["structure"]["conflict_detail"] = {"decision": {
        "party_a_statement": "由我单独决定", "party_b_statement": "必须双方签字",
        "facts_mutually_exclusive": True, "evidence_clue": True}}
    r = analyze_partnership(inp)
    assert r["ok"] and r["status"] == "待澄清" and r["grading"] is None
    assert "不出档位" in render_markdown(r)


def test_conflict_without_gates_still_grades():
    inp = copy.deepcopy(SAMPLE)
    inp["structure"]["decision"] = "不确定"
    inp["structure"]["uncertainty"] = {"decision": "描述冲突"}
    r = analyze_partnership(inp)
    assert r["ok"] and r["status"] == "正常" and r["grading"]
    assert any("存在未解决分歧" in n for n in r["notes"])


def test_undecided_triggers_g_and_worst_case():
    inp = copy.deepcopy(SAMPLE)
    inp["structure"]["decision"] = "不确定"
    inp["structure"]["uncertainty"] = {"decision": "尚未决定"}
    r = analyze_partnership(inp)
    assert r["structure"]["effective_values"]["decision"] == "单方主导"
    assert "G001" in [g["id"] for g in r["g_flags"]]
    assert any("最不利取值" in n for n in r["notes"])


def test_k3_cap_integration():
    inp = copy.deepcopy(SAMPLE)
    # P1 权重 .25/.30/.20/.15/.10：所有项有效，但除产品研发（互补）外全部双方弱 → q=75% → K3
    cap = {
        "A": {"产品研发": {"score": 5, "evidence": "专利"}, "市场销售": {"score": 1}, "财务管理": {"score": 1},
              "运营管理": {"score": 1}, "组织领导": {"score": 1}},
        "B": {"产品研发": {"score": 1}, "市场销售": {"score": 2}, "财务管理": {"score": 2},
              "运营管理": {"score": 2}, "组织领导": {"score": 2}},
    }
    inp["capability"] = cap
    r = analyze_partnership(inp)
    k = r["k_capability"]
    assert k["level"] == "K3" and k["cap"] == "G3"
    assert r["grading"]["K_Cap"] == "G3"
    assert r["grading"]["final_grade"] == r["grading"]["after_k_grade"]
    assert K.GRADE_ORD[r["grading"]["final_grade"]] >= 3


def test_k_pending_cap_g2_integration():
    inp = copy.deepcopy(SAMPLE)
    inp["capability"] = {"A": {}, "B": {}}
    r = analyze_partnership(inp)
    assert r["k_capability"]["level"] == "待核验" and r["grading"]["K_Cap"] == "G2"
    assert r["grading"]["final_grade"] == r["grading"]["matrix_grade"] or r["grading"]["final_grade"] == "G2"
    assert any("封顶" in n or "K_Cap" in n for n in r["notes"]) or not r["grading"]["capped"]


def test_window_extension_and_lookback():
    inp = copy.deepcopy(SAMPLE)
    inp["planned_start_year"] = 2038
    r = analyze_partnership(inp)
    tl = r["timeline"]
    assert tl["window"]["end"] == 2035 and tl["start_year_out_of_window"] and "超出可评估范围" in tl["extend_hint"]
    assert tl["future_three"] == []
    inp["extend_window"] = 5
    r2 = analyze_partnership(inp)
    tl2 = r2["timeline"]
    assert tl2["window"]["end"] == 2040 and tl2["window"]["extended_years"] == 5
    assert not tl2["start_year_out_of_window"]
    assert tl2["future_three"] == [2038, 2039, 2040]
    # 历史回溯最多 3 年
    inp3 = copy.deepcopy(SAMPLE)
    inp3["historical_lookback"] = 9
    r3 = analyze_partnership(inp3)
    assert r3["timeline"]["historical_lookback"] == 3
    assert len(r3["timeline"]["years"]) == 10 + 3


def test_timeline_formula_sanity():
    r = _run()
    tl = r["timeline"]
    # 窗口 2026—2035 + 回溯 1 年 → 11 行
    assert len(tl["years"]) == 11 and tl["window"]["start"] == 2026 and tl["window"]["end"] == 2035
    for row in tl["years"]:
        assert row["state_A"] in ("旺", "平", "衰") and row["state_B"] in ("旺", "平", "衰")
        assert row["risk_level"] in ("红", "黄", "绿")
        assert set(["S1", "S2", "S3", "S4", "S5", "S6", "S7"]) >= {s["id"] for s in row["signals"]}
        # 同一 interaction_activation 组只取一个（若 S1/S7 同时出现，风险按最大而非相加）
        ids = {s["id"] for s in row["signals"]}
        if "S1" in ids and "S7" in ids:
            assert row["risk"] <= 3.0 + 2.0 + 2.5 + 1.0 + 1.5 + 0.0 + 0.01
    # 计划事件叠加提示 3 条
    assert [x["year"] for x in r["event_overlays"]["rows"]] == [2026, 2027, 2029]
    # 引用 v1.6 口径：不判断事件可行性
    assert "不判断事件可行性" in r["event_overlays"]["header"]

# ---------------------------------------------------------------------------
# v0.2 需求补齐回归：农历闰月、出生地粗校正、夏令时覆盖、告知授权、对称性、证据账本
# ---------------------------------------------------------------------------
def test_lunar_calendar_and_leap_month_equivalent():
    from lunar_python import Solar
    # 公历 1990-05-05 对应农历同刻 → 四柱一致
    inp = copy.deepcopy(SAMPLE)
    pa = inp["persons"]["person_a"]
    b = pa["birth"]
    lun = Solar.fromYmdHms(b["y"], b["m"], b["d"], b["h"], b["minute"], 0).getLunar()
    pa["birth"] = {**b, "calendar": "农历", "y": lun.getYear(), "m": lun.getMonth(), "d": lun.getDay(), "leap": lun.getMonth() < 0}
    r = analyze_partnership(inp)
    base = _run()
    assert r["ok"] and r["persons"]["A"]["pillars"] == base["persons"]["A"]["pillars"]
    # 闰月：2020 年闰四月十五 = 公历 2020-06-06
    inp2 = copy.deepcopy(SAMPLE)
    inp2["persons"]["person_a"]["birth"] = {"calendar": "公历", "y": 2020, "m": 6, "d": 6, "h": 8, "minute": 0, "lon": 117.2, "truesun": True}
    r_solar = analyze_partnership(inp2)
    inp2["persons"]["person_a"]["birth"] = {"calendar": "农历", "leap": True, "y": 2020, "m": 4, "d": 15, "h": 8, "minute": 0, "lon": 117.2, "truesun": True}
    r_lunar = analyze_partnership(inp2)
    assert r_lunar["ok"] and r_lunar["persons"]["A"]["pillars"] == r_solar["persons"]["A"]["pillars"]
    # 非法农历日期 → CL4 拒出
    inp2["persons"]["person_a"]["birth"]["leap"] = False
    inp2["persons"]["person_a"]["birth"]["d"] = 31
    r_bad = analyze_partnership(inp2)
    assert not r_bad["ok"] and r_bad["code"] == "CL4" and "排盘失败" in r_bad["reason"]


def test_birth_location_fallback_and_cl2():
    inp = copy.deepcopy(SAMPLE)
    b = inp["persons"]["person_a"]["birth"]
    b.pop("lon", None); b.pop("city", None)
    b["province"] = "江苏"
    r = analyze_partnership(inp)
    pa = r["persons"]["A"]
    assert abs(pa["birth"]["lon"] - 118.7969) < 1e-6
    assert pa["birth"]["lon_assumed"] and pa["birth"]["lon_level"] == "capital"
    assert r["cl"] == "CL2" and any("省会粗校正" in x for x in pa["cl_reasons"])
    inp["persons"]["person_a"]["birth"] = {"y": 1990, "m": 5, "d": 5, "h": 8, "minute": 0, "truesun": True, "city": "深圳"}
    r2 = analyze_partnership(inp)
    assert abs(r2["persons"]["A"]["birth"]["lon"] - 114.0579) < 1e-6
    assert any("城市推定" in x for x in r2["persons"]["A"]["cl_reasons"])


def test_city_longitude_coverage_prefecture_cities():
    from partner_engine.bazi_adapter import CITY_LONGITUDES, resolve_birth_location
    # 覆盖全国地级市（含台州、自治州简称与全称别名），且省级兜底仍可用
    assert len(CITY_LONGITUDES) >= 400
    lon, city, level = resolve_birth_location({"city": "台州市"})
    assert abs(lon - 121.4286) < 1e-3 and city == "台州" and level == "city"
    lon2, city2, level2 = resolve_birth_location({"city": "延边"})
    lon3, city3, level3 = resolve_birth_location({"city": "延边朝鲜族自治州"})
    assert level2 == "city" and level3 == "city" and abs(lon2 - lon3) < 1e-6
    lon4, city4, level4 = resolve_birth_location({"city": "大理白族自治州"})
    assert level4 == "city" and abs(lon4 - 100.2257) < 1e-3
    # 用城市替代经度同样进入引擎
    inp = copy.deepcopy(SAMPLE)
    inp["persons"]["person_a"]["birth"].pop("lon", None)
    inp["persons"]["person_a"]["birth"]["city"] = "台州"
    r = analyze_partnership(inp)
    pa = r["persons"]["A"]["birth"]
    assert r["ok"] and pa["city"] == "台州" and pa["lon_level"] == "city" and abs(pa["lon"] - 121.4286) < 1e-3


def test_timezone_dst_override_and_minute_unknown():
    inp = copy.deepcopy(SAMPLE)
    inp["persons"]["person_a"]["birth"] = {"y": 1988, "m": 7, "d": 1, "h": 12, "minute": 0, "lon": 116.4, "truesun": True, "time_basis": "auto"}
    r_auto = analyze_partnership(inp)
    inp["persons"]["person_a"]["birth"]["time_basis"] = "standard"
    r_std = analyze_partnership(inp)
    assert r_auto["persons"]["A"]["pillars"] != r_std["persons"]["A"]["pillars"]
    assert r_auto["persons"]["A"]["upstream"]["paipan_meta"].get("夏令时回拨") is True
    assert r_std["persons"]["A"]["upstream"]["paipan_meta"].get("夏令时回拨") is False

    inp2 = copy.deepcopy(SAMPLE)
    inp2["persons"]["person_a"]["birth"]["minute"] = None
    r = analyze_partnership(inp2)
    assert r["ok"] and r["cl"] == "CL2" and any("出生分钟不详" in x for x in r["persons"]["A"]["cl_reasons"])


def test_symmetry_evidence_ledger_and_chapters():
    r = _run()
    sym = r["symmetry"]
    assert len(sym["six_rows"]) == 6 and all(x["a"] and x["b"] for x in sym["six_rows"])
    for k in ("D1", "D2", "D3", "D4", "D5", "D9a", "D6", "D7", "D8"):
        assert sym["dimensions"][k]["a_perspective"] and sym["dimensions"][k]["b_perspective"]
    assert abs(sym["asymmetry"] - abs(sym["C_a"] - sym["C_b"])) < 0.2
    led = r["evidence_ledger"]
    assert len(led) >= 10
    for e in led:
        assert e["rule_id"] and e["rule_version"] and e["input_snapshot"]
        assert set(e["four"]) == {"panmian", "rule", "interpretation", "advice"}
    md = render_markdown(r)
    for sec in ("## 1 结论卡", "## 2 输入摘要与置信度", "## 3 核心利益宫关系", "## 4 权责结构",
                "## 5 利益结构", "## 6 结构与资源互补", "## 7 现实能力覆盖", "## 8 商业情境适配",
                "## 9 合作压力日历", "## 10 条款清单", "## 11 证据账本", "## 12 待澄清事项与事实异议",
                "## 13 附录", "对 A 的意义", "对 B 的意义", "可协商区间", "四类证据分列", "能力边界与免责"):
        assert sec in md, sec
    for row in sym["six_rows"]:
        assert row["name"] in md and row["a"] in md and row["b"] in md
    assert r["meta"]["input_digest_sha256"] and r["meta"]["input_snapshot"]


def test_consent_record_and_decision_status_and_v4_summary():
    inp = copy.deepcopy(SAMPLE)
    inp["decision_status"] = "未约定"
    inp["consent"] = {"notices_confirmed": True, "party_a_authorized": True, "party_b_authorized": True,
                      "structure_confirmed_by_both": True, "purpose_confirmed_by_both": True}
    inp["v4"] = {"status": "已核验", "lifecycle": "已签署", "clause_summary": "",
                 "clauses": {"equity_decision_aligned": True, "major_matter_mechanism": True,
                             "exit_valuation_method": True, "exit_dispute_mechanism": True}}
    r = analyze_partnership(inp)
    assert r["ok"]
    assert any("决策机制现状未约定" in m["label"] for m in r["r_dimensions"]["D7"]["modifiers"])
    assert r["consent"]["party_a_authorized"] is True
    assert "生成前告知/授权记录" in render_markdown(r)
    # 无条款摘要的“已核验”在提供 key 时空串时按已声明处理
    assert r["v_constraints"]["items"]["V4"]["status"] == "已声明"
    inp["v4"]["clause_summary"] = "股权决策对齐；重大事项一致同意；退出按净资产估值；争议由约定机构仲裁"
    inp["v4"]["lifecycle"] = "已执行"
    r2 = analyze_partnership(inp)
    assert r2["v_constraints"]["items"]["V4"]["lifecycle"] == "已执行"
    assert r2["v_constraints"]["items"]["V4"]["status"] == "已核验"


def test_pending_clarification_report_checklist_and_k_notes():
    inp = copy.deepcopy(SAMPLE)
    inp["structure"]["decision"] = "不确定"
    inp["structure"]["uncertainty"] = {"decision": "描述冲突"}
    inp["structure"]["conflict_detail"] = {"decision": {
        "party_a_statement": "由我单独决定", "party_b_statement": "必须双方签字",
        "facts_mutually_exclusive": True, "evidence_clue": True, "evidence_type": "聊天记录"}}
    r = analyze_partnership(inp)
    md = render_markdown(r)
    assert r["status"] == "待澄清" and "不出档位" in md and "当事人 A 陈述" in md and "需补充的凭证" in md
    # 能力仅一方填写 → 标注且不豁免
    inp2 = copy.deepcopy(SAMPLE)
    inp2["capability"] = {"A": inp2["capability"]["A"], "B": {}}
    r2 = analyze_partnership(inp2)
    assert r2["k_capability"]["one_sided_incomplete"]
    assert any("能力数据不完整" in n for n in r2["notes"])
    assert "仅一方填写" in render_markdown(r2)


def test_cl3_display_rules():
    inp = copy.deepcopy(SAMPLE)
    inp["persons"]["person_a"]["birth"].pop("h")
    r = analyze_partnership(inp)
    rng = r["cl3_range"]
    assert rng["display_mode"] in ("same", "one_grade", "multi_grade")
    assert rng["grade_gap"] == K.GRADE_ORD[rng["base_grade"]] - K.GRADE_ORD[rng["ceiling_grade"]]
    if rng["grade_gap"] == 0:
        assert rng["display_mode"] == "same" and "—" not in rng["display_text"]
    elif rng["grade_gap"] == 1:
        assert rng["display_mode"] == "one_grade" and "跨一档" in rng["display_text"]
    else:
        assert rng["display_mode"] == "multi_grade" and "建议先补齐出生时辰" in rng["display_text"]


def test_cl3_impact_ranges_and_v_uncertainty():
    inp = copy.deepcopy(SAMPLE)
    inp["persons"]["person_a"]["birth"].pop("h")
    r = analyze_partnership(inp)
    rng = r["cl3_range"]
    assert rng["c_range"]["min"] <= rng["c_range"]["max"]
    assert rng["r_range"]["min"] <= rng["r_range"]["max"]
    dr = rng["dimension_ranges"]
    assert dr["D2"]["fixed"] is True  # D2 基于原局三柱，不受时柱影响
    assert set(rng["v_uncertainty"]) == {"V1", "V2", "V4", "V5", "V6"}
    for v in rng["v_uncertainty"].values():
        assert v["status"] in ("不触发", "确定触发", "可能触发")
        assert 0 <= v["triggered_count"] <= v["total"] == 9
    assert rng["protective_note"]
    md = render_markdown(r)
    assert "受时辰影响维度（按 9 个候选实测区间归类）" in md
    assert "否决/封顶项" in md and "保护性判断" in md


def test_full_report_summary_is_conclusion_first_and_visual():
    r = _run()
    md = render_markdown(r)
    head = md.split("## 2 输入摘要与置信度", 1)[0]
    g = r["grading"]
    assert "## 1 结论卡" in head
    assert f"**{g['final_grade']} · {g['final_name']}**" in head
    assert "**一句话结论**" in head and "**核心读数**" in head
    assert "C 关系结构" in head and "R 利益风险" in head and "K 能力覆盖" in head and "V 否决封顶" in head
    assert "**可借力" in head and "**主要失控点（按 R 贡献排序）**" in head and "**优先动作**" in head
    assert "**优先条款" in head and "**压力窗口**" in head
    assert "结构整改路径" not in head
    assert head.count("- **") <= 6


def test_cl3_report_summary_shows_base_ceiling_and_ranges():
    inp = copy.deepcopy(SAMPLE)
    inp["persons"]["person_a"]["birth"].pop("h")
    r = analyze_partnership(inp)
    md = render_markdown(r)
    head = md.split("## 2 输入摘要与置信度", 1)[0]
    assert "基准" in head and "上限" in head
    assert "C 关系结构" in head and "R 利益风险" in head
    assert "—" in head
    assert "CL3 口径" in head


def test_web_full_summary_hero_uses_radar_and_conclusion_first():
    html = (ROOT / "web" / "app_template.html").read_text(encoding="utf-8")
    assert "function renderFullSummary(res)" in html
    assert "renderFullSummary(res);" in html
    seg = html.split("function renderFullSummary(res)", 1)[1].split("const ROLE_STATUS_CN", 1)[0]
    assert "radarSummaryBox(res" in seg
    assert "full-ring" in seg and "full-keypoints" in seg
    assert "优先动作" in seg and "可借力" in seg and "主要失控点" in seg
    assert "C_position" in seg and "R_position" in seg and "参考 " in seg
    assert "SS_FULL_FAKE" not in html


def test_web_marriage_summary_does_not_reference_undefined_tier():
    """婚恋 Hero 曾误用角色模式的局部变量 tier，导致双人合盘渲染抛错无输出。"""
    html = (ROOT / "web" / "app_template.html").read_text(encoding="utf-8")
    assert "function renderMarriageSummary(res)" in html
    seg = html.split("function renderMarriageSummary(res)", 1)[1].split("function renderRoleSummary(res)", 1)[0]
    assert "marriage-verdict" in seg and "intro-ring" in seg
    assert "tier" not in seg
    assert "sc.position" in seg and "ref-pill" in seg and "参考分位" in seg


def test_web_role_summary_shows_reference_percentile():
    html = (ROOT / "web" / "app_template.html").read_text(encoding="utf-8")
    seg = html.split("function renderRoleSummary(res)", 1)[1].split("function renderSummary(res)", 1)[0]
    assert "sc.position" in seg and "rposTxt" in seg and "ref-pill" in seg
    assert "参考分位" in seg and "固定种子样本" in seg


def test_report_conclusion_card_and_structured_ledger():
    r = _run()
    md = render_markdown(r)
    assert "主要失控点（按 R 贡献排序）" in md
    for dk in ("D6", "D7", "D8"):
        assert dk in md.split("主要失控点（按 R 贡献排序）",1)[1].split("\n",1)[0]
    assert "三轴数值（不可通约）" in md
    assert "压力日历要点（2—4 条）" in md
    # 压力日历要点数量 2—4 条
    after = md.split("**压力日历要点（2—4 条）**", 1)[1].split("\n## ", 1)[0]
    bullets, started = [], False
    for ln in after.splitlines():
        if not ln.strip():
            if started:
                break
            continue
        if ln.strip().startswith("- "):
            started = True
            bullets.append(ln.strip())
    assert 2 <= len(bullets) <= 4, bullets
    assert "九态（保留方向）" in md and "生成后共同复核流程" in md
    assert "设定依据" in md and "证据等级" in md and "敏感度" in md and "校准状态" in md
    ledger = r["evidence_ledger"]
    assert len(ledger) == 15
    for row in ledger:
        assert row["claim_id"] and row["claim_text"]
        ev = row["evidence"]
        assert ev["panmian"]["type"] == "盘面事实" and ev["panmian"]["recomputable"] is True
        assert ev["rule"]["rule_id"] == row["rule_id"] and ev["rule"]["input_snapshot"]
        assert ev["interpretation"]["reviewable"] is True
        assert ev["advice"]["nature"] == "管理方案，非必然结果"
        assert "dimension" in row["impact"]
    assert r["meta"]["calc_versions"] and r["c_dimensions"]["D1"]["calc_version"]
    assert r["r_dimensions"]["D6"]["calc_version"]


def test_k3_report_mandatory_gap_line():
    inp = copy.deepcopy(SAMPLE)
    inp["capability"] = {
        "A": {"产品研发": {"score": 5, "evidence": "专利"}, "市场销售": {"score": 1}, "财务管理": {"score": 1},
              "运营管理": {"score": 1}, "组织领导": {"score": 1}},
        "B": {"产品研发": {"score": 1}, "市场销售": {"score": 2}, "财务管理": {"score": 2},
              "运营管理": {"score": 2}, "组织领导": {"score": 2}},
    }
    r = analyze_partnership(inp)
    assert r["k_capability"]["level"] == "K3"
    md = render_markdown(r)
    assert "能力缺口（K3 强制）" in md and "外部补位" in md


def test_language_forbidden_recommendations():
    r = _run()
    md = render_markdown(r)
    for bad in ("命中注定", "一定会", "最推荐", "适合加杠杆", "适合扩张", "适合融资"):
        assert bad not in md


def test_report_evidence_ledger_human_readable_blocks():
    """第 11 章证据账本按逐条证据块输出：人类可读快照，不直接暴露原始 Python dict。"""
    r = _run()
    md = render_markdown(r)
    n = len(r["evidence_ledger"])
    assert f"共 {n} 条结论" in md
    assert "结构={" not in md and "'funding':" not in md
    assert "**五维结构**：出资安排：双方出资；股权与收益：50:50；决策权：共同决策；职责分工：主内主外；合作期限：长期" in md
    assert "### E-C-D1 · 日主关系：日主" in md
    assert "① 盘面事实" in md and "② 规则事实" in md and "③ 解释结论" in md and "④ 治理建议" in md
    # 每条证据块都有规则 ID 与输入快照
    assert md.count("**规则 ID**：") >= n
    assert md.count("**输入快照**") >= n


def test_report_consent_text_default_checked():
    r = _run()
    md = render_markdown(r)
    assert "默认已勾选" in md and "一键取消全选" in md


def test_pending_clarification_keeps_meta_and_report_version():
    inp = copy.deepcopy(SAMPLE)
    inp["structure"]["decision"] = "不确定"
    inp["structure"]["uncertainty"] = {"decision": "描述冲突"}
    inp["structure"]["conflict_detail"] = {"decision": {
        "party_a_statement": "由我单独决定", "party_b_statement": "必须双方签字",
        "facts_mutually_exclusive": True, "evidence_clue": True, "evidence_type": "书面协议"}}
    r = analyze_partnership(inp)
    assert r["status"] == "待澄清" and r["grading"] is None
    assert r["meta"]["engine_version"] == K.ENGINE_VERSION
    assert r["meta"]["input_snapshot"]["structure"]["decision"] == "不确定"
    assert r["structure"]["input_status"]["decision"] == "描述冲突"
    md = render_markdown(r)
    assert "分析基准年**：2026" in md and "项目类型**：创业经营（产品＋销售）（P1）" in md
    assert "报告内容指纹（digest）" in md and "输入快照指纹" in md
    assert f"引擎 v{K.ENGINE_VERSION}" in md and "引擎 v—" not in md


def test_pending_clarification_with_unknown_hour():
    """待澄清优先于 CL3 区间：不出档位、不伪排盘、不崩溃，且不生成误导性的区间结论。"""
    inp = copy.deepcopy(SAMPLE)
    inp["structure"]["decision"] = "不确定"
    inp["structure"]["uncertainty"] = {"decision": "描述冲突"}
    inp["structure"]["conflict_detail"] = {"decision": {
        "party_a_statement": "由我单独决定", "party_b_statement": "必须双方签字",
        "facts_mutually_exclusive": True, "evidence_clue": True}}
    inp["persons"]["person_a"]["birth"].pop("h")
    r = analyze_partnership(inp)
    assert r["ok"] and r["status"] == "待澄清" and r["cl"] == "CL3"
    assert r["grading"] is None and "cl3_range" not in r
    assert r["persons"]["A"]["pillars"] == []
    assert r["meta"]["input_snapshot"]["persons"]["person_a"]["birth"].get("h") is None
    md = render_markdown(r)
    assert "不出档位" in md and "None" not in md and "区间评估结果" not in md
    assert "出生时辰未知（CL3）" in md


def test_k_pending_report_does_not_overstate_gaps():
    inp = copy.deepcopy(SAMPLE)
    inp["capability"] = {"A": {}, "B": {}}
    r = analyze_partnership(inp)
    md = render_markdown(r)
    assert "**覆盖率 cov**：—（未核验）" in md
    assert "**缺口度 q**：—（未核验）" in md
    assert "**互补度 comp**：—（未核验）" in md
    ek = [e for e in r["evidence_ledger"] if e["id"] == "E-K"][0]
    assert "覆盖率、缺口度、互补度待核验" in ek["four"]["interpretation"]
    assert "不把未核验项直接当作缺口或优势" in md


def test_pending_division_none_falls_back_without_placeholder():
    r = _run()
    r["structure"]["effective_values"]["division"] = None
    r["k_capability"]["buckets"]["重叠"] = ["财务管理"]
    md = render_markdown(r)
    assert "当前职责分工为“未填”" in md
    assert "None" not in md


def test_pending_report_keeps_consent_and_digest():
    inp = copy.deepcopy(SAMPLE)
    inp["structure"]["decision"] = "不确定"
    inp["structure"]["uncertainty"] = {"decision": "描述冲突"}
    inp["structure"]["conflict_detail"] = {"decision": {
        "party_a_statement": "由我单独决定", "party_b_statement": "必须双方签字",
        "facts_mutually_exclusive": True, "evidence_clue": True, "evidence_type": "书面协议"}}
    inp["consent"] = {"notices_confirmed": True, "party_a_authorized": True,
                      "party_b_authorized": True, "structure_confirmed_by_both": True,
                      "purpose_confirmed_by_both": True}
    r = analyze_partnership(inp)
    md = render_markdown(r)
    assert "A 授权出生资料：已完成" in md and "B 授权出生资料：已完成" in md
    assert "报告内容指纹（digest）" in md and "输入快照指纹" in md
    assert "徐州" in md and "上海" in md


def test_report_l1_labels_render_correct_fields():
    """L1 标签字段为 id/tag，报告不得渲染出 None 占位。"""
    r = _run()
    md = render_markdown(r)
    assert "None" not in md
    assert "L1-08 管理与风控型" in md
    assert "L1 盘面标签：L1-08 管理与风控型" in md


def test_report_humanizes_technical_values_and_avoids_duplicate_prefixes():
    """报告不得出现原始 dict/list、英文枚举/布尔值、重复“建议：/修正：”前缀。"""
    r = _run()
    md = render_markdown(r)
    for bad in ("None", "{'", "match=", "| True |", "[2027, 2028, 2029]",
                "治理建议：建议", "修正：+10 分红无上限｜修正", "（full）", "（partial）"):
        assert bad not in md, bad
    assert "模板 T1（完全匹配）" in md
    assert "命中 3/3 维" in md and "权重上调维度：D2、D7" in md
    assert "**C 维权重（基点，合计 10000）**：D1 980、D2 1764" in md
    assert "| A | 林川 | 男 |" in md and "| 是 |" in md
    assert "**④ 治理建议**：日主关系无绝对吉凶" in md
    assert "未来三年 2027、2028、2029" in md
    # 修改副本触发 V_Cap 来源展示，验证不再渲染 cap_sources 原始 list
    r2 = copy.deepcopy(r)
    r2["v_constraints"]["V_Cap"] = "G3"
    r2["v_constraints"]["cap_sources"] = [{"id": "V2", "cap": "G3"}]
    md2 = render_markdown(r2)
    assert "来源：V2→G3" in md2 and "[{'id'" not in md2


def test_report_k1_uncounted_and_cl3_humanized():
    r = _run()
    md = render_markdown(r)
    assert "K3/待核验必写" not in md
    assert "**未计入项（不参与当前等级 K1 的覆盖率/缺口度/互补度计算）**：财务管理（中间）" in md
    assert "未命中规则（修正 0 分）" in md
    # CL3 报告：不出现候选时辰原始 dict，不出现 "V1 V1"，并说明基准候选口径
    inp = copy.deepcopy(SAMPLE)
    inp["persons"]["person_a"]["birth"].pop("h")
    r3 = analyze_partnership(inp)
    md3 = render_markdown(r3)
    assert "{'A'" not in md3 and "V1 V1" not in md3
    base_h = r3["cl3_range"]["base_case_hours"]
    assert "CL3 展示口径" in md3 and f"A {base_h['A']}:00、B {base_h['B']}:00" in md3
    assert "基准候选组合" in md3
    assert r3["cl3_range"]["v_uncertainty"]["V1"]["name"] != "V1"


def test_k3_report_lists_actual_gap_items():
    inp = copy.deepcopy(SAMPLE)
    inp["capability"] = {
        "A": {"产品研发": {"score": 5, "evidence": "e"}, "市场销售": {"score": 1}, "财务管理": {"score": 1},
              "运营管理": {"score": 1}, "组织领导": {"score": 1}},
        "B": {"产品研发": {"score": 1}, "市场销售": {"score": 1}, "财务管理": {"score": 1},
              "运营管理": {"score": 1}, "组织领导": {"score": 1}},
    }
    r = analyze_partnership(inp)
    assert r["k_capability"]["level"] == "K3"
    md = render_markdown(r)
    assert "**能力缺口（K3 强制）**：市场销售、财务管理、运营管理、组织领导 存在缺口或覆盖不足" in md
    assert "补强缺口项（市场销售、财务管理、运营管理、组织领导）" in md
    assert "高缺口能力项 存在缺口" not in md


def test_report_window_and_input_time_and_remediation():
    r = _run()
    md = render_markdown(r)
    assert "公历 1990-05-05 08:00" in md
    assert "窗口**：2025—2035（分析窗口 2026—2035" in md
    assert "九态统计（分析窗口内）" in md
    assert "展示保留一位小数" in md and "展示保留一步小数" not in md
    assert "未计入（中间/无效/未填）=财务管理" in md
    assert "当前 G2（有条件合伙）：C_adj=50.1（C3） / R=39.9（R1），尚未满足 G1（建议合伙）" in md
    assert "未随输入提供" in md  # CLI 未带 consent
    ek = [e for e in r["evidence_ledger"] if e["id"] == "E-K"][0]
    assert "K1 能力覆盖达标，无需因能力项触发外部补位" in ek["four"]["advice"]


def test_supply_uses_mature_bazixiyong_and_target_first_baseline():
    """A-115：五行供需必须读 bazixiyong 成熟喜用/气候能量，并以目标方喜用相对 20% 基准判断偏多。"""
    from types import SimpleNamespace
    from partner_engine.bazi_adapter import build_chart
    from partner_engine.dimensions_c import chart_element_shares, chart_element_stance, d3_supply_demand, supply_component

    raw = copy.deepcopy(SAMPLE)
    a = build_chart(raw["persons"]["person_a"], as_of_year=2026)
    b = build_chart(raw["persons"]["person_b"], as_of_year=2026)
    # 喜用取 final_xiyong 三派融合，而非单一旺衰层；neutral 不再并入忌神
    assert a.yongshen == ["木", "火", "土"]
    assert a.upstream["xiyong_wangshuai"]["favored"] == ["土", "金"]
    assert a.jishen == [] and a.neutral == ["金", "水"]
    assert a.element_share_source == "upstream_climate_energy"
    assert round(chart_element_shares(a)["土"], 4) == 0.28
    assert chart_element_stance(a, "木") == "喜用"
    assert chart_element_stance(a, "金") == "中性"

    d3 = d3_supply_demand(a, b, include_plain=True)
    assert d3["c_AB"] == 0.2625 and d3["c_BA"] == 0.1825 and d3["score"] == 61.1
    view = d3["views"]["B_to_A"]
    assert view["yongshen"] == ["木", "火", "土"]
    assert view["favored_share"] == 0.673 and view["favored_baseline"] == 0.6
    assert "A 喜用 木、火、土" in d3["plain"] and "中性基准 60%" in d3["plain"]

    # 20% 中性基准：均分 = 0；喜用集中 = 正；完全不含喜用 = −1
    target = SimpleNamespace(name="T", yongshen=["木", "火", "土"], jishen=[])
    equal = {"木": 0.2, "火": 0.2, "土": 0.2, "金": 0.2, "水": 0.2}
    assert supply_component(equal, target)["c"] == 0
    concentrated = {"木": 0.4, "火": 0.2, "土": 0.2, "金": 0.1, "水": 0.1}
    assert supply_component(concentrated, target)["c"] == 0.5
    none = {"木": 0.0, "火": 0.0, "土": 0.0, "金": 0.5, "水": 0.5}
    assert supply_component(none, target)["c"] == -1
    target_ji = SimpleNamespace(name="T2", yongshen=["木"], jishen=["金"])
    mixed = {"木": 0.2, "火": 0.2, "土": 0.2, "金": 0.4, "水": 0.0}
    assert supply_component(mixed, target_ji)["c"] == -0.2
