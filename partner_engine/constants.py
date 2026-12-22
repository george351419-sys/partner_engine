# -*- coding: utf-8 -*-
"""规则引擎常量与参数（对应规格 v1.7 第 7、8、10、11、17 章）。

所有数值集中在此；标注 UNSPECIFIED / 待校准的，均为规格未给公式或明说
"待定"的产品参数，实现取值记录在 docs/IMPLEMENTATION_NOTES.md。
"""
from __future__ import annotations

ENGINE_VERSION = "0.8.2"
SPEC_VERSION = "v1.7"
RULE_VERSION = "1.8.0"
INTRO_VERSION = "intro-1.2"
ROLE_VERSION = "role-1.0"
MARRIAGE_VERSION = "marriage-2.1"
MARRIAGE_SPEC_VERSION = "v1.5"

# ---------------------------------------------------------------------------
# 7.12 C 六维基准权重（整数基点，和 = 10000）
# ---------------------------------------------------------------------------
C_BASE_WEIGHTS = {
    "D1": 1000,
    "D2": 1600,
    "D3": 3000,
    "D4": 1400,
    "D5": 400,
    "D9a": 2600,
}
C_WEIGHT_TOTAL = 10000

# R 三维基准权重（浮点；同样可整数化为 4000/3500/2500）
R_BASE_WEIGHTS = {"D6": 0.40, "D7": 0.35, "D8": 0.25}

# 模板上调系数（7.12.2 例：T1 上调 D2 取 1.125、D7 取 1.143）
TEMPLATE_C_MULTIPLIER = 1.125
TEMPLATE_R_MULTIPLIER = 1.143

# ---------------------------------------------------------------------------
# 10.5 / 10.6 D3 分段惩罚
# ---------------------------------------------------------------------------
D3_PENALTY_START = 50.0
D3_PENALTY_K_DEFAULT = 0.8
D3_PENALTY_K_OPTIONS = (0.6, 0.8, 1.0)

# 7.4 D3 位置权重（和未归一，按各自命盘的总权重归一）
D3_POSITION_WEIGHTS = {
    "year_gan": 0.5,
    "year_zhi": 0.6,
    "month_gan": 0.7,
    "month_zhi": 1.0,
    "day_gan": 0.7,
    "day_zhi": 0.8,
    "hour_gan": 0.5,
    "hour_zhi": 0.6,
}
# 7.4 藏干折入权重：本气 / 中气 / 余气
D3_HIDDEN_WEIGHTS = (0.6, 0.3, 0.1)

# ---------------------------------------------------------------------------
# 11.1 / 11.2 档位矩阵
# ---------------------------------------------------------------------------
C_BANDS = {  # 半开区间：C1 [78,100], C2 [65,78), C3 [50,65), C4 [0,50)
    "C1": (78.0, 100.0, True),
    "C2": (65.0, 78.0, False),
    "C3": (50.0, 65.0, False),
    "C4": (0.0, 50.0, False),
}
R_BANDS = {  # R4 [80,100]
    "R1": (0.0, 40.0, False),
    "R2": (40.0, 65.0, False),
    "R3": (65.0, 80.0, False),
    "R4": (80.0, 100.0, True),
}
GRADE_ORD = {"G1": 1, "G2": 2, "G3": 3, "G4": 4}
GRADE_ORD_TO_CODE = {v: k for k, v in GRADE_ORD.items()}
GRADE_NAMES = {
    "G1": "建议合伙",
    "G2": "有条件合伙",
    "G3": "建议调整结构",
    "G4": "不建议按当前结构合作",
}

# 11.2 矩阵：行=C 区间，列=R 区间
GRADE_MATRIX = {
    "C1": {"R1": "G1", "R2": "G2", "R3": "G3", "R4": "G4"},
    "C2": {"R1": "G2", "R2": "G2", "R3": "G3", "R4": "G4"},
    "C3": {"R1": "G2", "R2": "G3", "R3": "G3", "R4": "G4"},
    "C4": {"R1": "G3", "R2": "G4", "R3": "G4", "R4": "G4"},
}

# ---------------------------------------------------------------------------
# 7.2 D1 日主关系基础分
# ---------------------------------------------------------------------------
D1_SCORES = {
    "同气_比肩": 55.0,   # 同五行、同阴阳
    "同气_劫财": 65.0,   # 同五行、异阴阳
    "相生": 75.0,
    "相克": 70.0,
}
D1_KE_JISHEN_SCORE = 45.0   # 被克方以克方五行为忌神
D1_KE_YONGSHEN_SCORE = 85.0  # 被克方以克方五行为用神（因约束而成器）
# 初筛日主五合（甲己/乙庚/丙辛/丁壬/戊癸）：合中带克；保留喜忌方向，但基础分高于普通相克
D1_WUHE_SCORE = 72.0
D1_WUHE_YONGSHEN_SCORE = 82.0
D1_WUHE_JISHEN_SCORE = 55.0

# ---------------------------------------------------------------------------
# 7.3 D2 十神权力矩阵（规格只给五型与治理建议，未给分值：UNSPECIFIED）
# v0.1 暂定 0—100（越高越好）：
# ---------------------------------------------------------------------------
D2_SCORES = {
    "共生": 80.0,
    "金字塔": 75.0,
    "依附": 60.0,
    "散沙": 45.0,
    "双头": 35.0,
}
D2_DOMINANT_THRESHOLD = 0.28  # 双方同以官杀（或财）为主导（占比 ≥ 此值）时改判双头／共生

# 7.7.2 D9a
D9A_STRONG_GE = 65.0
D9A_WEAK_LE = 49.0
D9A_COMPLEMENT_WEIGHT = 0.65
D9A_WEAK_WEIGHT = 0.35
D9A_REQ = ["经营与获利", "创意与输出", "决策与管理", "资源与支持", "行动与竞争", "风险与承载"]
D9A_N_REQ = len(D9A_REQ)

# ---------------------------------------------------------------------------
# 6.2 六向（规格未给公式：UNSPECIFIED）v0.1 工程近似
# 十神占比 -> raw 线性式 -> score = clamp(round(50 + slope*(raw - baseline)))
# 基线/斜率来自 24 例随机样本的分位数粗估，未校准。
# ---------------------------------------------------------------------------
SIX_DIRECTION_BASELINE = {
    "经营与获利": 0.18,
    "创意与输出": 0.14,
    "决策与管理": 0.22,
    "资源与支持": 0.23,
    "行动与竞争": 0.17,
    "风险与承载": 0.51,
}
SIX_DIRECTION_SLOPE = {
    "经营与获利": 200.0,
    "创意与输出": 200.0,
    "决策与管理": 200.0,
    "资源与支持": 200.0,
    "行动与竞争": 200.0,
    "风险与承载": 120.0,
}

# ---------------------------------------------------------------------------
# 7.4 D4 刑冲合害
# ---------------------------------------------------------------------------
D4_PAIR_WEIGHTS = {
    ("day", "day"): 0.40,
    ("month", "month"): 0.25,
    ("day", "month"): 0.15,
    ("month", "day"): 0.15,
    ("year", "year"): 0.10,
    ("hour", "hour"): 0.10,
}
D4_BRANCH_SCORES = {
    "六合": 3.0,
    "三合": 2.5,
    "半合": 1.5,
    "拱合": 0.0,
    "六冲": -3.0,
    "三刑": -2.5,
    "自刑": -1.5,
    "六害": -1.5,
    "相破": -1.0,
}
D4_STEM_SCORES = {"五合": 3.0, "相克": -1.0, "相冲": -1.0}
D4_SCALE = 8.0              # D4 = clamp(50 + 8 × 加权总分)
D4_SINGLE_RELATION_CAP = 8.0  # 单条关系对 D4 总分摆动上限 ±8
D4_PAIR_CAP = 12.0          # 单个柱对合计贡献上限（规格只说"另设上限"）

# ---------------------------------------------------------------------------
# 7.7.3 K 能力覆盖
# ---------------------------------------------------------------------------
K_ITEMS = ["产品研发", "市场销售", "财务管理", "运营管理", "组织领导", "融资资源", "技术能力", "行业经验"]

# 8.3 项目能力权重表（六类有数；P5／P8 规格说"另表"未给 → 暂按 req 均分，见 IMPLEMENTATION_NOTES）
K_WEIGHTS = {
    "P1": {"产品研发": 0.25, "市场销售": 0.30, "财务管理": 0.20, "运营管理": 0.15, "组织领导": 0.10},
    "P2": {"产品研发": 0.30, "市场销售": 0.25, "财务管理": 0.10, "运营管理": 0.10, "组织领导": 0.15,
           "融资资源": 0.05, "技术能力": 0.05},
    "P3": {"产品研发": 0.35, "市场销售": 0.10, "财务管理": 0.10, "运营管理": 0.10, "组织领导": 0.10,
           "融资资源": 0.10, "技术能力": 0.15},
    "P4": {"产品研发": 0.10, "市场销售": 0.30, "财务管理": 0.25, "运营管理": 0.15, "组织领导": 0.10,
           "融资资源": 0.05, "行业经验": 0.05},
    "P5": {"市场销售": 1 / 3, "融资资源": 1 / 3, "行业经验": 1 / 3},
    "P6": {"产品研发": 0.10, "市场销售": 0.15, "财务管理": 0.30, "运营管理": 0.10, "组织领导": 0.15,
           "融资资源": 0.20},
    "P7": {"产品研发": 0.10, "市场销售": 0.25, "财务管理": 0.25, "运营管理": 0.30, "组织领导": 0.10},
    "P8": {"产品研发": 1 / 3, "运营管理": 1 / 3, "组织领导": 1 / 3},
}
K_PROJECT_TYPES = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8"]
PROJECT_TYPE_NAMES = {
    "P1": "P1 创业经营（产品＋销售）", "P2": "P2 内容创作／IP", "P3": "P3 技术研发型", "P4": "P4 商业贸易／渠道",
    "P5": "P5 资源整合／中介", "P6": "P6 投资合作", "P7": "P7 实体门店经营", "P8": "P8 短期项目制",
}
K_PROJECT_NAMES = {
    "P1": "创业经营（产品＋销售）",
    "P2": "内容创作／IP",
    "P3": "技术研发型",
    "P4": "商业贸易／渠道",
    "P5": "资源整合／中介",
    "P6": "投资合作",
    "P7": "实体门店经营",
    "P8": "短期项目制",
}
K_Q_K1_MAX = 0.20
K_Q_K3_MIN = 0.50
K_COV_K1_MIN = 0.80
K_COV_MIN = 0.50
K_CAP = {"K1": None, "K2": "G2", "K3": "G3", "待核验": "G2"}

# ---------------------------------------------------------------------------
# 7.8 / 7.9 / 7.10 D6—D8
# 十神占比的"旺/弱"阈值（spec 未给数字：UNSPECIFIED）
# ---------------------------------------------------------------------------
SHARE_STRONG = 0.28
SHARE_WEAK = 0.12
D6_BASE_SCORES = {"正财×正财": 35, "偏财×偏财": 65, "正财×偏财": 20, "双弱": 80, "一强一弱": 55}
D7_BASE_SCORES = {"双旺": 80, "双弱": 66, "一旺一弱": 28, "承压型": 62}
D8_BASE_SCORES = {"共享型": 20, "单损型": 50, "争利型": 80, "劫夺型": 85}
R_MODIFIER_CAP = 30

# 7.13 结构修正骨架 G001—G007：修正值待定（规格明示不先拍）→ 触发即记账，不计分
G_RULES = [
    {"id": "G001", "condition": "无重大事项清单", "dims": ["D7"], "group": "决策机制缺失", "applies": ["共同决策", "分域授权"]},
    {"id": "G002", "condition": "无单方授权范围说明", "dims": ["D7"], "group": "决策机制缺失", "applies": ["分域授权"]},
    {"id": "G003", "condition": "无分红上限或利润分配约定", "dims": ["D6", "D8"], "group": "分配规则缺失", "applies": ["股权关系", "利润分成"]},
    {"id": "G004", "condition": "无退出估值方法", "dims": ["D6"], "group": "退出机制缺失", "applies": ["股权关系"]},
    {"id": "G005", "condition": "单笔支出无审批权限", "dims": ["D6"], "group": "财务控制缺失", "applies": ["有现金出资"]},
    {"id": "G006", "condition": "无竞业与保密约定", "dims": ["D8"], "group": "协议缺位", "applies": ["全部"]},
    {"id": "G007", "condition": "裁决人由出资方兼任", "dims": ["D7"], "group": "决策机制缺失", "applies": ["共同决策"]},
]
G_DELTA_PENDING = None  # 修正值待定：None → 只记账不报分

# ---------------------------------------------------------------------------
# 2.3 五维取值 / 模板
# ---------------------------------------------------------------------------
STRUCTURE_FIELDS = ["funding", "equity", "decision", "division", "term"]
STRUCTURE_FIELD_CN = {"funding": "出资安排", "equity": "股权与收益", "decision": "决策权", "division": "职责分工", "term": "合作期限"}
STRUCTURE_ENUMS = {
    "funding": ["双方出资", "单方出资", "分阶段出资", "无现金出资", "不确定"],
    "equity": ["50:50", "70:30", "60:40", "利润分成", "收益权让渡", "不确定"],
    "decision": ["共同决策", "单方主导", "分域授权", "不确定"],
    "division": ["对等", "主内主外", "资金方＋操盘方", "不确定"],
    "term": ["长期", "阶段性", "单项目", "不确定"],
}
EQUITY_RELATION_VALUES = {"50:50", "70:30", "60:40"}
# "最不利取值" 试算映射（规格只说按最不利取值试算，未给方向：IMPLEMENTATION 假设）
WORST_CASE_VALUE = {
    "funding": "无现金出资",
    "equity": "利润分成",
    "decision": "单方主导",
    "division": "对等",
    "term": "单项目",
}
# "尚未决定" → 对应 G 规则（规格给了 决策权→G001、退出→G004 两例，其余为映射假设）
UNDECIDED_TO_G = {"decision": "G001", "equity": "G003", "funding": "G005", "division": "G006"}

# 模板：T1—T8（命中条件只看 出资/股权/决策 三维）
# "无股权" = equity 不属于 EQUITY_RELATION_VALUES
TEMPLATES = [
    {"id": "T1", "funding": "双方出资", "equity": "50:50", "decision": "共同决策", "boost": {"D2": 1, "D7": 1}},
    {"id": "T2", "funding": "双方出资", "equity": "70:30", "decision": "单方主导", "boost": {"D2": 1, "D8": 1}},
    {"id": "T3", "funding": "双方出资", "equity": "60:40", "decision": "分域授权", "boost": {"D9a": 1, "D4": 1}},
    {"id": "T4", "funding": "单方出资", "equity": "50:50", "decision": "共同决策", "boost": {"D6": 1, "D2": 1}},
    {"id": "T5", "funding": "单方出资", "equity": "70:30", "decision": "单方主导", "boost": {"D6": 1, "D7": 1}},
    {"id": "T6", "funding": "单方出资", "equity": "无股权", "decision": "单方主导", "boost": {"D6": 1}},
    {"id": "T7", "funding": "无现金出资", "equity": "50:50", "decision": "分域授权", "boost": {"D6": 1, "D9a": 1}},
    {"id": "T8", "funding": "无现金出资", "equity": "无股权", "decision": "共同决策", "boost": {"D9a": 1, "D8": 1}},
]

# ---------------------------------------------------------------------------
# 8.2 P_adj 情境修正（规格只给 ±8 上限、未给规则表：UNSPECIFIED）
# v0.1 候选规则（各 ±2，封顶 ±8），可整体关闭
# ---------------------------------------------------------------------------
P_ADJ_MAX = 8.0
P_ADJ_ENABLED = True
P_ADJ_RULES = [
    {"id": "P-01", "when": {"project": "P8", "term": "单项目"}, "delta": 2.0, "why": "短期项目制与单项目期限对齐"},
    {"id": "P-02", "when": {"project": "P8", "term": "长期"}, "delta": -2.0, "why": "长期绑定与短期项目制错配"},
    {"id": "P-03", "when": {"project": "P3", "decision": "分域授权"}, "delta": 2.0, "why": "技术研发型与分域授权对齐"},
    {"id": "P-04", "when": {"project": "P3", "decision": "单方主导"}, "delta": -2.0, "why": "技术研发型与单方主导错配"},
    {"id": "P-05", "when": {"project": "P1", "division": "资金方＋操盘方"}, "delta": 2.0, "why": "创业经营常见资金＋操盘分工"},
    {"id": "P-06", "when": {"project": "P6", "equity_in": ["50:50", "70:30", "60:40", "利润分成"]}, "delta": 2.0, "why": "投资合作的权益安排对齐"},
    {"id": "P-07", "when": {"project": "P6", "funding": "无现金出资"}, "delta": -2.0, "why": "投资合作无现金出资错配"},
    {"id": "P-08", "when": {"project": "P7", "division": "主内主外"}, "delta": 2.0, "why": "实体门店主内主外分工对齐"},
]

# ---------------------------------------------------------------------------
# 9 时间轴
# ---------------------------------------------------------------------------
ANALYSIS_WINDOW_YEARS = 10
LOOKBACK_YEARS = 3
EXTEND_YEARS = 5
YEAR_SCORE_GAN_WEIGHT = 0.4
YEAR_SCORE_ZHI_WEIGHT = 0.6
YEAR_SCORE_BINGLIN = -1.0
YEAR_SCORE_DAYUN_FAVOR = 0.5
SINGLE_STATE_HIGH = 1.0
SINGLE_STATE_LOW = -1.0

# 9.7 S 信号
S_SIGNAL_WEIGHTS = {"S1": 3.0, "S2": 2.0, "S3": 2.5, "S4": 1.0, "S5": 1.5, "S6": -1.0, "S7": 2.0}
S_SIGNAL_GROUPS = {"S1": "interaction_activation", "S7": "interaction_activation"}
S_RISK_RED_GT = 4.0
S_RISK_YELLOW_GE = 2.0

# 9.5 事件-压力叠加提示（v1.6：只做叠加提示，不判断可行性）
EVENT_OVERLAY = {
    "启动": {"同步走高": "无额外同步压力", "错峰": "存在状态差异，关注主导方", "同步承压": "同步压力提示：考虑推迟或缩短首期"},
    "扩张": {"同步走高": "无额外同步压力", "错峰": "关注责任分配", "同步承压": "重点关注双方风险承受能力与现金储备"},
    "融资": {"同步走高": "无额外同步压力", "错峰": "关注决策权与信息同步", "同步承压": "重点关注承诺边界与退出机制"},
    "签协议": {"同步走高": "按正常程序推进", "错峰": "按正常程序推进", "同步承压": "预留充分协商时间，双方独立审阅后确认"},
    "退出": {"同步走高": "按协议执行", "错峰": "关注双方节奏差异", "同步承压": "关注沟通与争议解决机制"},
}
EVENT_TYPES = list(EVENT_OVERLAY.keys())

# 四态展示分类（只发生在渲染层，数据层存九态）
NINE_STATE_DISPLAY = {
    ("旺", "旺"): "同步走高",
    ("旺", "平"): "错峰", ("旺", "衰"): "错峰",
    ("平", "旺"): "错峰", ("平", "衰"): "错峰",
    ("衰", "旺"): "错峰", ("衰", "平"): "错峰",
    ("平", "平"): "平稳",
    ("衰", "衰"): "同步承压",
}

# ---------------------------------------------------------------------------
# 3.2 置信度 CL1—CL4
# ---------------------------------------------------------------------------
CL_BOUNDARY_MINUTES = 15
CL_JIEQI_HOURS = 24
CL_TRUE_SOLAR_DIFF_MINUTES = 30

# ---------------------------------------------------------------------------
# 17.1 参数登记表（六字段：参数编号、当前值、设定依据、证据等级、敏感度、校准状态）
# ---------------------------------------------------------------------------
PARAM_REGISTRY = [
    {"id": "P-WS-1/2/3", "name": "旺衰三权重（规格 6.1）", "value": "4500/3000/2500",
     "basis": "扶抑 / 通根 / 天干帮扶三因子加权（规格 6.1；由 bazixiyong 旺衰引擎承接）",
     "evidence_level": "经验假设（上游未校准）", "sensitivity": "高：影响旺衰、喜用、D3/D5/D6/D7 及档位",
     "calibration_status": "未校准（由上游 bazixiyong 维护）", "status": "由 bazixiyong 旺衰引擎替代（A-01）"},
    {"id": "P-C-W", "name": "C 六维权重", "value": "D1 1000 / D2 1600 / D3 3000 / D4 1400 / D5 400 / D9a 2600",
     "basis": "专家经验：D3 喜用互济为主轴，D9a 资源互补次之，D5 日常体感权重最低（规格 7.12）",
     "evidence_level": "经验假设（无定量文献）", "sensitivity": "高：权重直接进入 C_weighted 与档位",
     "calibration_status": "规格定值（v1.7，冻结）", "status": "规格定值"},
    {"id": "P-R-W", "name": "R 三维权重", "value": "D6 4000 / D7 3500 / D8 2500",
     "basis": "专家经验：分钱（D6）> 权责（D7）> 分配治理（D8）（规格 7.12）",
     "evidence_level": "经验假设（无定量文献）", "sensitivity": "高：权重直接进入 R 与档位",
     "calibration_status": "规格定值（v1.7，冻结）", "status": "规格定值"},
    {"id": "P-D3-K", "name": "D3 斜率 k", "value": 0.8,
     "basis": "D3 低于 50 时的分段线性惩罚斜率，v1.5/v1.6 工程默认 0.8",
     "evidence_level": "经验假设（未校准）", "sensitivity": "中：0.6/0.8/1.0 对照观察档位翻转率（14.5）",
     "calibration_status": "未校准（备选 0.6/1.0）", "status": "生效，待 14.5 敏感性对照"},
    {"id": "P-D3-W", "name": "D3 五行能量与供需口径", "value": "五行能量取 bazixiyong `wangshuai.climate_energy_raw` 归一化（旧 Chart 回退年/月/日/时 1.0/1.2/1.5/0.8 + 藏干 0.6/0.3/0.1）；喜用/忌神取 `final_xiyong`（neutral 不并入忌神）；先看目标方喜用，再看来源方在喜用/忌神上相对每行 20% 基准的净超额",
     "basis": "复用成熟仓库 bazixiyong（commit 25c16549）的三派融合喜用与气候能量；不再另写简化五行占比",
     "evidence_level": "规格定值", "sensitivity": "中：改变位置权重会改变 D3 供需差",
     "calibration_status": "规格定值（冻结）", "status": "规格定值"},
    {"id": "P-D9A", "name": "D9a 互补分权重", "value": "0.65×互补度 + 0.35×(100−缺口度)；强≥65 弱≤49",
     "basis": "规格 7.7.2 指定 65/35 分法；六向打分基线/斜率为本实现另设",
     "evidence_level": "65/35 为规格定值；六向基线弱（24 例粗估）", "sensitivity": "中：D9a 权重 2600，缺口/互补分类边界敏感",
     "calibration_status": "分法冻结；六向基线未校准", "status": "生效"},
    {"id": "P-D6-D8", "name": "D6—D8 基础分与修正项", "value": "D6 35/65/20/80/55；D7 80/66/28/62；D8 20/50/80/85；阈值 STRONG≥0.28 / WEAK<0.12",
     "basis": "基础分与修正骨架来自规格 7.8—7.10；十神占比强弱阈值 0.28/0.12 为工程经验值",
     "evidence_level": "基础分规格定值；强弱阈值经验假设", "sensitivity": "高：直接改 R 与档位；边界样本易翻转",
     "calibration_status": "基础分规格定值；阈值未校准", "status": "规格定值 + 经验阈值"},
    {"id": "P-TL-GRAN", "name": "年度分干支粒度", "value": "流年天干 0.4 / 流年地支 0.6",
     "basis": "规格 9.2 显式锁死的年度分粒度",
     "evidence_level": "规格定值", "sensitivity": "低（冻结）",
     "calibration_status": "规格定值（冻结）", "status": "规格定值"},
    {"id": "P-TL-THRESH", "name": "年度分状态阈值", "value": "旺≥+1 / 衰≤−1；红>4 / 黄≥2",
     "basis": "规格 9.3/9.6 锁死四态与红黄绿分数映射；±1 为工程分界",
     "evidence_level": "规格定值（红黄绿）；分界经验值", "sensitivity": "中：边界年份四态/风险级别会翻转",
     "calibration_status": "风险分阈值规格定值；状态阈值未校准", "status": "生效"},
    {"id": "P-SIG", "name": "S 信号权重", "value": "S1 3.0 / S2 2.0 / S3 2.5 / S4 1.0 / S5 1.5 / S6 −1.0 / S7 2.0",
     "basis": "规格 9.7 信号权重；S1/S7 同组取大",
     "evidence_level": "规格定值", "sensitivity": "中：影响风险红黄绿，不进档位",
     "calibration_status": "规格定值（冻结）", "status": "规格定值"},
    {"id": "P-K-T", "name": "K 判定阈值", "value": "q≤20% 且 cov≥80%→K1；q>50%→K3；cov<50% 或未填→待核验",
     "basis": "规格 7.7.3 四分类；边界 20/50/50/80 为产品经验值",
     "evidence_level": "经验假设", "sensitivity": "高：边界样本档位/封顶翻转",
     "calibration_status": "未校准", "status": "生效"},
    {"id": "P-K-W", "name": "P 能力权重表", "value": "P1—P4/P6/P7 规格值；P5/P8 均分占位 1/3",
     "basis": "规格 8.3 给出六类权重，P5/P8 表格缺失按必需项均分占位",
     "evidence_level": "六类规格定值；P5/P8 产品假设", "sensitivity": "高：权重影响 q/cov 与 K 等级",
     "calibration_status": "P5/P8 待产品确认；其余规格定值", "status": "部分占位"},
    {"id": "P-DIR", "name": "六向基线/斜率（本实现新增）", "value": "见 SIX_DIRECTION_BASELINE / SIX_DIRECTION_SLOPE",
     "basis": "规格 6.2 未给公式，本实现用 24 例随机盘分位数粗估线性映射",
     "evidence_level": "弱（无实证校准）", "sensitivity": "中：通过 D9a、K 能力分桶影响结果",
     "calibration_status": "未校准", "status": "生效（自定公式）"},
    {"id": "P-PADJ", "name": "P_adj 规则表（本实现新增）", "value": "8 条 ±2 候选规则；合计封顶 ±8",
     "basis": "规格 8.2 只给上限 ±8，具体规则表由本实现补拟",
     "evidence_level": "经验假设", "sensitivity": "中：直接平移 C_adj，可能改变 C 档边界",
     "calibration_status": "未校准，待产品评审", "status": "可整体关闭（P_ADJ_ENABLED）"},
    {"id": "P-SYM", "name": "不对称度阈值", "value": "阈值 25；C_a/C_b 按六维双视角加权",
     "basis": "规格 7.11 要求不对称时结论卡强制提示，未给数值阈值",
     "evidence_level": "经验假设", "sensitivity": "低：只影响结论卡/摘要提示，不改档位",
     "calibration_status": "待产品确认", "status": "生效（展示层）"},
    {"id": "P-CL", "name": "置信度边界阈值", "value": "时辰边界 15 分钟；节气 24 小时；真太阳时差 30 分钟",
     "basis": "规格 L0-02 / L0-03 / L0-04 显式触发条件",
     "evidence_level": "规格定值", "sensitivity": "中：决定 CL2/CL3 与双解提示",
     "calibration_status": "规格定值（冻结）", "status": "规格定值"},
]

# 3.3 中间产物验收：每类中间产物可追溯到计算版本
CALC_VERSIONS = {
    "pillars": {"label": "四柱 / 藏干 / 十神", "source": "bazi_core + lunar_python", "version": "bazixiyong@vendor"},
    "wangshuai": {"label": "旺衰 / 喜用 / 忌神", "source": "bazixiyong", "version": "bazixiyong@vendor"},
    "dayun": {"label": "大运 / 流年", "source": "lunar_python", "version": "lunar_python@vendor"},
    "six_directions": {"label": "六向 / D9a", "source": "partner_engine", "version": ENGINE_VERSION},
    "dimensions": {"label": "D1—D9a 与 D6—D8", "source": "partner_engine", "version": ENGINE_VERSION},
    "constraints": {"label": "V1—V6 约束与档位", "source": "partner_engine", "version": RULE_VERSION},
    "timeline": {"label": "L3 压力日历 / S1—S7", "source": "partner_engine", "version": ENGINE_VERSION},
    "symmetry": {"label": "对称性 / 证据账本", "source": "partner_engine", "version": ENGINE_VERSION},
    "intro": {"label": "初筛模式（初识期八字预览）", "source": "partner_engine", "version": INTRO_VERSION},
    "role": {"label": "角色化关系观察", "source": "partner_engine", "version": ROLE_VERSION},
    "marriage": {"label": "婚恋合盘（双人合盘 / 我的婚姻底色）", "source": "partner_engine", "version": MARRIAGE_VERSION},
}

# ---------------------------------------------------------------------------
# 婚恋合盘模式（marriage-2.1，规格 v1.5）：双人展示合盘倾向分（不设 A/B/C），单人无总分
# ---------------------------------------------------------------------------
# 2026-12-22 信息量重估：五维近独立（最大 |r|≈0.03，R²<0.1%），N=3000 实测 SD 约
# DAY 10.3 / SUPPLY 11.9 / TONE 13.7 / FRICTION 9.9 / MONTH_STRUCT 8.2；权重按离散度
# 方向取整并做 1% 工程平衡 → 20% / 23% / 26% / 17% / 14%（sum=1.00），避免旧权重下
# DAY+SUPPLY 占 72% 方差。
MARRIAGE_WEIGHTS = {
    "DAY": 0.20,          # 夫妻宫互动（日支纯结构）
    "SUPPLY": 0.23,       # 五行供需（唯一读取喜忌）
    "TONE": 0.26,         # 日主互动基调（日干结构）
    "FRICTION": 0.17,     # 外围摩擦（年×年 + 时×时，纯结构）
    "MONTH_STRUCT": 0.14, # 月柱互助（事业与生活）
}
MARRIAGE_WEIGHT_PLANS = {
    "A": {"DAY": 0.20, "SUPPLY": 0.23, "TONE": 0.26, "FRICTION": 0.17, "MONTH_STRUCT": 0.14},
    "B": {"DAY": 0.20, "SUPPLY": 0.20, "TONE": 0.20, "FRICTION": 0.20, "MONTH_STRUCT": 0.20},
    "C": {"DAY": 0.24, "SUPPLY": 0.28, "TONE": 0.22, "FRICTION": 0.15, "MONTH_STRUCT": 0.11},
}
MARRIAGE_WINDOW_YEARS = 5
# 旧版留档（marriage-1.0，calculation_enabled=false）；新引擎不得使用
MARRIAGE_LEGACY_LEVELS = [(75.0, "A"), (55.0, "B"), (0.0, "C")]
MARRIAGE_LEGACY_D4_REST_WEIGHTS = {
    ("month", "month"): 0.25, ("day", "month"): 0.15, ("month", "day"): 0.15,
    ("year", "year"): 0.10, ("hour", "hour"): 0.10,
}

# ---------------------------------------------------------------------------
# 初筛模式（初识期八字预览，intro-1.2）：只用八字盘面，不涉及治理/K/V/档位。
# 所有数值为 v0.4 工程假设（未校准），记录于 docs/IMPLEMENTATION_NOTES.md。
# ---------------------------------------------------------------------------
INTRO_WEIGHTS = {
    "D9a": 0.20,     # 六向互补
    "D3": 0.20,      # 五行供需
    "WINDOW": 0.15,  # 大运流年窗口（未来 3 年）
    "MONTH": 0.15,   # 月令协作底盘（替代原日支 D5 作为合伙核心）
    "SELF": 0.15,    # 双方单人盘承载力（均值，非个人评级）
    "D1": 0.10,      # 日主关系
    "D4": 0.05,      # 刑冲合害（次要摩擦信号）
}
INTRO_LEVELS = [  # (下限含, 代码, 标题, 行动层)
    (75.0, "A", "盘面互补信号较明显", "deep_talk"),
    (55.0, "B", "盘面中性，需补现实信息", "verify_first"),
    (0.0, "C", "盘面张力较明显", "caution"),
]
INTRO_LEVEL_NAMES = {
    "A": "A · 可进入深谈",
    "B": "B · 先核验再推进",
    "C": "C · 先保持联系 / 谨慎推进",
}
INTRO_LEVEL_ACTIONS = {
    "deep_talk": "建议安排 1—2 次深谈，验证过往成果、资源真实性与分工边界；可先小范围、短周期试合作。",
    "verify_first": "先补齐现实核验（履历、成果、资金/资源、履约记录），用短周期项目验证配合度，再谈长期绑定。",
    "caution": "先保持联系、不急于重投入；重点复核风险点与对方现实记录，若合作优先采用项目制/顾问制并设退出条款。",
}
INTRO_BIJIE_STRONG = 0.28      # 比劫占比“旺”阈值（沿用 SHARE_STRONG）
INTRO_BIJIE_STEM_MULTI = 2     # 天干比劫（比肩/劫财）“多透”个数阈值
INTRO_BIJIE_STEM_STRONG = 0.22 # 天干比劫多透时，比劫占比达到该值按高风险处理
INTRO_SHISHANG_STRONG = 0.28   # 食伤旺阈值
INTRO_GUANSHAN_STRONG = 0.28   # 官杀旺阈值
INTRO_YIN_STRONG = 0.30        # 印旺阈值
INTRO_CAI_STRONG = 0.32        # 财旺阈值
INTRO_CAI_WEAK = 0.08          # 财弱阈值
INTRO_WINDOW_YEARS = 3         # 大运流年窗口：基准年起 3 年
INTRO_WINDOW_SCALE = 16.0      # 窗口分 = 50 + 16 × 平均年度分（年度分约 -2.5—+2.5）
INTRO_MONTH_REL_PTS = {"六合": 8.0, "半合": 4.0, "六冲": -10.0, "三刑": -8.0,
                       "自刑": -3.0, "六害": -5.0, "相破": -3.0, "拱合": 0.0, "无": 0.0}
INTRO_MONTH_STEM_PTS = 4.0
INTRO_MONTH_STEM_WUHE_PTS = 5.0   # 月干五合：默契/绑定信号（不等同合化成功）
INTRO_MONTH_STEM_CHONG_PTS = -4.0  # 月干相冲：直接张力信号
INTRO_MONTH_DELING_PTS = 3.0
INTRO_CARRY_BASE = 60.0
INTRO_CARRY_RANGE = (20.0, 95.0)
INTRO_PARAM_REGISTRY = [
    {"id": "I-W", "name": "初筛综合权重", "value": "D9a 20% / D3 20% / 大运流年 15% / 月令底盘 15% / 单人盘承载 15% / D1 10% / D4 5%；D2 仅角色标签不计分",
     "basis": "用户确认初筛方向后由本实现拟定，替代原日支 D5 为核心", "evidence_level": "经验假设", "sensitivity": "高：决定倾向分与 A/B/C 三档",
     "calibration_status": "未校准，待样本回测", "status": "生效（仅初筛模式）"},
    {"id": "I-LV", "name": "初筛三档阈值", "value": "A ≥75；B 55—74；C <55",
     "basis": "本实现拟定；只用于初筛行动建议，不与完整诊断档位对应", "evidence_level": "经验假设", "sensitivity": "中：改变档位展示",
     "calibration_status": "未校准", "status": "生效（仅初筛模式）"},
    {"id": "I-MONTH", "name": "月令协作底盘构成", "value": "月支藏干互益（基50+25×(s_AB+s_BA)）+ 月支关系（六合+8 / 半合+4 / 六冲−10 / 三刑−8 / 自刑−3 / 六害−5 / 相破−3 / 拱合0 / 无0）+ 月干五合+5 / 月干相冲−4 + 月干喜忌互益 ±4 + 得令各 +3；五合不判合化，仅作默契/牵制信号",
     "basis": "用户纠正：合伙看月令/月柱而非日支（日支属合婚视角）；用户要求核查天干五合后补入月干关系", "evidence_level": "经验假设", "sensitivity": "中：15% 权重",
     "calibration_status": "未校准", "status": "生效（仅初筛模式）"},
    {"id": "I-D1", "name": "日主关系与五合", "value": "同气比肩 55 / 劫财 65；相生 75；相克 70（被克方以克方为用神 85 / 忌神 45）；初筛日主五合 72（用神 82 / 忌神 55，合中带克）",
     "basis": "初筛引入日主五合：五合为合中带克，基础分高于普通相克但低于相生；保留喜忌方向，不判合化", "evidence_level": "经验假设", "sensitivity": "中：10% 权重",
     "calibration_status": "未校准", "status": "生效（仅初筛模式）"},
    {"id": "I-REF", "name": "倾向分参考水位", "value": "固定种子（20261222）随机 800 组命盘组合，按 10 分位区间报告水位（如 P40—P50）；均值 51.1、标准差 8.1",
     "basis": "用户要求给倾向分提供百分比区间参照；仅用于读分，不是人群统计或成功率", "evidence_level": "工程参照", "sensitivity": "低：不参与打分",
     "calibration_status": "工程参照（样本冻结）", "status": "生效（仅初筛模式）"},
    {"id": "I-WIN", "name": "大运流年窗口", "value": "基准年起 3 年；年度分 = 0.4×流年干 + 0.6×流年支（喜 +1 / 主用 +2 / 忌 −2）+ 大运助用 +0.5 / 大运全忌 −0.5；窗口分 = 50 + 16 × 平均年度分",
     "basis": "复用 L3 年度分口径简化，不做 S1—S7 与红黄绿风险分级", "evidence_level": "经验假设", "sensitivity": "中：15% 权重",
     "calibration_status": "未校准", "status": "生效（仅初筛模式）"},
    {"id": "I-SELF", "name": "单人盘承载力", "value": "基 60；中和 +6 / 极端旺衰 −4；格局成格 +6（清纯 +8）/ 成中有败·败中有救 +1 / 真破格 −8；主用有力 +3；每项高风险 −6、中风险 −3；优势 +2（上限 95、下限 20）",
     "basis": "本实现拟定，仅用于双人倾向分的 15% 模块；不出个人分、不做个人评级", "evidence_level": "经验假设", "sensitivity": "中：只进入双人倾向分",
     "calibration_status": "未校准", "status": "生效（仅初筛模式）"},
    {"id": "I-RISK", "name": "单人盘风险信号阈值", "value": "比劫 ≥28% / 劫财透干 / 天干比劫多透（≥2 个）；食伤 ≥28% 或伤官透干；官杀 ≥28%；印 ≥30%；财 <8% 或 ≥32%；表里落差：食伤透干且印+官杀 ≥35% 且食伤 <20%",
     "basis": "用户要求补充现实向单人盘提示（比劫争利、固执、夸大承诺、表里落差、格局高低）后拟定；措辞改为盘面信号 + 现实核验动作", "evidence_level": "经验假设", "sensitivity": "高：影响单人盘画像与核验清单",
     "calibration_status": "未校准", "status": "生效（仅初筛模式）"},
    {"id": "I-CL3", "name": "初筛时辰未知（CL3）", "value": "辰 08 / 午 12 / 戌 20 候选组合取保守端（最低分）为基准，同时给出区间上下限；结果中保留原始出生（时辰为空），候选时辰单独标注",
     "basis": "沿用完整诊断 CL3 三候选时辰口径", "evidence_level": "工程近似", "sensitivity": "中：时辰未知时给出分数区间",
     "calibration_status": "工程口径（冻结）", "status": "生效（仅初筛模式）"},
    {"id": "I-INPUT", "name": "初筛输入范围", "value": "分析基准年 1900—2200 的整数（缺省 2026）；时辰 0—23；分钟 0—59；缺出生日期或输入非法 → CL4 拒出并给出中文原因",
     "basis": "防止非法输入崩溃 / 误导，统一在引擎入口校验", "evidence_level": "工程约束", "sensitivity": "低：只影响非法输入",
     "calibration_status": "工程口径（冻结）", "status": "生效（仅初筛模式）"},
]

ROLE_PARAM_REGISTRY = [
    {"id": "R-MODE", "name": "角色观察产品边界", "value": "A / B 类均输出关系级互动倾向分（盘面初筛参考）、双方个人喜用/忌神、双向线索、证据状态与核验问题；B 类不生成个人画像、不排名、不做人员选择倾向判断；所有角色均给出行动与相处建议",
     "basis": "v0.3 评审确认：传统命盘不能直接映射能力、人品、诚信、可靠性或稳定性；2026-12 体验修订增加双人盘面初筛分与落地建议", "evidence_level": "产品边界",
     "sensitivity": "高：决定输出形态与防误用", "calibration_status": "产品约束（冻结）", "status": "生效（角色模式）"},
    {"id": "R-DIR", "name": "双向方向定义", "value": "BA=对方在该角色关系中对我方呈现的线索；AB=我方对对方呈现的线索；方向分不对外展示，双向差异只作待核验提示",
     "basis": "v0.3 评审：方向分差值阈值待案例分布校准", "evidence_level": "工程假设",
     "sensitivity": "中：影响双向展示", "calibration_status": "未校准", "status": "生效（角色模式）"},
    {"id": "R-PALACE", "name": "宫位归属（工程初值）", "value": "日干、日支、日柱整体分别登记；月柱为共事节奏主位；保姆日支提高至与月柱同级",
     "basis": "v0.3 规则表要求；统一初值仅作占位，待角色化案例校准", "evidence_level": "工程假设",
     "sensitivity": "中：影响线索归属", "calibration_status": "未校准", "status": "生效（角色模式）"},
    {"id": "R-SCORE", "name": "互动倾向分（A / B 类）", "value": "D1 日主关系 20% + D3 五行供需 25% + 月令互动 25% + D4 刑冲合害 15% + 大运流年窗口 15%；0—100，仅作盘面初筛参考，不设 A/B/C 档，不排名；B 类不生成个人画像或人员选择结论；CL3 与未授权不出分",
     "basis": "复用双人确定性模块的工程权重，未经案例分布校准；不纳入任何单人画像分；B 类仅作关系级初筛阅读", "evidence_level": "工程近似",
     "sensitivity": "中：用于初筛阅读顺序，不替代现实核验", "calibration_status": "未校准", "status": "生效（role-1.0 体验修订，A / B 类）"},
    {"id": "R-SUPPLY", "name": "喜用供需口径", "value": "先看目标方 final_xiyong 喜用/忌神，再看来源方 climate_energy_raw 归一五行能量在该组五行上相对每行 20% 中性基准偏多/偏少；A / B 类均展示双方个人喜用、忌神与共同喜用；B 类仅作关系级供需阅读，不生成个人画像或人员选择结论",
     "basis": "D3 五行供需既有规则；共同喜用只做阅读提示，不等同于互相补给", "evidence_level": "工程口径",
     "sensitivity": "中：依赖完整四柱与真太阳时", "calibration_status": "工程口径", "status": "生效（role-1.0 体验修订）"},
    {"id": "R-CL3", "name": "时辰未知处理", "value": "辰 08 / 午 12 / 戌 20 候选盘分别观察；方向一致给共同结论，冲突标注不稳定，部分命中标注条件性信号；不出互动倾向分",
     "basis": "v0.3 评审：不得把最差候选盘当成确定事实", "evidence_level": "工程近似",
     "sensitivity": "中：影响置信度与线索稳定性", "calibration_status": "工程口径（冻结）", "status": "生效（角色模式）"},
]

# ---------------------------------------------------------------------------
# 群组多人合伙模式（M0）——独立于双人引擎的群组规则
# ---------------------------------------------------------------------------
GROUP_SCHEMA_VERSION = "group-0.1"
GROUP_RULE_VERSION = "group-0.1.0"
GROUP_MIN_MEMBERS = 3
GROUP_MAX_MEMBERS = 8          # 引擎可穷举上限；产品 M0 建议 3—5 人
GROUP_CL3_COMBO_LIMIT = 500    # 未知时辰候选笛卡尔积超限时只保留非时辰依赖规则
GROUP_CALC_VERSIONS = {
    "group_individual": {"label": "L1 个体命盘画像", "source": "partner_engine", "version": GROUP_RULE_VERSION},
    "group_behavior": {"label": "L1 行为倾向假设", "source": "partner_engine", "version": "behavior-0.1"},
    "group_pairwise": {"label": "L2 双人有向网络", "source": "partner_engine", "version": GROUP_RULE_VERSION},
    "group_emergence": {"label": "L3 群体结构（五行/十神/六向/跨盘三支）", "source": "partner_engine", "version": GROUP_RULE_VERSION},
    "coalition": {"label": "L4 股东会治理沙盘", "source": "partner_engine", "version": GROUP_RULE_VERSION},
    "group_capability": {"label": "L5 现实能力矩阵", "source": "partner_engine", "version": GROUP_RULE_VERSION},
    "group_sensitivity": {"label": "留一敏感性与稳定性", "source": "partner_engine", "version": GROUP_RULE_VERSION},
}
