# -*- coding: utf-8 -*-
"""角色化关系观察配置（role-1.0）。

2026-12 体验修订边界（ROLE_VERSION 仍 role-1.0 以保兼容）：
- A / B 类均展示 0—100「互动倾向分」作为盘面初筛参考（双向模块加权，不评价个人能力，不设 A/B/C 档）；
- B 类（subordinate/nanny）同时展示双方个人喜用 / 忌神，但不生成个人画像、不排名或做人员选择结论；
- 所有命理信号均为待核验假设，不评价个人能力、人品、诚信、健康或可靠性。
"""
from __future__ import annotations

# A 类「互动倾向分」权重（role-1.0 体验修订）：只使用双人模块，不使用任何单人命理打分。
ROLE_TENDENCY_WEIGHTS = {
    "D1": 0.20,     # 日主关系
    "D3": 0.25,     # 五行供需（含双方喜用/忌神）
    "MONTH": 0.25,  # 月令协作底盘
    "D4": 0.15,     # 刑冲合害
    "WINDOW": 0.15, # 大运流年窗口（未来 3 年）
}
ROLE_TENDENCY_NAMES = {
    "D1": "日主关系",
    "D3": "五行供需",
    "MONTH": "月令互动",
    "D4": "刑冲合害",
    "WINDOW": "大运流年窗口",
}
ROLE_TENDENCY_BANDS = [
    (70.0, "complement", "互补偏多"),
    (58.0, "lean_complement", "略偏互补"),
    (45.0, "mixed", "互补与张力并存"),
    (0.0, "tension", "张力偏多"),
]

ROLE_PROFILES = {
    "peer": {
        "label": "平级搭档 / 同事",
        "tier": "A",
        "pilot": True,
        "subtypes": [],
        "direction_labels": {
            "BA": "对方在平级协作中对我方呈现的互动线索",
            "AB": "我方在平级协作中对对方呈现的互动线索",
        },
        "dimensions": [
            {"key": "month_rhythm", "name": "月令协作节奏", "weight": 0.30},
            {"key": "element_topic", "name": "五行供需议题", "weight": 0.20},
            {"key": "equality_style", "name": "平等与分工方向", "weight": 0.20},
            {"key": "friction", "name": "摩擦话题", "weight": 0.10},
            {"key": "interaction_risk", "name": "单人盘互动线索", "weight": 0.15},
            {"key": "window", "name": "阶段节奏变化", "weight": 0.05},
        ],
        "verification": [
            "分工边界与成果归属是否书面明确",
            "对接人、交付节点与同步机制是否清楚",
            "分歧升级路径与决策边界是否明确",
            "过往协作中的反馈方式与承诺兑现记录",
        ],
    },
    "leader": {
        "label": "领导 / 上级",
        "tier": "A",
        "pilot": False,
        "subtypes": [],
        "direction_labels": {
            "BA": "对方在领导关系中对我方呈现的互动线索",
            "AB": "我方在领导关系中对对方呈现的互动线索",
        },
        "dimensions": [
            {"key": "guidance_style", "name": "指导/传授线索", "weight": 0.15},
            {"key": "resource_style", "name": "资源支持线索", "weight": 0.15},
            {"key": "authority_boundary", "name": "权责与压力边界", "weight": 0.20},
            {"key": "communication_style", "name": "沟通节奏", "weight": 0.15},
            {"key": "month_rhythm", "name": "月令协作节奏", "weight": 0.15},
            {"key": "complement", "name": "互补线索", "weight": 0.10},
            {"key": "friction", "name": "摩擦话题", "weight": 0.10},
            {"key": "window", "name": "阶段节奏变化", "weight": 0.10},
        ],
        "verification": [
            "资源承诺是否在过往项目中兑现",
            "汇报渠道、决策权与自主空间是否明确",
            "分歧处理、复盘方式与授权边界",
            "团队稳定性与沟通反馈记录",
        ],
    },
    "mentor": {
        "label": "导师 / 教练 / 顾问",
        "tier": "A",
        "pilot": False,
        "subtypes": ["mentor", "coach", "consultant"],
        "direction_labels": {
            "BA": "对方在指导关系中对我方呈现的互动线索",
            "AB": "我方在指导关系中对对方呈现的互动线索",
        },
        "dimensions": [
            {"key": "insight_style", "name": "认知交流风格", "weight": 0.25},
            {"key": "expression_style", "name": "表达与体系线索", "weight": 0.15},
            {"key": "dependency_boundary", "name": "指导与依赖边界", "weight": 0.15},
            {"key": "month_rhythm", "name": "交流节奏", "weight": 0.10},
            {"key": "complement", "name": "互补线索", "weight": 0.10},
            {"key": "friction", "name": "摩擦话题", "weight": 0.10},
            {"key": "subtype_practice", "name": "子类型实践线索", "weight": 0.10},
            {"key": "window", "name": "阶段节奏变化", "weight": 0.05},
        ],
        "verification": [
            "方法论是否成体系、案例是否可追溯",
            "指导/训练/咨询的交付范围与阶段成果是否明确",
            "收费方式、责任边界与独立决策空间",
            "过往学员或客户评价与长期反馈",
        ],
    },
    "subordinate": {
        "label": "下属 / 员工",
        "tier": "B",
        "pilot": False,
        "subtypes": [],
        "direction_labels": {
            "BA": "候选人在管理协作中可能呈现的沟通线索",
            "AB": "管理者在协作中可能给出的授权与反馈线索",
        },
        "dimensions": [],
        "verification": [
            "履历、作品与过往交付成果",
            "推荐人 / 背调与团队协作反馈",
            "试岗任务、汇报方式与反馈响应",
            "授权边界、试用期目标与复盘节点",
        ],
    },
    "nanny": {
        "label": "保姆 / 育儿嫂",
        "tier": "B",
        "pilot": False,
        "subtypes": ["housekeeping", "childcare"],
        "direction_labels": {
            "BA": "服务者在同住节奏中可能呈现的边界线索",
            "AB": "雇主家庭在作息、边界与沟通上可能给出的条件线索",
        },
        "dimensions": [],
        "verification": {
            "housekeeping": [
                "身份背景、健康证明与家政培训/经验",
                "过往雇主评价与试工记录",
                "家务范围、作息安排与财物边界",
                "保密约定与问题反馈渠道",
            ],
            "childcare": [
                "身份背景、健康证明与育儿/早教相关资质培训",
                "过往家庭评价与试工中的孩子互动观察",
                "安全照护习惯、辅食/睡眠/喂养经验",
                "儿童护理或急救基础、育儿理念与家庭边界",
            ],
        },
    },
}

SUBTYPE_LABELS = {
    "mentor": {"mentor": "长期指导", "coach": "阶段训练", "consultant": "付费顾问"},
    "nanny": {"housekeeping": "普通家政", "childcare": "育儿嫂"},
}

TEN_GOD_HYPOTHESES = {
    "peer": {
        "正官": "规则与分工可能较清晰，也可能偏紧，可观察职责边界是否明确。",
        "七杀": "目标感与张力可能偏强，可观察分歧处理与协作节奏。",
        "正印": "可能偏向稳妥配合与经验传递。",
        "偏印": "思路可能非常规，分工与目标需要反复对齐。",
        "比肩": "同侪独立意识较强，边界需要先说清。",
        "劫财": "竞争与利益边界可能需要提前明确。",
        "食神": "表达与配合氛围可能较温和。",
        "伤官": "表达直接、想法多，规则与反馈方式值得观察。",
        "正财": "务实、结果导向，分工与回报边界需要说清。",
        "偏财": "机会导向，配合节奏与交付节点值得观察。",
    },
    "leader": {
        "正官": "规则与名分可能较清晰，也可能偏紧。",
        "七杀": "目标感与压力感可能偏强，需观察分歧处理与授权边界。",
        "正印": "可能偏向传授、保护或资源支持。",
        "偏印": "思路可能非常规，目标和路径需要反复对齐。",
        "比肩": "同辈感与边界感可能并存。",
        "劫财": "竞争感与边界感可能需要明确。",
        "食神": "可能更需要我方输出方案。",
        "伤官": "表达方式与方案讨论风格值得观察。",
        "正财": "权责与回报边界可能需要说清。",
        "偏财": "资源机会与权责匹配需要核验。",
    },
    "mentor": {
        "正印": "知识传递与经验传授线索。",
        "偏印": "独立思路较强，指导边界需对齐。",
        "比肩": "同侪交流线索，依赖边界需要明确。",
        "劫财": "竞争与边界感可能需要提前说清。",
        "食神": "表达与方法传递较温和。",
        "伤官": "观点锋利、表达活跃，体系稳定性值得核验。",
        "正财": "务实与商业化边界需要核验。",
        "偏财": "机会导向，交付范围与费用边界需要核验。",
        "正官": "规则与目标边界较明确。",
        "七杀": "目标感偏强，指导压力值得观察。",
    },
}

DISCLAIMERS = {
    "A": [
        "本报告仅基于双方八字盘面与传统十神结构，提供关系互动线索与待核验问题，不是关系成功率预测。",
        "报告不评价任何一方的人格、能力、信用或人品高低，不产生个人评级、排名或淘汰结论。",
        "盘中张力提示仅用于安排现实核验，不代表对个人的道德定性。",
        "不同角色的观察线索不可横向比较；是否推进关系，请结合真实沟通、履历、案例与书面约定自行判断。",
    ],
    "B": [
        "本模块不评估候选人/服务者的能力、人品、可靠性或照料能力，不输出录用、辞退、托付或不托付结论。",
        "人员选择必须以资质、履历、工作样本、推荐人、试岗/试工和实际观察为准；命理观察不能替代这些证据。",
        "报告中的互动假设不得作为拒绝、淘汰或不托付某人的依据。",
    ],
}

ROLE_IDS = tuple(ROLE_PROFILES.keys())


def profile_for(role: str) -> dict | None:
    return ROLE_PROFILES.get(role)


def validate_subtype(role: str, subtype: str | None) -> tuple[str | None, str | None]:
    """返回 (规范化子类型, 错误信息)。"""
    prof = profile_for(role)
    if not prof:
        return None, f"未知角色：{role!r}；可选 {', '.join(ROLE_IDS)}"
    allowed = prof["subtypes"]
    if not allowed:
        if subtype not in (None, "", None):
            return None, f"角色 {role} 不接受子类型 {subtype!r}"
        return None, None
    if not subtype:
        return None, f"角色 {role} 必须选择子类型：{', '.join(allowed)}"
    if subtype not in allowed:
        return None, f"子类型 {subtype!r} 不属于角色 {role}；可选 {', '.join(allowed)}"
    return subtype, None
