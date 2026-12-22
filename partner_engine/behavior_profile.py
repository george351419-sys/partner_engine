# -*- coding: utf-8 -*-
"""命理行为倾向假设（behavior-0.1）。

本模块只把十神、旺衰、格局与六向结构转成可核验的行为倾向线索，
用于辅助观察做事风格、承诺兑现、利益边界、承压状态与能力方向。
婚恋模式（mode="marriage"）切换为相处语境：相处风格、承诺与回应、
关系边界、承压状态、现实安排与相处方向，不套用商业口径。

边界：
- 不输出人品、信用、忠诚度、现实能力或可靠性的确定性结论；
- 不生成个人评分、排名、淘汰建议或人员选择结论；
- 所有线索均为传统命理框架下的假设，现实表现以履历、成果、反馈、
  履约记录、试岗试互动与独立背调为准。
"""
from __future__ import annotations

from typing import Any

from .bazi_adapter import Chart
from .ten_gods import TG_CATEGORY, SHENG_BY, ten_god

BEHAVIOR_VERSION = "behavior-0.1"
BEHAVIOR_SCOPE = "传统命理视角的行为倾向假设，不证明人品、信用、现实能力或可靠性"
MARRIAGE_BEHAVIOR_SCOPE = "传统命理视角的相处倾向假设，不证明人品、忠诚度、现实能力或可靠性"

WEAK = 0.12
YIN_STRONG = 0.30
SHISHANG_STRONG = 0.28
GUANSHA_STRONG = 0.28
BIJIE_STRONG = 0.28
CAI_WEAK = 0.08

MARRIAGE_DIRECTION_LABELS = {
    "经营与获利": "关系经营与现实安排",
    "创意与输出": "表达与分享",
    "决策与管理": "主见与安排",
    "资源与支持": "支持与照顾",
    "行动与竞争": "主动与边界",
    "风险与承载": "承压与稳定",
}


def _stem_names(chart: Chart) -> list[str]:
    names: list[str] = []
    for idx in (0, 1, 3):
        names.append(ten_god(chart.day_gan, chart.pillars[idx]["gan"]))
    return names


def _pct(v: float) -> str:
    return f"{v * 100:.0f}%"


def behavior_tendencies(chart: Chart, six: dict[str, Any] | None = None, mode: str = "partnership") -> dict[str, Any]:
    """生成单人行为倾向假设列表。

    返回结构：
    - version / scope / disclaimer：口径与边界；
    - items：逐条行为倾向线索；
    - summary：供报告直接展示的短句；
    - top_direction：六向最强方向（仅作结构倾向，不作能力结论）。
    """
    shares = chart.shares
    upstream = chart.upstream or {}
    ge = upstream.get("geju") or ""
    ge_status = upstream.get("ge_status") or ""
    clean = upstream.get("clean_level") or ""
    tag = chart.tag or ""
    stems = _stem_names(chart)
    stem_set = set(stems)
    bijie_stems = [x for x in stems if TG_CATEGORY[x] == "比劫"]
    stem_cats = {TG_CATEGORY[t] for t in stems}
    role_mode = mode == "role"
    marriage_mode = mode == "marriage"

    bij = shares["比劫"]
    shishang = shares["食伤"]
    cai = shares["财"]
    guansha = shares["官杀"]
    yin = shares["印"]
    yin_el = SHENG_BY[chart.day_element]

    items: list[dict[str, Any]] = []
    scope_text = MARRIAGE_BEHAVIOR_SCOPE if marriage_mode else BEHAVIOR_SCOPE

    def add(
        code: str,
        category: str,
        level: str,
        label: str,
        tendency: str,
        evidence: str,
        caution: str,
    ) -> None:
        if marriage_mode:
            category = {
                "承载力倾向": "关系底色",
                "做事风格": "相处风格",
                "利益边界": "关系边界",
                "承诺兑现倾向": "承诺与回应倾向",
                "能力方向倾向": "相处方向倾向",
                "变现倾向": "现实安排倾向",
            }.get(category, category)
        items.append({
            "code": code,
            "category": category,
            "level": level,
            "label": label,
            "tendency": tendency,
            "evidence": evidence,
            "caution": caution,
            "scope": scope_text,
        })

    # 格局 / 承载力线索
    if ge_status == "成格":
        clean_txt = "且清纯不杂" if clean == "清纯" else ""
        add("BH-GEJU-CLEAR", "承载力倾向", "观察",
            f"格局结构相对清晰（{ge or '成格'}）", "状态与支持条件线索" if marriage_mode else "承载力与资源整合潜力线索",
            (f"格局成格{clean_txt}，可作为观察现实经历、过往反馈与相处稳定性的线索；不代表现实能力高低。" if marriage_mode
             else f"格局成格{clean_txt}，可作为观察现实经历、过往反馈与表达稳定性的线索；不代表现实能力高低。"),
            ("核验过往经历、关系反馈、情绪稳定性与具体相处事例。" if marriage_mode
             else "核验可举证成果、过往反馈、平台体量与现实案例。"))
    elif ge_status in ("成中有败", "败中有救"):
        add("BH-GEJU-MIXED", "承载力倾向", "需核验",
            f"格局{ge_status}（{ge or '格局'}）", "发挥受环境与配合影响",
            ("盘面结构有潜力也有牵制，现实发挥可能受关系环境、对方与支持条件影响。" if marriage_mode
             else "盘面结构有潜力也有牵制，现实发挥可能受环境、搭档与资源条件影响。"),
            "用短周期相处场景观察其稳定发挥情况。" if marriage_mode else "用短周期任务或具体场景观察其稳定发挥情况。")
    elif ge_status == "真破格":
        add("BH-GEJU-BROKEN", "承载力倾向", "需核验",
            f"格局真破格（{ge or '格局'}）", "长期稳定与承诺落实需核验" if marriage_mode else "长期兑现稳定性需核验",
            ("盘面显示现有环境或支持条件可能压制优势，稳定表现与承诺落实需要结合现实经历单独核验。" if marriage_mode
             else "盘面显示现有资源或环境可能压制优势，兑现与稳定性需要结合现实经历单独核验。"),
            "核验过往经历、所处环境、长期反馈与压力期表现。" if marriage_mode
            else "核验近期可举证成果、所处平台、长期反馈与压力期表现。")

    # 旺衰 / 承压状态
    if "中和" in tag:
        add("BH-STRESS-STABLE", "承压状态", "观察",
            "旺衰中和", "节奏与承压相对中和",
            "盘面显示节奏与承压相对中和；现实互动中的稳定性仍需观察。",
            "结合过去压力阶段与顺境阶段的实际表现核验。")
    elif any(x in tag for x in ("无根", "极弱", "极旺")):
        add("BH-STRESS-VOLATILE", "承压状态", "需核验",
            f"旺衰{tag}", "顺境与压力期的状态波动可能偏大" if marriage_mode else "顺逆境波动可能偏大",
            f"日主强弱偏于一端，压力期与顺境中的表现可能不同；{'相处节奏与情绪支持安排' if marriage_mode else '协作节奏与资源安排' if role_mode else '合作节奏与现金流安排'}宜留缓冲。",
            "观察其过去在低谷、压力或条件受限阶段的真实应对方式。")
    elif tag:
        add("BH-STRESS-MIXED", "承压状态", "观察",
            f"旺衰{tag}", "相处方式与互补条件需要观察" if marriage_mode else "协作方式与互补条件需要观察",
            ("日主强弱偏于一端，相处方式、承压方式与互补条件需要现实观察。" if marriage_mode
             else "日主强弱偏于一端，协作方式、承压方式与互补条件需要现实观察。"),
            "通过具体相处场景观察其承压、沟通与回应节奏。" if marriage_mode
            else "通过具体任务配合观察其承压、沟通与交付节奏。")

    # 做事风格
    if shishang >= SHISHANG_STRONG or ("食伤" in stem_cats and shishang >= 0.20):
        add("BH-STYLE-EXPRESSIVE", "做事风格", "观察",
            "表达活跃、想法较多", "偏创意与表达",
            f"食伤占比 {_pct(shishang)}；想法、表达与愿景描绘较活跃，" +
            ("相处沟通中容易提出多种思路。" if marriage_mode else "方案讨论中容易提出多种思路。"),
            "重要事项用日常沟通和记录确认，避免只靠口头共识。" if marriage_mode
            else "重要事项以书面或记录方式确认，避免只靠口头共识。")
    if yin >= YIN_STRONG:
        if yin_el in chart.jishen:
            add("BH-STYLE-CAUTIOUS-SLOW", "做事风格", "需核验",
                "印旺为忌：回应节奏可能偏慢" if marriage_mode else "印旺为忌：决策节奏可能偏慢",
                "偏谨慎，回应速度需核验" if marriage_mode else "偏谨慎，推进速度需核验",
                f"印星占比 {_pct(yin)} 且为忌：容易想得多、回应偏慢，承担与回应情况需要观察。" if marriage_mode
                else f"印星占比 {_pct(yin)} 且为忌：容易想得多、推进慢，执行力与独立承担情况需要观察。",
                "观察做决定和回应节奏，约定明确回应时间与落实方式。" if marriage_mode
                else "观察做决定和交付的速度，约定明确截止时间与责任人。")
        else:
            add("BH-STYLE-CAUTIOUS", "做事风格", "观察",
                "印星偏旺：思考型、节奏偏稳", "偏谨慎稳健",
                f"印星占比 {_pct(yin)}：重视信息、学习与规则意识，{'做决定可能偏谨慎' if marriage_mode else '决策可能偏谨慎'}。",
                "给足信息与准备时间，同时约定明确回应节点。" if marriage_mode
                else "给足信息与准备时间，同时约定明确交付节点。")
    if guansha >= GUANSHA_STRONG:
        add("BH-STYLE-DRIVEN", "做事风格", "观察",
            "官杀占比偏高：秩序感与分寸感明显" if marriage_mode else "官杀占比偏高：规则与结果导向明显",
            "偏秩序、分寸与边界感" if marriage_mode else "偏规则、推进与压力约束",
            f"官杀占比 {_pct(guansha)}：对{'秩序、分寸和边界' if marriage_mode else '秩序、权责和结果'}要求较高，{('沟通方式与压力反应' if marriage_mode else '沟通方式与压力边界')}需要观察。",
            "明确自主空间、边界与分歧处理方式。" if marriage_mode else "明确决策权、自主空间与分歧处理方式。")

    # 利益边界 / 独立意识
    if bij >= BIJIE_STRONG or "劫财" in stem_set or len([x for x in stems if TG_CATEGORY[x] == "比劫"]) >= 2:
        if marriage_mode and bijie_stems:
            ordered = list(dict.fromkeys(bijie_stems))
            bijie_txt = "、".join(f"{x}×{bijie_stems.count(x)}" if bijie_stems.count(x) > 1 else x for x in ordered)
        else:
            bijie_txt = "、".join(bijie_stems) if bijie_stems else "无"
        add("BH-BOUNDARY-INDEPENDENT", "利益边界", "张力线索",
            "独立意识与边界话题明显", "偏独立、边界感较强" if marriage_mode else "偏独立、竞争意识较强",
            f"比劫占比 {_pct(bij)}，天干比劫：{bijie_txt}；" +
            ("个人空间、金钱与相处边界宜提前明确。" if marriage_mode
             else "分工、资源与决策边界宜提前明确。"),
            ("先写清时间、金钱、家庭安排与边界，避免只做口头承诺。" if marriage_mode
             else "先写清分工、资源、决策权与边界，避免只做口头均分。" if role_mode
             else "先写清出资、分工、分红、决策权与退出边界；避免只做口头均分。"))

    # 承诺兑现倾向
    if shishang >= SHISHANG_STRONG and yin < WEAK:
        add("BH-COMMITMENT-CHECK", "承诺兑现倾向", "需核验",
            ("愿景表达强，承诺落实需核验" if marriage_mode else "愿景表达强，承诺兑现需核验"),
            ("承诺与回应需要结合日常表现核验" if marriage_mode else "承诺与回应需要对照记录核验"),
            (f"食伤占比 {_pct(shishang)}、印星仅 {_pct(yin)}：想法多、表达强，容易把承诺说得超出实际能办到的范围；不代表一定失约。" if marriage_mode
             else f"食伤占比 {_pct(shishang)}、印星仅 {_pct(yin)}：想法多、表达强，容易出现承诺超出实际交付能力的情况；不代表一定失约。"),
            "把承诺落到日常相处与节点安排；核验近 3 年稳定回应、关系反馈与约定落实。" if marriage_mode
            else "把承诺写进里程碑与违约条款；核验近 3 年交付记录、客户反馈与回款。")

    # 变现 / 承载倾向
    if cai < CAI_WEAK:
        add("BH-CAI-WEAK", "现实安排倾向" if marriage_mode else "变现倾向", "观察",
            "现实安排与金钱敏感度需留意" if marriage_mode else "财星偏弱：成本与回款敏感度需补位",
            "现实安排与金钱敏感度偏弱" if marriage_mode else "变现与现金流敏感度偏弱",
            f"财星占比 {_pct(cai)}：对成本、回款和变现的敏感度可能一般，商业化环节需要搭档补位或引入专业角色。" if not marriage_mode
            else f"财星占比 {_pct(cai)}：对收入、支出和储蓄安排的敏感度可能一般，日常现实安排宜由双方共同分担或借助外部建议。",
            "确认谁负责收入、支出、储蓄与家庭安排；用钱规则提前谈清。" if marriage_mode
            else "确认谁负责定价、回款与现金流；成本/分钱规则提前约定。" if role_mode
            else "确认谁负责定价、回款与现金流；合作前把分钱规则写清。")

    # 六向最强方向
    top_direction = ""
    top_direction_out = ""
    if six and isinstance(six.get("scores"), dict):
        scores = six["scores"]
        top_direction = max(scores.keys(), key=lambda d: scores.get(d, 0)) if scores else ""
        if top_direction:
            level = (six.get("levels") or {}).get(top_direction, "中间")
            direction_label = MARRIAGE_DIRECTION_LABELS.get(top_direction, top_direction) if marriage_mode else top_direction
            top_direction_out = direction_label
            if marriage_mode:
                add("BH-CAPABILITY-DIRECTION", "能力方向倾向", "观察",
                    f"盘面结构偏「{direction_label}」", f"相处中更明显的方向：{direction_label}（{level}）",
                    "该方向只作为相处议题线索，不作现实能力判断。",
                    "结合经历、现实安排、相处反馈与实际承担核验。")
            else:
                add("BH-CAPABILITY-DIRECTION", "能力方向倾向", "观察",
                    f"盘面六向偏「{direction_label}」", f"六向最强方向：{direction_label}（{level}）",
                    f"六向得分 {scores.get(top_direction, 0)}；该方向只作为分工议题线索，不作现实能力评级。",
                    "结合职责、经验、权限、成果分配与实际交付核验。")

    empty_summary = ("盘面信号不足，可结合日常相处与现实经历继续观察" if marriage_mode
                     else "盘面信号不足，需补充现实信息后再观察")
    summary = "；".join(item["label"] for item in items[:3]) if items else empty_summary

    return {
        "version": BEHAVIOR_VERSION,
        "scope": scope_text,
        "disclaimer": (scope_text + "；现实判断以相处观察、过往经历、关系反馈与独立核验为准。" if marriage_mode
                       else scope_text + "；现实能力、履约与信用判断须以独立证据为准。"),
        "items": items,
        "summary": summary,
        "top_direction": top_direction_out,
    }
