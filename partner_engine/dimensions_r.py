# -*- coding: utf-8 -*-
"""R 三维：D6 财星协同、D7 官杀权力、D8 比劫分配（7.8—7.10）。

分值方向：R 维为"风险/压力"分，越高越差（R1 最低最稳，R4 最高最险）。
D_i = clamp(max(同组基础分) + Σ(冲突组取大后的修正), 0, 100)，跨组累加封顶 +30。
"""
from __future__ import annotations

from . import constants as K
from .bazi_adapter import Chart
from .ten_gods import HIDDEN_STEMS, STEM_ELEMENT, KE, KE_BY, tg_cat, ten_god


# ---------------------------------------------------------------------------
# 辅助
# ---------------------------------------------------------------------------
def _weighted_god_shares(chart: Chart) -> dict[str, float]:
    """十神十类占比（与五类同法：三天干 1.0 + 藏干 1.0/0.6/0.3 折入）。"""
    acc = {g: 0.0 for g in ("比肩", "劫财", "食神", "伤官", "偏财", "正财", "七杀", "正官", "偏印", "正印")}
    for i, p in enumerate(chart.pillars):
        if i != 2:
            acc[ten_god(chart.day_gan, p["gan"])] += 1.0
        for k, hs in enumerate(HIDDEN_STEMS[p["zhi"]]):
            acc[ten_god(chart.day_gan, hs)] += (1.0, 0.6, 0.3)[k]
    total = sum(acc.values()) or 1.0
    return {g: v / total for g, v in acc.items()}


def _level(share: float) -> str:
    if share >= K.SHARE_STRONG:
        return "强"
    if share < K.SHARE_WEAK:
        return "弱"
    return "中"


def _elem(chart: Chart, cat: str) -> str:
    from .ten_gods import SHENG, SHENG_BY
    de = chart.day_element
    return {"比劫": de, "食伤": SHENG[de], "财": KE[de], "官杀": KE_BY[de], "印": SHENG_BY[de]}[cat]


def _in_cat_group(chart: Chart, cat: str, group: list[str]) -> bool:
    return _elem(chart, cat) in group


def _aggregate_grouped(base: float, groups: list[list[tuple[float, str]]]) -> tuple[float, list[dict]]:
    """groups: 每个修正组为 [(delta, label)]；组内取最大，跨组累加，封顶 +30。"""
    total = 0.0
    ledger = []
    for idx, g in enumerate(groups, start=1):
        if not g:
            continue
        delta, label = max(g, key=lambda x: x[0])
        if delta > 0:
            total += delta
            ledger.append({"delta": delta, "label": label, "conflict_group": f"G{idx}"})
    total = min(total, float(K.R_MODIFIER_CAP))
    return max(0.0, min(100.0, base + total)), ledger


# ---------------------------------------------------------------------------
# D6 财星协同
# ---------------------------------------------------------------------------
def d6_wealth(a: Chart, b: Chart, ctx: dict) -> dict:
    ga, gb = _weighted_god_shares(a), _weighted_god_shares(b)
    ca, cb = a.shares["财"], b.shares["财"]
    la, lb = _level(ca), _level(cb)
    ta = "正财" if ga["正财"] >= ga["偏财"] else "偏财"
    tb = "正财" if gb["正财"] >= gb["偏财"] else "偏财"

    if la == "弱" and lb == "弱":
        base, base_key = K.D6_BASE_SCORES["双弱"], "双弱"
    elif (la == "弱") != (lb == "弱"):
        base, base_key = K.D6_BASE_SCORES["一强一弱"], "一强一弱"
    else:  # 双方均 ≥ 0.12（强或中）
        types = {ta, tb}
        if types == {"正财"}:
            base_key = "正财×正财"
        elif types == {"偏财"}:
            base_key = "偏财×偏财"
        else:
            base_key = "正财×偏财"
        base = K.D6_BASE_SCORES[base_key]

    groups: list[list[tuple[float, str]]] = []
    gov = ctx.get("governance") or {}
    eff = ctx.get("eff_values") or {}

    # M1 财星为忌且旺者掌资金审批权 +15（映射：单方主导 且任一方财为忌且强）
    if eff.get("decision") == "单方主导":
        hit = []
        for c, l in ((a, la), (b, lb)):
            if l == "强" and _in_cat_group(c, "财", c.jishen):
                hit.append(c.name)
        if hit:
            groups.append([(15.0, f"财星为忌且旺者掌资金审批权（{('、'.join(hit))}）")])

    # M2 双方财星皆无根 +10（无根代理：财占比 < 弱阈值）
    if la == "弱" and lb == "弱":
        groups.append([(10.0, "双方财星皆无根")])

    # M3 财星被合被冲被夺 +10（跨盘：对方柱支/干以负关系作用到本盘财星五行；或同盘比劫旺而财弱）
    hit3 = []
    from .ten_gods import branch_relation, stem_relation, BRANCH_ELEMENT, SHENG_BY
    idx_pairs = [(2, 2), (1, 1), (2, 1), (1, 2), (0, 0), (3, 3)]
    for ia, ib in idx_pairs:
        pa, pb = a.pillars[ia], b.pillars[ib]
        # 地支
        brel, braw = branch_relation(pa["zhi"], pb["zhi"])
        if braw < 0:
            if BRANCH_ELEMENT[pa["zhi"]] == KE[a.day_element]:
                hit3.append(f"{a.name}财星（{pa['zhi']}）被{brel}")
            if BRANCH_ELEMENT[pb["zhi"]] == KE[b.day_element]:
                hit3.append(f"{b.name}财星（{pb['zhi']}）被{brel}")
        # 天干
        srel, sraw = stem_relation(pa["gan"], pb["gan"])
        if sraw < 0:
            if STEM_ELEMENT[pa["gan"]] == KE[a.day_element]:
                hit3.append(f"{a.name}财星（{pa['gan']}）被{srel}")
            if STEM_ELEMENT[pb["gan"]] == KE[b.day_element]:
                hit3.append(f"{b.name}财星（{pb['gan']}）被{srel}")
    if not hit3:
        for c, l in ((a, la), (b, lb)):
            if c.shares["比劫"] >= K.SHARE_STRONG and l == "弱":
                hit3.append(f"{c.name}比劫旺而财弱（夺财）")
    if hit3:
        groups.append([(10.0, "财星被合被冲被夺：" + "；".join(sorted(set(hit3))))])

    # M4 收益一次性 +5
    income_mode = str(ctx.get("income_mode") or "")
    if "一次" in income_mode:
        groups.append([(5.0, f"收益方式为一次性（{income_mode}）")])

    # M5 投入现金为主且财星承载不足 +5（优先看显式 investment_mode；未给时回退 funding 代理）
    inv = str(ctx.get("investment_mode") or "").strip()
    cash_invest = None
    if inv:
        if inv in ("现金为主", "现金"):
            cash_invest = True
        elif any(x in inv for x in ("资源", "人力", "混合")):
            cash_invest = False
        elif "现金" in inv or "出资" in inv:
            cash_invest = True
        elif inv == "无现金出资":
            cash_invest = False
    if cash_invest is None:
        cash_invest = eff.get("funding") in ("双方出资", "单方出资", "分阶段出资") and inv != "无现金出资"
    if cash_invest and ("弱" in (la, lb)):
        groups.append([(5.0, "投入现金为主且财星承载不足（任一财弱）")])

    score, ledger = _aggregate_grouped(float(base), groups)
    detail = f"{base_key}（财占比 A={ca:.2f}[{la}·{ta}] / B={cb:.2f}[{lb}·{tb}]）基础 {base} 分"
    if ledger:
        detail += "；修正：" + "；".join(f"+{int(x['delta'])} {x['label']}" for x in ledger)
    return {
        "key": "D6", "name": "财星协同", "score": round(score, 1), "subtype": base_key,
        "base": base, "levelA": la, "levelB": lb, "typeA": ta, "typeB": tb,
        "modifiers": ledger, "detail": detail, "label": "财星协同",
    }


def _zhi_of_element(chart: Chart, element: str) -> str | None:
    from .ten_gods import BRANCH_ELEMENT
    for p in chart.pillars:
        if BRANCH_ELEMENT[p["zhi"]] == element:
            return p["zhi"]
    return None


# ---------------------------------------------------------------------------
# D7 官杀权力
# ---------------------------------------------------------------------------
def d7_power(a: Chart, b: Chart, ctx: dict) -> dict:
    ca, cb = a.shares["官杀"], b.shares["官杀"]
    la, lb = _level(ca), _level(cb)
    la_eff = "弱" if la == "中" else la  # 中 → 归弱侧
    lb_eff = "弱" if lb == "中" else lb

    a_bad = la == "强" and _in_cat_group(a, "官杀", a.jishen)
    b_bad = lb == "强" and _in_cat_group(b, "官杀", b.jishen)

    if la_eff == "强" and lb_eff == "强":
        base_key, base = "双旺", K.D7_BASE_SCORES["双旺"]
    elif a_bad or b_bad:
        base_key, base = "承压型", K.D7_BASE_SCORES["承压型"]
    elif la_eff == "弱" and lb_eff == "弱":
        base_key, base = "双弱", K.D7_BASE_SCORES["双弱"]
    else:
        base_key, base = "一旺一弱", K.D7_BASE_SCORES["一旺一弱"]

    groups: list[list[tuple[float, str]]] = []
    eff = ctx.get("eff_values") or {}
    decision = eff.get("decision")
    gov = ctx.get("governance") or {}
    status = ctx.get("status") or {}

    # ---- 冲突组「个人集权」：两条取最大 ----
    collect = []
    ds_boss = str(ctx.get("decision_status") or "").strip()
    if decision == "单方主导" or ds_boss == "一人拍板":
        hit_bad = []
        for c, bad, l in ((a, a_bad, la), (b, b_bad, lb)):
            if bad:
                hit_bad.append(c.name)
        if hit_bad and decision == "单方主导":
            collect.append((10.0, f"为忌且旺者任法人/唯一签字人（{('、'.join(hit_bad))}）"))
        # 一人拍板且该人为忌 +15（支配方日主五行 ∈ 另一方忌神；可用 decision_dominant 指定 A/B）
        boss = ctx.get("decision_boss")
        pairs = [(a, b)] if boss == "A" else ([(b, a)] if boss == "B" else [(a, b), (b, a)])
        for x, y in pairs:
            if x.day_element in y.jishen:
                collect.append((15.0, f"一人拍板且拍板人（{x.name}）日主为另一方忌神"))
                break
    if collect:
        groups.append(collect)

    # 官杀旺而无制 +10（该方 食伤<0.12 且 印<0.15）
    no_ctrl = []
    for c, l in ((a, la), (b, lb)):
        if l == "强" and c.shares["食伤"] < K.SHARE_WEAK and c.shares["印"] < 0.15:
            no_ctrl.append(c.name)
    if no_ctrl:
        groups.append([(10.0, f"官杀旺而无制（{('、'.join(no_ctrl))}）")])

    # 决策机制现状未约定 +10（显式 decision_status 优先；否则回退结构决策权状态）
    ds = str(ctx.get("decision_status") or "").strip()
    if ds:
        if ds == "未约定":
            groups.append([(10.0, "决策机制现状未约定（决策机制现状=未约定）")])
    elif status.get("decision") != "明确":
        groups.append([(10.0, f"决策机制现状未约定（{status.get('decision', '待补充')}）")])

    # 双签且双方官杀皆旺 +5（显式“双签”或结构为共同决策）
    is_dual_sign = (ds == "双签") or (not ds and decision == "共同决策")
    if is_dual_sign and la_eff == "强" and lb_eff == "强":
        groups.append([(5.0, "双签且双方官杀皆旺")])

    score, ledger = _aggregate_grouped(float(base), groups)
    detail = f"{base_key}（官杀占比 A={ca:.2f}[{la}] / B={cb:.2f}[{lb}]）基础 {base} 分"
    if ledger:
        detail += "；修正：" + "；".join(f"+{int(x['delta'])} {x['label']}" for x in ledger)
    return {
        "key": "D7", "name": "官杀权力", "score": round(score, 1), "subtype": base_key,
        "base": base, "levelA": la, "levelB": lb, "modifiers": ledger, "detail": detail, "label": "官杀权力",
    }


# ---------------------------------------------------------------------------
# D8 比劫分配
# ---------------------------------------------------------------------------
def d8_peer(a: Chart, b: Chart, ctx: dict) -> dict:
    ba, bb = a.shares["比劫"], b.shares["比劫"]
    wa, wb = ba >= K.SHARE_STRONG, bb >= K.SHARE_STRONG
    ja = _in_cat_group(a, "比劫", a.jishen)   # 日主五行 ∈ jishen
    jb = _in_cat_group(b, "比劫", b.jishen)
    ca, cb = a.shares["财"], b.shares["财"]
    any_cai_weak = ca < K.SHARE_WEAK or cb < K.SHARE_WEAK

    # 规格 7.10：构成劫夺 → 双方比劫皆旺且为忌 → 一方比劫为忌 → 双方比劫皆喜用。
    # 比劫是否“旺”只用占比阈值；是否为忌/喜用看日主五行是否在本方 jishen / yongshen。
    one_side_duo = (wa and ca < K.SHARE_WEAK) or (wb and cb < K.SHARE_WEAK)
    if one_side_duo:
        base_key = "劫夺型"
    elif wa and wb and ja and jb:
        base_key = "争利型"
    elif ja or jb:
        base_key = "单损型"
    else:
        base_key = "共享型"
    base = K.D8_BASE_SCORES[base_key]

    groups: list[list[tuple[float, str]]] = []
    gov = ctx.get("governance") or {}
    agreement_gap: list[tuple[float, str]] = []
    if gov.get("dividend_cap") is False:
        agreement_gap.append((10.0, "分红无上限"))
    if ctx.get("equity_established") and gov.get("vesting") is not True:
        agreement_gap.append((10.0, "无 vesting（成熟/回收安排）"))
    if agreement_gap:
        # 规格 7.13 示例：两项同归“协议缺位”组，组内只取最大值
        groups.append(agreement_gap)
    if (wa and wb and a.day_element == b.day_element
            and (a.day_gan == b.day_gan)):
        groups.append([(5.0, "双方比劫同气且同性")])

    score, ledger = _aggregate_grouped(float(base), groups)
    detail = f"{base_key}（比劫占比 A={ba:.2f}{'旺' if wa else '非旺'}{'/为忌' if ja else ''}；B={bb:.2f}{'旺' if wb else '非旺'}{'/为忌' if jb else ''}）基础 {base} 分"
    if ledger:
        detail += "；修正：" + "；".join(f"+{int(x['delta'])} {x['label']}" for x in ledger)
    return {
        "key": "D8", "name": "比劫分配", "score": round(score, 1), "subtype": base_key,
        "base": base, "modifiers": ledger, "detail": detail, "label": "比劫分配",
    }