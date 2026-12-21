# -*- coding: utf-8 -*-
"""群组证据账本：每条结论带 rule_id / 规则版本 / 输入摘要快照 / 四类证据分列。

input_snapshot 默认只保存 group_digest + 成员 ID + CL，不重复存出生原文；原始输入由调用方保管。
"""
from __future__ import annotations

import copy

from . import constants as K


def _snap(result: dict) -> dict:
    md = result.get("meta") or {}
    return {
        "as_of_year": md.get("as_of_year"),
        "group_rule_version": K.GROUP_RULE_VERSION,
        "group_digest": md.get("input_digest_sha256"),
        "member_ids": sorted((result.get("members") or {}).keys()),
        "cl": result.get("cl"),
    }


def build_group_evidence_ledger(result: dict) -> list[dict]:
    rows: list[dict] = []
    snap = _snap(result)

    def add(eid: str, kind: str, rule_id: str, claim: str, panmian: str, rule_fact: str,
            interp: str, advice: str, *, evidence: list | None = None, impact: str = "中") -> None:
        rows.append({
            "id": eid,
            "claim_id": eid,
            "claim_text": claim,
            "claim": claim,
            "kind": kind,
            "rule_id": rule_id,
            "rule_version": K.GROUP_RULE_VERSION,
            "input_snapshot": snap,
            "four": {
                "panmian": panmian,
                "rule": rule_fact,
                "interpretation": interp,
                "advice": advice,
            },
            "evidence": evidence or [],
            "impact": impact,
            "calc_version": f"{K.ENGINE_VERSION}/{K.GROUP_RULE_VERSION}",
        })

    members = result.get("members") or {}
    for mid in sorted(members.keys()):
        prof = members[mid] or {}
        ch = prof.get("chart")
        if not ch:
            add(
                f"E-L1-{mid}", "individual", "L1-INDIVIDUAL", f"成员 {mid}：CL3 超限，个体命盘未完成评估",
                f"member={mid}；hour_candidates={prof.get('hour_candidates')}",
                "G-CL3-LIMIT：仅运行非时辰依赖规则", "未形成个体命盘结论", "补齐出生时辰后重新评估，或以现实履历/试岗为准。",
                evidence=[mid], impact="低",
            )
            continue
        if prof.get("cl3_range"):
            pan = f"member={mid}；CL3 候选观测 {len(prof.get('candidates') or [])} 组；hour_candidates={prof.get('hour_candidates')}"
            interp = "时辰未知，保留候选观测，不做候选平均；仅稳定字段进入结论。"
        else:
            pan = (f"member={mid} 四柱 {' '.join(ch.get('pillars_text') or [])}；日主 {ch.get('day_master')}；"
                   f"喜用 {'/'.join(ch.get('yongshen') or [])}；中性 {'/'.join(ch.get('neutral') or [])}；"
                   f"忌神(不含中性) {'/'.join(ch.get('jishen_excluding_neutral') or [])}")
            interp = "个体命盘独立分析，中性单列；命盘结构仅作传统关系假设。"
        add(
            f"E-L1-{mid}", "individual", "L1-INDIVIDUAL", f"成员 {mid} 个体命盘画像",
            pan, "build_chart(require_sex=False, skip_dayun=True) + chart_element_stance（中性单列）",
            interp, "以现实履历、作品、试岗和绩效核验能力；不以命盘给个人评级。",
            evidence=[mid],
        )

    pairs = result.get("pairs") or []
    for idx, p in enumerate(pairs):
        pk = p.get("pair_key") or f"P{idx}"
        rels = p.get("relations")
        rel_n = len(rels) if isinstance(rels, list) else (len(p.get("relations_non_hour") or []))
        dirn = p.get("directed") or {}
        stable_note = ""
        if isinstance(p.get("stability"), dict):
            stable_note = "；CL3 不稳定字段=" + ("、".join(p["stability"].get("unstable_fields") or []) or "无")
        pan = f"pair={p.get('pair')}；关系明细 {rel_n} 条；有向元素明细 {'可用' if dirn.get('i_to_j') else '受时辰候选项门控'}{stable_note}"
        add(
            f"E-L2-{idx + 1}", "pair", "L2-PAIR",
            f"双人关系 {pk}：有向十神/五行 + D1/D2/D5/D9a + 关系全量枚举",
            pan, "group_pairwise.build_pair_card；跨成员 same_chart=False；D4 折叠分不复用",
            "A 看 B 与 B 看 A 分别计算；日支只作关系象义，D2 只作十神结构象义。",
            "将双向差异用于沟通/职责假设，并以真实协作记录验证。",
            evidence=[p.get("pair") or []],
        )

    em = result.get("emergence") or {}
    ec = em.get("element_profile")
    if ec:
        pan = "；".join(
            f"{e['element']} 喜用{len(e['stance_members'].get('喜用', []))}/中性{len(e['stance_members'].get('中性', []))}/"
            f"忌神{len(e['stance_members'].get('忌神', []))}" for e in ec.get("elements") or []
        )
        add(
            "E-L3-ELEM", "emergence", "L3-ELEMENT", "群体五行分布画像",
            pan, "逐成员 supply_share + target_stance；中性单列；不输出单一 A(i→j) 值",
            "五行分布展示成员差异，不等同团队拥有某元素能力或可转移资源。",
            "把五行差异当作访谈问题，不作为资源分配依据。",
        )
    tg = em.get("ten_god_profile")
    if tg:
        add(
            "E-L3-TG", "emergence", "L3-TEN-GOD", "群体十神功能画像",
            "成员主导十神大类：" + "；".join(f"{k}={v}" for k, v in (tg.get("dominant_category_by_member") or {}).items()),
            "十神大类占比聚合（仅象义）", "十神功能仅作访谈假设，不直接映射职位或能力。",
            "用访谈/试岗核验假设，不按十神直接任命 CEO/销售/财务。",
        )
    rc = em.get("role_coverage")
    if rc:
        add(
            "E-L3-ROLE", "emergence", "L3-ROLE-COVERAGE", "六向盘面候选覆盖",
            "；".join(f"{d['direction']}={d['state']}" for d in rc.get("directions") or []),
            "six_directions（强/中间/弱）→ single_source/multi_source/gap/mixed_or_unverified",
            "盘面候选覆盖不代表现实能力；现实能力证据状态标为未核验。",
            "单点/缺口方向建立备份与试岗计划，不把命理强信号直接当能力证明。",
        )
    bp = em.get("branch_patterns") or {}
    patterns = bp.get("patterns") or []
    if patterns:
        for idx, pat in enumerate(patterns):
            add(
                f"E-L3-PAT-{idx + 1}", "emergence", "L3-BRANCH-PATTERN",
                f"跨盘三支共现候选：{pat.get('label')} {pat.get('branches')}",
                f"members={pat.get('members')}；contributors={[(c.get('member'), c.get('pillar'), c.get('branch')) for c in pat.get('contributors') or []]}",
                "branch_patterns.scan_cross_member_patterns；cross_person=True；不判合化",
                f"仅结构候选（evidence_grade={pat.get('evidence_grade')}, transformation={pat.get('transformation')}）；不进分数。",
                "作为传统命理结构参考，不作合化成功或团队能力结论。",
                evidence=pat.get("members") or [], impact="低",
            )
    else:
        add(
            "E-L3-PAT", "emergence", "L3-BRANCH-PATTERN", "跨盘三支共现候选：未发现",
            f"单人原局候选已排除 {bp.get('excluded_single_person_count', 0)} 条",
            "仅保留 cross_person=True", "无候选结构，不代表关系好或坏。", "继续看双人关系与现实协作记录。",
            impact="低",
        )
    fr = em.get("friction")
    if fr:
        cut = fr.get("friction_cut") or {}
        add(
            "E-L3-FRIC", "emergence", "L3-FRICTION", "摩擦网络与探索性 friction_cut",
            f"pair={fr.get('pair_count')}；total_tension={fr.get('total_tension')}；cut={cut.get('partition')}；score={cut.get('normalized_score')}",
            "原始负性关系计数；friction_cut 穷举二分（未校准）",
            "不是经验证的组织学断层线；不生成高/中/低冲突确定性结论。",
            "高张力边集中时前置沟通机制、争议解决与退出条款。",
        )

    coal = result.get("coalition") or {}
    if coal.get("status") == "ok":
        for idx, rule in enumerate(coal.get("rules") or []):
            rid = rule.get("rule_id") or f"R{idx + 1}"
            add(
                f"E-L4-{idx + 1}", "governance", f"L4-{rid}",
                f"股东会表决「{rule.get('topic')}」：MWC / 阻断联盟 / 否决玩家",
                f"weights={rule.get('weights_bp')}；threshold={rule.get('threshold')}；veto={rule.get('veto_members')}",
                "coalition.analyze_weighted_rule：N≤8 精确穷举，Fraction 门槛比较",
                f"MWC={rule.get('minimal_winning_coalitions')}；最小阻断={rule.get('minimal_blocking_coalitions')}；否决玩家={rule.get('veto_players')}；deadlock={rule.get('deadlock')}；"
                "这是规则下的结构性权力，不是个人能力/价值判断。",
                "将 MWC、阻断情形、否决范围、僵局处理与退出机制写进章程/协议，并请法律顾问审核。",
                impact="高",
            )
    else:
        add(
            "E-L4", "governance", "L4-COALITION", "治理沙盘：未提供决策规则",
            "decision_rules 为空", "不计算联盟/否决权", "未假装能算治理结构", "补充股东会表决规则后再评估。",
            impact="低",
        )

    gc = result.get("group_capability") or {}
    if gc.get("status") == "ok":
        add(
            "E-L5-CAP", "capability", "L5-CAPABILITY", "现实能力矩阵（逐项证据状态）",
            f"project_type={gc.get('project_type')}；items={len(gc.get('matrix') or [])}",
            "group_capability（复用 K_ITEMS/K_WEIGHTS；不输出 K 等级或总分）",
            "≥4 分须证据才已核验；3 分中间；≤2 分较弱；未填不当作缺口。",
            "逐项确认主责/备份/试岗；能力缺口用招聘、外包、顾问或培训补位。",
        )
    else:
        add(
            "E-L5-CAP", "capability", "L5-CAPABILITY", "现实能力矩阵：未提供",
            "capability 为空", "不评估现实能力", "命理信号不等于现实能力", "补充履历、作品、试岗与绩效证据。",
            impact="低",
        )

    sens = result.get("sensitivity") or {}
    if sens.get("by_member"):
        sole = sens.get("sole_source_dependencies") or []
        dls = sens.get("governance_deadlock_on_exit") or []
        add(
            "E-SENS", "sensitivity", "L5-LOO", "留一敏感性：单点依赖与治理退出",
            f"sole_source={sole}；deadlock_on_exit={dls}",
            "leave_one_out：重算六向覆盖、跨盘三支、摩擦切分、固定权重门槛的治理联盟",
            "只提示单点/备份缺口，不代表成员可裁掉或价值排序。",
            "针对单点方向安排备份/交接；治理上预设僵局与退出处理条款。",
        )

    if result.get("cl") == "CL3":
        cl3 = result.get("cl3") or {}
        add(
            "E-CL3", "limitation", "CL3-GROUP", "CL3 未知时辰候选门控",
            f"combo_count={cl3.get('combo_count')}；limit={cl3.get('combo_limit')}；evaluated={cl3.get('evaluated')}；unstable_sections={cl3.get('unstable_sections')}",
            "候选 hour provider（candidate_hours_for）笛卡尔积；全候选一致才保留，不做候选平均",
            "任一时柱相关字段若随候选变化即置 null 并列入 unstable；超限只运行非时辰依赖规则。",
            "补齐出生时辰后重新评估，得到稳定个体/双人/群体结论。",
            impact="中",
        )
    for i, w in enumerate(result.get("meta", {}).get("input_warnings") or []):
        add(
            f"E-WARN-{i + 1}", "limitation", "INPUT-WARNING", w,
            "输入校验提示", "group_models.validate_group_input", "提示不阻塞命理结构分析；涉及治理/隐私时需补正。",
            "按提示补齐授权、治理规则或权重。", impact="低",
        )

    add(
        "E-BOUNDARY", "limitation", "PRODUCT-BOUNDARY",
        "产品边界：命理只提供传统视角的关系假设",
        "八字命盘、十神、五行、冲合刑害皆属传统命理体系",
        "群组规则 v" + K.GROUP_RULE_VERSION + "：明确非科学验证，不输出成功概率/团队总分/个人排名",
        "命理观察不能包装为经过科学验证的商业能力或成功概率。",
        "商业决策必须以现实能力、合同、职责分工、试岗与治理机制为依据。",
        impact="高",
    )
    return rows