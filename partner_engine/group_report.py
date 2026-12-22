# -*- coding: utf-8 -*-
"""群组多人合伙报告（Markdown）：确定性渲染，不含时间戳。

报告只复述结构化结果：不输出团队总分、排名、淘汰建议、自动 CEO 推荐、成败概率或合化成功。
"""
from __future__ import annotations

import json

from . import constants as K
from .group_pairwise import PILLAR_CN


def _list(xs) -> str:
    if not xs:
        return "—"
    return "、".join(str(x) for x in xs)


def _obj_text(v) -> str:
    """把嵌套 dict/list 以排序键的稳定文本输出，保证内存结果与 JSON 回读后报告一致。"""
    if v is None:
        return "—"
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


def _members_list(xs) -> str:
    if not xs:
        return "—"
    return "、".join(str(x) for x in xs)


def _frac_op(th: dict | None) -> str:
    if not th:
        return "—"
    op = "≥" if th.get("operator") == "gte" else ">"
    return f"{op} {th.get('num')}/{th.get('den')}"


def _pct(bp) -> str:
    if bp is None:
        return "—"
    return f"{bp}（{bp / 100:.2f}%）"


def _metric(d) -> str:
    if d is None:
        return "—"
    return f"{d.get('score')}（{d.get('subtype')}）"


def _rel_text(rel: dict) -> str:
    sp = PILLAR_CN.get(rel.get("source_pillar"), rel.get("source_pillar"))
    tp = PILLAR_CN.get(rel.get("target_pillar"), rel.get("target_pillar"))
    kind = "干" if rel.get("kind") == "stem" else "支"
    return f"{rel.get('source_member')}{sp}{kind}{rel.get('source_char')} → {rel.get('target_member')}{tp}{kind}{rel.get('target_char')}：[{'/'.join(rel.get('relation_types') or [])}]"


def _behavior_lines(p: dict) -> list[str]:
    bh = p.get("behavior")
    if not bh:
        return []
    items = bh.get("items") or []
    if not items:
        return [f"  - **行为倾向假设**：{bh.get('note') or 'CL3 不稳定或暂无足够信号，不进入稳定结论。'}"]
    out = ["  - **行为倾向假设**（命理线索，不做人品/信用/现实能力/可靠性结论）："]
    out.append(f"    - 概要：{bh.get('summary', '—')}")
    for item in items:
        out.append(
            f"    - **{item['category']}｜{item['label']}**：{item['evidence']} → 核验：{item['caution']}"
        )
    return out


def _member_chart_line(prof: dict) -> str:
    if not prof.get("chart"):
        known = " ".join(prof.get("known_pillars_text") or []) or "—"
        return (
            f"CL3 超限：时辰相关个体排盘未完成评估；已知三柱 {known}；"
            f"日主 {prof.get('day_master') or '—'}（{prof.get('day_element') or '—'}）"
        )
    if prof.get("cl3_range") and prof.get("chart"):
        ch = prof["chart"]
        return (
            f"CL3 区间（候选 {prof.get('hour_candidates')}）；已知三柱 {' '.join(ch.get('known_pillars_text') or []) or '—'}；"
            f"日主 {ch.get('day_master') or '—'}；稳定字段：{_list(prof.get('stable_fields'))}；不稳定字段：{_list(prof.get('unstable_fields'))}"
        )
    ch = prof.get("chart") or {}
    return (
        f"{' '.join(ch.get('pillars_text') or []) or '—'}；日主 {ch.get('day_master', '—')}（{ch.get('day_element', '—')}）；"
        f"喜用 {_list(ch.get('yongshen'))}；中性 {_list(ch.get('neutral'))}；忌神(不含中性) {_list(ch.get('jishen_excluding_neutral'))}；"
        f"旺衰标签 {ch.get('wangshuai_tag', '—')}；十神占比 {_obj_text(ch.get('ten_god_shares'))}"
    )


def render_group_markdown(result: dict) -> str:
    lines: list[str] = []
    if not result.get("ok"):
        lines.append("# 多合伙人商业合盘报告（群组模式 M0）")
        lines.append("")
        lines.append(f"**状态：{result.get('status', '拒出报告')}**（{result.get('code', '—')}）")
        lines.append("")
        lines.append(f"- **拒出原因**：{result.get('reason', '—')}")
        md = result.get("meta") or {}
        lines.append(f"- **规则版本**：群组规则 `{md.get('group_rule_version', K.GROUP_RULE_VERSION)}`｜引擎 v{md.get('engine_version', K.ENGINE_VERSION)}")
        lines.append(f"- **输入摘要**：`{md.get('input_digest_sha256', '—')}`")
        lines.append("")
        lines.append("> 未满足输入/可信度要求，本报告不输出任何命理或治理结论。请按拒出原因补正后重试。")
        return "\n".join(lines) + "\n"

    meta = result.get("meta") or {}
    members = result.get("members") or {}
    pairs = result.get("pairs") or []
    em = result.get("emergence") or {}
    coal = result.get("coalition") or {}
    cap = result.get("group_capability") or {}
    sens = result.get("sensitivity") or {}
    cl3 = result.get("cl3") or {}

    lines.append("# 多合伙人商业合盘报告（群组模式 M0）")
    lines.append("")
    lines.append(f"**状态**：{result.get('status', 'ok')}｜**群体可信度**：`{result.get('cl', '—')}`｜**评估状态**：`{result.get('evaluation_status', '—')}`")
    lines.append("")
    lines.append(f"> **产品边界**：{meta.get('disclaimer', '')}")
    lines.append("")
    lines.append(f"- **版本登记**：引擎 v{meta.get('engine_version', K.ENGINE_VERSION)}｜群组规则 `{meta.get('group_rule_version', K.GROUP_RULE_VERSION)}`｜Schema `{meta.get('schema_version', K.GROUP_SCHEMA_VERSION)}`｜基准年 {meta.get('as_of_year', '—')}")
    lines.append(f"- **成员**：{meta.get('member_count', len(members))} 人（{', '.join(meta.get('member_ids') or sorted(members))}）｜双人组合 {meta.get('n_pairs', len(pairs))} 对")
    lines.append(f"- **输入摘要**：`{meta.get('input_digest_sha256', '—')}`")
    lines.append(f"- **报告摘要（digest）**：`{result.get('digest_sha256', '—')}`")
    if result.get("cl_reasons"):
        lines.append("- **可信度说明**：")
        for r in result["cl_reasons"]:
            lines.append(f"  - {r}")
    if meta.get("input_warnings"):
        lines.append("- **输入提示**：")
        for w in meta["input_warnings"]:
            lines.append(f"  - {w}")
    lines.append("")

    # ---- CL3 block ----
    if cl3.get("triggered"):
        lines.append("## 0. CL3 时辰候选与门控说明")
        lines.append("")
        lines.append(f"- 未知时辰成员：{_members_list(cl3.get('unknown_hour_members'))}")
        lines.append(f"- 候选时辰：`{_obj_text(cl3.get('candidate_hours_by_member'))}`；组合数 {cl3.get('combo_count')}（上限 {cl3.get('combo_limit')}）；已评估：{cl3.get('evaluated')}")
        lines.append(f"- 门控策略：{cl3.get('policy', '—')}")
        if cl3.get("evaluated"):
            lines.append(f"- 不稳定分项：{_members_list(cl3.get('unstable_sections'))}")
            uf = cl3.get("unstable_fields") or {}
            for mid, fs in (uf.get("members") or {}).items():
                if fs:
                    lines.append(f"  - 成员 {mid} 不稳定字段：{_list(fs)}")
            for pk, fs in (uf.get("pairs") or {}).items():
                if fs:
                    lines.append(f"  - 双人 {pk} 不稳定字段：{_list(fs)}")
            lines.append(f"- 群体分项状态：`{cl3.get('emergence_section_status')}`")
        else:
            lines.append("- 候选组合超过上限：仅运行非时辰依赖规则；双人/群体涌现/留一敏感性标记 `not_evaluated`。")
        lines.append("")
        lines.append("> CL3 不做候选平均；候选中不一致的字段已置 `null`，不作为稳定结论。补齐出生时辰后可重跑。")
        lines.append("")

    # ---- Summary ----
    lines.append("## 1. 结构化摘要")
    lines.append("")
    for mid in sorted(members):
        prof = members[mid]
        role = (prof.get("reality") or {}).get("actual_role") or "—"
        extra = "（CL3 区间）" if prof.get("cl3_range") else ""
        lines.append(f"- **成员 {mid}（{prof.get('name', mid)}）**：CL `{prof.get('cl', '—')}`{extra}；现实角色 {role}")
    if coal.get("status") == "ok":
        for rule in coal.get("rules") or []:
            lines.append(
                f"- **治理「{rule.get('topic')}」**：门槛 {_frac_op(rule.get('threshold'))}（权重 {rule.get('weight_source')}）；"
                f"MWC={_members_list(['+'.join(s) for s in rule.get('minimal_winning_coalitions') or []])}；"
                f"最小阻断={_members_list(['+'.join(s) for s in rule.get('minimal_blocking_coalitions') or []])}；"
                f"否决玩家={_members_list(rule.get('veto_players'))}；deadlock={rule.get('deadlock')}；需全员一致={rule.get('effective_unanimity')}"
            )
    else:
        lines.append("- **治理沙盘**：未提供决策规则（不计算联盟/否决权）。")
    rc = em.get("role_coverage")
    if rc:
        sc = rc.get("state_counts") or {}
        lines.append(f"- **六向盘面候选覆盖**：single_source={sc.get('single_source', 0)}，multi_source={sc.get('multi_source', 0)}，gap={sc.get('gap', 0)}，mixed_or_unverified={sc.get('mixed_or_unverified', 0)}")
    else:
        lines.append("- **六向盘面候选覆盖**：CL3 不稳定或超限，未进入稳定结论（见 CL3 说明）。")
    bp = em.get("branch_patterns")
    if bp:
        lines.append(f"- **跨盘三支共现候选**：{len(bp.get('patterns') or [])} 条（仅候选、未判合化、不进分数）")
    if cap.get("status") == "ok":
        lines.append(f"- **现实能力矩阵**：已提供（项目类型 {cap.get('project_type')} {cap.get('project_name') or ''}；仅逐项证据状态，无 K 等级/总分）")
    else:
        lines.append("- **现实能力矩阵**：未提供（现实能力需另行核验）")
    if sens.get("by_member"):
        lines.append(f"- **留一敏感性**：单点依赖 {len(sens.get('sole_source_dependencies') or [])} 项；退出后规则变僵局 {len(sens.get('governance_deadlock_on_exit') or [])} 项（仅提示备份缺口）")
    elif sens.get("status") == "not_evaluated":
        lines.append("- **留一敏感性**：CL3 不稳定/超限，`not_evaluated`（不取候选平均）")
    lines.append("")

    # ---- L1 ----
    lines.append("## 2. L1 个体命盘")
    lines.append("")
    lines.append("| 成员 | 姓名 | CL | 出生（规范化） | 现实角色 | 股权 bp | 投票 bp | 董事会席位 | 否决议题 |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for mid in sorted(members):
        p = members[mid]
        b = p.get("birth") or {}
        htxt = "—" if b.get("h") is None else f"{b.get('h'):02d}"
        mtxt = "—" if b.get("minute") is None else f"{b.get('minute'):02d}"
        date_txt = (
            "—" if b.get("y") is None or b.get("m") is None or b.get("d") is None
            else f"{int(b.get('y')):04d}-{int(b.get('m')):02d}-{int(b.get('d')):02d}"
        )
        btxt = f"{date_txt} {htxt}:{mtxt} {b.get('city') or ''}"
        if b.get("timezone_assumed"):
            btxt += "（时区缺省 Asia/Shanghai）"
        r = p.get("reality") or {}
        lines.append(f"| {mid} | {p.get('name', mid)} | {p.get('cl', '—')} | {btxt.strip()} | {r.get('actual_role') or '—'} | {_pct(r.get('equity_bp'))} | {_pct(r.get('voting_bp'))} | {r.get('board_seats') if r.get('board_seats') is not None else '—'} | {_members_list(r.get('veto_topics'))} |")
    lines.append("")
    for mid in sorted(members):
        p = members[mid]
        lines.append(f"- **{mid} {p.get('name', mid)}**：{_member_chart_line(p)}")
        if p.get("cl_reasons"):
            lines.append(f"  - 可信度提示：{'；'.join(p['cl_reasons'])}")
        lines.extend(_behavior_lines(p))
        if p.get("candidates"):
            lines.append(f"  - 候选观测（不平均）：{len(p['candidates'])} 组，详情见 JSON members.{mid}.candidates")
    lines.append("")

    # ---- L2 ----
    lines.append("## 3. L2 双人有向关系网络")
    lines.append("")
    if not pairs:
        lines.append("_无 pair 结果（CL3 超限或未评估）。_")
    else:
        lines.append("| 双人 | D1 日主倾向 | D2 十神结构象义 | D5 日支关系象义 | D9a 六向互补 | 稳定字段 | 不稳定字段 |")
        lines.append("|---|---|---|---|---|---|---|")
        for p in pairs:
            sym = p.get("symmetric") or {}
            d1, d2, d5, d9a = sym.get("d1"), sym.get("d2"), sym.get("d5"), sym.get("d9a")
            st = p.get("stability") or {}
            lines.append(
                f"| {'/'.join(p.get('pair') or [])} | "
                f"{_metric(d1)} | {_metric(d2)} | {_metric(d5)} | {_metric(d9a)} | "
                f"{_list(st.get('stable_fields'))} | {_list(st.get('unstable_fields'))} |"
            )
        lines.append("")
        lines.append("> D2 是传统十神结构象义，不代表现实治理权力；D5 日支只作关系象义观察，不是「商业核心利益宫」；D4 折叠分未在群组使用，摩擦只保留原始关系计数。")
        lines.append("")
        for pair_idx, p in enumerate(pairs, start=1):
            pair_txt = "/".join(p.get("pair") or [])
            lines.append(f"### 3.{pair_idx} 双人 {pair_txt} 有向明细")
            lines.append("")
            directed = p.get("directed") or {}
            if not directed:
                lines.append("- 有向字段受 CL3 候选门控（`null`）。")
            else:
                for key in ("i_to_j", "j_to_i"):
                    d = directed.get(key)
                    if not d:
                        lines.append(f"- {key}：CL3 门控为 null（候选间不一致）。")
                        continue
                    tg = (d.get("ten_god_view_of_target") or {})
                    elems = "；".join(f"{e['element']} {e['source_share']:.4f}→{e['target_stance']}" for e in (d.get("element_support") or []))
                    lines.append(
                        f"- **{d.get('source')}→{d.get('target')}**：日主十神 {tg.get('day_master_ten_god', '—')}（{tg.get('day_master_category', '—')}）；"
                        f"可见干 {[(s.get('pillar'), s.get('gan'), s.get('ten_god'), s.get('category')) for s in tg.get('target_visible_stems') or []]}；"
                        f"日支净利(旧D5符号) {d.get('day_branch_net_to_target')}；逐元素供给：{elems}"
                    )
            lines.append("")
            rels = p.get("relations")
            vec = p.get("vectors") or {}
            lines.append(f"- 关系向量（全柱对）：{vec.get('tension_counts') or {}}；互补 {vec.get('complement_counts') or {}}；其他 {vec.get('neutral_counts') or {}}")
            vec_nh = p.get("vectors_non_hour") or {}
            lines.append(f"- 关系向量（非时柱，CL3 稳定基底）：{vec_nh.get('tension_counts') or {}}；互补 {vec_nh.get('complement_counts') or {}}")
            if rels is None:
                lines.append("- 全柱对关系：CL3 门控为 null（候选间不一致）；非时柱关系：")
                rel_show = p.get("relations_non_hour") or []
            else:
                rel_show = rels
            if rel_show:
                lines.append("- 关系明细：" + "；".join(_rel_text(r) for r in rel_show))
            else:
                lines.append("- 关系明细：无（或未评估）")
            lines.append("")

    # ---- L3 ----
    lines.append("## 4. L3 多人群体结构")
    lines.append("")
    if result.get("evaluation_status") == "CL3_over_limit_partial":
        lines.append("_CL3 候选组合超限：群体结构相关规则未评估（not_evaluated）。_")
        lines.append("")
    else:
        ec = em.get("element_profile")
        lines.append("### 4.1 群体五行分布")
        if ec:
            mids = ec.get("member_ids") or []
            lines.append("| 五行 | " + " | ".join(f"{m} 供给占比" for m in mids) + " | 均值(辅助) | 极差 | 喜用 | 中性 | 忌神 |")
            lines.append("|---|" + "---|" * len(mids) + "---|---|---|---|---|")
            for e in ec.get("elements") or []:
                sup = e.get("member_supply") or {}
                stm = e.get("stance_members") or {}
                lines.append(
                    f"| {e['element']} | " + " | ".join(f"{sup.get(m, 0):.4f}" for m in mids) +
                    f" | {e.get('supply_mean_aux')} | {e.get('supply_spread')} | {_members_list(stm.get('喜用'))} | {_members_list(stm.get('中性'))} | {_members_list(stm.get('忌神'))} |"
                )
            lines.append("")
            lines.append("> 五行分布仅作命理结构特征与关系象义，不是可转移资源、团队能力或科学验证的互补；中性单列。")
        else:
            lines.append("_CL3 候选间不稳定，未进入稳定结论（`not_evaluated`）。_")
        lines.append("")

        tg = em.get("ten_god_profile")
        lines.append("### 4.2 十神功能画像（仅象义假设）")
        if tg:
            lines.append("| 成员 | 比劫 | 食伤 | 财 | 官杀 | 印 | 占比最高大类 |")
            lines.append("|---|---|---|---|---|---|---|")
            for mid in tg.get("member_ids") or []:
                mc = (tg.get("member_category_shares") or {}).get(mid) or {}
                lines.append(f"| {mid} | " + " | ".join(f"{mc.get(c, 0):.4f}" for c in tg.get("categories") or []) + f" | {(tg.get('dominant_category_by_member') or {}).get(mid, '—')} |")
            lines.append("")
            lines.append("| 象义组 | 可供核验的协作假设 | 不允许直接推断 |")
            lines.append("|---|---|---|")
            for h in tg.get("interview_hypotheses") or []:
                lines.append(f"| {h['category']} | {h['hypothesis']} | {h['forbidden_inference']} |")
        else:
            lines.append("_CL3 候选间不稳定，未进入稳定结论（`not_evaluated`）。_")
        lines.append("")

        rcov = em.get("role_coverage")
        lines.append("### 4.3 六向角色覆盖矩阵")
        if rcov:
            actions = {
                "multi_source": "明确主责与备份，防止职责冲突",
                "single_source": "交接、培养备份、关键岗位连续性计划",
                "gap": "招聘、外包、顾问或培训补位",
                "mixed_or_unverified": "访谈、项目试岗，不任命",
            }
            lines.append("| 方向 | 状态 | 强信号成员 | 中间成员 | 弱信号成员 | 现实能力证据 | 动作建议 |")
            lines.append("|---|---|---|---|---|---|---|")
            for d in rcov.get("directions") or []:
                lines.append(
                    f"| {d['direction']} | {d['state']} | {_members_list(d.get('strong_members'))} | {_members_list(d.get('middle_members'))} | "
                    f"{_members_list(d.get('weak_members'))} | {d.get('reality_evidence_status', '未核验')} | {actions.get(d['state'], '—')} |"
                )
            lines.append("")
            lines.append("> 本表只是盘面候选信号覆盖；现实能力证据状态 M0 统一为「未核验」，不把命理强信号当能力证明。")
        else:
            lines.append("_CL3 候选间不稳定，未进入稳定结论（`not_evaluated`）。_")
        lines.append("")

        bp = em.get("branch_patterns")
        lines.append("### 4.4 跨盘三支共现候选")
        if bp:
            pats = bp.get("patterns") or []
            if pats:
                lines.append("| 类型 | 五行 | 地支 | 成员 | 贡献柱位 | 逐人立场 | 标签 |")
                lines.append("|---|---|---|---|---|---|---|")
                for pat in pats:
                    contrib = "、".join(f"{c['member']}{PILLAR_CN.get(c['pillar'], c['pillar'])}{c['branch']}" for c in pat.get("contributors") or [])
                    stance = "、".join(f"{m}:{v}" for m, v in (pat.get("member_stances") or {}).items()) or "—"
                    lines.append(f"| {pat.get('pattern_kind')} | {pat.get('element') or '—'} | {''.join(pat.get('branches') or [])} | {_members_list(pat.get('members'))} | {contrib} | {stance} | {pat.get('label')} |")
            else:
                lines.append("_未发现跨盘三支共现候选。_")
            if bp.get("excluded_single_person_count"):
                lines.append(f"\n_已排除单人原局候选 {bp['excluded_single_person_count']} 条（不进群组主结构）。_")
            lines.append("\n> 三合/三会只是跨盘三支共现候选，`transformation=未判`，不得写成「合化成功」；三刑只作结构候选；全部不进分数。")
        else:
            lines.append("_CL3 候选间不稳定或未评估。_")
        lines.append("")

        fr = em.get("friction")
        lines.append("### 4.5 摩擦网络与探索性 friction_cut")
        if fr:
            lines.append(f"- 依据：`{fr.get('basis')}`；pair={fr.get('pair_count')}；总张力计数={fr.get('total_tension')}；密度（探索性）={fr.get('tension_density')}")
            lines.append("")
            lines.append("| 双人 | 张力总计数 | 张力计数 | 互补总计数 |")
            lines.append("|---|---|---|---|")
            for e in fr.get("edges") or []:
                lines.append(f"| {'/'.join(e.get('pair') or [])} | {e.get('tension_total')} | {_obj_text(e.get('tension_counts'))} | {e.get('complement_total')} |")
            cut = fr.get("friction_cut") or {}
            lines.append("")
            lines.append(f"- **friction_cut**：status={cut.get('status')}；partition={cut.get('partition')}；cross={cut.get('cross_tension')}；within={cut.get('within_tension')}；cross−within={cut.get('cross_minus_within')}；normalized={cut.get('normalized_score')}；has_singleton={cut.get('has_singleton')}；阈值状态={cut.get('threshold_status')}")
            lines.append("> 摩擦计数未加权未校准，不生成高/中/低冲突确定性结论；friction_cut 是探索性工程指标，不是经验证的组织学断层线指标。")
        else:
            lines.append("_CL3 候选间不稳定或未评估。_")
        lines.append("")

    # ---- L4 ----
    lines.append("## 5. L4 商业治理沙盘（独立于命理）")
    lines.append("")
    if coal.get("status") != "ok":
        lines.append("_未提供 decision_rules：不计算获胜联盟、阻断联盟或否决玩家。_")
        lines.append("")
        for n in coal.get("notes") or []:
            lines.append(f"- {n}")
    else:
        for rule_idx, rule in enumerate(coal.get("rules") or [], start=1):
            lines.append(f"### 5.{rule_idx} 规则「{rule.get('topic')}」（{rule.get('rule_id')}）")
            lines.append("")
            lines.append(f"- 表决主体：`{rule.get('body')}`；权重来源：`{rule.get('weight_source')}`；总权重：{rule.get('total_weight_bp')} bp；门槛：{_frac_op(rule.get('threshold'))}（精确有理数比较）")
            lines.append(f"- 权重：{_obj_text(rule.get('weights_bp'))}；显性否决成员：{_members_list(rule.get('veto_members'))}")
            lines.append(f"- **最小获胜联盟（MWC）**：{_members_list(['+'.join(s) for s in rule.get('minimal_winning_coalitions') or []])}")
            lines.append(f"- **最小阻断联盟**：{_members_list(['+'.join(s) for s in rule.get('minimal_blocking_coalitions') or []])}")
            lines.append(f"- **结构性否决玩家**：{_members_list(rule.get('veto_players'))}")
            lines.append(f"- **僵局（无任何获胜联盟）**：{rule.get('deadlock')}；**需要全员一致**：{rule.get('effective_unanimity')}")
            lines.append(f"- 模型：{rule.get('model')}")
            lines.append(f"- 证据：{_obj_text(rule.get('evidence'))}")
            lines.append("")
        lines.append("> 以上仅为特定表决规则下的结构性权力推演，不表示个人能力、贡献或价值；M0 未实现 Banzhaf / Shapley–Shubik 指数；不替代法律意见。")
    gn = meta.get("governance_notes")
    if gn:
        lines.append(f"- **治理备注**：{gn}")
    lines.append("")

    # ---- L5 capability ----
    lines.append("## 6. L5 现实能力矩阵")
    lines.append("")
    if cap.get("status") == "ok":
        mids = cap.get("member_ids") or []
        lines.append(f"项目类型：`{cap.get('project_type')}` {cap.get('project_name') or ''}；只展示逐项、逐人现实证据状态，无 K 等级/总分。")
        lines.append("")
        lines.append("| 能力项 | " + " | ".join(mids) + " | 已核验 | 覆盖提示 |")
        lines.append("|---|" + "---|" * len(mids) + "---|---|")
        for item in cap.get("matrix") or []:
            cell = {r["member"]: r for r in item.get("members") or []}
            cells = []
            for m in mids:
                r = cell.get(m) or {}
                sc = "—" if r.get("score") is None else r.get("score")
                cells.append(f"{sc}・{r.get('status')}")
            lines.append(f"| {item['item']} | " + " | ".join(cells) + f" | {_members_list(item.get('verified_members'))} | {item.get('coverage_note')} |")
        lines.append("")
        for n in cap.get("notes") or []:
            lines.append(f"- {n}")
    else:
        lines.append("_未提供现实能力评分/证据：不对现实能力下结论。_")
        for n in cap.get("notes") or []:
            lines.append(f"- {n}")
    lines.append("")

    # ---- sensitivity ----
    lines.append("## 7. 留一敏感性与门槛边界")
    lines.append("")
    if sens.get("by_member"):
        lines.append("| 移除成员 | 丢失跨盘候选 | 单点依赖方向（移除后变缺口） | 新增 gap | multi→single | 治理退出变僵局 | 剩余 pair |")
        lines.append("|---|---|---|---|---|---|---|")
        for mid in sorted(sens["by_member"]):
            b = sens["by_member"][mid]
            dl = [f"{g.get('topic')}（{g.get('rule_id')}）" for g in b.get("governance_after") or [] if g.get("decision_becomes_deadlock")]
            lines.append(
                f"| {mid} | {b.get('patterns_lost_count')} | {_members_list(b.get('sole_source_dependencies'))} | "
                f"{_members_list(b.get('newly_gap_directions'))} | {_members_list(b.get('newly_single_source_directions'))} | {_members_list(dl)} | {b.get('remaining_pair_count')} |"
            )
        lines.append("")
        lines.append("> 留一结果仅提示单点依赖与备份缺口；不表示成员可裁掉、可替代或价值排序。")
    elif sens.get("status") == "not_evaluated":
        lines.append(f"_留一敏感性未进入稳定结论：{sens.get('reason')}_")
    else:
        lines.append("_无留一敏感性结果。_")
    if sens.get("threshold_margins"):
        lines.append("")
        lines.append("| 规则 | 门槛 | 最小获胜比例 | 最大未获胜比例 | 获胜联盟数 |")
        lines.append("|---|---|---|---|---|")
        for tm in sens.get("threshold_margins") or []:
            mw = tm.get("min_winning_ratio")
            ml = tm.get("max_losing_ratio")
            fmt = lambda x: "—" if not x else f"{x['num']}/{x['den']}（{x['value']}）"
            lines.append(f"| {tm.get('topic')}（{tm.get('rule_id')}） | {_frac_op(tm.get('threshold'))} | {fmt(mw)} | {fmt(ml)} | {tm.get('winning_coalition_count')} |")
    lines.append("")

    # ---- evidence ----
    lines.append("## 8. 证据账本（摘要）")
    lines.append("")
    ledger = result.get("evidence_ledger") or []
    lines.append("| ID | 类型 | 规则 | 结论 | 盘面事实 | 规则解释 | 建议 |")
    lines.append("|---|---|---|---|---|---|---|")
    for row in ledger:
        four = row.get("four") or {}
        lines.append(
            f"| {row.get('id')} | {row.get('kind')} | {row.get('rule_id')} | {row.get('claim')} | "
            f"{four.get('panmian', '')} | {four.get('interpretation', '')} | {four.get('advice', '')} |"
        )
    lines.append("")
    lines.append(f"- 完整四类证据、`input_snapshot`、`evidence` 字段见 JSON `evidence_ledger`。")
    lines.append("")

    # ---- boundary ----
    lines.append("## 9. 边界与使用说明")
    lines.append("")
    lines.append("1. 八字命盘/十神/五行/冲合刑害属于传统命理视角的关系假设，不是经过科学验证的商业能力、成功概率或组织绩效预测；")
    lines.append("2. 商业决策必须以现实能力、履历、合同、职责分工、试岗与治理机制为依据；")
    lines.append("3. 本报告不输出团队总分、成员排名、淘汰建议、自动 CEO 推荐或「合化成功」；")
    lines.append("4. 治理沙盘只做结构推演，不构成法律意见；章程/协议条款请由专业法律顾问审核；")
    lines.append("5. 出生信息属于个人信息；录入、分析、导出需取得授权并遵守适用隐私法规。")
    return "\n".join(lines) + "\n"