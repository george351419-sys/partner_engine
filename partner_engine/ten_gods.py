# -*- coding: utf-8 -*-
"""干支、五行、阴阳、藏干、十神、合冲刑害等基础表（自实现，教材通例）。"""
from __future__ import annotations

STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"

STEM_ELEMENT = {
    "甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
    "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水",
}
# 阳 1 / 阴 0
STEM_YINYANG = {
    "甲": 1, "乙": 0, "丙": 1, "丁": 0, "戊": 1,
    "己": 0, "庚": 1, "辛": 0, "壬": 1, "癸": 0,
}
BRANCH_ELEMENT = {
    "子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
    "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水",
}
# 地支藏干（本气 / 中气 / 余气）
HIDDEN_STEMS = {
    "子": ("癸",),
    "丑": ("己", "癸", "辛"),
    "寅": ("甲", "丙", "戊"),
    "卯": ("乙",),
    "辰": ("戊", "乙", "癸"),
    "巳": ("丙", "戊", "庚"),
    "午": ("丁", "己"),
    "未": ("己", "丁", "乙"),
    "申": ("庚", "壬", "戊"),
    "酉": ("辛",),
    "戌": ("戊", "辛", "丁"),
    "亥": ("壬", "甲"),
}

ELEMENTS = ["木", "火", "土", "金", "水"]
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}   # 我生
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}      # 我克
SHENG_BY = {v: k for k, v in SHENG.items()}   # 生我者
KE_BY = {v: k for k, v in KE.items()}         # 克我者

TEN_GODS = ["比肩", "劫财", "食神", "伤官", "偏财", "正财", "七杀", "正官", "偏印", "正印"]
TG_CATEGORY = {
    "比肩": "比劫", "劫财": "比劫",
    "食神": "食伤", "伤官": "食伤",
    "偏财": "财", "正财": "财",
    "七杀": "官杀", "正官": "官杀",
    "偏印": "印", "正印": "印",
}
CATEGORIES = ["比劫", "食伤", "财", "官杀", "印"]


def ten_god(day_gan: str, other_gan: str) -> str:
    """以 day_gan 为日主，求 other_gan 的十神名。"""
    de, oe = STEM_ELEMENT[day_gan], STEM_ELEMENT[other_gan]
    same_yy = STEM_YINYANG[day_gan] == STEM_YINYANG[other_gan]
    if de == oe:
        return "比肩" if same_yy else "劫财"
    if SHENG[de] == oe:
        return "食神" if same_yy else "伤官"
    if KE[de] == oe:
        return "偏财" if same_yy else "正财"
    if KE[oe] == de:
        return "七杀" if same_yy else "正官"
    # 生我
    return "偏印" if same_yy else "正印"


def tg_cat(day_gan: str, other_gan: str) -> str:
    return TG_CATEGORY[ten_god(day_gan, other_gan)]


def dm_relation(a_gan: str, b_gan: str) -> str:
    """日主关系：同气 / a生b / b生a / a克b / b克a。"""
    ae, be = STEM_ELEMENT[a_gan], STEM_ELEMENT[b_gan]
    if ae == be:
        return "同气"
    if SHENG[ae] == be:
        return "a生b"
    if SHENG[be] == ae:
        return "b生a"
    if KE[ae] == be:
        return "a克b"
    return "b克a"


def element_relations_of_day(day_element: str) -> dict:
    """日主视角的五行 → 十神大类：比/食伤/财/官杀/印。"""
    return {
        "比劫": day_element,
        "食伤": SHENG[day_element],
        "财": KE[day_element],
        "官杀": KE_BY[day_element],
        "印": SHENG_BY[day_element],
    }


# ---------------------------------------------------------------------------
# 合冲刑害表
# ---------------------------------------------------------------------------
LIUHE = {frozenset(p) for p in [("子", "丑"), ("寅", "亥"), ("卯", "戌"), ("辰", "酉"), ("巳", "申"), ("午", "未")]}
LIUCHONG = {frozenset(p) for p in [("子", "午"), ("丑", "未"), ("寅", "申"), ("卯", "酉"), ("辰", "戌"), ("巳", "亥")]}
LIUHAI = {frozenset(p) for p in [("子", "未"), ("丑", "午"), ("寅", "巳"), ("卯", "辰"), ("申", "亥"), ("酉", "戌")]}
LIUPO = {frozenset(p) for p in [("子", "酉"), ("卯", "午"), ("辰", "丑"), ("未", "戌"), ("寅", "亥"), ("巳", "申")]}
SANXING_PAIRS = {
    frozenset(("寅", "巳")), frozenset(("巳", "申")), frozenset(("寅", "申")),
    frozenset(("丑", "未")), frozenset(("未", "戌")), frozenset(("丑", "戌")),
    frozenset(("子", "卯")),
}
ZIXING = set("辰午酉亥")
SANHE_GROUPS = {  # 局 -> (成员, 旺支)
    "水": ({"申", "子", "辰"}, "子"),
    "木": ({"亥", "卯", "未"}, "卯"),
    "火": ({"寅", "午", "戌"}, "午"),
    "金": ({"巳", "酉", "丑"}, "酉"),
}
SANHUI_GROUPS = {
    "木": {"寅", "卯", "辰"}, "火": {"巳", "午", "未"},
    "金": {"申", "酉", "戌"}, "水": {"亥", "子", "丑"},
}

GAN_WUHE = {frozenset(p) for p in [("甲", "己"), ("乙", "庚"), ("丙", "辛"), ("丁", "壬"), ("戊", "癸")]}
GAN_CHONG = {frozenset(p) for p in [("甲", "庚"), ("乙", "辛"), ("丙", "壬"), ("丁", "癸")]}

# 五行 -> 天干
ELEMENT_STEMS = {
    "木": ("甲", "乙"), "火": ("丙", "丁"), "土": ("戊", "己"),
    "金": ("庚", "辛"), "水": ("壬", "癸"),
}


def branch_relation(a: str, b: str, *, same_chart: bool = True) -> tuple[str, float]:
    """两支关系（默认同盘/旧双人兼容）。返回 (关系名, 原始分)。

    一支可同时满足多种关系（如寅亥既六合又相破、寅巳既刑又害），
    取 |分| 最大者；同分按 冲 > 刑 > 自刑 > 害 > 破 > 六合 > 半合 > 拱合 优先。
    same_chart=False 时，相同地支不判自刑（跨不同成员命盘）。
    """
    cands: list[tuple[str, float]] = []
    s = frozenset((a, b))
    if a != b and s in LIUCHONG:
        cands.append(("六冲", -3.0))
    if a != b and s in SANXING_PAIRS:
        cands.append(("三刑", -2.5))
    if same_chart and a == b and a in ZIXING:
        cands.append(("自刑", -1.5))
    if a != b and s in LIUHAI:
        cands.append(("六害", -1.5))
    if a != b and s in LIUPO:
        cands.append(("相破", -1.0))
    if a != b and s in LIUHE:
        cands.append(("六合", 3.0))
    # 三合 / 半合 / 拱合
    for _ju, (members, wang) in SANHE_GROUPS.items():
        if a in members and b in members and a != b:
            if a == wang or b == wang:
                cands.append(("半合", 1.5))
            else:
                cands.append(("拱合", 0.0))
            break
    if not cands:
        return ("无", 0.0)
    order = {"六冲": 0, "三刑": 1, "自刑": 2, "六害": 3, "相破": 4, "六合": 5, "半合": 6, "拱合": 7}
    # 先按 |score| 降序，再按优先级
    cands.sort(key=lambda x: (-abs(x[1]), order[x[0]]))
    return cands[0]


def stem_relation(a: str, b: str) -> tuple[str, float]:
    """两天干关系：五合 / 相冲 / 相克 / 无。"""
    if a == b:
        return ("无", 0.0)
    s = frozenset((a, b))
    if s in GAN_WUHE:
        return ("五合", 3.0)
    if s in GAN_CHONG:
        return ("相冲", -1.0)
    ae, be = STEM_ELEMENT[a], STEM_ELEMENT[b]
    if KE[ae] == be or KE[be] == ae:
        return ("相克", -1.0)
    return ("无", 0.0)


def branch_relation_types(a: str, b: str, *, same_chart: bool = True) -> list[str]:
    """全量地支关系枚举（不按优先级删除叠加关系）。

    same_chart=False 用于不同成员的跨盘关系：相同地支返回 ["同支"]，不判自刑。
    同盘相同时支仅对辰/午/酉/亥返回 ["自刑"]。
    """
    out: list[str] = []
    if a == b:
        if same_chart and a in ZIXING:
            return ["自刑"]
        return ["同支"]
    pair = frozenset((a, b))
    if pair in LIUCHONG:
        out.append("六冲")
    if pair in LIUHE:
        out.append("六合")
    if pair in LIUHAI:
        out.append("六害")
    if pair in LIUPO:
        out.append("相破")
    if pair == frozenset(("子", "卯")):
        out.append("子卯刑")
    elif pair in SANXING_PAIRS:
        out.append("局部刑")
    for _ju, (members, wang) in SANHE_GROUPS.items():
        if a in members and b in members:
            out.append("半合" if (a == wang or b == wang) else "拱合")
            break
    return out or ["无"]


def stem_relation_types(a: str, b: str) -> list[str]:
    """全量天干关系枚举（保留五行关系与合/冲叠加）。"""
    out: list[str] = []
    if a == b:
        return ["同干"]
    pair = frozenset((a, b))
    if pair in GAN_WUHE:
        out.append("五合")
    if pair in GAN_CHONG:
        out.append("相冲")
    ae, be = STEM_ELEMENT[a], STEM_ELEMENT[b]
    if ae == be:
        out.append("同气")
    elif KE[ae] == be or KE[be] == ae:
        out.append("相克")
    elif SHENG[ae] == be or SHENG[be] == ae:
        out.append("相生")
    return out or ["无"]


def branch_wuxing(zhi: str) -> str:
    return BRANCH_ELEMENT[zhi]


def branch_chong(a: str, b: str) -> bool:
    return a != b and frozenset((a, b)) in LIUCHONG


def branch_he(a: str, b: str) -> bool:
    return a != b and frozenset((a, b)) in LIUHE


def branch_stimulated(year_branch: str, target: str) -> bool:
    """流年支是否引动 target 支：冲或合。"""
    return branch_chong(year_branch, target) or branch_he(year_branch, target)