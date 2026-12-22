# -*- coding: utf-8 -*-
"""角色化关系观察（role-1.0）：单元与防误用边界回归。"""
from __future__ import annotations

import copy
import json

from partner_engine.role_engine import analyze_role
from partner_engine.report import render_role_markdown


def _base_input(role: str, subtype: str | None = None, note: str = "示例备注") -> dict:
    raw = json.load(open("examples/sample_role_input.json", encoding="utf-8"))
    raw["role"] = role
    raw["relation_subtype"] = subtype
    raw["note"] = note
    return raw


def test_role_peer_basic_and_tendency_score():
    r = analyze_role(_base_input("peer"))
    assert r["ok"] is True
    assert r["mode"] == "role"
    assert r["tier"] == "A"
    assert r["role_label"] == "平级搭档 / 同事"
    assert r["cl"] in ("CL1", "CL2", "CL3")
    assert r["evidence_status"] in ("sufficient", "partial", "insufficient", "uncovered")

    assert set(r["directions"].keys()) == {"BA", "AB"}
    for side, d in r["directions"].items():
        assert d["label"]
        for s in d["signals"]:
            assert s["direction"] in ("complementary", "neutral", "tension")
            assert s["strength"] in ("weak", "med", "medium", "high", "low")
            assert s["title"] and s["detail"]
    assert r["verification_checklist"]
    assert len(r["evidence_ledger"]) >= 6
    assert r["disclaimers"]

    sc = r["score"]
    assert r["score_suppressed"] is False
    assert sc["label"] == "互动倾向分" and sc["max"] == 100
    assert 0 <= sc["total"] <= 100
    assert sc["band"] in ("互补偏多", "略偏互补", "互补与张力并存", "张力偏多")
    assert sc["summary"]
    pos = sc["position"]
    assert pos["band"].startswith("P") and pos["n"] == 800 and pos["direction"] == "higher_better"
    assert pos["reference_version"] == "role-ref-2026.2"
    assert set(sc["breakdown"]) == {"D1", "D3", "MONTH", "D4", "WINDOW"}
    assert sum(sc["weights"].values()) == 1.0
    # 不暴露方向指数、字母档位、排名或内部单人口径
    payload = json.dumps(r, ensure_ascii=False)
    for forbidden in ("level_label", "one_sided_shortboard", "grade", "ranking", "winner"):
        assert forbidden not in payload, forbidden
    for key in ("index", "I_BA", "I_AB", "I_total"):
        assert key not in payload, key
    sc_txt = json.dumps(sc, ensure_ascii=False)
    assert "适配分" not in sc_txt and "成功率" not in sc_txt
    for word in ("合伙", "股权", "分红", "退出", "贵人", "强搭档", "录用", "托付"):
        assert word not in payload, word


def test_role_yongshen_supply_and_symmetric_highlights():
    r = analyze_role(_base_input("peer"))
    ys = r["yongshen_supply"]
    assert ys["available"] is True and ys["visible_personal"] is True
    assert ys["yongshen"]["A"] == r["persons"]["A"]["yongshen"]
    assert ys["yongshen"]["B"] == r["persons"]["B"]["yongshen"]
    assert ys["common_yongshen"] == [e for e in ys["yongshen"]["A"] if e in ys["yongshen"]["B"]]
    for k in ("b_to_a", "a_to_b"):
        assert ys[k]["level"] in ("明显补给", "轻微补给", "基本中性", "轻微消耗", "明显消耗")
        assert ys[k]["status"] in ("supply", "neutral", "drain")
        assert "在该组五行上合计" in ys[k]["text"] and "中性基准" in ys[k]["text"]
    assert "从五行喜忌看" in ys["plain"]
    assert "共同喜用" in ys["note"]
    payload = json.dumps(r, ensure_ascii=False)
    assert '"c_BA"' not in payload and '"c_AB"' not in payload

    hl = r["highlights"]
    for tag in ("A", "B"):
        assert hl[tag]["name"] == r["persons"][tag]["name"]
        assert hl[tag]["strength"]["title"] and hl[tag]["risk"]["title"]
        assert isinstance(hl[tag]["strength"]["is_fallback"], bool)

    md = render_role_markdown(r)
    assert "角色互动速览" in md
    assert "互动倾向分" in md and f"{r['score']['total']:.1f} / 100" in md
    assert "喜用供需" in md and "共同喜用" in md and "谁补给谁" in md
    assert "可借力点" in md and "需留意" in md
    assert "喜用" in md and "共同喜用" in md


def test_role_a_has_behavior_hypotheses_without_personal_verdict():
    r = analyze_role(_base_input("peer"))
    for tag in ("A", "B"):
        bh = r["persons"][tag]["profile"]["behavior"]
        assert bh["version"] == "behavior-0.1"
        assert isinstance(bh["items"], list)
        payload = json.dumps(bh, ensure_ascii=False)
        for word in ("人品好", "人品差", "不诚信", "不可靠", "背叛", "成功率", "排名", "淘汰", "录用", "托付"):
            assert word not in payload, word
    md = render_role_markdown(r)
    assert "行为倾向假设" in md


def test_role_b_subordinate_has_score_and_personal_yongshen_without_profile_or_ranking():
    r = analyze_role(_base_input("subordinate"))
    assert r["ok"] is True
    assert r["tier"] == "B"
    assert r["score"]["total"] == 65.7
    assert r["score"]["band"] == "略偏互补"
    assert r["score"]["position"]["band"] == "P50–P60" and r["score"]["position"]["n"] == 800
    assert r["score_suppressed"] is False
    ys = r["yongshen_supply"]
    assert ys["available"] is True and ys["visible_personal"] is True
    assert ys["yongshen"]["A"] == r["persons"]["A"]["yongshen"]
    assert ys["yongshen"]["B"] == r["persons"]["B"]["yongshen"]
    assert ys["jishen"]["A"] == r["persons"]["A"]["jishen"]
    assert ys["jishen"]["B"] == r["persons"]["B"]["jishen"]
    assert ys["common_yongshen"] == [e for e in ys["yongshen"]["A"] if e in ys["yongshen"]["B"]]
    assert r["highlights"] is None
    assert r["relationship_highlights"]["complementary"]
    assert r["action_advice"]["items"]
    public = {k: v for k, v in r.items() if k not in ("disclaimers", "param_registry", "meta", "evidence_ledger")}
    payload = json.dumps(public, ensure_ascii=False)
    for forbidden in ("适配分", "适配指数", "档位", "排名", "录用", "辞退", "托付", "优先合作"):
        assert forbidden not in payload, forbidden
    for p in r["persons"].values():
        assert p.get("yongshen") and isinstance(p.get("jishen"), list)
        assert "profile" not in p and "behavior" not in p
    assert r["verification_checklist"]
    joined = "；".join(r["verification_checklist"])
    assert "履历" in joined or "作品" in joined
    assert "试岗" in joined or "试工" in joined
    md = render_role_markdown(r)
    head = md.split("## 2")[0]
    assert "B 喜用" in head and "B 忌神" in head and "A 喜用" in head and "A 忌神" in head
    assert "展示个人喜用 / 忌神，不生成个人画像" in head
    assert "参考 P50–P60" in head


def test_role_nanny_childcare_subtype_checklist_is_split():
    r = analyze_role(_base_input("nanny", "childcare"))
    assert r["ok"] is True
    assert r["subtype"] == "childcare"
    assert r["subtype_label"] == "育儿嫂"
    joined = "；".join(r["verification_checklist"])
    assert "育儿" in joined or "孩子" in joined or "儿童" in joined


def test_role_subtype_validation():
    missing = analyze_role(_base_input("mentor", None))
    assert missing["ok"] is False
    assert missing["code"] == "CL4"

    coach = analyze_role(_base_input("mentor", "coach"))
    assert coach["ok"] is True
    assert coach["subtype"] == "coach"

    bad = analyze_role(_base_input("nanny", "housekeeper"))
    assert bad["ok"] is False
    assert bad["code"] == "CL4"


def test_real_world_note_does_not_change_命理_signals():
    good = analyze_role(_base_input("peer", note="现实背景：非常优秀，履历亮眼，口碑极好"))
    poor = analyze_role(_base_input("peer", note="现实背景：一般，反馈较差，承诺兑现存疑"))
    rules_good = {side: [s["rule_id"] for s in d["signals"]] for side, d in good["directions"].items()}
    rules_poor = {side: [s["rule_id"] for s in d["signals"]] for side, d in poor["directions"].items()}
    details_good = {side: [s["detail"] for s in d["signals"]] for side, d in good["directions"].items()}
    details_poor = {side: [s["detail"] for s in d["signals"]] for side, d in poor["directions"].items()}
    assert rules_good == rules_poor
    assert details_good == details_poor


def test_role_b_relationship_summary_is_conclusion_first_and_relation_level():
    for role, subtype in (("subordinate", None), ("nanny", "childcare")):
        r = analyze_role(_base_input(role, subtype))
        assert r["ok"] is True and r["tier"] == "B"
        assert r["score"]["total"] == 65.7 and r["score_suppressed"] is False
        assert r["action_advice"]["items"]
        sig = r["signal_summary"]
        assert sig["one_liner"] and ("张力" in sig["one_liner"] or "互补" in sig["one_liner"])
        rh = r["relationship_highlights"]
        assert rh and rh["complementary"] and rh["tension"]
        assert "不做个人画像评价" in rh["note"]
        md = render_role_markdown(r)
        head = md.split("## 2")[0]
        assert "**互动倾向分**" in head and "65.7 / 100" in head
        assert "**一句话结论**" in head and "**观察定位**" in head
        assert head.index("**互动倾向分**") < head.index("**一句话结论**") < head.index("**观察定位**")
        assert "**可借力处**" in head and "**需提前说清**" in head
        assert "**双向线索**" in head
        assert "**喜用供需**" in head and "A 喜用" in head and "B 喜用" in head
        assert "A 忌神" in head and "B 忌神" in head and "共同喜用" in head
        assert "行动与相处建议" in md
        assert "个人喜用" not in json.dumps(rh, ensure_ascii=False)
        assert "适配分" not in json.dumps(rh, ensure_ascii=False)


def test_role_action_advice_present_for_all_roles_and_cl3():
    for role, subtype in (("peer", None), ("leader", None), ("mentor", "mentor"),
                          ("subordinate", None), ("nanny", "childcare")):
        r = analyze_role(_base_input(role, subtype))
        adv = r["action_advice"]
        assert 3 <= len(adv["items"]) <= 5
        assert all(it.get("topic") and it.get("text") for it in adv["items"])
        assert adv.get("note")
        assert "行动与相处建议" in render_role_markdown(r)
    raw = _base_input("peer")
    for person in raw["persons"].values():
        person["birth"]["h"] = None
    r = analyze_role(raw)
    assert r["action_advice"]["items"]
    assert "行动与相处建议" in render_role_markdown(r)


def test_role_cl3_hour_unknown_keeps_candidates():
    raw = _base_input("peer")
    for person in raw["persons"].values():
        person["birth"]["h"] = None
    r = analyze_role(raw)
    assert r["ok"] is True
    assert r["cl"] == "CL3"
    assert r["cl3_candidates"]
    assert r["score"] is None and r["score_suppressed"] is True
    assert r["yongshen_supply"]["available"] is False
    assert r["evidence_status"] in ("partial", "insufficient")
    for c in r["cl3_candidates"]:
        assert c["hours"]["A"] in (8, 12, 20)
        assert c["hours"]["B"] in (8, 12, 20)


def test_role_missing_birthday_refuses_cl4():
    raw = _base_input("peer")
    del raw["persons"]["person_a"]["birth"]["y"]
    r = analyze_role(raw)
    assert r["ok"] is False
    assert r["code"] == "CL4"
    assert "出生日期缺失" in r["reason"]


def test_role_unauthorized_party_b_does_not_profile():
    raw = _base_input("peer")
    raw["consent"]["party_b_authorized"] = False
    r = analyze_role(raw)
    assert r["ok"] is True
    assert r["evidence_status"] == "insufficient"
    assert r["directions"]["BA"]["signals"] == []
    assert r["directions"]["AB"]["signals"] == []
    assert "persons" not in r
    assert "B 未明确授权" in r["notes"][0]
    assert r["authorization"]["mode"] == "self_only"


def test_role_unauthorized_party_a_does_not_profile():
    raw = _base_input("peer")
    raw["consent"]["party_a_authorized"] = False
    r = analyze_role(raw)
    assert r["ok"] is True
    assert r["evidence_status"] == "insufficient"
    assert r["directions"]["BA"]["signals"] == []
    assert r["directions"]["AB"]["signals"] == []
    assert "persons" not in r
    assert "A 未明确授权" in r["notes"][0]
    assert r["authorization"]["mode"] == "self_only"


def test_role_blocked_report_renders_without_persons():
    raw = _base_input("peer")
    raw["consent"]["party_b_authorized"] = False
    r = analyze_role(raw)
    md = render_role_markdown(r)
    assert "双方命盘摘要" not in md
    assert "未明确授权" in md


def test_role_schema_aligns_with_design():
    r = analyze_role(_base_input("peer"))
    assert r["meta"]["confidence"] == r["cl"]
    for side, d in r["directions"].items():
        assert d["evidence_status"] == r["evidence_status"]
        for s in d["signals"]:
            assert s["rule_id"].startswith("ROLE-peer-")
            assert s["strength"] in ("weak", "medium", "strong")
    assert r["asymmetry"]["status"] == "pending_calibration"
    assert r["verification"] == r["verification_checklist"]


def test_role_report_renders_and_has_boundary_copy():
    r = analyze_role(_base_input("peer"))
    md = render_role_markdown(r)
    assert "# 角色化关系观察报告" in md
    assert "双向互动线索" in md
    assert "现实核验清单" in md
    assert "证据账本" in md
    for forbidden in ("适配分", "关系指数", "档位：A", "档位：B", "录用", "托付"):
        assert forbidden not in md, forbidden


def test_role_deterministic_digest():
    a = analyze_role(_base_input("peer"))
    b = analyze_role(_base_input("peer"))
    assert a["digest_sha256"] == b["digest_sha256"]
    assert len(a["digest_sha256"]) == 64


def test_role_declared_self_only_mode_blocks_party_b():
    raw = _base_input("peer")
    raw["consent"] = {"mode": "self_only"}
    r = analyze_role(raw)
    assert r["ok"] is True
    assert r["authorization"]["mode"] == "self_only"
    assert r["authorization"]["a_authorized"] is True
    assert r["authorization"]["b_authorized"] is False
    assert "B 未明确授权" in r["notes"][0]
    assert "persons" not in r


def test_role_output_strips_internal_numbers_and_personal_ratings():
    r = analyze_role(_base_input("peer"))
    payload = json.dumps(r, ensure_ascii=False)
    for bad_key in ('"c_AB"', '"c_BA"', '"s_AB"', '"s_BA"', "_points", '"levels"', "score_A", "score_B"):
        assert bad_key not in payload, bad_key
    assert "six_directions" not in r["persons"]["A"]
    assert "A" not in r["relationship"]["D9a"] and "B" not in r["relationship"]["D9a"]
    assert "合作" not in payload
    advice = r["window"]["advice"]
    assert "协作" in advice or "节奏" in advice
    assert "试合作" not in advice and "绑定节奏" not in advice and "退出条件" not in advice


def test_role_reality_record_is_display_only():
    note = "现实背景：对方负责渠道，过往反馈一般"
    r = analyze_role(_base_input("peer", note=note))
    rr = r["reality_record"]
    assert rr["user_note"] == note
    assert rr["included_in_calculation"] is False
    md = render_role_markdown(r)
    assert "现实核验记录" in md
    assert note in md
    assert "不参与命理计算" in md and "独立留存" in md


def test_role_b_tier_has_no_ability_level_ratings():
    for role, sub in (("subordinate", None), ("nanny", "childcare")):
        r = analyze_role(_base_input(role, sub))
        payload = json.dumps({k: v for k, v in r.items() if k not in ("disclaimers", "param_registry")}, ensure_ascii=False)
        assert '"levels"' not in payload
        assert "six_directions" not in r["persons"]["A"]


def test_role_authorization_defaults_fail_closed():
    raw = _base_input("peer")
    raw.pop("consent", None)
    r = analyze_role(raw)
    assert r["ok"] is True
    assert r["status"] == "信息不足"
    assert r["authorization"] == {"mode": "unknown", "a_authorized": False, "b_authorized": False}
    assert r["evidence_status"] == "insufficient"
    assert r["cl"] == "CL3"
    assert r["meta"]["confidence"] == "CL3"
    assert "persons" not in r
    assert "param_registry" in r

    raw = _base_input("peer")
    raw["consent"] = {"mode": "fox"}
    r = analyze_role(raw)
    assert r["authorization"]["mode"] == "unknown"
    assert "persons" not in r

    raw = _base_input("peer")
    raw["consent"]["party_b_authorized"] = "false"
    r = analyze_role(raw)
    assert r["authorization"] == {"mode": "self_only", "a_authorized": True, "b_authorized": False}
    assert "persons" not in r


def test_role_cl3_meta_confidence_and_direction_status_consistent():
    raw = _base_input("peer")
    for person in raw["persons"].values():
        person["birth"]["h"] = None
    r = analyze_role(raw)
    assert r["cl"] == "CL3"
    assert r["meta"]["confidence"] == "CL3"
    for d in r["directions"].values():
        assert d["evidence_status"] == r["evidence_status"]


def test_role_month_label_matches_branch_relation_and_details_preserved():
    r = analyze_role(_base_input("peer"))
    month = r["relationship"]["month_chassis"]
    assert month["month_branch_relation"] == "无"
    assert month["label"] == "月令中性" and month["subtype"] == "月令中性"
    assert "月支关系" in month["detail"]
    assert r["relationship"]["D1"]["detail"] == "相生（己→庚）"
    assert r["relationship"]["D3"]["detail"].startswith("供需象限")
    assert r["relationship"]["D4"]["detail"].startswith("正向关系")
    for pair in r["relationship"]["D4"].get("pairs") or []:
        for rel_item in pair.get("relations") or []:
            assert "flag" not in rel_item
    md = render_role_markdown(r)
    assert "月令中性" in md and "月令张力" not in md


def test_role_peer_ten_god_dimension_is_mapped_for_peer():
    r = analyze_role(_base_input("peer"))
    tg = [s for s in r["directions"]["BA"]["signals"] if s["rule_id"].endswith("TG-BA")]
    assert tg and tg[0]["dimension"] == "interaction_style"
    assert r["directions"]["BA"]["signals"][0]["dimension"] == "equality_style"
    md = render_role_markdown(r)
    assert "指导/传授线索" not in md
    assert "互动风格线索" in md


def test_role_b_tier_omits_personal_profile_and_six_direction_signals():
    for role, sub in (("subordinate", None), ("nanny", "childcare")):
        r = analyze_role(_base_input(role, sub))
        assert "profile" not in r["persons"]["A"] and "profile" not in r["persons"]["B"]
        assert "D9a" not in r["relationship"]
        sigs = r["directions"]["BA"]["signals"] + r["directions"]["AB"]["signals"]
        assert sigs
        dims = {s["dimension"] for s in sigs}
        assert "interaction_risk" not in dims and "division_topic" not in dims
        payload = json.dumps({"directions": r["directions"], "observations": r["observations"],
                              "boundary_hypotheses": r["boundary_hypotheses"], "hypotheses": r["hypotheses"],
                              "evidence_ledger": r["evidence_ledger"], "verification": r["verification"],
                              "window": r["window"]}, ensure_ascii=False)
        for banned in ("格局结构", "旺衰", "劫财", "食伤", "印星占比", "主见较强", "竞争与边界感"):
            assert banned not in payload, banned
        assert r["observations"] == r["directions"]["BA"]["signals"]
        assert r["boundary_hypotheses"] == r["directions"]["AB"]["signals"]


def test_role_nanny_wording_is_household_not_workplace():
    r = analyze_role(_base_input("nanny", "childcare"))
    text = json.dumps({"directions": r["directions"], "hypotheses": r["hypotheses"],
                       "verification_checklist": r["verification_checklist"], "evidence_ledger": r["evidence_ledger"],
                       "relationship": r["relationship"], "window": r["window"]}, ensure_ascii=False)
    assert "协作" not in text
    assert "分工" not in text
    assert "相处" in text
    assert r["relationship"]["month_chassis"]["name"] == "月令相处底盘"
    r2 = analyze_role(_base_input("nanny", "childcare", note="家里需要协作"))
    assert r2["reality_record"]["user_note"] == "家里需要协作"


def test_role_report_blocked_numbering_and_authorization_line():
    raw = _base_input("peer")
    raw["consent"]["party_b_authorized"] = False
    md = render_role_markdown(analyze_role(raw))
    assert "授权状态" in md and "仅 A 已授权" in md
    heads = [ln for ln in md.splitlines() if ln.startswith("## ")]
    nums = [int(h.split()[1]) for h in heads]
    assert nums == list(range(1, len(nums) + 1))
    assert "证据账本" not in md and "双方命盘摘要" not in md


def test_role_b_report_opens_with_personnel_declaration():
    md = render_role_markdown(analyze_role(_base_input("nanny", "childcare")))
    assert md.index("人员选择声明") < md.index("## 2 ")
    assert "不构成录用、辞退、托付或不托付结论" in md
    assert "观察假设与边界线索" in md


def test_role_b_tier_persons_keep_yongshen_jishen_but_hide_profile_and_wangshuai():
    for role, sub in (("subordinate", None), ("nanny", "childcare")):
        r = analyze_role(_base_input(role, sub))
        allowed = {"name", "pillars", "day_master", "day_element", "yongshen", "jishen", "birth", "cl"}
        for tag in ("A", "B"):
            p = r["persons"][tag]
            assert set(p.keys()) <= allowed
            assert p.get("yongshen") and isinstance(p.get("jishen"), list)
            assert p["yongshen"] == r["yongshen_supply"]["yongshen"][tag]
            assert p["jishen"] == r["yongshen_supply"]["jishen"][tag]
            for dropped in ("wangshuai_tag", "ten_god_shares", "da_yun", "profile", "behavior", "six_directions"):
                assert dropped not in p
        md = render_role_markdown(r)
        assert "| 姓名 | 四柱（年 月 日 时） | 日主 | 喜用 | 忌神 |" in md
        assert "旺衰" not in md and "| 喜用 |" in md and "| 忌神 |" in md
        # 第 2 章命盘摘要同时列出双方喜用 / 忌神
        chapter2 = md.split("## 2 ", 1)[1].split("## 3 ", 1)[0]
        assert "/".join(r["persons"]["A"]["yongshen"]) in chapter2
        assert "/".join(r["persons"]["B"]["jishen"]) in chapter2
    peer = analyze_role(_base_input("peer"))
    assert peer["persons"]["A"].get("wangshuai_tag")
    assert "| 旺衰 |" in render_role_markdown(peer)


def test_role_nanny_param_registry_uses_household_wording():
    r = analyze_role(_base_input("nanny", "childcare"))
    reg = json.dumps(r["param_registry"], ensure_ascii=False)
    for banned in ("协作", "分工", "共事"):
        assert banned not in reg
    assert "相处" in reg
    # 其他角色不受影响
    peer = analyze_role(_base_input("peer"))
    assert "共事" in json.dumps(peer["param_registry"], ensure_ascii=False)


def test_role_b_blocked_keeps_output_skeleton():
    raw = _base_input("nanny", "childcare")
    raw["consent"]["party_b_authorized"] = False
    r = analyze_role(raw)
    assert r["ok"] is True and r["status"] == "信息不足"
    assert r["observations"] == [] and r["boundary_hypotheses"] == []
    assert "persons" not in r and "param_registry" in r
    assert "共事" not in json.dumps(r["param_registry"], ensure_ascii=False)


def test_role_missing_birth_uses_party_labels_when_name_blank():
    raw = _base_input("peer")
    raw["persons"]["person_a"]["name"] = ""
    raw["persons"]["person_b"]["name"] = ""
    raw["persons"]["person_a"]["birth"]["d"] = None
    raw["persons"]["person_b"]["birth"]["m"] = None
    r = analyze_role(raw)
    assert r["ok"] is False and r["code"] == "CL4"
    assert "当事人A：出生日期缺失" in r["reason"]
    assert "当事人B：出生日期缺失" in r["reason"]
    assert "未命名" not in r["reason"]


def test_role_b_report_uses_neutral_dimension_names():
    md = render_role_markdown(analyze_role(_base_input("nanny", "childcare")))
    for label in ("沟通与边界线索", "互动节奏线索", "摩擦话题", "五行供需议题"):
        assert label in md
    peer_md = render_role_markdown(analyze_role(_base_input("peer")))
    assert "沟通与边界线索" not in peer_md and "互动节奏线索" not in peer_md
    assert "平等与分工方向" in peer_md
