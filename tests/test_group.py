# -*- coding: utf-8 -*-
"""群组多人合伙模式（M0）工程回归测试。

说明：仓库未提供 24 例专家共识集与 12 例留出集，本文件覆盖的是接口评审与 v1.0 §12 的工程可验证项。
"""
import copy
import itertools
import json
import random
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import pytest

import partner_engine
from partner_engine import constants as K
from partner_engine.branch_patterns import scan_cross_member_patterns
from partner_engine.coalition import analyze_weighted_rule
from partner_engine.capability import parse_capability_score
from partner_engine.dimensions_c import chart_element_stance, d1_pair, element_contributions
from partner_engine.engine import analyze_partnership
from partner_engine.group_engine import analyze_group_partnership, result_digest
from partner_engine.group_individual import build_member_chart, profile_from_chart, profile_stability_fields
from partner_engine.group_models import GroupValidationError, validate_group_input
from partner_engine.group_pairwise import gate_pair_from_candidates, pair_relation_details
from partner_engine.group_report import render_group_markdown
from partner_engine.ten_gods import branch_relation, branch_relation_types, stem_relation_types

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_GROUP = json.loads((ROOT / "examples" / "sample_group_input.json").read_text(encoding="utf-8"))
SAMPLE_PAIR = json.loads((ROOT / "examples" / "sample_input.json").read_text(encoding="utf-8"))


def _run(raw=None):
    return analyze_group_partnership(copy.deepcopy(raw or SAMPLE_GROUP))


def _three_raw(births=None):
    births = births or [
        {"date": "1990-05-05", "time": "08:00", "timezone": "Asia/Shanghai", "city": "徐州"},
        {"date": "1988-11-20", "time": "14:30", "timezone": "Asia/Shanghai", "city": "上海"},
        {"date": "1988-06-15", "time": "08:30", "timezone": "Asia/Shanghai", "city": "上海"},
    ]
    ids = ["A", "B", "C"]
    return {
        "mode": "business_group",
        "members": [
            {"id": ids[i], "name": f"成员{ids[i]}", "birth": births[i],
             "reality": {"equity_bp": 4000 if i == 0 else 3000, "voting_bp": 4000 if i == 0 else 3000}}
            for i in range(len(ids))
        ],
        "decision_rules": [
            {"id": "R1", "topic": "普通经营", "body": "shareholders", "weight_source": "voting_bp",
             "threshold_num": 2, "threshold_den": 3, "threshold_operator": "gte"}
        ],
        "consent": {"birth_data_authorized": True},
    }


def test_legacy_baseline_unchanged():
    r = analyze_partnership(copy.deepcopy(SAMPLE_PAIR))
    assert r["digest_sha256"] == "e6be133feed657b55e71cc806a2629edcdfa86a93f2148bf9884bfb7ccffb3d7"
    assert partner_engine.__version__ == "0.7.13"
    assert callable(partner_engine.analyze_group_partnership)
    # 旧默认同盘自刑行为保留
    assert branch_relation("午", "午") == ("自刑", -1.5)


def test_sample_group_deterministic_and_report():
    r1 = _run()
    r2 = _run()
    assert r1["ok"] and r1["status"] == "ok"
    assert json.dumps(r1, ensure_ascii=False, sort_keys=True) == json.dumps(r2, ensure_ascii=False, sort_keys=True)
    assert result_digest(r1) == r1["digest_sha256"]
    assert r1["mode"] == "business_group"
    assert r1["meta"]["group_rule_version"] == K.GROUP_RULE_VERSION
    assert len(r1["pairs"]) == 3
    md = render_group_markdown(r1)
    for sec in ("CL3", "L1 个体命盘", "L2 双人有向关系网络", "L3 多人群体结构",
                "L4 商业治理沙盘", "L5 现实能力矩阵", "留一敏感性", "证据账本"):
        assert sec in md, sec
    assert r1["digest_sha256"][:16] in md
    # 禁止输出项：结构里不存在总分/排名/自动 CEO 字段
    flat_keys = json.dumps(r1, ensure_ascii=False)
    for forbidden_key in ('"total_score"', '"ranking"', '"recommended_ceo"', '"success_probability"'):
        assert forbidden_key not in flat_keys
    # 三合候选不得判成化
    for p in r1["emergence"]["branch_patterns"]["patterns"]:
        assert p["transformation"] == "未判" and p["evidence_grade"] == "low"
        assert "score" not in p


def test_group_behavior_hypotheses_are_hypotheses_only():
    r = _run()
    assert r["ok"] is True
    banned = ("人品好", "人品差", "不诚信", "不可靠", "背叛", "成功率", "排名", "淘汰", "录用", "托付")
    for _, p in r["members"].items():
        bh = p["behavior"]
        assert bh["version"] == "behavior-0.1"
        assert isinstance(bh["items"], list)
        payload = json.dumps(bh, ensure_ascii=False)
        for word in banned:
            assert word not in payload, word
        for item in bh["items"]:
            assert item["code"] and item["category"] and item["label"]
            assert item["evidence"] and item["caution"]
    md = render_group_markdown(r)
    assert "行为倾向假设" in md


def test_input_schema_version_and_permutation_invariance():
    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["members"] = list(reversed(raw["members"]))
    r_perm = _run(raw)
    r_base = _run()
    assert r_perm["digest_sha256"] == r_base["digest_sha256"]
    # v1.0 与旧 schema 都能解析
    g = validate_group_input(copy.deepcopy(SAMPLE_GROUP))
    assert [m["id"] for m in g["members"]] == ["A", "B", "C"]
    assert g["members"][2]["birth"]["y"] == 1988 and g["members"][2]["birth"]["h"] == 8


@pytest.mark.parametrize("mutate,code", [
    (lambda r: r["members"].__delitem__(0), "GROUP_INPUT"),
    (lambda r: r["members"][1].__setitem__("id", "A"), "GROUP_INPUT"),
    (lambda r: r["members"][0]["reality"].__setitem__("voting_bp", 5000), "GROUP_INPUT"),
    (lambda r: r["members"][0]["reality"].pop("equity_bp"), "GROUP_INPUT"),
    (lambda r: r["decision_rules"][0].__setitem__("body", "board"), "GROUP_INPUT"),
    (lambda r: r["decision_rules"][0].__setitem__("threshold_den", 0), "GROUP_INPUT"),
    (lambda r: r["decision_rules"][0].__setitem__("quorum_bp", 500), "GROUP_INPUT"),
    (lambda r: r["decision_rules"][0].__setitem__("abstention_policy", "count_as_total"), "GROUP_INPUT"),
    (lambda r: r["decision_rules"][0].__setitem__("veto_topics", ["重大事项"]), "GROUP_INPUT"),
    (lambda r: r["members"][0]["birth"].__setitem__("timezone", "America/New_York"), "CL4"),
    (lambda r: r["members"][0]["birth"].__setitem__("date", "1990/05/05"), "CL4"),
    (lambda r: r["members"][0]["birth"].__setitem__("time", "25:00"), "CL4"),
    (lambda r: r.__setitem__("consent", {"birth_data_authorized": False}), "GROUP_INPUT"),
])
def test_validation_refusals(mutate, code):
    raw = copy.deepcopy(SAMPLE_GROUP)
    mutate(raw)
    r = analyze_group_partnership(raw)
    assert r["ok"] is False and r["status"] == "拒出报告"
    assert r["code"] == code
    assert r["reason"]
    md = render_group_markdown(r)
    assert "拒出报告" in md and r["code"] in md


def test_input_optional_governance_and_capability():
    raw = copy.deepcopy(SAMPLE_GROUP)
    raw.pop("decision_rules")
    raw.pop("capability")
    r = _run(raw)
    assert r["ok"]
    assert r["coalition"]["status"] == "未提供"
    assert r["group_capability"]["status"] == "未提供"
    md = render_group_markdown(r)
    assert "未提供" in md and "不计算获胜联盟" in md


def test_group_capability_no_grade_and_statuses():
    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["capability"]["A"]["财务管理"] = {"score": 4}  # 高评分无证据
    raw["capability"]["B"]["市场销售"] = {"score": 2}
    r = _run(raw)
    gc = r["group_capability"]
    assert gc["status"] == "ok" and gc["present"] is True
    assert "level" not in gc and "cov" not in gc and "cap" not in gc
    rows = {it["item"]: {m["member"]: m for m in it["members"]} for it in gc["matrix"]}
    assert rows["运营管理"]["C"]["status"] == "已核验"
    assert rows["财务管理"]["A"]["status"] == "证据不足"
    assert rows["市场销售"]["A"]["status"] == "中间"
    assert rows["市场销售"]["B"]["status"] == "较弱"
    assert rows["财务管理"]["B"]["status"] == "未填"


def test_cross_member_same_branch_no_zixing_and_full_enumeration():
    assert branch_relation_types("午", "午", same_chart=False) == ["同支"]
    assert branch_relation_types("午", "午", same_chart=True) == ["自刑"]
    for a, b in [("子", "卯"), ("寅", "巳"), ("寅", "申"), ("丑", "戌")]:
        ts = branch_relation_types(a, b, same_chart=False)
        assert ts and ts != ["自刑"]
    assert "子卯刑" in branch_relation_types("子", "卯", same_chart=False)
    assert "局部刑" in branch_relation_types("寅", "巳", same_chart=False)
    assert "六害" in branch_relation_types("寅", "巳", same_chart=False)
    # 天干全量关系：五合与相克可叠加
    st = stem_relation_types("甲", "己")
    assert "五合" in st and "相克" in st

    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["members"][1]["birth"] = copy.deepcopy(raw["members"][0]["birth"])
    r = _run(raw)
    pair = next(p for p in r["pairs"] if p["pair"] == ["A", "B"])
    for rel in pair["relations"]:
        assert "自刑" not in rel["relation_types"]
    assert any(rel["relation_types"] == ["同支"] for rel in pair["relations"])


def test_neutral_is_not_jishen_in_group():
    g = validate_group_input(copy.deepcopy(SAMPLE_GROUP))
    charts = {m["id"]: build_member_chart(m, 2026) for m in g["members"]}
    profiles = {m["id"]: profile_from_chart(m, charts[m["id"]]) for m in g["members"]}
    found_neutral = False
    for mid in sorted(profiles):
        ch = charts[mid]
        for el in ch.yongshen:
            assert chart_element_stance(ch, el) == "喜用"
        for el in ch.neutral:
            if el not in ch.yongshen:
                found_neutral = True
                assert chart_element_stance(ch, el) == "中性"
                assert profiles[mid]["chart"]["element_stance"][el] == "中性"
                assert el not in (profiles[mid]["chart"]["jishen_excluding_neutral"] or [])
    assert found_neutral
    # element_contributions 使用中性单列立场
    for i, j in itertools.permutations(sorted(charts), 2):
        for row in element_contributions(charts[i], charts[j]):
            assert row["target_stance"] == chart_element_stance(charts[j], row["element"])
            assert set(row.keys()) == {"element", "source_share", "target_stance"}
    r = _run()
    ec = r["emergence"]["element_profile"]
    for e in ec["elements"]:
        st = e["stance_members"]
        for mid in st["中性"]:
            assert profiles[mid]["chart"]["element_stance"][e["element"]] == "中性"


def test_pair_matrix_directed_not_merged():
    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["members"].append({
        "id": "D", "name": "D", "birth": {"date": "1985-03-10", "time": "10:00", "city": "杭州"},
        "reality": {"equity_bp": 0, "voting_bp": 0},
    })
    # 重新分配股权使总和 10000
    for m in raw["members"]:
        m["reality"]["equity_bp"] = 2500
        m["reality"]["voting_bp"] = 2500
    r = _run(raw)
    assert r["ok"] and len(r["pairs"]) == 6
    for p in r["pairs"]:
        assert set(p["members"].values()) == set(p["pair"])
        d = p["directed"]
        assert set(d.keys()) == {"i_to_j", "j_to_i"}
        for k in ("i_to_j", "j_to_i"):
            block = d[k]
            assert block["source"] != block["target"]
            assert len(block["element_support"]) == 5
            tg = block["ten_god_view_of_target"]
            assert tg["source_day_master"] == block["ten_god_view_of_target"]["source_day_master"]
            assert tg["day_master_ten_god"]
        # D5 只在 symmetric.d5，明确不称核心利益宫（只作否定边界声明）
        assert "不是商业核心利益宫" in p["symmetric"]["mapping_note"]
        assert "日支" in p["symmetric"]["mapping_note"]


def test_cross_branch_patterns_cross_person_and_candidates():
    occ = [
        {"member": "A", "pillar": "year", "branch": "申"},
        {"member": "B", "pillar": "month", "branch": "子"},
        {"member": "C", "pillar": "day", "branch": "辰"},
    ]
    ps = scan_cross_member_patterns(occ)
    sanhe = [p for p in ps if p["pattern_code"] == "SANHE"]
    assert len(sanhe) == 1 and sanhe[0]["element"] == "水"
    assert sanhe[0]["members"] == ["A", "B", "C"] and sanhe[0]["cross_person"] is True
    assert sanhe[0]["transformation"] == "未判" and sanhe[0]["evidence_grade"] == "low"
    # 三会
    occ2 = [
        {"member": "A", "pillar": "year", "branch": "寅"},
        {"member": "B", "pillar": "month", "branch": "卯"},
        {"member": "C", "pillar": "day", "branch": "辰"},
    ]
    ps2 = scan_cross_member_patterns(occ2)
    assert any(p["pattern_code"] == "SANHUI" and p["element"] == "木" for p in ps2)
    # 三刑
    occ3 = [
        {"member": "A", "pillar": "year", "branch": "寅"},
        {"member": "B", "pillar": "month", "branch": "巳"},
        {"member": "C", "pillar": "day", "branch": "申"},
    ]
    ps3 = scan_cross_member_patterns(occ3)
    assert any(p["pattern_code"] == "SANXING" for p in ps3)
    # 单人三支不进入群组
    occ4 = [
        {"member": "A", "pillar": "year", "branch": "申"},
        {"member": "A", "pillar": "month", "branch": "子"},
        {"member": "A", "pillar": "day", "branch": "辰"},
    ]
    ps4 = scan_cross_member_patterns(occ4)
    assert ps4 and all(not p["cross_person"] for p in ps4)


def test_group_branch_patterns_integration_sanhe_sanhui():
    raw = _three_raw([
        {"date": "1992-06-15", "time": "12:00", "timezone": "Asia/Shanghai", "city": "上海"},  # 申年
        {"date": "1996-06-15", "time": "12:00", "timezone": "Asia/Shanghai", "city": "上海"},  # 子年
        {"date": "1988-06-15", "time": "12:00", "timezone": "Asia/Shanghai", "city": "上海"},  # 辰年
    ])
    for m in raw["members"]:
        m["reality"]["equity_bp"] = 3334 if m["id"] == "A" else 3333
        m["reality"]["voting_bp"] = m["reality"]["equity_bp"]
    r = _run(raw)
    assert r["ok"]
    pats = r["emergence"]["branch_patterns"]["patterns"]
    assert all(p["cross_person"] for p in pats)
    assert any(p["pattern_code"] == "SANHE" and p["element"] == "水" and p["branches"] == ["申", "子", "辰"] for p in pats)

    raw2 = _three_raw([
        {"date": "1986-06-15", "time": "12:00", "timezone": "Asia/Shanghai", "city": "上海"},  # 寅年
        {"date": "1987-06-15", "time": "12:00", "timezone": "Asia/Shanghai", "city": "上海"},  # 卯年
        {"date": "1988-06-15", "time": "12:00", "timezone": "Asia/Shanghai", "city": "上海"},  # 辰年
    ])
    for m in raw2["members"]:
        m["reality"]["equity_bp"] = 3334 if m["id"] == "A" else 3333
        m["reality"]["voting_bp"] = m["reality"]["equity_bp"]
    r2 = _run(raw2)
    pats2 = r2["emergence"]["branch_patterns"]["patterns"]
    assert any(p["pattern_code"] == "SANHUI" and p["element"] == "木" and p["branches"] == ["寅", "卯", "辰"] for p in pats2)


def _bruteforce(ids, weights, num, den, op, veto):
    ids = sorted(ids)
    veto = set(veto or [])
    total = sum(weights[m] for m in ids)
    q = Fraction(num, den)

    def win(S):
        if not veto.issubset(S):
            return False
        r = Fraction(sum(weights[m] for m in S), total)
        return r > q if op == "gt" else r >= q

    all_set = set(ids)
    winning = []
    blocking = []
    for r in range(1, len(ids) + 1):
        for sub in itertools.combinations(ids, r):
            S = set(sub)
            if win(S):
                winning.append(tuple(sorted(S)))
            if not win(all_set - S):
                blocking.append(tuple(sorted(S)))
    mwc = []
    for S in winning:
        if not any(win(set(S) - {m}) for m in S):
            mwc.append(S)
    min_block = []
    bset = set(blocking)
    for B in blocking:
        if not any(tuple(sorted(ps)) in bset for r in range(1, len(B)) for ps in itertools.combinations(B, r)):
            min_block.append(B)
    veto_players = [m for m in ids if not win(all_set - {m})]
    return {
        "winning": sorted(winning, key=lambda s: (len(s), s)),
        "blocking": sorted(blocking, key=lambda s: (len(s), s)),
        "mwc": sorted(mwc, key=lambda s: (len(s), s)),
        "min_blocking": sorted(min_block, key=lambda s: (len(s), s)),
        "veto_players": veto_players,
        "deadlock": len(winning) == 0,
    }


def test_coalition_key_scenarios_and_exact_threshold():
    w = {"A": 4000, "B": 3000, "C": 3000}
    r = analyze_weighted_rule(["A", "B", "C"], w, 2, 3, "gte")
    assert r["minimal_winning_coalitions"] == [["A", "B"], ["A", "C"]]
    assert r["minimal_blocking_coalitions"] == [["A"], ["B", "C"]]
    assert r["veto_players"] == ["A"]
    assert r["deadlock"] is False and r["effective_unanimity"] is False

    r2 = analyze_weighted_rule(["A", "B", "C"], w, 1, 2, "gt")
    assert r2["minimal_winning_coalitions"] == [["A", "B"], ["A", "C"], ["B", "C"]]
    assert r2["veto_players"] == []

    # 3334/3333/3333 + ≥2/3：A 与任意一人可达 6667/10000 > 2/3；精确 Fraction 可分辨
    r3 = analyze_weighted_rule(["A", "B", "C"], {"A": 3334, "B": 3333, "C": 3333}, 2, 3, "gte")
    assert r3["minimal_winning_coalitions"] == [["A", "B"], ["A", "C"]]
    assert r3["veto_players"] == ["A"]

    # 严格需全员：最大两人和 6670 < 67% * 10000
    r4 = analyze_weighted_rule(["A", "B", "C"], {"A": 3340, "B": 3330, "C": 3330}, 67, 100, "gte")
    assert r4["minimal_winning_coalitions"] == [["A", "B", "C"]]
    assert r4["effective_unanimity"] is True and r4["deadlock"] is False

    # 50/50 + >1/2：全员同意可过，因此不是无获胜联盟，而是需全员一致
    r5 = analyze_weighted_rule(["A", "B"], {"A": 5000, "B": 5000}, 1, 2, "gt")
    assert r5["minimal_winning_coalitions"] == [["A", "B"]]
    assert r5["effective_unanimity"] is True and r5["deadlock"] is False
    assert r5["veto_players"] == ["A", "B"]

    # 60/20/20 + >50%：A 单人拍板
    r6 = analyze_weighted_rule(["A", "B", "C"], {"A": 6000, "B": 2000, "C": 2000}, 1, 2, "gt")
    assert r6["minimal_winning_coalitions"] == [["A"]]
    assert r6["veto_players"] == ["A"] and r6["effective_unanimity"] is False

    # 显性否决权
    r7 = analyze_weighted_rule(["A", "B", "C"], w, 2, 3, "gte", ["B"])
    assert r7["minimal_winning_coalitions"] == [["A", "B"]]
    assert r7["veto_players"] == ["A", "B"]


def test_coalition_matches_bruteforce_random():
    rng = random.Random(20261221)
    for n in (3, 4, 5):
        ids = [chr(65 + i) for i in range(n)]
        for _ in range(12):
            weights = {m: rng.randint(0, 20) for m in ids}
            if sum(weights.values()) == 0:
                weights[ids[0]] = 1
            num, den = rng.choice([(1, 2), (2, 3), (3, 5), (1, 3), (4, 5), (2, 5)])
            op = rng.choice(["gt", "gte"])
            veto = [m for m in ids if rng.random() < 0.15]
            got = analyze_weighted_rule(ids, weights, num, den, op, veto)
            exp = _bruteforce(ids, weights, num, den, op, veto)
            assert got["winning_coalitions"] == [list(s) for s in exp["winning"]]
            assert got["blocking_coalitions"] == [list(s) for s in exp["blocking"]]
            assert got["minimal_winning_coalitions"] == [list(s) for s in exp["mwc"]]
            assert got["minimal_blocking_coalitions"] == [list(s) for s in exp["min_blocking"]]
            assert got["veto_players"] == exp["veto_players"]
            assert got["deadlock"] == exp["deadlock"]


def test_group_governance_sample_rules_and_veto_topics():
    r = _run()
    rules = {x["rule_id"]: x for x in r["coalition"]["rules"]}
    assert rules["R1"]["minimal_winning_coalitions"] == [["A", "B"], ["A", "C"], ["B", "C"]]
    assert rules["R1"]["veto_players"] == []
    assert rules["R2"]["veto_members"] == ["C"]
    assert rules["R2"]["minimal_winning_coalitions"] == [["A", "C"]]
    assert rules["R2"]["veto_players"] == ["A", "C"]
    assert {tuple(x) for x in rules["R2"]["minimal_blocking_coalitions"]} == {("A",), ("C",)}
    assert r["coalition"]["power_indices"]["banzhaf"] == "not_implemented_M0"


def test_sensitivity_leave_one_out_and_exit_deadlock():
    r = _run()
    sens = r["sensitivity"]
    assert set(sens["by_member"].keys()) == {"A", "B", "C"}
    for mid, b in sens["by_member"].items():
        assert b["remaining_pair_count"] == 1
        assert b["remaining_members"] == [x for x in "ABC" if x != mid]
        assert isinstance(b["friction_after"], dict) and b["friction_after"]["pair_count"] == 1
        assert len(b["governance_after"]) == 2
    # 移除 A 后 R2（2/3，且 C 否决）剩余 B/C 只有 6000/10000 < 2/3 → 无获胜联盟（僵局）
    exit_a = {g["rule_id"]: g for g in sens["by_member"]["A"]["governance_after"]}
    assert exit_a["R2"]["decision_becomes_deadlock"] is True
    assert exit_a["R2"]["after_deadlock"] is True
    exit_b = {g["rule_id"]: g for g in sens["by_member"]["B"]["governance_after"]}
    assert exit_b["R2"]["decision_becomes_deadlock"] is False
    assert sens["threshold_margins"]
    assert "不可替代" not in json.dumps(sens, ensure_ascii=False)


def test_evidence_ledger_shape_and_privacy():
    r = _run()
    ledger = r["evidence_ledger"]
    assert ledger and any(x["id"] == "E-BOUNDARY" for x in ledger)
    snap = ledger[0]["input_snapshot"]
    assert snap["group_digest"] == r["meta"]["input_digest_sha256"]
    assert snap["member_ids"] == ["A", "B", "C"]
    assert "birth" not in json.dumps(snap, ensure_ascii=False)
    for row in ledger:
        assert row["rule_version"] == K.GROUP_RULE_VERSION
        assert row["calc_version"] == f"{K.ENGINE_VERSION}/{K.GROUP_RULE_VERSION}"
        assert set(row["four"].keys()) == {"panmian", "rule", "interpretation", "advice"}
        assert row["id"] == row["claim_id"]
    # 输入快照不重复存出生原文
    inp_snap_txt = json.dumps(r["meta"]["input_snapshot"], ensure_ascii=False)
    for k in ('"y":', '"m":', '"d":', '"h":', '"minute":', '"city":'):
        assert k not in inp_snap_txt


def test_cl3_three_unknown_hours_gating():
    raw = _three_raw([
        {"date": "1990-05-05", "time": "", "timezone": "Asia/Shanghai", "city": "徐州"},
        {"date": "1988-11-20", "time": "", "timezone": "Asia/Shanghai", "city": "上海"},
        {"date": "1988-06-15", "time": "", "timezone": "Asia/Shanghai", "city": "上海"},
    ])
    r = _run(raw)
    assert r["ok"] and r["cl"] == "CL3"
    assert r["evaluation_status"] == "CL3_range_evaluated"
    assert r["cl3"]["triggered"] and r["cl3"]["evaluated"]
    assert r["cl3"]["combo_count"] == 27
    assert r["cl3"]["unknown_hour_members"] == ["A", "B", "C"]
    for mid in "ABC":
        prof = r["members"][mid]
        assert prof["cl"] == "CL3" and prof["cl3_range"] is True
        assert prof["hour_known"] is False and prof["hour_used"] is None
        assert prof["hour_candidates"] == [8, 12, 20]
        assert prof["birth"]["h"] is None
        assert prof["chart"]["status"] == "CL3_range"
        assert len(prof["chart"]["known_pillars_text"]) == 3
        assert prof["unstable_fields"]
        assert prof["candidates"] and all(len(c["hours"]) >= 1 for c in prof["candidates"])
        assert prof["behavior"]["status"] == "CL3_unstable"
        assert prof["behavior"]["items"] == []
    for p in r["pairs"]:
        st = p["stability"]
        assert st["candidate_count"] == 27
        assert st["unstable_fields"]
        for k in st["unstable_fields"]:
            if k in ("d1", "d2", "d5", "d9a"):
                assert p["symmetric"][k] is None
            else:
                assert p[k] is None
        assert isinstance(p["relations_non_hour"], list)
        assert p["vectors_non_hour"]["tension_total"] >= 0
    bp = r["emergence"]["branch_patterns"]
    assert bp is not None
    assert all(v is False for v in bp["hour_pillars_included"].values())
    assert all(p["cross_person"] for p in bp["patterns"])
    assert "members" in r["cl3"]["unstable_sections"] and "pairs" in r["cl3"]["unstable_sections"]
    assert any(x["id"] == "E-CL3" for x in r["evidence_ledger"])
    # 确定性 + 报告可渲染
    r2 = _run(raw)
    assert r["digest_sha256"] == r2["digest_sha256"]
    assert "CL3" in render_group_markdown(r)


def test_cl3_one_unknown_keeps_known_pairs_stable():
    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["members"][2]["birth"] = {"date": "1988-06-15", "time": "", "timezone": "Asia/Shanghai", "city": "上海"}
    r = _run(raw)
    assert r["ok"] and r["cl"] == "CL3" and r["cl3"]["combo_count"] == 3
    assert r["members"]["A"].get("cl3_range") is False
    assert r["members"]["C"]["cl3_range"] is True
    assert r["members"]["A"]["behavior"]["version"] == "behavior-0.1"
    assert r["members"]["C"]["behavior"]["status"] == "CL3_unstable"
    assert r["members"]["C"]["behavior"]["items"] == []
    pair_ab = next(p for p in r["pairs"] if p["pair"] == ["A", "B"])
    # A/B 时辰已知且不受 C 候选影响：pair 稳定
    assert pair_ab["stability"]["stable"] is True
    pair_ac = next(p for p in r["pairs"] if p["pair"] == ["A", "C"])
    assert pair_ac["stability"]["unstable_fields"]


def test_cl3_over_limit_runs_only_hour_independent():
    births = [
        {"date": f"199{k}-0{k + 1}-15", "time": "", "timezone": "Asia/Shanghai", "city": "上海"}
        for k in range(6)
    ]
    members = []
    weights = [1667, 1667, 1667, 1667, 1666, 1666]  # sum 10000
    for i, b in enumerate(births):
        members.append({
            "id": chr(65 + i), "name": f"M{i}", "birth": b,
            "reality": {"voting_bp": weights[i], "equity_bp": weights[i]},
        })
    raw = {
        "mode": "business_group", "members": members,
        "decision_rules": [{"id": "R1", "topic": "普通经营", "body": "shareholders",
                            "weight_source": "voting_bp", "threshold_num": 1, "threshold_den": 2,
                            "threshold_operator": "gt"}],
        "consent": {"birth_data_authorized": True},
    }
    r = _run(raw)
    assert r["ok"] and r["cl"] == "CL3"
    assert r["evaluation_status"] == "CL3_over_limit_partial"
    assert r["cl3"]["evaluated"] is False and r["cl3"]["combo_count"] == 3 ** 6 > K.GROUP_CL3_COMBO_LIMIT
    assert r["pairs"] == [] and r["pairs_status"] == "not_evaluated"
    assert r["emergence"]["status"] == "not_evaluated"
    assert r["sensitivity"]["status"] == "not_evaluated"
    # 非时辰依赖规则仍给出
    assert r["coalition"]["status"] == "ok"
    assert len(r["coalition"]["rules"][0]["winning_coalitions"]) > 0
    for m in r["members"].values():
        assert m["cl"] == "CL3" and m["chart"] is None
        assert len(m["known_pillars_text"]) == 3
        assert m["day_master"] is None and m["day_element"] is None
    assert any(x["id"] == "E-CL3" for x in r["evidence_ledger"])
    md = render_group_markdown(r)
    assert "CL3 超限" in md or "超过上限" in md
    assert "not_evaluated" in md
    assert "已知三柱" in md
    assert "None-None-None" not in md and "1990-01-15" in md


def test_group_reality_field_types_rejected():
    bad_mutations = [
        lambda r: r["members"][0]["reality"].update(actual_role=["CEO"]),
        lambda r: r["members"][0]["reality"].update(full_time="maybe"),
        lambda r: r["members"][0]["reality"].update(verified_skills={"python": 1}),
        lambda r: r["members"][0]["reality"].update(capability_note=["note"]),
        lambda r: r["members"][0]["reality"].update(notes=["note"]),
    ]
    for mutate in bad_mutations:
        raw = copy.deepcopy(SAMPLE_GROUP)
        mutate(raw)
        with pytest.raises(GroupValidationError) as ei:
            validate_group_input(raw)
        assert ei.value.code == "GROUP_INPUT"


def test_group_models_direct_helpers():
    raw = copy.deepcopy(SAMPLE_GROUP)
    g = validate_group_input(raw)
    assert g["group_rule_version"] == K.GROUP_RULE_VERSION
    assert g["members"][0]["birth"]["timezone"] == "Asia/Shanghai"
    # 无授权显式拒绝
    raw_bad = copy.deepcopy(raw)
    raw_bad["consent"] = {"birth_data_authorized": False}
    r = analyze_group_partnership(raw_bad)
    assert not r["ok"] and r["code"] == "GROUP_INPUT"


def test_governance_notes_preserved_and_reportable():
    r = _run()
    assert r["meta"]["governance_notes"] == "示例数据，仅用于演示群组引擎输出结构；不构成法律意见。"
    md = render_group_markdown(r)
    assert "治理备注" in md and "示例数据" in md

    raw = copy.deepcopy(SAMPLE_GROUP)
    raw.pop("governance_notes")
    r2 = _run(raw)
    assert r2["meta"]["governance_notes"] is None

    raw["governance_notes"] = ["协议条款文本"]
    with pytest.raises(GroupValidationError) as ei:
        validate_group_input(raw)
    assert ei.value.code == "GROUP_INPUT"


def test_cl3_snapshot_includes_direct_pillars_and_jishen():
    g = validate_group_input(copy.deepcopy(SAMPLE_GROUP))
    m = g["members"][0]
    chart = build_member_chart(m, 2026)
    prof = profile_from_chart(m, chart)
    snap = profile_stability_fields(prof)
    assert "pillars" in snap and "jishen" in snap
    assert snap["pillars"] == prof["chart"]["pillars"]
    assert snap["jishen"] == prof["chart"]["jishen"]

    raw = _three_raw([
        {"date": "1990-05-05", "time": "", "timezone": "Asia/Shanghai", "city": "徐州"},
        {"date": "1988-11-20", "time": "", "timezone": "Asia/Shanghai", "city": "上海"},
        {"date": "1988-06-15", "time": "", "timezone": "Asia/Shanghai", "city": "上海"},
    ])
    r = _run(raw)
    for prof in r["members"].values():
        assert prof["chart"]["pillars"] is None
        # jishen 若在候选间稳定则保留；不稳定必须置 None，不能由派生字段间接放行
        assert prof["chart"]["jishen"] is None or "jishen" in prof["stable_fields"]

def test_validation_privacy_project_capability_hardening():
    # 隐私授权：显式 false-like / 非法值一律拒出；缺省才告警
    for bad_auth in (False, 0, "0", "false", "off", "no", "n", "否", "maybe", None):
        raw = copy.deepcopy(SAMPLE_GROUP)
        raw["consent"] = {"birth_data_authorized": bad_auth}
        with pytest.raises(GroupValidationError) as ei:
            validate_group_input(raw)
        assert ei.value.code == "GROUP_INPUT"
    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["consent"] = {}
    w = validate_group_input(raw)["input_warnings"]
    assert any("出生数据授权" in x for x in w)

    # as_of_year 范围与类型
    for bad_year in (1800, 2300, -1, True, "2026年", "9" * 5000):
        raw = copy.deepcopy(SAMPLE_GROUP)
        raw["as_of_year"] = bad_year
        with pytest.raises(GroupValidationError) as ei:
            validate_group_input(raw)
        assert ei.value.code == "GROUP_INPUT"
    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["as_of_year"] = "2026"
    assert validate_group_input(raw)["as_of_year"] == 2026

    # project_type 透传与非法值拒出
    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["project_type"] = "P3"
    r = _run(raw)
    assert r["ok"] and r["group_capability"]["project_type"] == "P3"
    assert r["group_capability"].get("project_name")
    raw["project_type"] = "P9"
    with pytest.raises(GroupValidationError) as ei:
        validate_group_input(raw)
    assert ei.value.code == "GROUP_INPUT"

    # 能力分数：非法 / 越界 / 非有限 / 布尔拒绝，不崩溃；字符串整数可用
    for bad_score in ("nan", "inf", float("nan"), float("inf"), True, 0, 6, -1, 4.5, [4], 10 ** 400, "9" * 5000):
        raw = copy.deepcopy(SAMPLE_GROUP)
        raw["capability"]["A"]["产品研发"] = {"score": bad_score, "evidence": "x"}
        with pytest.raises(GroupValidationError) as ei:
            validate_group_input(raw)
        assert ei.value.code == "GROUP_INPUT"

    # evidence 只接受字符串；空字符串按未提供处理
    for bad_evidence in (["x"], {"url": "x"}, 1, True):
        raw = copy.deepcopy(SAMPLE_GROUP)
        raw["capability"]["A"]["产品研发"] = {"score": 4, "evidence": bad_evidence}
        with pytest.raises(GroupValidationError) as ei:
            validate_group_input(raw)
        assert ei.value.code == "GROUP_INPUT"

    # 能力项必须属于 K_ITEMS，避免隐藏/拼写错误项被静默忽略
    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["capability"]["A"]["创新能力"] = {"score": 4, "evidence": "x"}
    with pytest.raises(GroupValidationError) as ei:
        validate_group_input(raw)
    assert ei.value.code == "GROUP_INPUT"

    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["capability"]["A"]["产品研发"] = {"score": "4", "evidence": "   "}
    raw["members"][0]["reality"]["notes"] = "   "
    raw["members"][0]["reality"]["capability_note"] = "   "
    g = validate_group_input(raw)
    assert g["members"][0]["reality"]["notes"] is None
    assert g["members"][0]["reality"]["capability_note"] is None
    row = g["capability"]["A"]["产品研发"]
    assert row["evidence"] == "" or not str(row.get("evidence") or "").strip()

    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["capability"]["A"]["产品研发"] = {"score": "4", "evidence": "可核验结果"}
    r = _run(raw)
    assert r["ok"]
    row = next(x for x in r["group_capability"]["matrix"] if x["item"] == "产品研发")
    a_row = next(x for x in row["members"] if x["member"] == "A")
    assert a_row["score"] == 4 and a_row["status"] == "已核验"

    # 缺省 timezone 给出提醒；隐私快照只保留授权布尔，不携带额外 consent 字段
    raw = copy.deepcopy(SAMPLE_GROUP)
    raw["members"][0]["birth"].pop("timezone", None)
    raw["consent"] = {"birth_data_authorized": True, "secret_note": "不应进入快照"}
    r = _run(raw)
    assert any("timezone" in x for x in r["meta"]["input_warnings"])
    assert r["meta"]["input_snapshot"]["consent"] == {"birth_data_authorized": True}

    # parse_capability_score 不因非有限值抛异常
    assert parse_capability_score("nan") is None and parse_capability_score("inf") is None
    assert parse_capability_score(True) is None


def test_d1_neutral_separate_option_keeps_old_default():
    victim = SimpleNamespace(day_gan="甲", day_element="木", yongshen=set(), jishen={"金"}, neutral={"金"})
    controller = SimpleNamespace(day_gan="庚", day_element="金", yongshen=set(), jishen=set(), neutral=set())
    old = d1_pair(victim, controller)
    new = d1_pair(victim, controller, neutral_separate=True)
    assert old["score"] == K.D1_KE_JISHEN_SCORE and "忌神" in old["detail"]
    assert new["score"] == K.D1_SCORES["相克"] and "为中性" in new["detail"]
    assert "为忌神" not in new["detail"]


def test_cl3_pair_gate_blocks_nested_d9a_and_legacy_reference_instability():
    def _card(d9a_score, legacy_score):
        return {
            "symmetric": {
                "d1": {"score": 50.0}, "d2": {"score": 50.0}, "d5": {"score": 50.0},
                "d9a": {
                    "score": 50.0, "subtype": "s", "complement": [], "gap": [], "overlap": [], "middle": [],
                    "groups": {}, "A": {"scores": {"经营与获利": d9a_score}}, "B": {"scores": {"经营与获利": 0}},
                },
            },
            "directed": {"i_to_j": {"x": 1}},
            "relations": [], "vectors": {}, "relations_non_hour": [], "vectors_non_hour": {},
            "legacy_d3_reference": {"score": legacy_score},
        }

    gated_d9a = gate_pair_from_candidates([_card(50, 1), _card(60, 1)])
    assert gated_d9a["symmetric"]["d9a"] is None
    assert "d9a" in gated_d9a["stability"]["unstable_fields"]
    assert gated_d9a["legacy_d3_reference"] == {"score": 1}

    gated_legacy = gate_pair_from_candidates([_card(50, 1), _card(50, 2)])
    assert gated_legacy["symmetric"]["d9a"] is not None
    assert gated_legacy["legacy_d3_reference"] is None
    assert "legacy_d3_reference" in gated_legacy["stability"]["unstable_fields"]


def test_leave_one_out_redundant_cross_branch_pattern_survives():
    # A/B 同盘（年支申），C 年支子，D 年支辰：去掉 A 或 B 后三合水候选仍由其余至少两人覆盖
    raw = {
        "mode": "business_group",
        "members": [
            {"id": "A", "name": "A", "birth": {"date": "1992-06-15", "time": "12:00", "timezone": "Asia/Shanghai", "city": "上海"}, "reality": {"equity_bp": 2500, "voting_bp": 2500}},
            {"id": "B", "name": "B", "birth": {"date": "1992-06-15", "time": "12:00", "timezone": "Asia/Shanghai", "city": "上海"}, "reality": {"equity_bp": 2500, "voting_bp": 2500}},
            {"id": "C", "name": "C", "birth": {"date": "1996-06-15", "time": "12:00", "timezone": "Asia/Shanghai", "city": "上海"}, "reality": {"equity_bp": 2500, "voting_bp": 2500}},
            {"id": "D", "name": "D", "birth": {"date": "1988-06-15", "time": "12:00", "timezone": "Asia/Shanghai", "city": "上海"}, "reality": {"equity_bp": 2500, "voting_bp": 2500}},
        ],
        "decision_rules": [],
        "consent": {"birth_data_authorized": True},
    }
    r = _run(raw)
    patterns = r["emergence"]["branch_patterns"]["patterns"]
    assert any(p["pattern_id"] == "PAT-SANHE-水" and set(p["members"]) == {"A", "B", "C", "D"} for p in patterns)
    assert r["sensitivity"]["by_member"]["A"]["patterns_lost_count"] == 0
    assert r["sensitivity"]["by_member"]["B"]["patterns_lost_count"] == 0
    c_lost = {x["pattern_id"] for x in r["sensitivity"]["by_member"]["C"]["patterns_lost"]}
    assert "PAT-SANHE-水" in c_lost


def test_group_report_pair_numbering_and_json_roundtrip():
    r = _run()
    md = render_group_markdown(r)
    assert "### 3.1 双人 A/B 有向明细" in md
    assert "### 3.2 双人 A/C 有向明细" in md
    assert "### 3.3 双人 B/C 有向明细" in md
    # 输出经 JSON 落盘再读回（键顺序变化）后报告必须逐字一致
    roundtrip = json.loads(json.dumps(r, ensure_ascii=False, sort_keys=True))
    assert render_group_markdown(roundtrip) == md
