# -*- coding: utf-8 -*-
"""Markdown 报告渲染（按规格 v1.7 第 12.6 节 13 章结构）。

章节：
  1 结论卡；2 输入摘要与置信度；3 核心利益宫关系（D1、D4）；4 权责结构（D2、D7）；
  5 利益结构（D6、D8）；6 结构与资源互补（D3、D9a）；7 现实能力覆盖（K）；
  8 商业情境适配（模板 / P_adj / 计算链）；9 合作压力日历与事件-压力叠加；
  10 条款清单（编号、优先级、可协商区间）；11 证据账本（四类证据分列）；
  12 待澄清事项与事实异议；13 附录（参数版本、规则版本、免责）。
"""
from __future__ import annotations

from . import constants as K
from .role_profiles import ROLE_PROFILES


def _row(cells) -> str:
    return "| " + " | ".join(str(c).replace("\n", " ").replace("|", "／") for c in cells) + " |"


def _table(headers, rows) -> list[str]:
    out = [_row(headers), "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append(_row(r))
    return out


def _fmt_mods(mods) -> str:
    if not mods:
        return "无"
    return "；".join(f"+{x['delta']:g} {x['label']}" for x in mods)


_TEMPLATE_MATCH_CN = {"full": "完全匹配", "partial": "部分匹配", "none": "未命中"}


def _strip_advice_prefix(text) -> str:
    s = str(text or "").strip()
    for p in ("建议：", "建议:"):
        if s.startswith(p):
            return s[len(p):].strip()
    return s


def _fmt_weight_map(w: dict | None) -> str:
    if not w:
        return "—"
    return "、".join(f"{k} {v}" for k, v in w.items())


def _k_pending(kc: dict | None) -> bool:
    return bool(kc and kc.get("level") == "待核验")


def _k_metric(kc: dict, key: str) -> str:
    """待核验时不把 0%/100% 缺口度误写成能力结论。"""
    if _k_pending(kc):
        return "—（未核验）"
    return f"{float(kc.get(key, 0)):.1%}"


def _k_interp(kc: dict) -> str:
    if _k_pending(kc):
        return "覆盖率、缺口度、互补度待核验：当前未形成能力结论；补齐双方评分与行为举证后再纳入判定。"
    return (f"覆盖率 cov={float(kc.get('cov', 0)):.1%}，缺口度 q={float(kc.get('q', 0)):.1%}，"
            f"互补度 comp={float(kc.get('comp', 0)):.1%}，K_Cap={kc.get('cap') or '无'}")


def _fmt_case_hours(h) -> str:
    if isinstance(h, dict):
        parts = []
        for tag in ("A", "B"):
            if tag in h:
                try:
                    parts.append(f"{tag} {int(h[tag]):02d}:00")
                except (TypeError, ValueError):
                    parts.append(f"{tag} {h[tag]}")
        return "、".join(parts) or "—"
    return str(h or "—")


def _perspective_lines(result: dict, key: str) -> list[str]:
    p = ((result.get("symmetry") or {}).get("perspectives") or {}).get(key)
    if not p:
        return []
    return ["", f"**对 A 的意义**：{p.get('a', '—')}", "", f"**对 B 的意义**：{p.get('b', '—')}"]


def _six_rows_lines(result: dict) -> list[str]:
    rows = (result.get("symmetry") or {}).get("six_rows") or []
    if not rows:
        return []
    lines = ["", "### 7.11 双视角对称对比", "",
             "| 维度 | A 视角 | B 视角 |", "|-|-|-|"]
    for row in rows:
        lines.append(f"| {row.get('name', '—')} | {row.get('a', '—')} | {row.get('b', '—')} |")
    return lines


def _r_contributions(result: dict) -> list[tuple[str, float, int, float]]:
    r_dims = result.get("r_dimensions") or {}
    weights = ((result.get("weights") or {}).get("R")) or {}
    out = []
    for k in ("D6", "D7", "D8"):
        d = r_dims.get(k) or {}
        w = int(weights.get(k) or 0)
        contrib = float(d.get("score") or 0) * w / K.C_WEIGHT_TOTAL
        out.append((k, float(d.get("score") or 0), w, round(contrib, 1)))
    out.sort(key=lambda x: (-x[3], x[0]))
    return out


def _timeline_highlights(result: dict) -> list[str]:
    tl = result.get("timeline") or {}
    years = [y for y in (tl.get("years") or []) if y.get("phase") != "历史回溯"]
    items: list[str] = []
    reds = [y for y in years if y.get("risk_level") == "红"]
    yellows = [y for y in years if y.get("risk_level") == "黄"]
    if reds:
        items.append("红级年份：" + "、".join(str(y["year"]) for y in reds[:4]) + (" 等" if len(reds) > 4 else "") + "（风险分 >4）")
    else:
        items.append("窗口内无红级年份" + (f"；黄级 {len(yellows)} 年" if yellows else "，风险分整体为绿/黄"))
    summ = tl.get("summary") or {}
    longest = int(summ.get("longest_consecutive_sync_pressure") or 0)
    sync_years = [str(y["year"]) for y in years if y.get("display_class") == "同步承压"]
    if sync_years:
        extra = f"，最长连续 {longest} 年" if longest else ""
        items.append("同步承压年份：" + "、".join(sync_years[:4]) + (" 等" if len(sync_years) > 4 else "") + extra + "（只影响谨慎程度，不入档位）")
    else:
        up_years = [str(y["year"]) for y in years if y.get("display_class") == "同步走高"]
        items.append("无同步承压年份" + ("；同步走高：" + "、".join(up_years[:4]) + "（不推出加杠杆/扩张）" if up_years else ""))
    ft = tl.get("future_three") or []
    if ft:
        states = []
        for y in years:
            if y.get("year") in ft:
                states.append(f"{y['year']} {y.get('nine_state', '')}")
        if states:
            items.append("未来三年：" + "；".join(states))
    elif tl.get("start_year_out_of_window"):
        items.append("计划启动年超出可评估窗口：" + (tl.get("extend_hint") or "需扩展窗口"))
    ev = result.get("event_overlays") or {}
    if ev.get("rows"):
        first = ev["rows"][0]
        items.append(f"事件叠加提示：{first.get('year')} {first.get('event')}（{first.get('display_class', '')}）；不判断事件可行性")
    if len(items) < 2:
        items.append("口径：年度分是同人不同年份的相对高低；历史回溯仅作校验，压力日历不参与档位")
    return items[:4]


def build_clauses(result: dict) -> list[dict]:
    """生成 3—6 条条款清单（编号 C1…；优先级；可协商区间）。"""
    st = result.get("structure") or {}
    vals = st.get("effective_values") or {}
    c_dims = result.get("c_dimensions") or {}
    r_dims = result.get("r_dimensions") or {}
    gov = (result.get("meta") or {}).get("input_snapshot", {}).get("governance") or {}
    g_ids = {g["id"] for g in (result.get("g_flags") or [])}
    vres = result.get("v_constraints") or {}
    v_items = vres.get("items") or {}
    eq = bool(st.get("equity_established"))
    kc = result.get("k_capability") or {}
    sym = result.get("symmetry") or {}
    clauses: list[dict] = []

    def add(priority, basis, text, negotiable):
        clauses.append({"id": f"C{len(clauses) + 1}", "priority": priority, "basis": basis,
                        "text": text, "negotiable": negotiable})

    # V2 / V5 / V6 强制缓解条件未满足 → 必写条款（规格 10.2）
    if (v_items.get("V2") or {}).get("triggered") and not (v_items.get("V2") or {}).get("mitigations"):
        add("必写", "V2 强制缓解条件",
            "被克方不做主要出资人并降低股比，或调整为非主要出资/非控股安排；实际出资节奏与股比写入书面协议。",
            "可协商：股比具体数值、出资节奏；不可让渡：被克方不得担任主要出资人。")
    if (v_items.get("V5") or {}).get("triggered") and not (v_items.get("V5") or {}).get("mitigations"):
        add("必写", "V5 强制缓解条件",
            "在章程中设立平票裁决人、僵局处理程序与裁决人产生方式，并明确裁决人独立于双方、不得由单一出资方兼任。",
            "可协商：裁决人产生方式、表决程序；不可让渡：平票裁决机制必须写入章程。")
    if (v_items.get("V6") or {}).get("triggered") and not (v_items.get("V6") or {}).get("mitigations"):
        add("必写", "V6 强制缓解条件",
            "分钱规则前置：明确分红/利润分配口径、留存与发放顺序并办理公证或形成可核对书面确认。",
            "可协商：分配比例与发放节奏；不可让渡：分配规则前置并公证/书面留痕。")

    # 1 决策机制与重大事项
    if (vals.get("decision") in ("共同决策", "分域授权", "单方主导") or g_ids & {"G001", "G002", "G007"}
            or (c_dims.get("D2") or {}).get("subtype") in ("双头", "散沙", "金字塔")):
        add("必写", "D2/决策机制" + ("/G001" if "G001" in g_ids else "") + ("/G002" if "G002" in g_ids else ""),
            "书面约定决策事项分级：重大事项清单（一致同意）＋日常授权额度＋单方授权范围＋僵局裁决人；裁决人不得由出资方单方兼任。",
            "可协商：日常授权额度、会议频率、裁决人产生方式；不可让渡：重大事项清单与书面留痕。")
    # 2 出资节奏与单笔审批
    if (vals.get("funding") != "无现金出资" or "G005" in g_ids or (v_items.get("V4") or {}).get("triggered")):
        add("必写", "D6/出资安排" + ("/G005" if "G005" in g_ids else "") + ("/V4" if (v_items.get("V4") or {}).get("triggered") else ""),
            "明确出资节奏、到账条件、共管账户或资金审批权限；单笔支出超过约定额度须双方书面同意，亏损追加与保底责任写清。",
            "可协商：出资节点、单笔审批额度、预算周期；不可让渡：超预算支出书面同意与财务知情权。")
    # 3 利润分配与分红上限
    if (eq or vals.get("equity") == "利润分成" or "G003" in g_ids or (r_dims.get("D8") or {}).get("score", 0) >= 50
            or (r_dims.get("D6") or {}).get("score", 0) >= 50):
        add("必写", f"D6/D8{('/G003' if 'G003' in g_ids else '')}",
            "约定利润分配口径、分红上限/留存比例、亏损分担与现金流优先顺序；工资/提成与股东分红分账，避免混同。",
            "可协商：分红比例、留存上限、发放节奏；不可让渡：亏损分担与分配计算口径书面化。")
    # 4 退出估值与争议解决
    if (eq or "G004" in g_ids or (v_items.get("V4") or {}).get("triggered")
            or (c_dims.get("D4") or {}).get("score", 50) <= 35):
        add("必写", f"V4/D4{('/G004' if 'G004' in g_ids else '')}",
            "约定退出触发情形、估值方法（净资产/收入倍数/第三方评估）、股权回购或转让限制、退出争议解决路径与管辖。",
            "可协商：估值方法及折扣区间、回购分期；不可让渡：退出触发条件、争议解决条款与管辖。")
    # 5 职责边界、竞业与知识产权保密（通用建议；触发 G006 或能力重叠时升为必写）
    overlap = (kc.get("buckets") or {}).get("重叠") or []
    ip_must = "G006" in g_ids or overlap
    add("必写" if ip_must else "建议",
        ("D9a/K" if overlap else "通用职责") + ("/G006" if "G006" in g_ids else "") + ("/K重叠" if overlap else ""),
        "列明双方职责边界、交付标准与决策接口；核心客户/渠道/知识产权归属、保密与竞业限制（期限、地域、补偿）写入协议。",
        "可协商：职责清单细节、竞业期限与补偿标准；不可让渡：知识产权归属、保密义务与客户数据归属。")
    # 6 阶段复盘与压力窗口保护
    v3 = vres.get("V3_timing") or {}
    if (v3.get("triggered") or result.get("cl") == "CL3" or sym.get("is_asymmetric")
            or (c_dims.get("D3") or {}).get("score", 100) < 50):
        add("建议", "V3/D3/CL3/对称性",
            "设置固定阶段复盘（现金流、职责履行、情绪与信任）；同步承压或双衰年份避免重投入/长期不可逆承诺，必要时缩短首期合作周期。",
            "可协商：复盘频率、首期合作周期与预算上限；不可让渡：财务数据查看权与退出窗口的提前通知期。")
    # 7 V4 四条款若已触发且未覆盖完整
    v4 = v_items.get("V4") or {}
    if v4.get("triggered") and v4.get("status") != "已核验":
        add("必写", "V4 四条款",
            "补齐 V4 四项机制：股权与决策权对齐、重大事项共同决策机制、退出估值方法、退出争议解决机制，并保留条款摘要/文件供核验。",
            "可协商：四项机制的具体形式；不可让渡：四项均须落在书面协议中并可核查。")
    # 保底 3 条
    if len(clauses) < 3:
        add("建议", "通用最低条款", "约定信息同步与财务透明度（定期提供经营数据、重大变化即时告知）。",
            "可协商：同步频率与口径；不可让渡：重大事项及时告知义务。")
    if len(clauses) < 3:
        add("建议", "通用最低条款", "约定合作目标、决策记录与书面变更流程，口头承诺无效。",
            "可协商：文档形式；不可让渡：书面变更与留痕。")
    return clauses[:5]


def _remediation(result: dict) -> list[str]:
    g = result.get("grading") or {}
    vres = result.get("v_constraints") or {}
    kc = result.get("k_capability") or {}
    c_dims = result.get("c_dimensions") or {}
    r_dims = result.get("r_dimensions") or {}
    items = []
    if vres.get("V_Cap"):
        src = "、".join(f"{c['id']}→{c['cap']}" for c in (vres.get("cap_sources") or []))
        items.append(f"**① 问题**：否决/封顶触发（{src}），最终档位被限制在 {vres['V_Cap']}。")
        items.append("**② 验证条件**：V1 日支六冲＋用神互忌不可缓解；V2/V5/V6 需提供可举证的真实缓解措施；V4 需补齐四条款并标明已核验。")
        items.append("**③ 重新评估**：修改结构/治理/协议后重新运行；V4 补齐四条款并核验通过后不封顶，缓解声明须有凭证。")
    elif kc.get("cap"):
        gaps = (kc.get("buckets") or {}).get("缺口") or []
        uncounted = kc.get("missing_items") or []
        items.append(f"**① 问题**：K 能力覆盖为 {kc.get('level')}（{kc.get('reason', '')}），K_Cap 封顶 {kc['cap']}。")
        if kc.get("level") == "待核验":
            items.append(f"**② 验证条件**：先补齐未填/未计入项（{('、'.join(uncounted) or '能力评分与举证')}），完成双方评分与行为举证后重评。")
        else:
            items.append(f"**② 验证条件**：补强缺口项（{('、'.join(gaps) or '缺口能力项')}）——提升评分并附行为举证，或引入外部补位（招聘/外聘/顾问）后重评" + (f"；未计入项（{'、'.join(uncounted)}）如需纳入请补齐举证" if uncounted else "") + "；双方同强项仅作重叠标注。")
        items.append("**③ 重新评估**：补打分与举证后重跑；若调整业务权重需同步调整 P 类型。")
    else:
        grade = g.get("final_grade") or "—"
        gname = g.get("final_name") or ""
        c_adj, r_val = g.get("C_adj"), g.get("R")
        c_band, r_band = g.get("C_band") or "—", g.get("R_band") or "—"
        target = {"G2": "G1（建议合伙）", "G3": "G2（有条件合伙）", "G4": "G3（建议调整结构）"}.get(grade, "更高档位")
        low_c = [f"{k} {(c_dims.get(k) or {}).get('name') or ''}".strip() for k in ("D3", "D4", "D5", "D9a")
                 if (c_dims.get(k) or {}).get("score") is not None and (c_dims.get(k) or {}).get("score") < 50]
        top_r = "；".join(f"{k} {(r_dims.get(k) or {}).get('subtype') or (r_dims.get(k) or {}).get('name') or ''} {sc:.1f} 分" for k, sc, _w, _c in _r_contributions(result)[:2])
        items.append(f"**① 问题**：当前 {grade}（{gname}）：C_adj={c_adj:.1f}（{c_band}） / R={r_val:.1f}（{r_band}），尚未满足 {target}的结构与利益条件。")
        focus = []
        if low_c:
            focus.append("C 端偏低维度：" + "、".join(low_c))
        if top_r:
            focus.append("R 端主要失控点：" + top_r)
        g_labels = "、".join(x.get("trigger") or x.get("condition") or x.get("id") or "" for x in (result.get("g_flags") or []))
        governance_focus = g_labels or "重大事项清单、分红上限、退出估值、单笔审批、竞业保密"
        items.append("**② 验证条件**：" + ("；".join(focus) + "。" if focus else "") + f"优先整改触发项对应的治理条款（{governance_focus}），并把结果写入书面协议。")
        items.append("**③ 重新评估**：协议落地并实际执行后，重新收集治理与结构信息重跑；不带预期重算。")
    return items


_GRADE_VERDICT_LINE = {
    "G1": "结构与利益条件支持合伙；把必写条款落到书面协议后推进。",
    "G2": "整体具备合伙基础，但需先落实关键条款与边界条件。",
    "G3": "当前不建议按原结构直接合伙；先调整结构与治理条款，再重新评估。",
    "G4": "当前结构下不建议合伙；需调整合作结构或重新评估合作方式。",
}


def _clause_short_label(clause: dict) -> str:
    """给条款清单一个短标签，供结论卡速览使用（全文仍在第 10 章）。"""
    basis = str(clause.get("basis") or "")
    text = str(clause.get("text") or "")
    pairs = [
        ("V2 强制缓解条件", "V2 强制缓解条件"),
        ("V5 强制缓解条件", "平票裁决机制"),
        ("V6 强制缓解条件", "分钱规则前置"),
        ("V4 四条款", "补齐 V4 四项机制"),
        ("决策事项分级", "决策分级与僵局裁决"),
        ("出资节奏", "出资节奏与审批"),
        ("利润分配口径", "利润分配与分红上限"),
        ("退出触发情形", "退出估值与争议解决"),
        ("职责边界", "职责边界与竞业保密"),
        ("阶段复盘", "阶段复盘与压力窗口"),
        ("信息同步与财务透明度", "信息同步与财务透明"),
        ("合作目标、决策记录", "书面变更与留痕"),
    ]
    for needle, label in pairs:
        if needle in basis or needle in text:
            return label
    return (clause.get("basis") or "通用条款").split("/")[-1][:12]


def _full_summary_data(result: dict) -> dict:
    """完整诊断开头速览：结论、双量表、抓手、失控点、优先动作与条款。"""
    g = result.get("grading") or {}
    cl3 = result.get("cl3_range") if result.get("cl") == "CL3" else None
    kc = result.get("k_capability") or {}
    v_items = (result.get("v_constraints") or {}).get("items") or {}
    c_dims = result.get("c_dimensions") or {}
    r_dims = result.get("r_dimensions") or {}
    cl = result.get("cl") or "CL2"
    cl_label = (_CL_LABEL.get(cl) or ("未知", ""))[0]
    if cl3:
        grade = cl3.get("base_grade") or g.get("final_grade") or "—"
        grade_name = cl3.get("base_name") or g.get("final_name") or ""
        cr = cl3.get("c_range") or {}
        rr = cl3.get("r_range") or {}
        c_text = f"{float(cr.get('min', 0)):.1f}—{float(cr.get('max', 0)):.1f}" if cr else "—"
        r_text = f"{float(rr.get('min', 0)):.1f}—{float(rr.get('max', 0)):.1f}" if rr else "—"
        c_band = "/".join(cr.get("bands") or []) or "—"
        r_band = "/".join(rr.get("bands") or []) or "—"
        c_pos = (cl3.get("c_position_range") or {}).get("band") or (g.get("C_position") or {}).get("band") or "—"
        r_pos = (cl3.get("r_position_range") or {}).get("band") or (g.get("R_position") or {}).get("band") or "—"
        matrix = f"基准 {grade}（上限 {cl3.get('ceiling_grade')}）"
        if cl3.get("display_mode") == "same":
            matrix += " · 三候选时辰档位一致"
    else:
        grade = g.get("final_grade") or "—"
        grade_name = g.get("final_name") or ""
        c_text = f"{float(g.get('C_adj') or 0):.1f} / 100"
        r_text = f"{float(g.get('R') or 0):.1f} / 100"
        c_band = g.get("C_band") or "—"
        r_band = g.get("R_band") or "—"
        c_pos = (g.get("C_position") or {}).get("band") or "—"
        r_pos = (g.get("R_position") or {}).get("band") or "—"
        matrix = f"{c_band} × {r_band} → {g.get('matrix_grade') or grade}"
    grade_line = f"{grade} · {grade_name}"

    caps = g.get("caps") or []
    if caps:
        cap_text = "；".join(f"{c.get('source')} → {c.get('cap')}（{c.get('before')}=>{c.get('after')}）" for c in caps)
    elif g.get("K_Cap") or g.get("V_Cap"):
        cap_text = f"K_Cap={g.get('K_Cap') or '无'} / V_Cap={g.get('V_Cap') or '无'}"
    else:
        cap_text = "无 K / V 封顶"
    possible_v = []
    if cl3:
        possible_v = [
            f"{vid}（{v.get('status')}，{v.get('triggered_count')}/{v.get('total')} 组合）"
            for vid, v in (cl3.get("v_uncertainty") or {}).items()
            if v.get("status") == "可能触发"
        ]
    triggered_v = [
        f"{vid} {(v.get('name') or '').strip()}".strip()
        for vid, v in (v_items or {}).items()
        if v.get("triggered")
    ]
    if g.get("V_Cap"):
        v_text = f"V_Cap={g.get('V_Cap')}" + ((" · " + "；".join(triggered_v[:2])) if triggered_v else "")
    elif possible_v:
        v_text = "可能触发 " + "、".join(possible_v[:2])
    elif triggered_v:
        v_text = "触发 " + "；".join(triggered_v[:2])
    else:
        v_text = "无"

    if _k_pending(kc):
        k_note = "能力数据待核验"
    else:
        k_note = f"cov={float(kc.get('cov') or 0):.1%} · q={float(kc.get('q') or 0):.1%}"
        gaps = (kc.get("buckets") or {}).get("缺口") or []
        if gaps:
            k_note += " · 缺口：" + "、".join(gaps)
    if kc.get("cap"):
        k_note += f" · K_Cap {kc.get('cap')}"

    c_sorted = sorted(
        (
            {"key": key, "name": d.get("name") or key, "score": float(d.get("score") or 0), "subtype": d.get("subtype") or ""}
            for key, d in c_dims.items()
            if d.get("score") is not None
        ),
        key=lambda x: (-x["score"], x["key"]),
    )
    strengths = [d for d in c_sorted if d["score"] >= 55][:2] or c_sorted[:1]
    risks = []
    for key, score, _w, contrib in _r_contributions(result):
        d = r_dims.get(key) or {}
        risks.append({
            "key": key,
            "name": d.get("name") or key,
            "score": score,
            "subtype": d.get("subtype") or "",
            "contrib": contrib,
        })

    low_c_items = sorted(
        [
            {"key": k, "name": (c_dims.get(k) or {}).get("name") or k, "score": float((c_dims.get(k) or {}).get("score") or 0)}
            for k in ("D3", "D4", "D5", "D9a")
            if (c_dims.get(k) or {}).get("score") is not None and (c_dims.get(k) or {}).get("score") < 50
        ],
        key=lambda x: (x["score"], x["key"]),
    )
    low_c = [x["name"] for x in low_c_items]
    action_parts: list[str] = []
    if caps:
        action_parts.append("先核验 / 解除封顶项（" + "、".join(f"{c.get('source')}→{c.get('cap')}" for c in caps) + "）")
    if kc.get("level") == "K3":
        gaps = (kc.get("buckets") or {}).get("缺口") or []
        action_parts.append("先补齐能力缺口" + (f"（{'、'.join(gaps)}）" if gaps else "") + "或外部补位")
    if grade == "G3":
        bits = []
        if low_c:
            bits.append("补强" + "、".join(low_c[:2]))
        if risks and risks[0]["score"] >= 50:
            bits.append(f"控制{risks[0]['name']}的 R 贡献")
        action_parts.append("先调整结构" + ("：" + "，".join(bits) if bits else "") + "，条款落地后重评")
    elif grade == "G1":
        action_parts.append("按必写条款把决策、出资、分配与退出安排落到书面协议后推进")
    elif grade == "G2":
        action_parts.append("先落实必写条款与主要风险约束，确认可接受后再按有条件合伙推进")
    elif grade == "G4":
        action_parts.append("当前结构下不建议合伙；先调整合作结构或降低投入，再重新评估")
    else:
        action_parts.append("按第 10 章条款清单推进")
    action = "；".join(action_parts) + "。"

    clauses = build_clauses(result) if g else []
    clause_briefs = [{
        "id": c["id"],
        "priority": c["priority"],
        "short": _clause_short_label(c),
    } for c in clauses[:3]]

    warnings = []
    sym = result.get("symmetry") or {}
    if sym.get("alert"):
        warnings.append(str(sym["alert"]))
    if cl3:
        possible_v = [
            vid for vid, v in (cl3.get("v_uncertainty") or {}).items()
            if v.get("status") == "可能触发"
        ]
        if possible_v:
            warnings.append("时辰未知导致否决不确定：" + "、".join(possible_v) + "（按保护性判断处理）")

    tl = result.get("timeline") or {}
    years = [y for y in (tl.get("years") or []) if y.get("phase") != "历史回溯"]
    reds = [str(y.get("year")) for y in years if y.get("risk_level") == "红"]
    sync = [str(y.get("year")) for y in years if y.get("display_class") == "同步承压"]
    tl_parts = []
    if reds:
        tl_parts.append("红级年份 " + "、".join(reds[:4]) + (" 等" if len(reds) > 4 else ""))
    else:
        tl_parts.append("窗口内无红级年份")
    if sync:
        tl_parts.append("同步承压 " + "、".join(sync[:4]) + (" 等" if len(sync) > 4 else ""))
    timeline_brief = " ｜ ".join(tl_parts)

    return {
        "grade": grade,
        "grade_name": grade_name,
        "grade_line": grade_line,
        "matrix": matrix,
        "verdict": _GRADE_VERDICT_LINE.get(grade, ""),
        "action": action,
        "cl": cl,
        "cl_label": cl_label,
        "c_text": c_text,
        "r_text": r_text,
        "c_band": c_band,
        "r_band": r_band,
        "c_pos": c_pos,
        "r_pos": r_pos,
        "k_level": kc.get("level") or "—",
        "k_cap": kc.get("cap") or g.get("K_Cap") or "",
        "k_note": k_note,
        "cap_text": cap_text,
        "v_text": v_text,
        "strengths": strengths,
        "risks": risks,
        "clauses": clause_briefs,
        "warnings": warnings,
        "timeline": timeline_brief,
    }


def render_markdown(result: dict) -> str:
    if not result.get("ok"):
        lines = ["# 合伙合盘诊断报告",
                 "", "## 结论卡", "",
                 f"- **状态**：{result.get('status', '拒出报告')}（{result.get('code', '')}）",
                 f"- **原因**：{result.get('reason', '')}",
                 "", "> 拒出报告：不输出任何档位或评级。请补齐必需信息后重新提交。"]
        return "\n".join(lines)

    status = result.get("status")
    meta = result.get("meta") or {}
    raw = meta.get("input_snapshot") or {}
    persons = result.get("persons") or {}
    pa = persons.get("A") or {}
    pb = persons.get("B") or {}
    st = result.get("structure") or {}
    vals = st.get("effective_values") or {}
    tmpl = st.get("template") or {}
    c_dims = result.get("c_dimensions") or {}
    r_dims = result.get("r_dimensions") or {}
    kc = result.get("k_capability") or {}
    vres = result.get("v_constraints") or {}
    v_items = vres.get("items") or {}
    padj = result.get("p_adj") or {}
    grading = result.get("grading") or {}
    sym = result.get("symmetry") or {}
    tl = result.get("timeline") or {}
    l1 = result.get("l1_labels") or {}
    lines: list[str] = ["# 合伙合盘诊断报告", ""]
    if meta.get("digest_sha256"):
        pass  # digest 在附录列出（顶层字段）

    # =====================================================================
    # 1 结论卡
    # =====================================================================
    lines += ["## 1 结论卡", ""]
    cl3 = result.get("cl3_range") if result.get("cl") == "CL3" else None
    if status == "待澄清":
        lines += ["- **状态**：待澄清 → **不出档位**（15.6 四门槛全部满足：单字段 / 双方各自陈述 / 事实互斥 / 有凭证线索）",
                  f"- **原因**：{result.get('reason', '')}",
                  "- **下一步**：补齐凭证线索、重新核对结构描述后重跑；未澄清前不输出任何档位。",
                  "- **边界**：不判断事件可行性，不构成投资/法律意见。", ""]
        return _render_pending_and_tail(result, lines)
    ssum = _full_summary_data(result)
    lines += [
        f"> **{ssum['grade_line']}** ｜ 置信度 **{ssum['cl_label']} · {ssum['cl']}** ｜ 判定 **{ssum['matrix']}** ｜ {ssum['cap_text']}",
        "",
        f"**一句话结论**：{ssum['verdict']}",
        "",
    ]
    if ssum["warnings"]:
        lines += ["**关键提示**：" + "；".join(ssum["warnings"]), ""]
    lines += ["**核心读数**", ""]
    lines += _table(
        ["指标", "读数", "位置 / 状态"],
        [
            ["C 关系结构（越高越好）", f"**{ssum['c_text']}**", f"{ssum['c_band']} · 参考 {ssum['c_pos']}"],
            ["R 利益风险（越低越可控）", f"**{ssum['r_text']}**", f"{ssum['r_band']} · 参考 {ssum['r_pos']}（低风险方向）"],
            ["K 能力覆盖", f"**{ssum['k_level']}**", ssum["k_note"]],
            ["V 否决封顶", f"**{ssum['v_text']}**", "保护性判断" if ("可能触发" in ssum["v_text"] or "触发" in ssum["v_text"]) else "未触发 / 无封顶"],
        ],
    )
    lines += ["", "**关键结论**", ""]
    strength_txt = "；".join(f"{d['name']} {d['score']:.1f}（{d['subtype']}）" for d in ssum["strengths"]) or "暂无"
    risk_txt = "；".join(f"{d['key']} {d['name']} {d['score']:.1f}（{d['subtype']}，贡献 {d['contrib']}）" for d in ssum["risks"]) or "暂无"
    lines.append(f"- **可借力（C 维度较高项）**：{strength_txt}")
    lines.append(f"- **主要失控点（按 R 贡献排序）**：{risk_txt}")
    if kc.get("level") == "K3":
        miss = "、".join((kc.get("buckets") or {}).get("缺口") or []) or "高缺口能力项"
        lines.append(f"- **能力缺口（K3 强制）**：{miss} 存在缺口或覆盖不足；应外部补位（招聘/外聘/顾问）或降低该环节业务权重后重评。")
    lines.append(f"- **优先动作**：{ssum['action']}")
    if ssum["clauses"]:
        lines.append("- **优先条款（详见第 10 章）**：" + " ｜ ".join(
            f"{c['id']} {c['short']}（{c['priority']}）" for c in ssum["clauses"]))
    if ssum["timeline"]:
        lines.append(f"- **压力窗口**：{ssum['timeline']}")
    lines.append("")
    match_cn = _TEMPLATE_MATCH_CN.get(tmpl.get("match"), tmpl.get("match") or "—")
    foot_bits = [
        f"输入：{st.get('project_name', '')}（{st.get('project_type', '')}）",
        f"模板 {tmpl.get('template') or '未命中'}（{match_cn}）",
        f"CL {ssum['cl']}",
        f"三轴数值（不可通约）：C_adj {ssum['c_text']}（{ssum['c_band']}）｜R {ssum['r_text']}（{ssum['r_band']}）｜K {ssum['k_level']}",
    ]
    if cl3:
        foot_bits.append("CL3 口径：辰 08:00 / 午 12:00 / 戌 20:00 各跑完整组合，跨档时取最悲观档为基准；禁止端点拼接")
    foot_bits.append(f"参考分位：N={((result.get('grading') or {}).get('C_position') or {}).get('n', 800)} 固定种子样本（业务配置固定为示例模板；工程参照；C 越高越好、R 按越低越可控折算）")
    foot_bits.append("档位：G1 建议合伙｜G2 有条件合伙｜G3 建议调整结构｜G4 不建议按当前结构合作；三轴不可通约，不是成功率预测")
    lines += ["> " + " ｜ ".join(foot_bits), ""]

    # =====================================================================
    # 2 输入摘要与置信度
    # =====================================================================
    lines += ["## 2 输入摘要与置信度", "",
              f"- **分析基准年**：{raw.get('as_of_year', meta.get('as_of_year', '—'))}；**项目类型**：{K.K_PROJECT_NAMES.get(raw.get('project_type'), raw.get('project_type', 'P1'))}",
              f"- **投入方式**：{raw.get('investment_mode') or '未填'}；**收益方式**：{raw.get('income_mode') or raw.get('income_settlement') or '未填'}；**决策机制现状**：{raw.get('decision_status') or '未填'}",
              f"- **计划启动年**：{raw.get('planned_start_year') or '未填'}；**回溯年数**：{tl.get('historical_lookback', raw.get('historical_lookback', 0))}；**扩展窗口**：{tl.get('window', {}).get('extended_years', raw.get('extend_window', 0))} 年",
              f"- **真太阳时口径**：按出生城市中心经度（覆盖全国地级市等约 380 城）或省级省会粗校正并降级 CL2；1986—1991 中国夏令时支持自动回拨与手动覆盖。",
              f"- **输入快照指纹**：`{meta.get('input_digest_sha256', '—')[:16]}…`（完整快照保存在 JSON 的 meta.input_snapshot）", ""]
    # 命盘与真太阳时
    p_rows = []
    for tag, p in (("A", pa), ("B", pb)):
        b = p.get("birth") or {}
        pm = ((p.get("upstream") or {}).get("paipan_meta") or {})
        cal = b.get("calendar") or "solar"
        _ht = (f" {int(b['h']):02d}:{int(b.get('minute') or 0):02d}" if b.get("h") is not None else " 时辰未填")
        birth_s = (f"农历 {b.get('y')}-{b.get('m')}-{b.get('d')}" + ("（闰月）" if b.get("leap") else "")
                   if cal == "lunar" else f"公历 {b.get('y')}-{b.get('m'):02d}-{b.get('d'):02d}") + _ht
        diff = pm.get("真太阳时校正分钟")
        diff_s = ("—" if diff is None else f"{float(diff):+.1f} 分钟")
        place = b.get("city") or b.get("lon_city") or b.get("province") or "未填"
        if isinstance(b.get("lon"), (int, float)):
            place += f"（{float(b['lon']):.2f}°E）"
        if b.get("lon_assumed"):
            place += f"·{'城市推定' if b.get('lon_level') == 'city' else '省会粗校正'}"
        dls = pm.get("夏令时回拨")
        dls_s = "是" if dls is True else ("否" if dls is False else (str(dls) if dls else "无"))
        p_rows.append([tag, p.get("name", "—"), "男" if p.get("sex") == "male" else ("女" if p.get("sex") == "female" else "未填"),
                       birth_s, pm.get("公历") or "—", diff_s, dls_s, place,
                       " ".join(p.get("pillars") or []), p.get("wangshuai_tag") or "—",
                       "/".join(p.get("yongshen") or []) or "—", "/".join(p.get("jishen") or []) or "—"])
    lines += _table(["", "姓名", "性别", "输入出生", "校正后公历", "真太阳时校正", "夏令时回拨", "出生地/经度", "四柱", "旺衰", "喜用", "忌神"], p_rows)
    lines.append("")
    pending_struct = [f"{K.STRUCTURE_FIELD_CN.get(f, f)}（{s}）" for f, s in (st.get("input_status") or {}).items() if s in ("待补充", "尚未决定", "描述冲突")]
    if pending_struct:
        lines.append("- **待补充 / 未定信息清单**：" + "、".join(pending_struct) + "；均已在试算中按最不利取值并标注“参考”，补齐后重新运行。")
        lines.append("")
    # L0-04 >30min explicit
    for tag, p in (("A", pa), ("B", pb)):
        pm = ((p.get("upstream") or {}).get("paipan_meta") or {})
        try:
            diff = float(pm.get("真太阳时校正分钟") or 0)
        except (TypeError, ValueError):
            diff = 0.0
        if abs(diff) > K.CL_TRUE_SOLAR_DIFF_MINUTES:
            lines.append(f"- **L0-04 真太阳时偏差提示（{tag} {p.get('name')}）**：校正 {diff:+.1f} 分钟（>30），校正前 `{pm.get('原始公历', '—')}` → 校正后 `{pm.get('公历', '—')}`（不降级）。")
    lines += ["", f"**置信度：{result.get('cl', 'CL1')}**", ""]
    for r in (result.get("cl_reasons") or []):
        lines.append(f"- {r}")
    if cl3:
        aff = cl3.get("affected_dimensions") or {}
        base_h_s = _fmt_case_hours(cl3.get("base_case_hours"))
        ceil_h_s = _fmt_case_hours(cl3.get("ceiling_case_hours"))
        lines += ["", f"- **CL3 展示口径**：下方命盘摘要与主档位明细采用最悲观基准候选组合（{base_h_s}）作代表展示；其余候选的维度区间与否决状态见本节 CL3 表格及 JSON 的 `cl3_range.candidates`。",
                  "", "### CL3 时辰未知区间评估", "",
                  f"- **展示规则**：{cl3.get('display_text')}",
                  f"- **下限档（最悲观）**：{cl3.get('base_grade')}（{cl3.get('base_name')}），候选时辰 {base_h_s}",
                  f"- **上限档（最乐观）**：{cl3.get('ceiling_grade')}（{cl3.get('ceiling_name')}），候选时辰 {ceil_h_s}",
                  f"- **受时辰影响维度（按 9 个候选实测区间归类）**：固定展示：{'、'.join(aff.get('fixed') or [])}；随时辰变化（另行标明）：{'、'.join(aff.get('affected') or [])}。",
                  f"- **保护性判断**：{cl3.get('protective_note', '')}",
                  f"- **口径**：{cl3.get('note')}"]
        dr = cl3.get("dimension_ranges") or {}
        if dr:
            lines.append("")
            lines += _table(["维度", "候选取值区间", "是否固定", "展示处理"],
                            [[f"{k} {v.get('name', '')}", f"{v.get('min')}—{v.get('max')}", "固定" if v.get("fixed") else "随时辰变化",
                              "固定值展示" if v.get("fixed") else "区间/逐候选标注（不预设）"] for k, v in dr.items()])
        vu = cl3.get("v_uncertainty") or {}
        if vu:
            lines.append("")
            def _v_label(vid, v):
                nm = v.get("name") or ""
                if not nm or nm == vid:
                    nm = (v_items.get(vid) or {}).get("name") or ""
                return f"{vid} {nm}".strip()
            lines += _table(["否决/封顶项", "时辰未知下的状态", "候选触发数", "依据"],
                            [[_v_label(vid, v), v.get("status"), f"{v.get('triggered_count')}/{v.get('total')}", v.get("detail", "")] for vid, v in vu.items()])
    lines.append("")

    # =====================================================================
    # 3 核心利益宫关系（D1、D4）
    # =====================================================================
    lines += ["## 3 核心利益宫关系（D1、D4）", "", "### 双方命盘摘要", ""]
    for tag, p in (("A", pa), ("B", pb)):
        lines.append(f"- **{tag} · {p.get('name')}**：四柱 {' '.join(p.get('pillars') or [])}；日主 {p.get('day_master')}（{p.get('day_element')}）；{p.get('wangshuai_tag')}；喜用 {'/'.join(p.get('yongshen') or [])}；忌神 {'/'.join(p.get('jishen') or [])}；十神占比 " +
                     "、".join(f"{k}{v:.2f}" for k, v in (p.get("ten_god_shares") or {}).items()))
        lines.append(f"  - L1 盘面标签：{'；'.join(f"{x.get('id')} {x.get('tag')}" for x in (l1.get(tag) or [])) or '—'}")
    lines += ["", "### D1 日主关系 / D4 刑冲合害", ""]
    for k in ("D1", "D4"):
        d = c_dims.get(k) or {}
        lines.append(f"- **{k} {d.get('name')}**：{d.get('score')} 分｜{d.get('label') or d.get('subtype')}｜{d.get('detail')}")
    d4 = c_dims.get("D4") or {}
    for pair in (d4.get("pairs") or []):
        if pair.get("relations"):
            lines.append(f"  - {pair['pair']}（{pair['chars']}，权重 {pair['weight']}）：" +
                         "；".join(f"{r['type']}({r['chars']}) {r['adjusted']:+.1f}{('·' + r['flag']) if r.get('flag') else ''}" for r in pair["relations"]) +
                         f" → {pair['points']:+.1f}")
    lines += _perspective_lines(result, "core_interest")
    # V1/V4 related
    v_lines = []
    for vid in ("V1", "V4"):
        it = v_items.get(vid)
        if it and (it.get("triggered") or vid == "V4"):
            v_lines.append(f"- **{vid} {it.get('name')}**：{'触发' if it.get('triggered') else '未触发'}｜{it.get('detail')}" + (f"｜状态：{it.get('status')}；生命周期：{it.get('lifecycle')}；四条款：{'通过' if it.get('clauses_ok') else '未通过'}" if vid == "V4" else "") +
                           (f"｜条款摘要：{it.get('clause_summary') or it.get('clause_doc') or '未提供'}" if vid == "V4" else ""))
            if vid == "V4" and it.get("lifecycle_note"):
                v_lines.append(f"  - {it['lifecycle_note']}")
    if v_lines:
        lines.append("")
        lines += v_lines
    lines.append("")

    # =====================================================================
    # 4 权责结构（D2、D7）
    # =====================================================================
    lines += ["## 4 权责结构（D2、D7）", ""]
    d2, d7 = c_dims.get("D2") or {}, r_dims.get("D7") or {}
    lines.append(f"- **D2 {d2.get('name')}**：{d2.get('score')} 分｜{d2.get('label')}｜{d2.get('detail')}｜治理建议：{_strip_advice_prefix(d2.get('governance')) or '—'}")
    d7_detail = str(d7.get('detail') or "")
    d7_mods = d7.get('modifiers') or []
    d7_tail = "" if (d7_mods and "修正：" in d7_detail) else f"｜修正：{_fmt_mods(d7_mods)}"
    lines.append(f"- **D7 {d7.get('name')}**：{d7.get('score')} 分｜{d7.get('subtype')}｜{d7_detail}{d7_tail}")
    # V2/V5
    for vid in ("V2", "V5"):
        it = v_items.get(vid)
        if it:
            lines.append(f"- **{vid} {it.get('name')}**：{'触发' if it.get('triggered') else '未触发'}｜{it.get('detail')}" +
                         (f"｜已声明缓解：{'是' if it.get('mitigations') else '否'}" if it.get("triggered") else ""))
    lines += _perspective_lines(result, "power")
    lines.append("")

    # =====================================================================
    # 5 利益结构（D6、D8）
    # =====================================================================
    lines += ["## 5 利益结构（R 三维明细 · D6、D8）", ""]
    for k in ("D6", "D8"):
        d = r_dims.get(k) or {}
        detail = str(d.get('detail') or "")
        mods = d.get('modifiers') or []
        tail = "" if (mods and "修正：" in detail) else f"｜修正：{_fmt_mods(mods)}"
        lines.append(f"- **{k} {d.get('name')}**：{d.get('score')} 分｜{d.get('subtype')}｜{detail}{tail}")
    it = v_items.get("V6")
    if it:
        lines.append(f"- **V6 {it.get('name')}**：{'触发' if it.get('triggered') else '未触发'}｜{it.get('detail')}" +
                     (f"｜已声明缓解：{'是' if it.get('mitigations') else '否'}" if it.get("triggered") else ""))
    lines += _perspective_lines(result, "benefit")
    lines.append("")

    # =====================================================================
    # 6 结构与资源互补（D3、D9a）
    # =====================================================================
    lines += ["## 6 结构与资源互补（C 六维明细）", ""]
    lines += _table(["维度", "得分", "标签/子型", "明细"],
                    [[f"{k} {c_dims[k].get('name')}", c_dims[k].get("score"), c_dims[k].get("label") or c_dims[k].get("subtype"), c_dims[k].get("detail")]
                     for k in ("D1", "D2", "D3", "D4", "D5", "D9a") if k in c_dims])
    lines.append("")
    d3, d9 = c_dims.get("D3") or {}, c_dims.get("D9a") or {}
    lines.append(f"- **D3 五行供需**：{d3.get('subtype', '—')}｜{d3.get('score')} 分｜c(B→A)={d3.get('c_BA'):+.4f}；c(A→B)={d3.get('c_AB'):+.4f}；Index={d3.get('index'):+.4f}（<50 触发 D3 惩罚）")
    if d3.get("plain"):
        lines.append(f"  - 解读：{d3['plain']}")
    if d3.get("formula"):
        lines.append(f"  - 口径：{d3['formula']}")
    views = d3.get("views") or {}
    for key, src, dst in (("B_to_A", "B", "A"), ("A_to_B", "A", "B")):
        v = views.get(key) or {}
        if v:
            ytxt = "、".join(v.get("yongshen") or []) or "—"
            diff = round(float(v.get("favored_excess") or 0.0) * 100)
            tilt = f"偏多 {diff} 个百分点" if diff > 0 else (f"偏少 {abs(diff)} 个百分点" if diff < 0 else "持平")
            jtxt = ""
            if v.get("jishen"):
                jdiff = round(float(v.get("jishen_excess") or 0.0) * 100)
                jt = f"偏多 {jdiff} 个百分点" if jdiff > 0 else (f"偏少 {abs(jdiff)} 个百分点" if jdiff < 0 else "持平")
                jtxt = f"；忌神 {'、'.join(v['jishen'])} 合计 {round(float(v.get('jishen_share') or 0)*100)}%（基准 {round(float(v.get('jishen_baseline') or 0)*100)}%，{jt}）"
            lines.append(f"  - **{dst} 视角（{src}→{dst}）**：{dst} 喜用 {ytxt}；{src} 在该组五行上合计 {round(float(v.get('favored_share') or 0)*100)}%（中性基准 {round(float(v.get('favored_baseline') or 0)*100)}%，{tilt}）{jtxt}；c={float(v.get('c') or 0):+.4f}")
    lines.append(f"- **D9a 六向互补**：互补 {len(d9.get('complement') or [])} 项（{'、'.join(d9.get('complement') or []) or '无'}）；缺口 {len(d9.get('gap') or [])} 项（{'、'.join(d9.get('gap') or []) or '无'}）；重叠 {len(d9.get('overlap') or [])} 项（{'、'.join(d9.get('overlap') or []) or '无'}）")
    lines.append("")
    # 五维结构
    lines += ["### 五维结构有效值（含试算口径）", ""]
    lines += _table(["字段", "输入状态", "有效值（试算）", "取证口径"],
                    [[f"{K.STRUCTURE_FIELD_CN[f]}（{f}）", (st.get("input_status") or {}).get(f, "—"),
                      vals.get(f) or "—", (st.get("effective_basis") or {}).get(f) or "—"] for f in K.STRUCTURE_FIELDS])
    tpl_match = _TEMPLATE_MATCH_CN.get(tmpl.get("match"), tmpl.get("match") or "—")
    boost_dims = "、".join((tmpl.get("boost") or {}).keys()) or "无"
    w_all = result.get("weights") or {}
    lines += ["", f"- **模板匹配**：{tmpl.get('template') or '未命中'}（{tpl_match}，命中 {tmpl.get('hits', 0)}/3 维）｜{tmpl.get('note')}｜权重上调维度：{boost_dims}",
              f"- **C 维权重（基点，合计 10000）**：{_fmt_weight_map(w_all.get('C'))}",
              f"- **R 维权重（基点，合计 10000）**：{_fmt_weight_map(w_all.get('R'))}"]
    lines += _perspective_lines(result, "complement")
    lines.append("")

    # =====================================================================
    # 7 现实能力覆盖（K）
    # =====================================================================
    lines += ["## 7 现实能力覆盖（K 能力覆盖）", ""]
    lines += _table(["能力项", "权重", "A 分", "B 分", "A 举证", "B 举证", "有效性", "分类"],
                    [[i["item"], i["weight"], i["A"] if i["A"] is not None else "未填", i["B"] if i["B"] is not None else "未填",
                      "有" if i["evidenceA"] else "无", "有" if i["evidenceB"] else "无", i["status"], i["class"]] for i in (kc.get("items") or [])])
    lines += ["",
              f"- **覆盖率 cov**：{_k_metric(kc, 'cov')}；**缺口度 q**：{_k_metric(kc, 'q')}；**互补度 comp**：{_k_metric(kc, 'comp')}；**等级**：{kc.get('level')}（K_Cap={kc.get('cap') or '无'}）",
              f"- **判定说明**：{kc.get('reason')}",
              f"- **分桶**：互补={('、'.join((kc.get('buckets') or {}).get('互补') or []) or '无')}；重叠={('、'.join((kc.get('buckets') or {}).get('重叠') or []) or '无')}；缺口={('、'.join((kc.get('buckets') or {}).get('缺口') or []) or '无')}；未计入（中间/无效/未填）={('、'.join((kc.get('buckets') or {}).get('无效或未填') or []) or '无')}"]
    if kc.get("level") == "K3":
        miss = "、".join((kc.get("buckets") or {}).get("缺口") or []) or "高缺口能力项"
        lines.append(f"- **能力缺口（K3 强制）**：{miss} 存在缺口或覆盖不足；应外部补位（招聘/外聘/顾问）或降低该环节业务权重后重评。")
    uncounted = [i for i in (kc.get("items") or []) if not i.get("counted")]
    if uncounted:
        unc_txt = "、".join(f"{i['item']}（{i.get('status', '未计入')}）" for i in uncounted)
        if kc.get("level") == "待核验":
            lines.append(f"- **待核验必写**：未计入项：{unc_txt}。先补齐双方评分与行为举证，不把未核验项直接当作缺口或优势。")
        else:
            lines.append(f"- **未计入项（不参与当前等级 {kc.get('level')} 的覆盖率/缺口度/互补度计算）**：{unc_txt}；如需纳入判断，需补齐为有效项（≥4 分并附举证）。")
    overlap_items = (kc.get("buckets") or {}).get("重叠") or []
    division_txt = vals.get("division") or "未填"
    if overlap_items:
        if division_txt == "对等":
            lines.append(f"- **角色争夺提示**：双方在 {('、'.join(overlap_items))} 上均强且职责分工为“对等”，职责/授权重叠时触发角色争夺提示，需明确唯一负责人。")
        else:
            lines.append(f"- **重叠标注**：双方在 {('、'.join(overlap_items))} 上均强；当前职责分工为“{division_txt}”，仅在职责/授权重叠时提示角色争夺。")
    if kc.get("one_sided_incomplete"):
        lines.append(f"- **数据不完整**：能力数据仅一方填写，未启用 K 封顶豁免；建议双方分别完成打分与举证。")
    lines += _perspective_lines(result, "capability")
    lines += _six_rows_lines(result)
    lines.append("")

    # =====================================================================
    # 8 商业情境适配（模板 / P_adj / 计算链）
    # =====================================================================
    lines += ["## 8 商业情境适配（模板、P_adj、计算链）", "",
              f"- **项目类型**：{K.K_PROJECT_NAMES.get(st.get('project_type'), st.get('project_type'))}（{st.get('project_type')}）",
              f"- **结构模板**：{tmpl.get('template') or '未命中'}（{tmpl.get('note')}）"]
    if padj.get("matched"):
        for m in padj["matched"]:
            lines.append(f"- **P_adj {m['id']}**：{m['delta']:+.1f} 分｜{m['why']}")
    else:
        lines.append(f"- **P_adj**：未命中规则（修正 0 分）")
    lines.append(f"- **P_adj 合计**：{padj.get('delta', 0):+.1f}（上限 ±{K.P_ADJ_MAX:g}）")
    # G
    lines += ["", "### G 结构修正标记", ""]
    if result.get("g_flags"):
        lines += _table(["规则", "条件", "维度", "分组", "状态", "来源与说明"],
                        [[g["id"], g["trigger"], "/".join(g["dims"]), g["group"], g["status"], g["detail"]] for g in result["g_flags"]])
        lines.append("")
        lines.append("> G001—G007 修正值待定，触发即记账，不计入 R 维总分。")
    else:
        lines.append("- 未触发 G 结构修正标记。")
    # V summary
    lines += ["", "### V 否决与封顶约束", ""]
    lines += _table(["编号", "名称", "触发", "强制缓解条件", "状态/详情", "效果"],
                    [[vid, (v_items.get(vid) or {}).get("name"), "是" if (v_items.get(vid) or {}).get("triggered") else "否",
                      (v_items.get(vid) or {}).get("condition", "—"), (v_items.get(vid) or {}).get("detail", ""),
                      (v_items.get(vid) or {}).get("effect", "")] for vid in ("V1", "V2", "V4", "V5", "V6")])
    lines.append("")
    v3 = vres.get("V3_timing") or {}
    lines.append(f"- **V3 启动时点风险提示**：{v3.get('detail')}")
    cap_src_s = "、".join(f"{c.get('id')}→{c.get('cap')}" for c in (vres.get("cap_sources") or [])) or "无"
    lines.append(f"- **V_Cap 汇总**：{vres.get('V_Cap') or '无'}；来源：{cap_src_s}｜{vres.get('note')}")
    # Calculation chain
    lines += ["", "### 档位计算链", ""]
    _grade_note = grading.get("note", "")
    if _grade_note == "档位按未舍入值判定，展示保留一位小数":
        _grade_note = "—"
    lines += _table(["步骤", "公式/结果", "说明"],
                    [["C 加权", f"{grading.get('C_weighted')}", "Σ C 维权重×得分 / 10000"],
                     ["D3 惩罚", f"{grading.get('D3_penalty')}", "k×max(0,50−D3)，k=" + str(grading.get("k"))],
                     ["C_pen", f"{grading.get('C_pen')}", "C_weighted − D3 惩罚"],
                     ["P_adj", f"{grading.get('P_adj')}", "项目/结构情境修正"],
                     ["C_adj", f"{grading.get('C_adj')}（{grading.get('C_band')}）", "clamp(C_pen+P_adj, 0, 100)"],
                     ["R_final", f"{grading.get('R')}（{grading.get('R_band')}）", "R 三维加权"],
                     ["矩阵档位", f"{grading.get('matrix_grade')}", "C 区间 × R 区间"],
                     ["K 封顶后", f"{grading.get('after_k_grade')}", f"K_Cap={grading.get('K_Cap') or '无'}"],
                     ["V 封顶后", f"{grading.get('final_grade')}（{grading.get('final_name')}）", f"V_Cap={grading.get('V_Cap') or '无'}"],
                     ["说明", "档位按未舍入值判定，展示保留一位小数", _grade_note]])
    lines.append("")

    # =====================================================================
    # 9 合作压力日历与事件-压力叠加
    # =====================================================================
    lines += ["## 9 合作压力日历与事件-压力叠加提示（V3 时间提示）", ""]
    if tl.get("start_year_out_of_window"):
        lines.append(f"- **窗口提示**：{tl.get('extend_hint')}")
    win = tl.get("window") or {}
    tsum = tl.get("summary") or {}
    counts = tsum.get("nine_state_counts") or {}
    counts_s = "、".join(f"{k} {v} 年" for k, v in counts.items()) or "—"
    key_ev = tsum.get("key_event_years") or []
    key_s = "；".join(f"{k['year']} {k.get('display_class')}/{k.get('nine_state')}" + (f"({'、'.join(k.get('events') or [])})" if k.get("events") else "") for k in key_ev) or "无"
    ft_years = "、".join(str(y) for y in (tl.get("future_three") or [])) or "—"
    year_nums = [y.get("year") for y in (tl.get("years") or []) if y.get("year") is not None]
    shown_start = min(year_nums) if year_nums else win.get("start")
    lines += [f"- **窗口**：{shown_start}—{win.get('end')}（分析窗口 {win.get('start')}—{win.get('end')}；含历史回溯 {tl.get('historical_lookback', 0)} 年 + 未来 10 年 + 扩展 {win.get('extended_years', 0)} 年）；未来三年：{ft_years}",
              f"- **九态统计（分析窗口内）**：{counts_s}；**同向率**：{float(tsum.get('sync_ratio', 0)):.1%}（{tsum.get('sync_ratio_note', '仅派生描述，不参与判定')}）；**最长连续同步承压**：{tsum.get('longest_consecutive_sync_pressure', 0)} 年（{tsum.get('double_decline_note', '')}）",
              f"- **关键事件年**：{key_s}",
              f"- **口径**：{tl.get('formula_note', '状态/风险仅为流年观察，不判断事件可行性')}", ""]
    highlights = _timeline_highlights(result)
    if highlights:
        lines.append("**压力日历要点（2—4 条）**")
        lines.append("")
        for h in highlights:
            lines.append(f"- {h}")
        lines.append("")
    if tl.get("years"):
        lines += _table(["年份", "区间", "流年", "A 大运/状态", "B 大运/状态", "四态展示", "九态（保留方向）", "风险分", "等级", "主要信号"],
                        [[y["year"], y.get("phase", ""), y.get("gz", ""),
                          f"{y.get('dayun_A') or '—'}/{y.get('state_A', '')}", f"{y.get('dayun_B') or '—'}/{y.get('state_B', '')}",
                          y.get("display_class", ""), y.get("nine_state", ""), f"{y.get('risk', 0):.1f}", y.get("risk_level", ""),
                          "、".join(f"{s['id']}({s.get('detail', '')})" for s in (y.get("signals") or []))] for y in tl["years"]])
        lines.append("")
    ov = result.get("event_overlays") or {}
    lines += ["### 事件-压力叠加提示", "", f"> {ov.get('header') or '事件-压力叠加提示：本表只描述叠加提示，不判断事件可行性（不做成败预测）。'}", ""]
    if ov.get("rows"):
        lines += _table(["年份", "事件", "状态", "提示"],
                        [[r["year"], r["event"], r.get("display_class", ""), r.get("note", "")] for r in ov["rows"]])
    else:
        lines.append("- 计划事件为空或未落入当前窗口。")
    lines.append("")
    lines.append(f"- **V3（时间提示，不改档位）**：{v3.get('detail')}")
    lines.append("")

    # =====================================================================
    # 10 条款清单
    # =====================================================================
    clauses = build_clauses(result) if grading else []
    lines += ["## 10 条款清单（编号、优先级、可协商区间）", ""]
    lines += _table(["编号", "优先级", "触发依据", "条款内容", "可协商区间"],
                    [[c["id"], c["priority"], c["basis"], c["text"], c["negotiable"]] for c in clauses])
    lines.append("")
    if grading and grading.get("final_grade") != "G1":
        lines += ["### 结构整改路径（针对当前结构安排的整改条件）", ""]
        lines += _remediation(result)
        lines.append("")

    # =====================================================================
    # 11 证据账本
    # =====================================================================
    lines += ["## 11 证据账本（四类证据分列）", "",
              "> 每条结论均携带 rule_id、规则版本、输入快照，并按「① 盘面事实 / ② 规则事实 / ③ 解释结论 / ④ 治理建议」四类分列；治理建议均为建议，以现实证据为准。", ""]
    ledger = result.get("evidence_ledger") or []
    lines.append(f"共 {len(ledger)} 条结论；网页版支持按类别筛选并展开查看四类证据，下方为逐条完整留档。")
    lines.append("")
    for e in ledger:
        f4 = e.get("four") or {}
        snap = e.get("input_snapshot") or {}
        pt = snap.get("project_type") or "—"
        pt_cn = K.K_PROJECT_NAMES.get(pt, "")
        project_txt = f"{pt} {pt_cn}".strip()
        snap_bits = [f"基准年 {snap.get('as_of_year', '—')}", project_txt,
                     f"模板 {snap.get('template', '—')}", f"置信度 {snap.get('cl', '—')}"]
        lines.append(f"### {e.get('id') or e.get('claim_id') or '证据'} · {e.get('claim') or e.get('claim_text', '')}")
        lines.append("")
        lines.append(f"- **规则 ID**：{e.get('rule_id', '—')}（v{e.get('rule_version', '—')}）")
        lines.append("- **输入快照**：" + " ｜ ".join(snap_bits))
        eff = snap.get("structure_effective") or {}
        if eff:
            struct_txt = "；".join(
                f"{K.STRUCTURE_FIELD_CN.get(k, k)}：{'—' if v is None else v}" for k, v in eff.items())
            lines.append(f"  - **五维结构**：{struct_txt}")
        lines.append(f"- **① 盘面事实**：{f4.get('panmian', '')}")
        lines.append(f"- **② 规则事实**：{f4.get('rule', '')}")
        lines.append(f"- **③ 解释结论**：{f4.get('interpretation', '')}")
        lines.append(f"- **④ 治理建议**：{_strip_advice_prefix(f4.get('advice'))}")
        lines.append("")

    # =====================================================================
    # 12 待澄清事项与事实异议
    # =====================================================================
    lines += ["## 12 待澄清事项与事实异议", ""]
    conflict = st.get("conflict") or {}
    pending_fields = [f for f, s in (st.get("input_status") or {}).items() if s == "描述冲突"]
    if status == "待澄清":
        d = conflict.get("detail") or {}
        f = (conflict.get("fields") or [""])[0]
        lines += [f"- **状态**：待澄清 → **不出档位**（15.6 四门槛全部满足）",
                  f"- **分歧字段**：{K.STRUCTURE_FIELD_CN.get(f, f)}（{f}）",
                  f"- **当事人 A 陈述**：{d.get('party_a_statement') or d.get('a') or '—'}",
                  f"- **当事人 B 陈述**：{d.get('party_b_statement') or d.get('b') or '—'}",
                  f"- **事实互斥**：{'是' if d.get('facts_mutually_exclusive') else '否'}",
                  f"- **凭证线索**：{'有' if d.get('evidence_clue') else '无'}" + (f"（类型：{d.get('evidence_type') or '未注明'}）" if d.get("evidence_clue") else ""),
                  f"- **需补充的凭证**：原始出资/转账凭证、签署协议或书面往来记录、工商登记信息、双方书面确认（至少一项可核对凭证）",
                  "- **处理流程**：补充凭证 → 双方重新确认五维输入 → 重新运行引擎；若仍无法达成一致，按 15.6 不出档位，转人工/法律复核。"]
    elif pending_fields:
        lines.append(f"- **存在未解决分歧字段**：{'、'.join(K.STRUCTURE_FIELD_CN.get(f, f) for f in pending_fields)}（未满足 15.6 单字段/双方陈述/事实互斥/凭证线索四门槛）")
        lines.append("- **处理**：结论基于单方陈述，已在有效值中按最不利取值试算并标注；请补证后重跑或更正输入。")
    else:
        lines.append("- 当前无待澄清事项，也无未解决的事实异议。")
    lines.append("- **事实异议通道**：如对盘面事实（出生日期/时辰/经度/历法）有异议，更正原始输入后重算；盘面解读可复核，但不得修改排盘原始事实。")
    lines += ["", "### 生成后共同复核流程（15.5 共同确认）", "",
              "1. 双方分别确认五维结构描述是否真实，与各自陈述是否一致。",
              "2. 双方核对风险事实（封顶、否决、条款触发依据）是否准确、是否遗漏重要事实。",
              "3. 逐条查看判断与证据来源（盘面事实 / 规则事实 / 解释结论 / 治理建议）以及规则版本与输入快照摘要。",
              "4. 标出可修改的结构项（重大事项清单、分红/退出/审批/竞业等治理约定）并共同确认修改方案。",
              "5. 修改后重新收集输入并重算，不沿用旧报告或修改盘面原始事实。"]
    lines.append("")

    # =====================================================================
    # 13 附录
    # =====================================================================
    lines += ["## 13 附录（参数版本、规则版本、免责）", ""]
    consent = result.get("consent")
    if isinstance(consent, dict):
        items = []
        for k, label in (("notices_confirmed", "4 项告知逐条确认"), ("party_a_authorized", "A 授权出生资料"),
                         ("party_b_authorized", "B 授权出生资料"), ("structure_confirmed_by_both", "双方确认结构描述"),
                         ("purpose_confirmed_by_both", "双方确认报告用途")):
            items.append(f"{label}：{'已完成' if consent.get(k) else '未确认'}")
        lines.append("- **生成前告知/授权记录**：" + "；".join(items) + "（用户声明，系统不验证授权真实性；出资方不得代另一方授权）")
    else:
        lines.append("- **生成前告知/授权记录**：未随输入提供（程序化调用）；网页版默认已勾选 4 项告知与 A/B 双方授权，可一键取消全选或逐项调整；系统不验证授权真实性，出资方不得代另一方授权。")
    lines += ["- **版本登记**：" + f"引擎 v{meta.get('engine_version', '—')}｜规则 v{meta.get('rule_version', '—')}｜规格 {meta.get('spec_version', '—')}｜PRD {meta.get('prd_version', '—')}｜输入快照指纹 `{meta.get('input_digest_sha256', '—')}`",
              f"- **报告内容指纹（digest）**：`{result.get('digest_sha256', '—')}`",
              "- **能力边界与免责**：",
              "  1. 本报告是关系结构测量工具，不是成功率预测，不判断事件可行性，不构成投资、法律、税务或心理诊疗建议。",
              "  2. 三轴维度（命理倾向 / 现实结构 / 时间状态）不可通约；不计算单一总分，也不对个人做价值评级、排序或筛选。",
              "  3. 命理部分来自 bazixiyong（排盘/喜用）与 lunar_python（大运），规则阈值存在 v0.1 工程近似；请以现实证据、专业法律与财务意见为准。",
              "  4. 系统只保证 V4 的“已填写/已核验”两项；“已签署/已执行”为用户上传或后续跟踪状态，系统无法验证，不影响档位。",
              "  5. 任一当事人可拒绝授权或停止评估；已生成报告不构成对未授权方的评价。",
              "", "### 参数登记（17.1）", ""]
    lines += _table(["参数 ID", "名称", "当前值", "设定依据", "证据等级", "敏感度", "校准状态", "状态"],
                    [[p["id"], p["name"], p["value"], p.get("basis", ""), p.get("evidence_level", ""),
                      p.get("sensitivity", ""), p.get("calibration_status", ""), p.get("status", "")] for p in (result.get("param_registry") or [])])
    lines.append("")
    return "\n".join(lines)


def _pending_birth_text(p: dict) -> str:
    b = p.get("birth") or {}
    cal = b.get("calendar") or "公历"
    if b.get("y") and b.get("m") and b.get("d"):
        date_txt = f"{cal} {b.get('y')}-{int(b.get('m')):02d}-{int(b.get('d')):02d}"
    else:
        date_txt = "出生日期未填"
    if b.get("h") is not None:
        date_txt += f" {int(b['h']):02d}:{int(b.get('minute') or 0):02d}"
    else:
        date_txt += " 时辰未填"
    place = b.get("city") or b.get("province") or "未填城市"
    return f"{date_txt}，{place}"


def _render_pending_and_tail(result: dict, lines: list[str]) -> str:
    """待澄清状态：仍输出输入快照、待澄清清单与附录，但不出档位。"""
    meta = result.get("meta") or {}
    raw = meta.get("input_snapshot") or {}
    persons = result.get("persons") or {}
    st = result.get("structure") or {}
    conflict = result.get("conflict") or {}
    d = conflict.get("detail") or {}
    f = (conflict.get("fields") or [""])[0]
    project_type = raw.get("project_type") or "P1"
    project_name = K.K_PROJECT_NAMES.get(project_type, project_type)
    consent = result.get("consent")
    consent_items = []
    if isinstance(consent, dict):
        for k, label in (("notices_confirmed", "4 项告知逐条确认"), ("party_a_authorized", "A 授权出生资料"),
                         ("party_b_authorized", "B 授权出生资料"), ("structure_confirmed_by_both", "双方确认结构描述"),
                         ("purpose_confirmed_by_both", "双方确认报告用途")):
            consent_items.append(f"{label}：{'已完成' if consent.get(k) else '未确认'}")
    consent_txt = "；".join(consent_items) if consent_items else "未随输入提供（程序化调用；系统不验证授权真实性）"
    lines += ["## 2 输入摘要与置信度", "",
              f"- **分析基准年**：{raw.get('as_of_year', '—')}；**项目类型**：{project_name}（{project_type}）；**置信度**：{result.get('cl', '—')}",
              f"- **说明**：待澄清状态下不出档位，不计算 C/R/K/V 与时间轴，待补证后重算。", ""]
    for tag, p in (("A", persons.get("A") or {}), ("B", persons.get("B") or {})):
        sex_cn = "男" if p.get("sex") == "male" else ("女" if p.get("sex") == "female" else "性别未填")
        if p.get("pillars"):
            lines.append(f"- **{tag} · {p.get('name')}**：{sex_cn}；{_pending_birth_text(p)}；四柱 {' '.join(p.get('pillars') or [])}；{p.get('wangshuai_tag', '')}；喜用 {'/'.join(p.get('yongshen') or [])}")
        else:
            lines.append(f"- **{tag} · {p.get('name')}**：{sex_cn}；{_pending_birth_text(p)}；出生时辰未知（CL3），待澄清状态暂不排盘、不出档位")
    lines += ["", "## 12 待澄清事项与事实异议", "",
              f"- **状态**：待澄清 → **不出档位**（15.6 四门槛全部满足）",
              f"- **分歧字段**：{K.STRUCTURE_FIELD_CN.get(f, f)}（{f}）",
              f"- **当事人 A 陈述**：{d.get('party_a_statement') or d.get('a') or '—'}",
              f"- **当事人 B 陈述**：{d.get('party_b_statement') or d.get('b') or '—'}",
              f"- **事实互斥**：{'是' if d.get('facts_mutually_exclusive') else '否'}",
              f"- **凭证线索**：{'有' if d.get('evidence_clue') else '无'}" + (f"（类型：{d.get('evidence_type') or '未注明'}）" if d.get("evidence_clue") else ""),
              "- **需补充的凭证**：原始出资/转账凭证、签署协议或书面往来记录、工商登记信息、双方书面确认（至少一项可核对凭证）",
              "- **处理流程**：补充凭证 → 双方重新确认五维输入 → 重新运行引擎；仍无法一致则不出档位。",
              "", "## 13 附录（参数版本、规则版本、免责）", "",
              f"- **生成前告知/授权记录**：{consent_txt}（出资方不得代另一方授权）",
              f"- **版本登记**：引擎 v{meta.get('engine_version', '—')}｜规则 v{meta.get('rule_version', '—')}｜规格 {meta.get('spec_version', '—')}｜PRD {meta.get('prd_version', '—')}",
              f"- **输入快照指纹**：`{meta.get('input_digest_sha256', '—')}`",
              f"- **报告内容指纹（digest）**：`{result.get('digest_sha256', '—')}`",
              "- **免责**：本报告是关系结构测量工具，不是成功率预测，不构成投资、法律或税务意见。",
              ""]
    return "\n".join(lines)


# ===========================================================================
# 初筛模式报告（初识期八字预览，intro-1.2）
# ===========================================================================
def _intro_ev_table(result: dict) -> list[str]:
    rows = []
    for e in (result.get("evidence_ledger") or []):
        f4 = e.get("four") or {}
        rows.append([e.get("id", "—"), e.get("claim", "—"), f4.get("panmian", "—"),
                     f4.get("rule", "—"), f4.get("interpretation", "—"), f4.get("advice", "—")])
    if not rows:
        return []
    return _table(["编号", "结论", "① 盘面事实", "② 规则事实", "③ 解释结论", "④ 行动建议"], rows)


def _intro_profile_lines(tag: str, p: dict) -> list[str]:
    lines: list[str] = []
    lines += [f"### {tag} · {p.get('name', '未命名')}", "",
              f"- **一句话画像**：{p.get('summary', '—')}",
              f"- **角色倾向**：{p.get('role_hint', '—')}",
              f"- **十神占比**：比劫 {p.get('ten_god_shares', {}).get('比劫', 0):.0%} ｜ 食伤 {p.get('ten_god_shares', {}).get('食伤', 0):.0%} ｜ 财 {p.get('ten_god_shares', {}).get('财', 0):.0%} ｜ 官杀 {p.get('ten_god_shares', {}).get('官杀', 0):.0%} ｜ 印 {p.get('ten_god_shares', {}).get('印', 0):.0%}"]
    if p.get("strengths"):
        lines.append("- **优势 / 承载力信号**：")
        for s in p["strengths"]:
            lines.append(f"  - **{s['title']}**：{s['detail']}")
    if p.get("risks"):
        lines.append("- **风险 / 磨合提示**（盘面信号，仅用于现实核验，非人格定性）：")
        for s in p["risks"]:
            lines.append(f"  - **{s['title']}**：{s['detail']}" + (f" → 核验动作：{s['verify']}" if s.get("verify") else ""))
    if p.get("traits"):
        lines.append("- **相处与磨合提示**：")
        for s in p["traits"]:
            lines.append(f"  - **{s['title']}**：{s['detail']}" + (f" → {s['verify']}" if s.get("verify") else ""))
    if p.get("behavior") and p["behavior"].get("items"):
        bh = p["behavior"]
        lines.append("- **行为倾向假设**（命理线索，不做人品/信用/可靠性结论）：")
        lines.append(f"  - 概要：{bh.get('summary', '—')}")
        for item in bh["items"]:
            lines.append(
                f"  - **{item['category']}｜{item['label']}**：{item['evidence']}"
                f" → 核验：{item['caution']}"
            )
    if p.get("window_signals"):
        lines.append("- **当前大运提示**：")
        for s in p["window_signals"]:
            lines.append(f"  - {s['title']}：{s['detail']}")
    if p.get("verify_items"):
        lines.append("- **现实核验清单**：")
        for v in p["verify_items"]:
            lines.append(f"  - {v}")
    lines.append("")
    return lines


_CL_LABEL = {
    "CL1": ("高", "出生时间与地点精确，且不在节气 / 时辰边界附近"),
    "CL2": ("中", "时间精确但接近时辰边界，或出生地按城市推定；核心结论可用，边界敏感项需复核"),
    "CL3": ("低", "出生时辰未知；按候选时辰给区间或保守端，涉时柱结论需补时辰后再看"),
    "CL4": ("不可用", "关键出生信息缺失或冲突，暂不出具报告"),
}


def _cl_display(cl: str) -> str:
    label, meaning = _CL_LABEL.get(cl, ("未知", "置信度未标注"))
    return f"**{label} · {cl or '—'}**（{meaning}）"


def render_intro_markdown(result: dict) -> str:
    """初筛模式 Markdown 报告：轻量、可读、带行动建议与现实核验清单。"""
    meta = result.get("meta") or {}
    if not result.get("ok"):
        reason_txt = str(result.get("reason", ""))
        if "缺失" in reason_txt:
            hint = "> 初筛需要双方完整的出生日期（年/月/日）。补齐后重新提交即可。"
        else:
            hint = "> 请按「原因」修正输入后重新提交（年/月/日、时辰 0—23、分钟 0—59、分析基准年 1900—2200 的整数）。"
        return "\n".join([
            "# 初识期八字初筛报告", "", "## 1 初筛结论", "",
            f"- **状态**：{result.get('status', '拒出报告')}（{result.get('code', '')}）",
            f"- **原因**：{reason_txt}", "", hint,
        ])

    raw = meta.get("input_snapshot") or {}
    pa = result["single_profiles"]["A"]
    pb = result["single_profiles"]["B"]
    sc = result["score"]
    rel = result["relationship"]
    month = result["month_chassis"]
    win = result["window"]
    sym = result["symmetry"]
    cl3 = result.get("cl3_range") if result.get("cl") == "CL3" else None

    lines: list[str] = ["# 初识期八字初筛报告", ""]

    # 1 初筛结论
    lines += ["## 1 初筛结论", ""]
    pos = sc.get("position") or {}
    pos_txt = ""
    if pos.get("band") and pos.get("percentile") is not None:
        pos_txt = f"；参考水位 **{pos['band']}**（{pos.get('label', '')}，约高于 {pos['percentile']:.0f}% 的参考组合）"
    lines += [f"- **初筛倾向**：**{sc['level']} · {sc['title']}**（双人盘面倾向分 {sc['total']} / 100{pos_txt}）",
              f"- **行动层**：{sc['level_name']}",
              f"- **建议**：{sc['action']}"]
    if cl3:
        lines.append(f"- **时辰未知区间（CL3）**：{cl3['display_text']}；以下盘面亮点 / 风险 / 双人维度均按保守端候选时辰盘面展示")
    pairs = result.get("highlight_pairs") or []
    if pairs:
        def _cell(x: dict) -> str:
            tag = "（非强项）" if x.get("fallback") else ""
            return f"{tag}**{x['title']}** — {x['detail']}"
        lines += ["", "**盘面亮点 / 可借力点（双方对照）**", ""]
        lines += _table([f"A · {pa['name']}", f"B · {pb['name']}"],
                        [[_cell(hp["a"]), _cell(hp["b"])] for hp in pairs])
        for h in (result.get("shared_highlights") or []):
            lines.append(f"- {h}")
    elif result.get("highlights"):
        lines += ["", "**盘面亮点 / 可借力点**", ""]
        for h in result["highlights"]:
            lines.append(f"- {h}")
    if result.get("cautions"):
        lines += ["", "**需要重点核验 / 留意**", ""]
        for c in result["cautions"]:
            lines.append(f"- {c}")
    lines += ["", "**倾向分构成（各模块 0—100）**", ""]
    lines += _table(["模块", "得分", "权重", "贡献", "说明"],
                    [[v["name"], f"{v['score']:.1f}", f"{v['weight']:.0%}" if v["weight"] else "不计分",
                      f"{v['contribution']:.2f}" if v["weight"] else "—", v["detail"]]
                     for v in sc["breakdown"].values()])
    lines += [
        "",
        f"> **读表说明**：置信度 {_cl_display(result.get('cl', ''))}。倾向分只比较这组两人在八字盘面上的互补 / 张力信号，**不是合作成功率，也不是任何一方的个人评分**；不排名、不淘汰备选。参考水位来自固定种子的随机构造样本（N={pos.get('n', '—')}），是工程参照，不是人群统计。",
        "",
    ]

    # 2 双方命盘摘要
    lines += ["## 2 双方命盘摘要", ""]
    cl3_sides = list((cl3 or {}).get("unknown_sides") or [])
    rows = []
    for tag, p in (("A", pa), ("B", pb)):
        ptxt = " ".join(p["pillars"]) + ("（时柱按候选时辰暂列）" if tag in cl3_sides else "")
        rows.append([tag, p["name"], ptxt, f"{p['day_master']}{p['day_element']}",
                     p["wangshuai_tag"] or "—", f"{p['geju'] or '—'}（{p['ge_status'] or '未定'}）",
                     "/".join(p["yongshen"]) or "—", "/".join(p["jishen"]) or "—"])
    lines += _table(["", "姓名", "四柱（年 月 日 时）", "日主", "旺衰", "格局", "喜用", "忌神"], rows)
    lines += ["", f"- **取用口径**：旺衰 / 喜用 / 忌神 / 格局来自 bazixiyong（bazi_core）；大运由 lunar_python 推排。",
              f"- **分析基准年**：{meta.get('as_of_year', '—')}；**初筛版本**：{meta.get('intro_version', K.INTRO_VERSION)}。"]
    if cl3:
        bh = cl3.get("base_hours") or {}
        unk_names = cl3.get("unknown_names") or cl3_sides
        side_txt = "、".join(f"{t}（{unk_names[i]}，{int(bh.get(t, 0)):02d}:00 候选）"
                            for i, t in enumerate(cl3_sides) if t in bh)
        lines.append(
            f"- **时辰未知（CL3）**：{side_txt or '至少一方'} 的出生时辰未知，上表时柱及涉时柱项按**保守端候选时辰**暂列；"
            f"全量候选为辰 08:00 / 午 12:00 / 戌 20:00，分数区间见第 1 章。补出生时辰后可收窄；结果 JSON 的出生信息保留原始录入（时辰仍为空）。")
    pt = raw.get("project_type") or ""
    if pt:
        lines.append(f"- **项目方向（仅展示，不参与打分）**：{K.PROJECT_TYPE_NAMES.get(pt, pt)}")
    note_txt = (raw.get("note") or "").strip()
    if note_txt:
        lines.append(f"- **合作方向 / 角色备注（用户填写，仅展示）**：{note_txt}")
    lines.append("")

    # 3 单人盘画像
    lines += ["## 3 单人盘画像与核验提示", "",
              "> 单人盘画像用于回答两件事：这个人本身有哪些可借力的优势、合作前必须核验哪些风险点。所有风险均为“盘面信号 + 现实核验动作”，不做人格或道德定性。", ""]
    lines += _intro_profile_lines("A", pa)
    lines += _intro_profile_lines("B", pb)

    # 4 月令协作底盘
    lines += ["## 4 月令协作底盘（合伙核心）", "",
              f"- **结论**：**{month['subtype']}**（{month['score']:.1f} 分）",
              f"- **通俗解读**：{month.get('plain') or month['detail']}",
              f"- **天干五合检查**：{month.get('month_stem_relation_note') or f'月干关系为「{month.get("month_stem_relation", "无")}」，无五合（五合代表默契 / 绑定与牵制并存的信号，不直接判吉）；日主关系 D1 已检查日主五合（合中带克，保留喜忌方向）。'}",
              f"- **月干十神**：B 月干对 A 为 {month['month_stem_tg']['B月干对A']}；A 月干对 B 为 {month['month_stem_tg']['A月干对B']}",
              f"- **计算明细**：{month['detail']}",
              f"- **口径说明**：{month['note']}", ""]

    # 5 双人结构匹配
    lines += ["## 5 双人结构匹配（日主 / 五行 / 六向 / 刑冲）", ""]
    lines += _table(["维度", "结论", "得分", "盘面事实"],
                    [[rel["D1"]["name"], rel["D1"]["subtype"], f"{rel['D1']['score']:.1f}", rel["D1"]["detail"]],
                     [rel["D3"]["name"], rel["D3"]["subtype"], f"{rel['D3']['score']:.1f}", rel["D3"].get("plain") or rel["D3"]["detail"]],
                     [rel["D9a"]["name"], rel["D9a"]["subtype"], f"{rel['D9a']['score']:.1f}", rel["D9a"]["detail"]],
                     [rel["D4"]["name"], rel["D4"]["subtype"], f"{rel['D4']['score']:.1f}", rel["D4"]["detail"]],
                     [rel["D2"]["name"] + "（仅角色标签）", rel["D2"]["subtype"], "不计分", rel["D2"]["detail"]]])
    groups = rel["D9a"].get("groups") or {}
    lines += ["", f"- **六向互补**：{'、'.join(groups.get('互补') or []) or '无'}",
              f"- **共同缺口**：{'、'.join(groups.get('缺口') or []) or '无'}",
              f"- **重叠项**：{'、'.join(groups.get('重叠') or []) or '无'}",
              f"- **十神权力角色提示**：{rel['D2']['subtype']} — {rel['D2'].get('governance', '')}", ""]

    # 6 大运流年窗口
    lines += ["## 6 大运流年窗口（未来 3 年）", "",
              f"- **结论**：**{win['label']}**（{win['score']:.1f} 分）｜{win['summary']}",
              f"- **建议**：{win['advice']}", ""]
    wrows = []
    for r in win["years"]:
        wrows.append([r["year"], r["ganzhi"],
                      f"{r.get('dayun_A') or '—'} / {r['state_A']}",
                      f"{r.get('dayun_B') or '—'} / {r['state_B']}", r["combined"],
                      "；".join(r.get("notes") or []) or "—"])
    lines += _table(["年份", "流年", "A 大运 / 状态", "B 大运 / 状态", "双人组合", "提示"], wrows)
    lines += ["", f"> {win['note']}", ""]

    # 7 双视角对照
    lines += ["## 7 双视角对照（A 看 B / B 看 A）", ""]
    lines += _table(["维度", f"A 视角（看 {pb['name']}）", f"B 视角（看 {pa['name']}）"],
                    [[r["name"], r["a"], r["b"]] for r in sym["rows"]])
    lines += ["", f"- **{sym['a_view']}**", "", f"- **{sym['b_view']}**", ""]

    # 8 行动清单
    ap = result["action_plan"]
    lines += ["## 8 行动清单与现实核验", "", f"- **行动层**：{ap['headline']}", "", "**建议步骤**", ""]
    for i, s in enumerate(ap["steps"], 1):
        lines.append(f"{i}. {s}")
    lines += ["", "**现实核验清单**", ""]
    for v in ap["verify"]:
        lines.append(f"- {v}")
    lines.append("")

    # 9 证据账本
    lines += ["## 9 证据账本", "",
              "共 %d 条；每条拆成「① 盘面事实 / ② 规则事实 / ③ 解释结论 / ④ 行动建议」。网页版支持按类别筛选并展开查看。" % len(result.get("evidence_ledger") or []), ""]
    lines += _intro_ev_table(result)
    lines.append("")

    # 10 边界声明与版本
    lines += ["## 10 边界声明与版本", ""]
    for d in (result.get("disclaimers") or []):
        lines.append(f"- {d}")
    consent = result.get("consent")
    if isinstance(consent, dict):
        consent_txt = "；".join(f"{label}：{'已确认' if consent.get(k) else '未确认'}" for k, label in
                                (("notices_confirmed", "3 项初筛告知"), ("party_a_authorized", "A 授权出生资料"),
                                 ("party_b_authorized", "B 授权出生资料")))
        lines.append(f"- **初筛前确认记录**：{consent_txt}")
    else:
        lines.append("- **初筛前确认记录**：未随输入提供（程序化调用）")
    for n in (result.get("notes") or []):
        lines.append(f"- **说明**：{n}")
    lines += ["", f"- **版本登记**：引擎 v{meta.get('engine_version', '—')}｜初筛口径 {meta.get('intro_version', K.INTRO_VERSION)}｜规格 {meta.get('spec_version', '—')}｜输入快照指纹 `{meta.get('input_digest_sha256', '—')}`",
              f"- **报告内容指纹（digest）**：`{result.get('digest_sha256', '—')}`", ""]
    lines += ["### 参数登记（初筛模式）", ""]
    lines += _table(["参数 ID", "名称", "当前值", "设定依据", "校准状态"],
                    [[p["id"], p["name"], p["value"], p.get("basis", ""), p.get("calibration_status", "")]
                     for p in (result.get("param_registry") or [])])
    lines.append("")
    return "\n".join(lines)


_ROLE_DIRECTION_CN = {"complementary": "互补线索", "neutral": "中性观察", "tension": "张力线索"}
_ROLE_STRENGTH_CN = {"weak": "弱", "med": "中", "medium": "中", "high": "高", "low": "低", "strong": "强"}
_ROLE_STATUS_CN = {"sufficient": "线索较充分", "partial": "部分线索", "insufficient": "信息不足，结论不稳定", "uncovered": "暂无足够信号"}
_ROLE_DIMENSION_EXTRA_NAMES = {
    "division_topic": "分工互补议题",
    "guidance_style": "指导/传授线索",
    "insight_style": "认知交流风格",
    "element_topic": "五行供需议题",
    "interaction_style": "互动风格线索",
    "interaction_risk": "单人盘互动线索",
}


def _role_dimension_map(role: str | None) -> dict[str, str]:
    names: dict[str, str] = {}
    prof = ROLE_PROFILES.get(role or "")
    if prof:
        for dim in prof.get("dimensions", []):
            names[dim["key"]] = dim["name"]
    names.update(_ROLE_DIMENSION_EXTRA_NAMES)
    return names


_ROLE_B_DIMENSION_NAMES = {
    "boundary_topic": "沟通与边界线索",
    "month_rhythm": "互动节奏线索",
    "friction": "摩擦话题",
    "element_topic": "五行供需议题",
}


def _role_dimension_name(dim: str | None, names: dict[str, str], tier: str | None) -> str:
    if not dim:
        return "—"
    if tier == "B":
        # B 类只用中性、非评价性的维度名；未知维度统一回退为“边界线索”
        return _ROLE_B_DIMENSION_NAMES.get(dim, "边界线索")
    if dim in names:
        return names[dim]
    return "互动线索"


def _role_signal_rows(direction: dict, dim_map: dict[str, str], tier: str | None) -> list[list[str]]:
    rows = []
    for s in direction.get("signals") or []:
        rows.append([
            _ROLE_DIRECTION_CN.get(s.get("direction"), s.get("direction", "—")),
            _ROLE_STRENGTH_CN.get(s.get("strength"), s.get("strength", "—")),
            _role_dimension_name(s.get("dimension"), dim_map, tier),
            s.get("title", "—"),
            s.get("detail", "—"),
            s.get("verification", "—"),
        ])
    return rows


def _role_auth_text(auth: dict | None) -> str:
    auth = auth if isinstance(auth, dict) else {}
    a, b = bool(auth.get("a_authorized")), bool(auth.get("b_authorized"))
    if a and b:
        return "双方均已授权"
    if a or b:
        yes, no = ("A", "B") if a else ("B", "A")
        return f"仅 {yes} 已授权（{no} 未授权：不生成 {no} 盘面画像、关系线索与窗口结果）"
    return "双方均未授权（不生成任何盘面画像、关系线索与窗口结果）"


def _role_behavior_lines(tag: str, p: dict) -> list[str]:
    bh = (p.get("profile") or {}).get("behavior")
    if not bh or not bh.get("items"):
        return []
    lines = [f"### {tag} 行为倾向假设", "",
             f"- 概要：{bh.get('summary', '—')}",
             "- 口径：命理线索，不做人品、信用、现实能力或可靠性结论；现实判断以履历、成果、反馈、履约记录和试岗试互动为准。", ""]
    for item in bh["items"]:
        lines.append(f"- **{item['category']}｜{item['label']}**：{item['evidence']} → 核验：{item['caution']}")
    lines.append("")
    return lines


def render_role_markdown(result: dict) -> str:
    """角色化关系观察 Markdown 报告（role-1.0）。章节按实际内容动态编号，信息不足时不出现空表与跳号。"""
    if not result.get("ok"):
        return "\n".join([
            "# 角色化关系观察报告", "", "## 1 状态", "",
            f"- **状态**：{result.get('status', '拒出报告')}（{result.get('code', '')}）",
            f"- **原因**：{result.get('reason', '')}", "",
            "> 请按原因修正输入后重新提交。",
        ])

    meta = result.get("meta") or {}
    role_id = result.get("role")
    role_label = result.get("role_label") or role_id
    tier = result.get("tier")
    subtype_label = result.get("subtype_label")
    dim_map = _role_dimension_map(role_id)
    title = f"{role_label}" + (f"（{subtype_label}）" if subtype_label else "")
    blocks: list[tuple[str, list[str]]] = []

    # 1 角色互动速览：先给结论 / 互动倾向分 / 喜用供需 / 对称亮点；长说明与边界压到章末灰色引文
    nature = ("传统命理视角的互动节奏假设与待核验问题，不是适配评分、成功率预测或个人评级；"
              "不评估候选人 / 服务者的能力、人品、可靠性与照料能力。" if tier == "B"
              else "传统命理视角的关系互动线索与待核验问题，不是适配评分、成功率预测或个人评级。")
    sc = result.get("score") if isinstance(result.get("score"), dict) else None
    sup = result.get("yongshen_supply") or {}
    s1 = ["- **角色**：" + title]
    if tier == "A" and sc:
        rpos = sc.get("position") or {}
        pos_txt = f" ｜ 参考 {rpos.get('band', '—')}（约高于 {float(rpos.get('percentile', 0)):.0f}% 参考组合）" if rpos.get("percentile") is not None else ""
        s1 += [f"- **互动倾向分**：{float(sc.get('total', 0)):.1f} / 100 ｜ {sc.get('band', '—')}{pos_txt}",
               f"- **一句话结论**：{sc.get('summary', '')}"]
    elif tier == "A" and result.get("score_suppressed"):
        s1.append("- **互动倾向分**：暂不出分（" + ("时辰未知（CL3），补时辰后再看完整盘面" if result.get("cl") == "CL3" else "信息不足") + "）")
    elif tier == "B":
        sig = result.get("signal_summary") or {}
        b_scored = bool(sc and not result.get("score_suppressed"))
        if b_scored:
            rpos = sc.get("position") or {}
            pos_txt = f" ｜ 参考 {rpos.get('band', '—')}（约高于 {float(rpos.get('percentile', 0)):.0f}% 参考组合）" if rpos.get("percentile") is not None else ""
            s1.append(f"- **互动倾向分**：{float(sc.get('total', 0)):.1f} / 100 ｜ {sc.get('band', '—')}{pos_txt}")
            s1.append(f"- **一句话结论**：{sc.get('summary', '')}")
        else:
            cl_note = "时辰未知（CL3），补时辰后再看完整盘面" if result.get("cl") == "CL3" else "信息不足 / 未授权"
            s1.append(f"- **互动倾向分**：暂不出分（{cl_note}）")
            if sig.get("one_liner"):
                s1.append(f"- **一句话结论**：{sig['one_liner']}")
        s1.append("- **观察定位**：" + ("B 类高敏观察 · 关系级初筛分，展示个人喜用 / 忌神，不生成个人画像" if b_scored
                                       else "B 类高敏观察 · 暂不出分"))
        rh = result.get("relationship_highlights") or {}
        comp_titles = [x.get("title", "") for x in (rh.get("complementary") or []) if x.get("title")]
        ten_titles = [x.get("title", "") for x in (rh.get("tension") or []) if x.get("title")]
        if comp_titles:
            s1.append("- **可借力处**：" + "；".join(comp_titles))
        if ten_titles:
            s1.append("- **需提前说清**：" + "；".join(ten_titles))
        s1.append(f"- **双向线索**：互补 {sig.get('complementary', 0)} · 中性 {sig.get('neutral', 0)} · 张力 {sig.get('tension', 0)}")

    if sup.get("available"):
        if sup.get("visible_personal"):
            y = sup.get("yongshen") or {}
            j = sup.get("jishen") or {}
            common = "、".join(sup.get("common_yongshen") or []) or "无交集"
            s1 += [f"- **喜用供需**：A 喜用 {'/'.join(y.get('A') or []) or '—'} ｜ A 忌神 {'/'.join(j.get('A') or []) or '—'} ｜ B 喜用 {'/'.join(y.get('B') or []) or '—'} ｜ B 忌神 {'/'.join(j.get('B') or []) or '—'} ｜ 共同喜用 {common}",
                   f"- **谁补给谁**：{sup['b_to_a']['text']}；{sup['a_to_b']['text']}（整体：{sup.get('quad', '—')}）"]
            if sup.get("plain"):
                s1.append(f"- **白话看供需**：{sup['plain']}")
        else:
            s1 += [f"- **五行供需**：{sup.get('quad', '—')}；{sup['b_to_a']['text']}；{sup['a_to_b']['text']}（仅作关系级方向线索）"]
            if sup.get("plain"):
                s1.append(f"- **白话看供需**：{sup['plain']}")
    elif result.get("cl") == "CL3":
        s1.append("- **喜用供需**：时辰未知，双方喜用与供需可能随时辰变化，补时辰后再看")

    hl = result.get("highlights")
    if tier == "A" and isinstance(hl, dict):
        for tag in ("A", "B"):
            item = hl.get(tag) or {}
            if item:
                s1.append(f"- **{tag}（{item.get('name', '')}）**：可借力点：{item['strength']['title']}；需留意：{item['risk']['title']}")

    rel_preview = result.get("relationship") or {}
    d9 = rel_preview.get("D9a") or {}
    if d9:
        groups = d9.get("groups") or {}
        def _g(name):
            items = groups.get(name) or []
            return f"{name} {len(items)} 项" + (f"（{'、'.join(items)}）" if items else "")
        s1.append("- **六向互补**：" + "；".join(_g(n) for n in ("互补", "缺口", "重叠")))

    win = result.get("window") or {}
    if win.get("label"):
        s1.append(f"- **大运流年**：{win.get('label', '—')} ｜ {win.get('summary', '')}")
    s1.append(f"- **证据状态**：{_ROLE_STATUS_CN.get(result.get('evidence_status'), result.get('evidence_status', 'uncovered'))} ｜ **置信度**：{result.get('cl') or '—'}")

    foot = [f"观察性质：{nature}", f"授权状态：{_role_auth_text(result.get('authorization'))}"]
    if sc:
        foot.append(f"互动倾向分口径：{sc.get('note', '')}")
    elif result.get("score_note"):
        foot.append(result["score_note"])
    for n in (result.get("notes") or []):
        foot.append(f"说明：{n}")
    s1 += ["", "> " + "｜".join(foot)]
    if tier == "B":
        s1 += ["", "> **人员选择声明**：人员选择应以资质、工作样本、履历、推荐人、试岗/试工和实际观察为准；"
                    "本报告不构成录用、辞退、托付或不托付结论，也不得作为拒绝、淘汰或不托付某人的依据。"]
    blocks.append(("角色互动速览", s1))

    # 2 双方命盘摘要（B 类高敏观察列姓名 / 四柱 / 日主 / 喜用 / 忌神，不展示旺衰与行为倾向）
    if result.get("persons"):
        rows = []
        for tag in ("A", "B"):
            p = result["persons"].get(tag, {})
            base_cols = [tag, p.get("name", "—"), " ".join(p.get("pillars") or []),
                         f"{p.get('day_master', '—')}{p.get('day_element', '')}"]
            if tier == "B":
                rows.append(base_cols + ["/".join(p.get("yongshen") or []) or "—",
                                         "/".join(p.get("jishen") or []) or "—"])
            else:
                rows.append(base_cols + [p.get("wangshuai_tag") or "—",
                                         "/".join(p.get("yongshen") or []) or "—",
                                         "/".join(p.get("jishen") or []) or "—"])
        cols = ["", "姓名", "四柱（年 月 日 时）", "日主"] + (["喜用", "忌神"] if tier == "B" else ["旺衰", "喜用", "忌神"])
        body = _table(cols, rows)
        if tier != "B":
            for tag in ("A", "B"):
                body += _role_behavior_lines(tag, result["persons"].get(tag, {}))
        blocks.append(("双方命盘摘要", body))

    # 3 双向互动线索 / 观察假设
    dirs = result.get("directions") or {}
    has_signals = any((d or {}).get("signals") for d in dirs.values())
    if has_signals:
        s3: list[str] = []
        for side in ("BA", "AB"):
            d = dirs.get(side) or {}
            if not d:
                continue
            s3 += [f"### {d.get('label', side)}", "",
                   f"- **证据状态**：{_ROLE_STATUS_CN.get(result.get('evidence_status'), result.get('evidence_status', '—'))}", ""]
            sig_rows = _role_signal_rows(d, dim_map, tier)
            if sig_rows:
                s3 += _table(["方向", "强度", "维度", "线索", "盘面/假设", "现实核验"], sig_rows)
            else:
                s3.append("- 暂无足够信号。")
            s3.append("")
        blocks.append(("观察假设与边界线索" if tier == "B" else "双向互动线索", s3))

    # 4 阶段节奏假设
    if result.get("hypotheses"):
        blocks.append(("阶段节奏假设", [f"- {h}" for h in result["hypotheses"]]))

    # 5 结构事实线索
    rel = result.get("relationship") or {}
    if rel:
        rel_rows = []
        for key in ("D1", "D2", "D3", "D4", "D9a", "month_chassis"):
            item = rel.get(key)
            if not item:
                continue
            rel_detail = item.get("plain") if key == "D3" and item.get("plain") else item.get("detail", "—")
            rel_rows.append([item.get("name", key), item.get("subtype") or item.get("label") or "—", rel_detail])
        if rel_rows:
            blocks.append(("结构事实线索", _table(["模块", "标签", "盘面事实"], rel_rows)))

    # 行动与相处建议：所有角色场景均给落地建议
    adv = result.get("action_advice") or {}
    if adv.get("items"):
        s_adv = [f"- **{it.get('topic', '建议')}**：{it.get('text', '')}" for it in adv["items"]]
        if adv.get("note"):
            s_adv += ["", f"> {adv['note']}"]
        blocks.append(("行动与相处建议", s_adv))

    # 6 大运流年窗口
    win = result.get("window") or {}
    if win and win.get("years"):
        s6 = [f"- **节奏提示**：{win.get('label', '—')}｜{win.get('summary', '')}"]
        if win.get("advice"):
            s6.append(f"- **节奏建议**：{win['advice']}")
        s6 += ["- **口径**：只观察互动节奏变化，不预测离职、留存、健康或成败。", ""]
        wrows = [[r["year"], r["ganzhi"], r.get("combined", "—"), "；".join(r.get("notes") or []) or "—"] for r in win.get("years") or []]
        s6 += _table(["年份", "流年", "双人组合", "节奏提示"], wrows)
        blocks.append(("大运流年窗口（未来 3 年）", s6))

    # 7 现实核验清单
    verify_lines = [f"- {v}" for v in (result.get("verification_checklist") or [])] or ["- （无）"]
    blocks.append(("现实核验清单", verify_lines))

    # 8 现实核验记录（用户填写，仅展示）
    rr = result.get("reality_record") or {}
    user_note = rr.get("user_note") or "（未填写）"
    user_note = " / ".join(x.strip() for x in user_note.replace("\r", "\n").split("\n") if x.strip()) or "（未填写）"
    blocks.append(("现实核验记录（用户填写，仅展示）", [
        f"- **现实背景备注**：{user_note}",
        f"- **口径**：{rr.get('note') or '现实背景备注独立留存，不参与命理计算。'}",
        "- **现实核验方向**：履历与资质、作品/工作样本、推荐人与背调、试岗/试工或真实沟通观察、书面约定。",
    ]))

    # 9 证据账本
    ledger = result.get("evidence_ledger") or []
    if ledger:
        ev_rows = [[e["id"], e["claim"], e["panmian"], e["rule"], e["hypothesis"], e["verification"]] for e in ledger]
        s9 = [f"共 {len(ledger)} 条；每条拆成盘面事实、规则事实、关系假设与核验动作。", ""]
        s9 += _table(["编号", "线索", "盘面事实", "规则", "关系假设", "核验动作"], ev_rows)
        blocks.append(("证据账本", s9))

    # 10 边界声明与版本
    s_last = [f"- {d}" for d in (result.get("disclaimers") or [])]
    s_last += ["",
               f"- **版本登记**：引擎 v{meta.get('engine_version', '—')}｜角色口径 {meta.get('role_version', K.ROLE_VERSION)}｜规格 {meta.get('spec_version', '—')}｜输入快照指纹 `{meta.get('input_digest_sha256', '—')}`",
               f"- **报告内容指纹（digest）**：`{result.get('digest_sha256', '—')}`"]
    blocks.append(("边界声明与版本", s_last))

    lines = ["# 角色化关系观察报告", ""]
    for n, (sec_title, body) in enumerate(blocks, 1):
        while body and body[-1] == "":
            body = body[:-1]
        lines += [f"## {n} {sec_title}", ""] + body + [""]
    return "\n".join(lines).rstrip() + "\n"


# ===========================================================================
# 婚恋合盘模式（marriage-2.1，规格 v1.5）报告：双人合盘 couple / 我的婚姻底色 self
# ===========================================================================
from .marriage_profiles import (  # noqa: E402
    FOCUS_LABELS, MARRIAGE_PARAM_REGISTRY, MARRIAGE_RULE_REGISTRY, STAGE_ADVICE,
)


def _contra_lines(dim: dict) -> list[str]:
    contra = dim.get("contradicting_signals") or []
    if not contra:
        return []
    return ["- **并存 / 反向信号**：" + "；".join(str(x.get("summary", x)) for x in contra)]


def _marriage_diff_lines(result: dict) -> list[str]:
    diff = result.get("cl3_supplement_diff")
    if not isinstance(diff, dict):
        return []
    out = ["### 补时辰差异（对比上次 CL3 结果，不静默覆盖）", "",
           f"- **摘要**：{diff.get('summary', '—')}"]
    for item in diff.get("kept") or []:
        out.append(f"- **保持不变**｜{item.get('label', item.get('id'))}：{item.get('value', '—')}")
    for item in diff.get("added") or []:
        out.append(f"- **新增**｜{item.get('label', item.get('id'))}：{item.get('value', '—')}")
    for item in diff.get("changed") or []:
        rule_txt = f"；规则：{item['rule_id']}" if item.get("rule_id") else ""
        out.append(f"- **已更新**｜{item.get('label', item.get('id'))}：{item.get('before', '—')} → {item.get('after', '—')}"
                   f"（{item.get('reason', '请复核')}{rule_txt}）")
    for item in diff.get("removed") or []:
        out.append(f"- **已撤回**｜{item.get('label', item.get('id'))}：{item.get('before', '—')}（{item.get('reason', '—')}）")
    if diff.get("note"):
        out.append(f"- **说明**：{diff['note']}")
    out.append("")
    return out


def _marriage_rule_table() -> list[str]:
    rows = [[r["rule_id"], r["effective_version"], "true" if r.get("calculation_enabled") else "false",
             "、".join(r.get("input_deps") or []) or "—", "、".join(r.get("parameters") or []) or "—"]
            for r in MARRIAGE_RULE_REGISTRY]
    return _table(["rule_id", "effective_version", "calculation_enabled", "input_deps", "parameters"], rows)


def _marriage_ev_table(result: dict) -> list[str]:
    rows = []
    for e in (result.get("evidence_ledger") or []):
        f4 = e.get("four") or {}
        interp = str(f4.get("interpretation", "—"))
        lim = "；".join(e.get("limitations") or [])
        if lim:
            interp += "（限制：" + lim + "）"
        adv = str(f4.get("advice", "")).strip()
        if adv:
            interp += " 建议：" + adv
        contra = "；".join(str(x.get("summary", x)) for x in (e.get("contradicting_signals") or [])) or "无"
        status_bits = [
            str(e.get("evidence_status", "—")),
            str(e.get("certainty_scope", "—")),
            str(e.get("validation_level", "—")),
        ]
        src_ids = e.get("source_signal_ids") or []
        if src_ids:
            status_bits.append("来源：" + "、".join(str(x) for x in src_ids))
        rows.append([
            e.get("id", "—"),
            f"{e.get('layer', '—')} / {e.get('claim_type', '—')}",
            e.get("claim", "—"),
            f4.get("panmian", "—"),
            f4.get("rule", "—"),
            interp,
            contra,
            "｜".join(status_bits),
        ])
    if not rows:
        return []
    return _table(["编号", "层级 / claim_type", "结论", "① 盘面事实", "② 规则事实", "③ 解释、限制与建议", "④ 反向信号",
                   "证据状态｜适用范围｜验证级别｜来源"], rows)


def _marriage_consent_text(result: dict) -> str:
    snap = (result.get("meta") or {}).get("input_snapshot") or {}
    consent = snap.get("consent")
    if not isinstance(consent, dict):
        return "未随输入提供（程序化调用）；本模式不需要对方单独授权"
    items = consent.get("notice_items") or []
    ok = bool(consent.get("notices_confirmed"))
    cnt = f"（{sum(1 for x in items if x)}/{len(items)} 项）" if items else ""
    return f"边界告知：{'已确认' if ok else '未确认'}{cnt}；本模式不需要对方单独授权"


def _marriage_param_table() -> list[str]:
    return _table(["参数 ID", "名称", "当前值", "设定依据", "校准状态"],
                  [[p["id"], p["name"], p["value"], p.get("basis", ""), p.get("calibration_status", "")]
                   for p in MARRIAGE_PARAM_REGISTRY])


def _marriage_behavior_lines(p: dict, tag: str) -> list[str]:
    bh = (p or {}).get("behavior") or {}
    if not bh:
        return []
    lines = [f"### {tag} · 相处倾向假设", "",
             f"- 概要：{bh.get('summary', '—')}",
             "- 口径：" + (bh.get("disclaimer") or "传统命理视角的相处倾向假设，不证明人品、忠诚度、现实能力或可靠性；现实判断以相处观察、过往经历、关系反馈与独立核验为准。"), ""]
    items = bh.get("items") or []
    if not items:
        lines.append("- 暂未形成足够的相处倾向线索，可结合日常相处与现实经历继续观察。")
    for item in items:
        lines.append(f"- **{item['category']}｜{item['label']}**：{item['evidence']} → 核验：{item['caution']}")
    lines.append("")
    return lines


def _marriage_birth_input_text(p: dict) -> str:
    """把婚恋输入的出生信息转成可读的一行输入摘要（不参与计算）。"""
    p = p if isinstance(p, dict) else {}
    b = p.get("birth") if isinstance(p.get("birth"), dict) else {}
    cal_raw = str(b.get("calendar") or "solar").strip().lower()
    cal = "农历" if cal_raw in ("lunar", "农历") else "公历"
    date_s = "出生日期未填"
    try:
        if b.get("y") is not None and b.get("m") is not None and b.get("d") is not None:
            date_s = f"{cal} {int(b['y']):04d}-{int(b['m']):02d}-{int(b['d']):02d}"
    except (TypeError, ValueError):
        pass
    h = b.get("h")
    minute = b.get("minute", b.get("min", 0))
    if h is None or str(h).strip() == "":
        time_s = "时辰未填"
    else:
        try:
            time_s = f"{int(h):02d}:{int(minute or 0):02d}"
        except (TypeError, ValueError):
            time_s = "时辰未填"
    place = b.get("lon_city") or b.get("city") or b.get("province") or "出生地未填"
    lon = b.get("lon")
    if isinstance(lon, (int, float)):
        place += f"（{float(lon):.2f}°E）"
    if b.get("lon_assumed"):
        place += "·" + ("城市推定" if b.get("lon_level") == "city" else "省会粗校正")
    ts = "开启" if b.get("truesun") else "关闭"
    return f"{date_s} {time_s}｜{place}｜真太阳时：{ts}"


def _marriage_input_lines(result: dict) -> list[str]:
    """婚恋报告第 2 章开头的可读输入摘要（关系设置 + 双方出生输入 + 备注）。"""
    meta = result.get("meta") or {}
    snap = meta.get("input_snapshot") or {}
    focus = result.get("focus") or {}
    focus_labels = [str(x) for x in (focus.get("labels") or []) if str(x).strip()]
    if not focus_labels:
        focus_labels = [str(x) for x in (snap.get("focus") or []) if str(x).strip()]
    stage = result.get("stage_label") or "—"
    rtype = result.get("rel_type_label") or "—"
    as_of = meta.get("as_of_year", snap.get("as_of_year", "—"))
    future_txt = "开启" if result.get("future_enabled") else "未开启"
    lines = ["### 输入摘要", "",
             f"- **关系阶段 / 类型**：{stage} · {rtype}；**分析基准年**：{as_of}",
             f"- **本次关注**：{'、'.join(focus_labels) if focus_labels else '未选择'}；**未来 5 年议题**：{future_txt}"]
    persons = result.get("persons") or {}
    tags = ["A", "B"] if result.get("entry") != "self" else ["A"]
    for tag in tags:
        p = persons.get(tag)
        if not isinstance(p, dict):
            continue
        sex = p.get("sex_label") or {"male": "男", "female": "女"}.get(p.get("sex") or "", "性别未填")
        lines.append(f"- **{tag} · {p.get('name', '—')}（{sex}）**：{_marriage_birth_input_text(p)}")
    note = str(result.get("note") or "").strip()
    if note:
        lines.append(f"- **备注（用户填写，仅展示，不参与计算）**：{note}")
    lines.append("")
    return lines


def _marriage_person_rows(result: dict) -> list[list[str]]:
    rows = []
    for tag in ("A", "B"):
        p = (result.get("persons") or {}).get(tag)
        if not p:
            continue
        ptxt = " ".join(p.get("pillars") or [])
        if p.get("hour_unknown"):
            ptxt += "（时辰未知：时柱不展示，旺衰 / 喜忌不计）"
        rows.append([tag, p.get("name", "—"), ptxt, f"{p.get('day_master', '')}{p.get('day_element', '')}",
                     p.get("day_branch", "—"), p.get("wangshuai_tag") or "—",
                     "/".join(p.get("yongshen") or []) or "—", "/".join(p.get("jishen") or []) or "—"])
    return rows


def _marriage_meta_lines(result: dict) -> list[str]:
    meta = result.get("meta") or {}
    calc = meta.get("calc_versions") or {}
    bh_version = (calc.get("behavior") or {}).get("version")
    bh_txt = f"｜相处倾向 {bh_version}" if bh_version else ""
    return [
        f"- **版本登记**：引擎 v{meta.get('engine_version', '—')}｜婚恋口径 {meta.get('marriage_version', K.MARRIAGE_VERSION)}｜算法规格 {meta.get('marriage_spec_version', K.MARRIAGE_SPEC_VERSION)}{bh_txt}｜输入快照指纹 `{meta.get('input_digest_sha256', '—')}`（可读输入摘要见第 2 章）",
        f"- **报告内容指纹（digest）**：`{result.get('digest_sha256', '—')}`",
    ]


_SELF_FOCUS_HINTS = {
    "compat": "第 3—5 章（夫妻宫 / 十神结构 / 伴侣星线索）",
    "conflict": "第 3、8 章（夫妻宫与相处建议 / 现实核验）",
    "timing": "第 6 章（未来 5 年关系议题观察）",
    "window": "第 6 章（未来 5 年关系议题观察）",
    "needs": "第 3、5 章（夫妻宫 / 伴侣星与吸引线索）",
    "self": "第 3、4 章（夫妻宫 / 十神结构）",
}


def _marriage_focus_line(result: dict) -> str | None:
    focus = result.get("focus") or {}
    hints = focus.get("hints") or []
    if not hints:
        return None
    is_self = result.get("entry") == "self"
    future_note = ""
    if result.get("cl") == "CL3":
        future_note = "（CL3 暂不评估）"
    elif not result.get("future_enabled"):
        future_note = "（本次未开启）"
    parts = []
    for h in hints:
        chap = _SELF_FOCUS_HINTS.get(h["key"], h["chapter"]) if is_self else h["chapter"]
        if h["key"] in ("timing", "window"):
            chap += future_note
        parts.append(f"{h['label']} → {chap}")
    return "- **本次关注**：" + "；".join(parts)


def render_marriage_markdown(result: dict) -> str:
    """婚恋合盘 Markdown：marriage-2.1（双人展示合盘倾向分，不设 A/B/C 档）。"""
    if not result.get("ok"):
        reason_txt = str(result.get("reason", ""))
        return "\n".join([
            "# 婚恋合盘报告", "", "## 1 合盘结论", "",
            f"- **状态**：{result.get('status', '拒出报告')}（{result.get('code', '')}）",
            f"- **原因**：{reason_txt}", "",
            "> 补齐/修正输入后重新提交即可。全部计算在浏览器本地完成，出生数据不会上传。", "",
        ])
    if result.get("entry") == "self":
        return _render_marriage_self(result)
    return _render_marriage_couple(result)


def _card_lines(result: dict) -> list[str]:
    card = result.get("observation_card") or {}
    out = ["**关系观察卡**", ""]
    clues = card.get("complementary") or []
    topics = card.get("topics") or []
    qs = card.get("questions") or []
    if clues:
        out.append("**可借力 / 互补线索**")
        out += [f"- {x}" for x in clues]
    else:
        out.append("- **互补线索**：" + (card.get("limited_text") or "当前可识别的线索有限。"))
    if topics:
        out += ["", "**待沟通议题**"] + [f"- {x}" for x in topics]
    else:
        out += ["", "- **待沟通议题**：当前未触发明确的结构性沟通议题，可按日常相处观察。"]
    if qs:
        out += ["", "**对话问题（共同讨论用）**"] + [f"{i}. {q}" for i, q in enumerate(qs, 1)]
    out.append("")
    return out


def _marriage_dim_pair_line(result: dict) -> str | None:
    """相对强项 / 优先磨合：只做五维内部排序，不做个人评价。"""
    dims = result.get("dimensions") or {}
    order = ("DAY", "SUPPLY", "TONE", "FRICTION", "MONTH_STRUCT")
    avail = [(k, dims.get(k) or {}) for k in order
             if (dims.get(k) or {}).get("available") and isinstance((dims.get(k) or {}).get("score"), (int, float))]
    if not avail:
        return None
    hi = max(avail, key=lambda x: float(x[1]["score"]))
    lo = min(avail, key=lambda x: float(x[1]["score"]))
    if hi[0] == lo[0]:
        return f"- **相对强项**：{hi[1].get('name', hi[0])} {float(hi[1]['score']):.1f}（{hi[1].get('zone_label') or hi[1].get('label', '—')}）"
    return (f"- **相对强项**：{hi[1].get('name', hi[0])} {float(hi[1]['score']):.1f}（{hi[1].get('zone_label') or hi[1].get('label', '—')}）"
            f"｜**优先磨合**：{lo[1].get('name', lo[0])} {float(lo[1]['score']):.1f}（{lo[1].get('zone_label') or lo[1].get('label', '—')}）")


def _marriage_cl_brief(cl: str) -> str:
    label = _CL_LABEL.get(cl, ("未知", ""))[0]
    return f"{label}（{cl or '—'}）"


def _render_marriage_couple(result: dict) -> str:
    meta = result.get("meta") or {}
    pa, pb = result["persons"]["A"], result["persons"]["B"]
    dims = result.get("dimensions") or {}
    rel = result.get("relationship") or {}
    stance = rel.get("TONE_TG") or {}
    sp = result["spouse_palaces"]
    stars = result.get("spouse_stars") or {}
    act = result.get("relationship_activity")
    cl3 = result.get("cl3") if result.get("cl") == "CL3" else None
    stars_on = bool(result.get("star_enabled"))
    day, supply, tone = dims.get("DAY") or {}, dims.get("SUPPLY") or {}, dims.get("TONE") or {}
    fr, month = dims.get("FRICTION") or {}, dims.get("MONTH_STRUCT") or {}

    lines: list[str] = ["# 婚恋合盘报告 · 双人合盘", ""]

    # 1 速览：先给结论，模型 / 置信度 / 免责信息收进章末灰色引文
    lines += ["## 1 合盘速览", ""]
    score = result.get("score") if isinstance(result.get("score"), dict) else {}
    if score.get("total") is not None:
        mpos = score.get("position") or {}
        pos_txt = f"；参考水位 **{mpos.get('band', '—')}**（约高于 {float(mpos.get('percentile', 0)):.0f}% 参考组合）" if mpos.get("percentile") is not None else ""
        lines.append(f"- **合盘倾向分**：**{float(score['total']):.1f} / 100** · {score.get('band', '—')}{pos_txt}")
        if score.get("summary"):
            lines.append(f"- **一句话结论**：{score['summary']}")
    elif cl3:
        lines.append("- **状态**：信息不足（时辰未知 · CL3）｜本次不出合盘倾向分")
    pair_line = _marriage_dim_pair_line(result)
    if pair_line:
        lines.append(pair_line)
    card = result.get("observation_card") or {}
    lines.append(f"- **关系观察卡**：互补线索 {len(card.get('complementary') or [])} 条 · 待沟通议题 {len(card.get('topics') or [])} 条 · 对话问题 {len(card.get('questions') or [])} 个")
    if result.get("future_enabled") and isinstance(act, dict):
        highs = [str(r.get("year")) for r in (act.get("years") or []) if r.get("level") == "高"]
        lines.append("- **未来 5 年议题**：" + ("高活跃年 " + "、".join(highs) if highs else "无高活跃年（详见第 9 章）"))
    lines.append("")
    lines += _card_lines(result)
    lines += _marriage_diff_lines(result)
    foot = [f"{meta.get('marriage_version', 'marriage-2.1')} · 五维盘面结构观察", f"置信度 {_marriage_cl_brief(result.get('cl', ''))}",
            f"关系阶段：{result.get('stage_label', '—')}", f"关系类型：{result.get('rel_type_label', '—')}"]
    focus_line = _marriage_focus_line(result)
    if focus_line:
        foot.append(focus_line.replace("- **本次关注**：", "本次关注："))
    if cl3:
        foot.append("时辰未知（CL3）不出综合指数，只展示日主 / 夫妻宫 / 月柱已知线索")
    if not result.get("future_enabled") and not cl3:
        foot.append("未来 5 年议题未开启")
    lines += ["> " + " · ".join(foot),
              "> 口径：合盘倾向分只作盘面结构初筛比较，不设 A/B/C 档，不是结婚成功率，也不判断去留；不评价任何人的人品、忠诚度或外貌。", ""]

    # 2 命盘
    lines += ["## 2 双方命盘摘要", ""]
    lines += _marriage_input_lines(result)
    lines += _table(["", "姓名", "四柱（年 月 日 时）", "日主", "日支（夫妻宫）", "旺衰", "喜用", "忌神"], _marriage_person_rows(result))
    lines += ["", f"- **算法规格**：{meta.get('marriage_spec_version', '—')}；**婚恋口径**：{meta.get('marriage_version', '—')}。"]
    if result.get("star_note"):
        lines.append(f"- **伴侣星**：{result['star_note']}")
    lines += _marriage_behavior_lines(pa, "A")
    lines += _marriage_behavior_lines(pb, "B")
    lines.append("")

    # 3 日主互动
    lines += ["## 3 日主互动基调（TONE）", ""]
    if not tone.get("available"):
        lines += ["> 当前不可用。", ""]
    else:
        if cl3:
            lines += [f"- **结论（定性）**：{tone['stem_relation']}（{tone.get('chars', '—')}）——CL3 仅展示日干结构关系，不展示内部数值。",
                      f"- **公式**：{tone['formula']}"]
        else:
            lines += [f"- **结论**：{tone['stem_relation']} · 分区 {tone.get('zone_label', '—')}（{tone['score']:.1f}）——{tone['detail']}",
                      f"- **公式**：{tone['formula']}"]
        lines += ["- **三层区分**：结构类型 = 五合 / 相生 / 同气 / 相克 / 相冲；传统解释方向由 L2 假设表达；78 / 70 / 60 / 42 / 36 是产品内部排序值（相克与中性分离、相冲更强），不是传统理论分或统计。",
                  f"- **天干相冲开关**：{'开启' if tone.get('chong_enabled') else '关闭（四组归相克）'}",
                  f"- **双向十神**：{stance.get('detail', '—')}",
                  f"  - A 看 B：{stance.get('A_sees_B', {}).get('ten_god', '—')}（{stance.get('A_sees_B', {}).get('keyword', '—')}）",
                  f"  - B 看 A：{stance.get('B_sees_A', {}).get('ten_god', '—')}（{stance.get('B_sees_A', {}).get('keyword', '—')}）",
                  "", "> 双向十神仅作互动角色假设，不表示任何一方就是这样的人。", ""]

    # 4 夫妻宫
    lines += ["## 4 夫妻宫互动（DAY）", ""]
    if not day.get("available"):
        lines += ["> 当前不可用。", ""]
    else:
        if cl3:
            lines += [f"- **结论（定性）**：{day['label']}——日支 {day['detail']}（CL3 不展示内部数值）",
                      f"- **公式**：{day['formula']}"]
        else:
            lines += [f"- **结论**：{day['label']} · 分区 {day.get('zone_label', '—')}（{day['score']:.1f}）——日支 {day['detail']}",
                      f"- **公式**：{day['formula']}"]
        lines += ["- **规则**：先穷举全部关系；完整三合 / 三刑需要三支齐全，只在跨盘结构叙事中检测，不进入 DAY 分。"]
        if day.get("relations"):
            if cl3:
                lines += _table(["关系"], [[r["type"]] for r in day["relations"]])
            else:
                lines += _table(["关系", "分量"], [[r["type"], f"{r['offset']:+g}"] for r in day["relations"]])
        if day.get("contradicting_signals"):
            lines += ["", "- **并存 / 反向信号**：" + "；".join(x["summary"] for x in day["contradicting_signals"])]
        lines.append("")
    for i, tag in enumerate(("A", "B"), 1):
        p = result["persons"][tag]
        s = sp[tag]
        hidden_txt = "、".join(f"{h['gan']}（{h['ten_god']}{'，本气' if h['is_main'] else ''}）" for h in s["hidden"])
        lines += [f"### 4.{i} {tag} · {p['name']} 的夫妻宫", "",
                  f"- **日支**：{s['day_branch']}；藏干：{hidden_txt}",
                  f"- **本气十神**：{s['main_ten_god']} → **{s['main_keyword']}**" + (f"（中余气兼见 {'、'.join(s['secondary'])}）" if s["secondary"] else ""),
                  f"- **亲密关系里的需要（假设）**：{s['main_need']}",
                  f"- **原局夫妻宫动静**：{s['own_relations_text']}",
                  f"- **现实核验**：{s['main_verify']}", ""]
    gp = rel.get("GLOBAL_PATTERNS") or []
    narr = rel.get("DAY_NARRATIVE") or {}
    if gp or narr:
        lines += ["### 4.3 组合叙事与跨盘结构补充（不计分）", ""]
        if narr:
            lines.append(f"- **日柱组合叙事标签**：{narr.get('label')}——{narr.get('detail')}")
        if cl3:
            lines.append("- **跨盘完整三合 / 三刑**：时辰未知，未做八支齐全检测（不以候选时辰替代；本项不计分）。")
        elif gp:
            lines.append("- **跨盘完整结构**：" + "；".join(f"{x['type']}（{x['group']}）" for x in gp))
        else:
            lines.append("- **跨盘完整三合 / 三刑**：未检测到三支齐全结构。")
        lines.append("")

    # 5 五行供需
    lines += ["## 5 五行供需（SUPPLY）", ""]
    if not supply.get("available") or cl3:
        lines += ["> 时辰未知：五行供需需要完整四柱与喜用 / 忌神，本报告暂不评估；补时辰后再看。", ""]
    else:
        lines += [f"- **结论**：{supply['subtype']} · 分区 {supply.get('zone_label', '—')}（{supply['score']:.1f}）",
                  f"- **公式**：{supply['formula']}",
                  f"- **盘面事实**：c(A→B)={supply['c_AB']:+.4f}（A 对 B），c(B→A)={supply['c_BA']:+.4f}（B 对 A），S={supply['S']:+.4f}。",
                  "- **范围**：W ∈ [0,1] 且 ΣW=1；P ∈ {+1,0,−1}；c ∈ [−1,+1]；SUPPLY ∈ [0,100]。",
                  "- **计算顺序**：先看目标方喜用 / 忌神是什么，再看来源方成熟五行能量（bazixiyong `wangshuai.climate_energy_raw` 归一化）在该组五行上相对每行 20% 中性基准是偏多还是偏少；中性五行不加减。"]
        views = supply.get("views") or {}
        for key, src, dst in (("B_to_A", "B", "A"), ("A_to_B", "A", "B")):
            v = views.get(key) or {}
            if not v:
                continue
            ytxt = "、".join(v.get("yongshen") or []) or "—"
            diff = round(float(v.get("favored_excess") or 0.0) * 100)
            tilt = f"偏多 {diff} 个百分点" if diff > 0 else (f"偏少 {abs(diff)} 个百分点" if diff < 0 else "持平")
            lines.append(f"- **{dst} 的供需视角（{src}→{dst}）**：{dst} 喜用 {ytxt}；{src} 在该组五行上合计 {round(float(v.get('favored_share') or 0)*100)}%（中性基准 {round(float(v.get('favored_baseline') or 0)*100)}%，{tilt}）；c({src}→{dst})={float(v.get('c') or 0):+.4f}")
            if v.get("jishen"):
                jdiff = round(float(v.get("jishen_excess") or 0.0) * 100)
                jt = f"偏多 {jdiff} 个百分点" if jdiff > 0 else (f"偏少 {abs(jdiff)} 个百分点" if jdiff < 0 else "持平")
                lines.append(f"  - {src} 在 {dst} 忌神（{'、'.join(v['jishen'])}）上合计 {round(float(v.get('jishen_share') or 0)*100)}%（基准 {round(float(v.get('jishen_baseline') or 0)*100)}%，{jt}）")
            rows = [[row["element"], f"{row['source_share']*100:.1f}%", row["target_stance"], f"{row['excess']*100:+.1f}pp"]
                    for row in (v.get("elements") or [])]
            lines += [""] + _table(["五行", f"{src} 能量占比", f"相对 {dst} 的立场", "相对 20% 基准"], rows) + [""]
        lines.append("- **原始能量占比（成熟模块 climate_energy_raw 归一）**：A " + "、".join(f"{e} {v:.2f}" for e, v in supply["W_A"].items())
                     + "；B " + "、".join(f"{e} {v:.2f}" for e, v in supply["W_B"].items()))
        lines += ["- **结论边界**：五行供需是本模型唯一读取喜用 / 忌神的维度；c 为归一化结构量，不代表现实事件概率。"]
        lines += _contra_lines(supply) + [""]

    # 6 外围摩擦
    lines += ["## 6 外围摩擦（FRICTION）", ""]
    if not fr.get("available") or cl3:
        lines += ["> 时辰未知：外围摩擦含时×时柱对，本报告暂不评估；补时辰后再看。", ""]
    else:
        lines += [f"- **结论**：{fr['label']} · 分区 {fr.get('zone_label', '—')}（{fr['score']:.1f}）",
                  f"- **公式**：{fr['formula']}",
                  "- **范围**：只算年×年（50%）与时×时（50%）两组同类柱相配；日干×日干归入第 3 章日主互动基调（TONE）、日支×日支归入第 4 章夫妻宫互动（DAY），月×月归入第 7 章月柱互助（MONTH_STRUCT），不重复计分；日×月 / 月×日交叉无直接经典依据，已移除。",
                  f"- **边界**：{fr['note']}", ""]
        rows = []
        for p in fr["pairs"]:
            rtxt = "、".join(f"{r['type']}{r['chars']}({r['offset']:+g})" for r in p["relations"])
            rows.append([p["pair"], p["chars"], f"{p['weight']:.0%}", rtxt, f"{p['offset']:+g}", p["topic"]])
        lines += _table(["柱对", "双方干支", "权重", "结构关系", "柱对净偏移", "对应观察议题（L2 假设）"], rows)
        lines += _contra_lines(fr)
        lines.append("")

    # 7 月柱互助
    lines += ["## 7 月柱互助（MONTH_STRUCT）", ""]
    if not month.get("available"):
        lines += ["> 当前不可用。", ""]
    elif cl3:
        mb_rels = "、".join(f"{r['type']}" for r in (month.get("month_branch_relations") or []))
        lines += [f"- **结论（定性）**：{month['label']}——月支结构：{mb_rels or '无明显关系'}；月干关系：{month.get('month_stem_relation', '—')}",
                  f"- **公式**：{month['formula']}",
                  f"- **边界说明**：{month['note']}",
                  "- **CL3 范围**：仅展示月干 / 月支结构关系，不展示内部数值，不含时柱。",
                  "- **解释范围**：月柱×月柱用于观察事业节奏、资源协作与家庭生活安排能否互相接上；属盘面结构假设，不代表现实事业能力、收入、晋升或必然旺夫 / 旺妻。", ""]
    else:
        mb_list = "、".join(f"{r['type']}（{r['offset']:+g}）" for r in (month.get("month_branch_relations") or []))
        lines += [f"- **结论**：{month['label']} · 分区 {month.get('zone_label', '—')}（{month['score']:.1f}）",
                  f"- **公式**：{month['formula']}",
                  f"- **盘面事实**：{month['detail']}",
                  f"- **月支完整关系清单**：{mb_list or '无明显关系'}；**月干关系**：{month.get('month_stem_relation', '—')}",
                  f"- **边界说明**：{month['note']}",
                  "- **解释范围**：月柱×月柱用于观察事业节奏、资源协作与家庭生活安排能否互相接上；属盘面结构假设，不代表现实事业能力、收入、晋升或必然旺夫 / 旺妻。"]
        lines += _contra_lines(month) + [""]

    # 8 各自底色
    lines += ["## 8 各自的婚姻底色（只写关系相关，不评价人品）", ""]
    for tag in ("A", "B"):
        p = result["persons"][tag]
        s = sp[tag]
        lines += [f"### {tag} · {p['name']}", "",
                  f"- **夫妻宫**：日支 {s['day_branch']}，本气 {s['main_ten_god']}（{s['main_keyword']}）。{s['main_need']}",
                  f"- **原局夫妻宫动静**：{s['own_relations_text']}。"]
        if cl3:
            lines.append("- **十神占比 / 伴侣星**：CL3 统一暂不展示（涉及完整四柱口径）；见第 4 章夫妻宫线索。")
        else:
            shares = p.get("ten_god_shares") or {}
            lines.append("- **十神占比**：" + " ｜ ".join(f"{k} {shares.get(k, 0):.0%}" for k in ("比劫", "食伤", "财", "官杀", "印")))
            star = stars.get(tag)
            if stars_on and star:
                lines.append(f"- **伴侣星（辅助，不计分）**：{star['summary']}")
            else:
                lines.append(f"- **伴侣星**：{result.get('star_note')}")
        lines.append(f"- **现实核验**：{s['main_verify']}")
        lines.append("")

    # 9 关系议题观察
    lines += ["## 9 未来 5 年关系议题观察（活跃度 + 双方同步度）", ""]
    if cl3:
        lines += ["> 时辰未知（CL3）：大运与完整四柱不可用，本报告暂不评估关系议题观察；补时辰后再看。", ""]
    elif act is None:
        lines += ["> 未开启大运 / 未来议题观察：本次输入未开启该项，不计算未来 5 年议题活跃度与双方同步度。如需查看，请在输入中设置 `rules.include_future: true`（网页版勾选“开启大运 / 未来 5 年议题观察”）。", ""]
    else:
        lines += [f"- **总结**：{act['summary']}",
                  "- **用途**：只表示该年夫妻宫被流年 / 大运结构性引动的数量与强度，以及双方是否同年被引动；不评分、不预测结婚或分手，不使用配偶星与喜忌计分。",
                  f"- **阈值**：低 ≤{act['thresholds']['low_max']}；中 {act['thresholds']['low_max'] + 1}—{act['thresholds']['medium_max']}；高 ≥{act['thresholds']['medium_max'] + 1}。", ""]
        rows = []
        for r in act["years"]:
            sig_a = "、".join(s["text"] for s in r["signals_A"]) or "—"
            sig_b = "、".join(s["text"] for s in r["signals_B"]) or "—"
            rows.append([r["year"], r["ganzhi"], f"{r['points_A']}｜{sig_a}", f"{r['points_B']}｜{sig_b}",
                         r["level"] + "活跃", r["sync_label"], "；".join(r["topics"])])
        lines += _table(["年份", "流年", "A 侧信号（点数）", "B 侧信号（点数）", "整体活跃度", "双方同步度", "观察议题"], rows)
        lines.append("")

    # 10 现实确认
    card = result.get("observation_card") or {}
    lines += ["## 10 现实确认问题（共同讨论，不测试对方）", ""]
    for i, q in enumerate(card.get("questions") or [], 1):
        lines.append(f"{i}. {q}")
    lines.append("")

    # 11 建议与核验
    lines += ["## 11 相处建议与核验清单", ""]
    lines.append(f"- **阶段提示**：{STAGE_ADVICE.get(result.get('stage'), '')}")
    lines += ["", "**建议（3—5 条，可执行）**", ""]
    for i, a in enumerate(result.get("advice") or [], 1):
        lines.append(f"{i}. {a}")
    lines += ["", "**现实核验清单**", ""]
    for v in result.get("verify") or []:
        lines.append(f"- {v}")
    lines.append("")

    # 12 方法与边界
    lines += ["## 12 方法与边界", ""]
    if score.get("weights"):
        w_names = {"DAY": "夫妻宫", "SUPPLY": "五行供需", "TONE": "日主互动",
                   "FRICTION": "外围摩擦", "MONTH_STRUCT": "月柱互助"}
        lines.append("- **五维权重**：" + " / ".join(
            f"{w_names.get(k, k)} {float(v):.0%}" for k, v in score["weights"].items()))
    for d in (result.get("disclaimers") or []):
        lines.append(f"- {d}")
    if result.get("cl_reasons"):
        lines.append("- **置信度说明**：" + "；".join(result["cl_reasons"]))
    lines.append(f"- **边界告知记录**：{_marriage_consent_text(result)}")
    for n in (result.get("notes") or []):
        lines.append(f"- **说明**：{n}")
    lines += _marriage_meta_lines(result)
    lines += ["", "### 参数登记（婚恋模式）", ""] + _marriage_param_table() + [""]
    lines += ["### 规则登记（effective_version / calculation_enabled / input_deps / parameters）", ""] + _marriage_rule_table() + [""]

    # 13 账本
    ledger = result.get("evidence_ledger") or []
    lines += ["## 13 附录：依据账本", "",
              f"共 {len(ledger)} 条；每条包含 layer / claim_type / 限制 / 反向信号 / 证据状态，网页版支持筛选查看。", ""]
    lines += _marriage_ev_table(result)
    lines.append("")
    return "\n".join(lines)


def _render_marriage_self(result: dict) -> str:
    meta = result.get("meta") or {}
    pa = result["persons"]["A"]
    prof = result["self_profile"]
    palace = prof["spouse_palace"]
    star = prof.get("spouse_star")
    shares = prof.get("share_signals") or []
    act = prof.get("activity")
    cl3 = result.get("cl3") if result.get("cl") == "CL3" else None

    lines: list[str] = ["# 我的婚姻底色 · 单人报告", ""]

    lines += ["## 1 婚姻底色速览", ""]
    lines.append("- **三个关键词**：" + " ｜ ".join(prof.get("keywords") or []))
    lines.append(f"- **关系底色**：{palace.get('main_keyword', '—')}（夫妻宫本气 {palace.get('main_ten_god', '—')}）")
    lines.append(f"- **相处吸引线索**：{prof.get('attraction', '—')}")
    if result.get("future_enabled") and isinstance(act, dict):
        highs = [str(r.get("year")) for r in (act.get("years") or []) if r.get("level") == "高"]
        lines.append("- **未来 5 年议题**：" + ("高活跃年 " + "、".join(highs) if highs else "无高活跃年（详见第 6 章）"))
    elif not cl3:
        lines.append("- **未来 5 年议题**：本次未开启")
    if cl3:
        lines.append("- **状态**：时辰未知（CL3）｜仅展示夫妻宫已知线索，十神占比 / 伴侣星 / 议题观察暂不评估")
    lines.append("")
    lines += _marriage_diff_lines(result)
    foot = ["我的婚姻底色 · 单人模式（不打分、不排名）", f"置信度 {_marriage_cl_brief(result.get('cl', ''))}",
            f"当前阶段：{result.get('stage_label', '—')}", f"关系类型：{result.get('rel_type_label', '—')}"]
    focus_line = _marriage_focus_line(result)
    if focus_line:
        foot.append(focus_line.replace("- **本次关注**：", "本次关注："))
    lines += ["> " + " · ".join(foot),
              "> 口径：传统文化视角的自我观察参考，不是科学预测，不判断结婚 / 离婚，也不描述具体对象的长相、职业或姓名。", ""]

    lines += ["## 2 我的命盘摘要", ""]
    lines += _marriage_input_lines(result)
    lines += _table(["", "姓名", "四柱（年 月 日 时）", "日主", "日支（夫妻宫）", "旺衰", "喜用", "忌神"], _marriage_person_rows(result))
    lines += ["", f"- **算法规格**：{meta.get('marriage_spec_version', '—')}；**婚恋口径**：{meta.get('marriage_version', '—')}。"]
    if result.get("star_note"):
        lines.append(f"- **伴侣星**：{result['star_note']}")
    lines += _marriage_behavior_lines(prof, "我的")
    lines.append("")

    hidden_txt = "、".join(f"{h['gan']}（{h['ten_god']}{'，本气' if h['is_main'] else ''}）" for h in palace["hidden"])
    lines += ["## 3 夫妻宫：我在亲密关系里需要什么", "",
              f"- **日支**：{palace['day_branch']}；藏干：{hidden_txt}",
              f"- **本气十神**：{palace['main_ten_god']} → **{palace['main_keyword']}**" + (f"（中余气兼见 {'、'.join(palace['secondary'])}）" if palace["secondary"] else ""),
              f"- **亲密关系里的需要（假设）**：{palace['main_need']}",
              f"- **原局夫妻宫动静**：{palace['own_relations_text']}（只作线索，不作吉凶判断）",
              f"- **现实核验**：{palace['main_verify']}", ""]

    lines += ["## 4 十神结构与关系模式", ""]
    if cl3:
        lines += ["> 时辰未知：十神占比涉及完整四柱，本报告暂不展示；补时辰后再看。", ""]
    else:
        sh = pa.get("ten_god_shares") or {}
        lines.append("- **十神占比**：" + " ｜ ".join(f"{k} {sh.get(k, 0):.0%}" for k in ("比劫", "食伤", "财", "官杀", "印")))
        if shares:
            lines.append("")
            for s in shares[:4]:
                lines.append(f"- **{s['title']}**（{s['category']} {s['share']:.0%}）：{s['detail']}")
                lines.append(f"  - 相处建议：{s['advice']}")
        else:
            lines += ["", "- 十神占比未触发明显阈值：结构相对均衡；关系质量更看具体相处与沟通方式。"]
        lines.append("")

    lines += ["## 5 伴侣星与吸引线索", ""]
    if star:
        lines.append(f"- **伴侣星（辅助，不计分）**：{star['summary']}")
        lines.append(f"- **吸引线索（相处层面，不是具体人像）**：{prof.get('attraction', '—')}")
    else:
        lines.append(f"- **伴侣星**：{prof.get('star_note') or result.get('star_note') or '—'}")
        lines.append(f"- **吸引线索（相处层面，不是具体人像）**：{prof.get('attraction', '—')}")
    lines += ["", "> 传统命理中的“伴侣星”只作自我理解的辅助线索，不预测对方姓名、职业、长相或出现地点。", ""]

    lines += ["## 6 未来 5 年关系议题观察", ""]
    if cl3:
        lines += ["> 时辰未知（CL3）：大运与完整四柱不可用，本报告暂不评估关系议题观察；补时辰后再看。", ""]
    elif act is None:
        lines += ["> 未开启大运 / 未来议题观察：本次输入未开启该项，不计算未来 5 年议题活跃度。如需查看，请在输入中设置 `rules.include_future: true`（网页版勾选“开启大运 / 未来 5 年议题观察”）。", ""]
    else:
        lines += [f"- **总结**：{act['summary']}",
                  "- **用途**：只表示每年夫妻宫被流年 / 大运结构性引动的活跃度，不评分、不预测是否遇到正缘或结婚。", ""]
        rows = []
        for r in act["years"]:
            sigs = "、".join(s["text"] for s in r["signals"]) or "—"
            rows.append([r["year"], r["ganzhi"], r["points"], r["level"] + "活跃", sigs, "；".join(r["topics"])])
        lines += _table(["年份", "流年", "信号点数", "活跃度", "信号", "观察议题"], rows)
        lines.append("")

    lines += ["## 7 自我观察卡：现实确认问题", ""]
    for i, q in enumerate((result.get("observation_card") or {}).get("questions") or [], 1):
        lines.append(f"{i}. {q}")
    lines.append("")

    lines += ["## 8 相处建议与现实核验", ""]
    lines.append(f"- **阶段提示**：{STAGE_ADVICE.get(result.get('stage'), '')}")
    lines += ["", "**建议**", ""]
    for i, a in enumerate(prof.get("advice") or [], 1):
        lines.append(f"{i}. {a}")
    lines += ["", "**现实核验清单**", ""]
    for v in prof.get("verify") or []:
        lines.append(f"- {v}")
    lines.append("")

    lines += ["## 9 方法与边界", ""]
    for d in (result.get("disclaimers") or []):
        lines.append(f"- {d}")
    lines.append(f"- **边界告知记录**：{_marriage_consent_text(result)}")
    for n in (result.get("notes") or []):
        lines.append(f"- **说明**：{n}")
    lines += _marriage_meta_lines(result)
    lines += ["", "### 参数登记（婚恋模式）", ""] + _marriage_param_table() + [""]
    lines += ["### 规则登记（effective_version / calculation_enabled / input_deps / parameters）", ""] + _marriage_rule_table() + [""]

    ledger = result.get("evidence_ledger") or []
    lines += ["## 10 附录：依据账本", "",
              f"共 {len(ledger)} 条；每条包含 layer / claim_type / 限制 / 反向信号 / 证据状态。", ""]
    lines += _marriage_ev_table(result)
    lines.append("")
    return "\n".join(lines)
