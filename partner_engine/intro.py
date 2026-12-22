# -*- coding: utf-8 -*-
"""初筛模式（初识期八字预览，intro-1.2）。

定位：用户刚认识一个潜在合伙人、同时还有多个备选时，只基于双方八字盘面做轻量比较。
本模块：
  - 只复用排盘 / 旺衰 / 喜用 / 格局（bazi_core）与六向、D1/D3/D4/D9a；
  - 不计算五维结构、G 规则、K 能力、V 封顶、时间轴档位、最终 G1—G4 档位；
  - 合伙核心看「月令协作底盘」（月柱 / 月支），不使用日支（日支属合婚视角）；
  - 加入大运流年（未来 3 年）窗口；
  - 加入单人盘画像：格局承载力、比劫/食伤/官杀/印等现实向信号 + 现实核验动作；
  - 输出双人倾向分（0—100）与 A/B/C 三档行动提示，明确“不是成功率、不是个人评级、不排名”。
"""
from __future__ import annotations

import copy
import hashlib
import json
import math

from . import __version__, SPEC_VERSION, PRD_VERSION, constants as K
from .bazi_adapter import Chart, RefuseAnalysis, build_chart, CANDIDATE_HOURS
from .behavior_profile import behavior_tendencies
from .dimensions_c import d1_pair, d2_power, d3_supply_demand, d4_relations, d9a_complement
from .six_directions import six_direction_scores, DIRECTIONS
from .ten_gods import (
    STEM_ELEMENT, BRANCH_ELEMENT, HIDDEN_STEMS, SHENG, SHENG_BY, KE,
    ten_god, TG_CATEGORY, branch_relation, stem_relation,
)
from .timeline import _year_ganzhi, _dayun_for, _f, _state


DIRECTION_ROLES = {
    "经营与获利": "变现经营型",
    "创意与输出": "内容创意型",
    "决策与管理": "管理决策型",
    "资源与支持": "资源整合型",
    "行动与竞争": "行动开拓型",
    "风险与承载": "稳健承载型",
}

DISCLAIMERS = [
    "初筛仅基于双方八字盘面与五行十神结构，给出双人盘面倾向与行动提示，不是合作成功率预测。",
    "初筛不评价任何一方的人格、信用或能力高低，不产生单人评级、个人分、排名或淘汰结论。",
    "盘中风险提示（如比劫争利、表达夸大、固执倾向等）仅用于安排现实核验，不代表对个人的道德定性。",
    "最终是否合作，请结合真实履历、可举证成果、资金与资源证明、法律与财务尽调后自行决定。",
]


def _r(x: float, nd: int = 1) -> float:
    return round(float(x) + 0.0, nd)


def _input_digest(raw: dict) -> str:
    payload = json.dumps(raw or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _with_digest(result: dict) -> dict:
    payload = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    result["digest_sha256"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return result


def _combine_cl(cls: list[str]) -> str:
    order = {"CL1": 1, "CL2": 2, "CL3": 3, "CL4": 4}
    return max(cls, key=lambda c: order.get(c, 9)) if cls else "CL1"


def _base_meta(raw: dict, as_of_year: int) -> dict:
    return {
        "engine_version": __version__,
        "rule_version": K.RULE_VERSION,
        "spec_version": SPEC_VERSION,
        "prd_version": PRD_VERSION,
        "intro_version": K.INTRO_VERSION,
        "mode": "intro",
        "as_of_year": as_of_year,
        "input_digest_sha256": _input_digest(raw),
        "input_snapshot": copy.deepcopy(raw),
        "calc_versions": {k: copy.deepcopy(K.CALC_VERSIONS[k]) for k in ("pillars", "wangshuai", "dayun", "six_directions", "dimensions", "intro")},
    }


def _hour_missing(p: dict | None) -> bool:
    b = (p if isinstance(p, dict) else {}).get("birth")
    if not isinstance(b, dict):
        return True
    return b.get("h") is None or b.get("h") == ""


# ---------------------------------------------------------------------------
# 单人盘画像
# ---------------------------------------------------------------------------
def _stem_ten_gods(c: Chart) -> list[dict]:
    out = []
    for pos, idx in (("年干", 0), ("月干", 1), ("时干", 3)):
        gan = c.pillars[idx]["gan"]
        tg = ten_god(c.day_gan, gan)
        out.append({"pos": pos, "gan": gan, "ten_god": tg, "category": TG_CATEGORY[tg]})
    return out


def _hidden_ten_gods(c: Chart) -> set[str]:
    return {ten_god(c.day_gan, h) for p in c.pillars for h in HIDDEN_STEMS[p["zhi"]]}


def _current_dayun(c: Chart, year: int) -> dict | None:
    for d in c.da_yun:
        if d["start_year"] <= year <= d["end_year"]:
            return d
    return None


def _dayun_state(c: Chart, d: dict | None) -> str:
    """大运是否助用：favor / bad / neutral / none。"""
    if not d or not d.get("ganzhi") or len(d["ganzhi"]) < 2:
        return "none"
    eg = STEM_ELEMENT[d["ganzhi"][0]]
    ez = BRANCH_ELEMENT[d["ganzhi"][1]]
    fav = eg in c.yongshen or ez in c.yongshen
    bad = eg in c.jishen and ez in c.jishen
    if fav:
        return "favor"
    if bad:
        return "bad"
    return "neutral"


def _single_profile(c: Chart, sdir: dict, as_of_year: int) -> dict:
    """单人盘画像：信号 + 承载力分（仅作为双人倾向分的 15% 模块，不单独展示为个人分）。"""
    shares = c.shares
    up = c.upstream or {}
    ge = up.get("geju") or ""
    ge_status = up.get("ge_status") or ""
    clean = up.get("clean_level") or ""
    tag = c.tag or ""
    stems = _stem_ten_gods(c)
    stem_names = {x["ten_god"] for x in stems}
    stem_cats = {x["category"] for x in stems}
    hidden_names = _hidden_ten_gods(c)

    bij = shares["比劫"]
    shishang = shares["食伤"]
    cai = shares["财"]
    guansha = shares["官杀"]
    yin = shares["印"]
    day_el = c.day_element
    yin_el = SHENG_BY[day_el]
    cai_el = KE[day_el]

    signals: list[dict] = []

    def add(code: str, kind: str, severity: str, title: str, detail: str, verify: str = ""):
        signals.append({"code": code, "kind": kind, "severity": severity,
                        "title": title, "detail": detail, "verify": verify})

    # ---- 格局 / 承载力 ----
    if ge_status == "成格":
        if clean == "清纯":
            add("S-GEJU", "strength", "high", f"格局成格且清纯（{ge or '成格'}）",
                "格局成格、清纯不杂：事业承载力、资源整合与长期发展潜力相对较强。属于值得保持长期联系、积极争取合作的“贵人 / 强搭档”型对象（现实履历与资源仍需核验，不因格局好直接让渡主导权）。",
                "核验其平台、职级/项目体量、可举证成果与行业口碑")
        else:
            add("S-GEJU", "strength", "high", f"格局成格（{ge or '成格'}）",
                "格局成格：事业承载力与资源整合潜力较强，可保持长期联系、争取进入深谈；不代表必然成功，仍需核验现实成果。",
                "核验其平台、职级/项目体量、可举证成果与行业口碑")
    elif ge_status in ("成中有败", "败中有救"):
        add("T-GEJU", "trait", "low", f"格局{ge_status}（{ge or '格局'}）",
            "有潜力也有明显牵制，发挥受环境与搭档影响较大；适合先小范围试合作观察，不宜一开始就重绑定。",
            "用小项目或短周期合作验证其发挥是否稳定")
    elif ge_status == "真破格":
        add("R-GEJU", "risk", "high", f"格局真破格（{ge or '格局'}）",
            "格局真破格：现有资源/环境可能压制其优势，长期稳定性与兑现能力存在不确定性；不宜因单一亮点就重投入。",
            "重点核验其现实平台、近 3 年持续业绩与稳定性")

    # ---- 旺衰 ----
    if "中和" in tag:
        add("S-BAL", "strength", "med", "旺衰中和",
            "旺衰中和：节奏与承压相对稳定，合作中不容易走极端。", "")
    elif any(x in tag for x in ("无根", "极弱", "极旺")):
        add("R-EXTREME", "risk", "med", f"旺衰{tag}：节奏与承压需观察",
            f"日主{tag}：顺境时可能推进很猛，逆境或压力下波动偏大；合作节奏与现金流安排要留缓冲。",
            "观察其过去在压力期/低谷期的真实表现")
    elif tag:
        add("T-WS", "trait", "low", f"旺衰{tag}", "日主强弱偏于一端，合作中需要与互补型搭档搭配。", "")

    # ---- 比劫 / 劫财 ----
    # 天干比劫问题（用户重点关注）：劫财透干，或天干出现 ≥2 个比肩 / 劫财（多透）→ 不宜无条件简单合伙 / 均分
    bij_stems = [x["ten_god"] for x in stems if x["category"] == "比劫"]
    multi_bij = len(bij_stems) >= K.INTRO_BIJIE_STEM_MULTI
    if "劫财" in stem_names:
        sev = "high" if (bij >= K.INTRO_BIJIE_STRONG or cai < K.SHARE_WEAK or multi_bij) else "med"
        if sev == "high":
            add("R-JIECAI", "risk", "high", "劫财透干（且比劫偏重）：不适合无条件简单合伙 / 平均分配",
                f"天干透出劫财，天干比劫共 {len(bij_stems)} 个（{'、'.join(bij_stems)}），比劫占比 {bij:.0%}、财星占比 {cai:.0%}："
                "天干层面就有争主导权、争利益分配的信号。不建议无条件简单合伙或 50:50 均分股权；如要合作，必须先把出资、股权、分红、决策权与退出写成书面规则。",
                "先写股权成熟（vesting）、分红与退出规则；不接受书面规则时改项目制 / 顾问制，不做股权合伙")
        else:
            add("R-JIECAI", "risk", "med", "劫财透干：分配边界要先说清",
                "天干透出劫财：竞争意识、资源占有欲与利益边界感较强；如果股权/分红平均化，后期容易争利、搭便车或觉得“分不均”。",
                "谈清出资、股权、分红与退出；避免简单 50:50，先写书面规则")
    elif multi_bij:
        sev = "high" if (bij >= K.INTRO_BIJIE_STEM_STRONG or cai < K.SHARE_WEAK) else "med"
        if sev == "high":
            add("R-BIJIE-STEM", "risk", "high", "天干比劫多透：不适合无条件简单合伙 / 平均分配",
                f"天干出现 {len(bij_stems)} 个比肩 / 劫财（{'、'.join(bij_stems)}），比劫占比 {bij:.0%}、财星占比 {cai:.0%}："
                "合伙中容易争主导权、各自为政或争利益分配。天干层面即有争利信号，不建议无条件简单合伙或平均分配；如要合作，先定书面股权、分工与退出规则。",
                "先定书面股权、分工、分红与退出规则；先以小项目试合作，再谈长期绑定")
        else:
            add("R-BIJIE-STEM", "risk", "med", "天干比劫多透：独立意识强，分配边界要先说清",
                f"天干出现 {len(bij_stems)} 个比肩 / 劫财（{'、'.join(bij_stems)}），比劫占比 {bij:.0%}："
                "自尊心与独立意识强，适合边界清晰的合作；若平均分配或口头约定，容易在主导权与分钱上起摩擦。",
                "先定书面股权、分工、分红与退出规则，明确各自负责的领域与决策边界")
    elif "比肩" in stem_names:
        add("T-BIJIAN", "trait", "low", "比肩透干：独立意识较强",
            "天干透出比肩：自尊心与独立意识强，适合边界清晰的合作，不适合被过度指挥。",
            "明确各自负责的领域与决策边界")
    if bij >= K.INTRO_BIJIE_STRONG and (day_el in c.jishen or cai < K.SHARE_WEAK):
        add("R-BIJIE-WANG", "risk", "high", "比劫旺而为忌：不适合简单合伙 / 平均分配",
            f"比劫占比 {bij:.0%}，财星占比 {cai:.0%}：合伙容易争主导权与利益分配。若直接均分股权或口头分账，后期争议概率高；更适合项目制、顾问制、雇佣制或有明确规则的合伙。",
            "如要合作：先做股权成熟（vesting）、分红规则与退出估值；先小项目试合作")

    # ---- 食伤（表达 / 承诺） ----
    if "伤官" in stem_names:
        add("T-SHANGUAN", "trait", "low", "伤官透干：表达锋利、想法多",
            "天干透出伤官：聪明、表达强、有主见，也容易对规则和权威不耐烦；沟通时宜给足尊重与空间。",
            "重要事项用书面确认，避免只靠口头共识")
    if shishang >= K.INTRO_SHISHANG_STRONG or ("食伤" in stem_cats and shishang >= 0.20):
        sev = "high" if (shishang >= K.INTRO_SHISHANG_STRONG and yin < K.SHARE_WEAK) else "med"
        title = "食伤旺而无印收敛：表达强、承诺需重点核验（夸大风险）" if sev == "high" else "食伤旺/透：想法与愿景活跃，承诺需核验"
        detail = ("食伤占比 %.0f%%、印星仅 %.0f%%：想法多、表达强、善于描绘愿景，容易出现“说得多、落得少”或夸大承诺。"
                  "不代表一定说谎，但关键承诺必须落到里程碑与证据。" % (shishang * 100, yin * 100)) if sev == "high" else \
                 ("食伤占比 %.0f%%：表达活跃、点子多，愿意讲愿景；同时也可能承诺超出实际交付能力。" % (shishang * 100))
        add("R-SHISHANG", "risk", sev, title, detail,
            "把承诺写进里程碑与违约条款；核验近 3 年交付记录、客户评价与回款")

    # ---- 官杀 ----
    if ("正官" in stem_names and "七杀" in stem_names) or (
            "正官" in (stem_names | hidden_names) and "七杀" in (stem_names | hidden_names) and guansha >= K.INTRO_GUANSHAN_STRONG):
        add("R-GUANMIX", "risk", "med", "官杀混杂：控制感与压力感偏强",
            "正官、七杀同见：对秩序、权责和结果要求高，决策风格偏硬；也可能外在压力大、容易焦虑或过度控制。",
            "明确决策权、否决权与自主空间；观察其面对分歧时的沟通方式")
    elif "七杀" in stem_names and shishang < K.SHARE_WEAK and yin < 0.15:
        add("R-QISHA", "risk", "med", "七杀透干无制：进攻性与压迫感偏强",
            "七杀透干且缺少食伤/印星制化：做事狠、推进快，但容易给搭档造成压迫或急于求成。",
            "约定节奏、复盘机制与退出条件，避免被单一目标绑死")

    # ---- 印 ----
    if yin >= K.INTRO_YIN_STRONG:
        if yin_el in c.jishen:
            add("R-YIN-WANG", "risk", "med", "印旺为忌：依赖 / 拖延 / 判断偏慢的可能",
                f"印星占比 {yin:.0%} 且为忌：容易想得多做得慢、依赖熟悉路径或需要被推着走；需观察执行力与独立承担能力。",
                "观察其做决定和交付的速度；设定明确截止时间与责任人")
        else:
            add("T-YIN", "trait", "low", "印星偏旺：思考型、节奏偏稳",
                f"印星占比 {yin:.0%}：重视安全感、学习与信誉，决策偏谨慎，推进速度可能不如销售型选手。",
                "给足信息与准备时间，同时约定明确的交付节点")

    # ---- 财 ----
    if cai < K.INTRO_CAI_WEAK:
        add("T-CAI-WEAK", "trait", "low", "财星偏弱：成本与回款敏感度需补位",
            f"财星占比 {cai:.0%}：对成本、回款和变现的敏感度可能一般，商业化环节需要搭档补位或引入专业角色。",
            "确认谁负责定价、回款与现金流；合作前把分钱规则写清")
    elif cai >= K.INTRO_CAI_STRONG and cai_el in c.jishen:
        add("R-CAI-WANG", "risk", "med", "财旺为忌：机会导向、需盯现金流",
            f"财星占比 {cai:.0%} 且为忌：看到机会容易铺摊子，投入上限和现金流需要有人把关。",
            "约定投入上限、预算审批与止损线")

    # ---- 表里落差（谨慎表述，不做道德定性） ----
    if ("食伤" in stem_cats) and (yin + guansha) >= 0.35 and shishang < 0.20:
        add("R-EXPR-GAP", "risk", "med", "外显表达与内里取向可能有落差（表里落差风险）",
            "天干透食伤（外显健谈、想法多），但盘内印/官杀占比较高（内里偏谨慎、保守或压力感重）：可能表现为场面话多、真实想法保留。不是定性“表里不一”，而是提醒关键承诺要看记录、看书面。",
            "重要事项要求书面确认；核验其过往承诺与实际行动是否一致，不要只听口头表达")
    elif ("食伤" not in stem_cats) and shishang >= 0.25 and (yin + bij) >= 0.35:
        add("T-INNER-EXPR", "trait", "low", "内里想法多但外显收敛",
            "食伤藏于地支、天干偏印/比劫：内心有主意但未必直说，合作中需要主动对齐预期，避免互相猜测。",
            "定期做书面同步，鼓励对方把顾虑直接说出来")

    # ---- 固执 / 磨合提示 ----
    if bij >= K.INTRO_BIJIE_STRONG or yin >= K.INTRO_YIN_STRONG or guansha >= K.INTRO_GUANSHAN_STRONG:
        add("T-STUBBORN", "trait", "low", "主见强、决策弹性可能偏弱（磨合需注意）",
            "比劫/印/官杀占比较高：原则性强、不太容易被说服；与其争论立场效果差，适合用数据、书面方案和小步试错推进。",
            "磨合期先定试点期与复盘节点；用数据和书面方案沟通，避免正面硬碰")

    # ---- 当前大运（窗口信号，不计入单人承载分） ----
    dy = _current_dayun(c, as_of_year)
    dy_state = _dayun_state(c, dy)
    if dy and dy_state == "favor":
        add("W-DAYUN", "window", "low", f"当前大运 {dy['ganzhi']} 助用（{dy['start_year']}—{dy['end_year']}）",
            "当前所在大运有助于用神发挥：现阶段状态相对顺，适合推进合作沟通与试合作。", "")
    elif dy and dy_state == "bad":
        add("W-DAYUN", "window", "low", f"当前大运 {dy['ganzhi']} 偏忌（{dy['start_year']}—{dy['end_year']}）",
            "当前大运干支均为忌神：现阶段状态可能有压力或内耗，合作节奏宜放慢，多给试错空间。", "")
    elif dy:
        add("W-DAYUN", "window", "low", f"当前大运 {dy['ganzhi']}（{dy['start_year']}—{dy['end_year']}）",
            "当前大运喜忌中性：状态平稳，关键看流年与个人现实安排。", "")

    strengths = [s for s in signals if s["kind"] == "strength"]
    risks = [s for s in signals if s["kind"] == "risk"]
    traits = [s for s in signals if s["kind"] == "trait"]
    windows = [s for s in signals if s["kind"] == "window"]

    # ---- 承载力分（仅内部用于双人倾向分） ----
    score = K.INTRO_CARRY_BASE
    if "中和" in tag:
        score += 6
    elif any(x in tag for x in ("无根", "极弱", "极旺")):
        score -= 4
    elif tag:
        score += 2
    if ge_status == "成格":
        score += 8 if clean == "清纯" else 6
    elif ge_status in ("成中有败", "败中有救"):
        score += 1
    elif ge_status == "真破格":
        score -= 8
    if c.primary_wuxings and any(e in c.yongshen for e in c.primary_wuxings):
        score += 3
    for s in signals:
        if s["kind"] == "risk":
            score -= 6 if s["severity"] == "high" else 3
        elif s["kind"] == "strength":
            score += 2
    lo, hi = K.INTRO_CARRY_RANGE
    score = round(max(lo, min(hi, score)), 1)

    # ---- 六向最强方向 → 角色倾向 ----
    s_scores = sdir.get("scores") or {}
    top_dir = max(DIRECTIONS, key=lambda d: s_scores.get(d, 0)) if s_scores else ""
    top_score = s_scores.get(top_dir, 0) if top_dir else 0
    try:
        if float(top_score).is_integer():
            top_score = int(top_score)
    except (TypeError, ValueError):
        pass
    role_hint = f"{DIRECTION_ROLES.get(top_dir, '综合型')}（六向最强：{top_dir} {top_score}）" if top_dir else "综合型"

    dominant = [k for k, v in sorted(shares.items(), key=lambda kv: -kv[1]) if v >= 0.28]

    verify_items: list[str] = []
    for s in risks:
        if s.get("verify") and s["verify"] not in verify_items:
            verify_items.append(s["verify"])
    for s in strengths:
        if s.get("verify") and s["verify"] not in verify_items:
            verify_items.append(s["verify"])
    if not verify_items:
        verify_items.append("核验近 3 年可举证成果、资金/资源真实性与履约记录")

    summary = f"{ge or '格局未明'}（{ge_status or '未定'}）· {tag or '旺衰未标'} · 日主{c.day_gan}{day_el} · 喜用 {'/'.join(c.yongshen) or '—'}"
    behavior = behavior_tendencies(c, sdir)

    return {
        "tag": "",
        "name": c.name,
        "pillars": [p["gan"] + p["zhi"] for p in c.pillars],
        "day_master": c.day_gan,
        "day_element": day_el,
        "wangshuai_tag": tag,
        "geju": ge,
        "ge_status": ge_status,
        "clean_level": clean,
        "yongshen": list(c.yongshen),
        "jishen": list(c.jishen),
        "primary_wuxings": list(c.primary_wuxings),
        "ten_god_shares": {k: round(v, 4) for k, v in shares.items()},
        "stem_ten_gods": stems,
        "dominant_categories": dominant,
        "role_hint": role_hint,
        "current_dayun": dy,
        "dayun_state": dy_state,
        "summary": summary,
        "carry_score": score,
        "signals": signals,
        "behavior": behavior,
        "strengths": strengths,
        "risks": risks,
        "traits": traits,
        "window_signals": windows,
        "verify_items": verify_items,
    }


# ---------------------------------------------------------------------------
# 月令协作底盘（替代原日支 D5 作为初筛核心）
# ---------------------------------------------------------------------------
def _pillar_to_other(src: Chart, dst: Chart, pos: int) -> float:
    """src 的第 pos 柱地支藏干对 dst 喜忌的净贡献（-1—+1）。"""
    hs = HIDDEN_STEMS[src.pillars[pos]["zhi"]]
    weights = [K.D3_HIDDEN_WEIGHTS[i] for i in range(len(hs))]
    tot = sum(weights) or 1.0
    acc = 0.0
    for h, w in zip(hs, weights):
        el = STEM_ELEMENT[h]
        if el in dst.yongshen:
            acc += w / tot
        elif el in dst.jishen:
            acc -= w / tot
    return acc


def _deling(c: Chart) -> bool:
    """得令：月支本气五行与日主同五行（旺）或生助日主（相）。"""
    mel = BRANCH_ELEMENT[c.pillars[1]["zhi"]]
    return mel == c.day_element or SHENG[mel] == c.day_element


def month_chassis(a: Chart, b: Chart) -> dict:
    """D5′ 月令协作底盘：月支藏干互益 + 月支关系 + 月干五合/相冲 + 月干喜忌互益 + 得令。"""
    s_ba = _pillar_to_other(b, a, 1)   # B 月支对 A 的净贡献
    s_ab = _pillar_to_other(a, b, 1)
    base = 50.0 + 25.0 * (s_ab + s_ba)

    ma, mb = a.pillars[1], b.pillars[1]
    rel_name, rel_raw = branch_relation(ma["zhi"], mb["zhi"])
    rel_pts = K.INTRO_MONTH_REL_PTS.get(rel_name, 0.0)
    stem_rel = stem_relation(ma["gan"], mb["gan"])[0]
    stem_rel_pts = {"五合": K.INTRO_MONTH_STEM_WUHE_PTS,
                    "相冲": K.INTRO_MONTH_STEM_CHONG_PTS}.get(stem_rel, 0.0)
    if stem_rel == "五合":
        stem_rel_note = f"月干五合（{ma['gan']}{mb['gan']}）：传统上代表默契、吸引力与绑定倾向，合中带克、也带牵制；未判合化成功，不直接作吉论。"
    elif stem_rel == "相冲":
        stem_rel_note = f"月干相冲（{ma['gan']}×{mb['gan']}）：工作节奏与资源环境更容易直接碰撞，需明确协作规则。"
    else:
        stem_rel_note = ""

    stem_pts = 0.0
    stem_notes = []
    for g, dst, src_name in ((mb["gan"], a, "B"), (ma["gan"], b, "A")):
        el = STEM_ELEMENT[g]
        if el in dst.yongshen:
            stem_pts += K.INTRO_MONTH_STEM_PTS
            stem_notes.append(f"{src_name}月干{g}{el}为对方喜用（+{K.INTRO_MONTH_STEM_PTS:g}）")
        elif el in dst.jishen:
            stem_pts -= K.INTRO_MONTH_STEM_PTS
            stem_notes.append(f"{src_name}月干{g}{el}为对方忌神（-{K.INTRO_MONTH_STEM_PTS:g}）")
    dl_a, dl_b = _deling(a), _deling(b)
    dl_pts = K.INTRO_MONTH_DELING_PTS * (int(dl_a) + int(dl_b))

    score = max(0.0, min(100.0, base + rel_pts + stem_rel_pts + stem_pts + dl_pts))
    if score >= 65:
        label = "月令互补"
    elif score <= 35:
        label = "月令张力"
    else:
        label = "月令中性"

    tg_ab = ten_god(a.day_gan, mb["gan"])   # B 月干是 A 的什么十神
    tg_ba = ten_god(b.day_gan, ma["gan"])

    detail = (
        f"月柱：A {ma['gan']}{ma['zhi']} × B {mb['gan']}{mb['zhi']}；"
        f"月支藏干净贡献 A→B {s_ab:+.2f}、B→A {s_ba:+.2f}（基 {base:.1f}）；"
        f"月支关系 {rel_name}（{rel_pts:+g}）；"
        f"月干关系 {stem_rel}（{stem_rel_pts:+g}）；"
        f"{'；'.join(stem_notes) if stem_notes else '月干互益无喜忌命中（0）'}；"
        f"得令：A {'是' if dl_a else '否'} / B {'是' if dl_b else '否'}（+{dl_pts:g}）→ {score:.1f}"
    )
    plain = (
        f"月支关系：{rel_name}；月干关系：{stem_rel}"
        + (f"（{ma['gan']}{mb['gan']}五合）" if stem_rel == "五合" else "")
        + f"；得令：A{'是' if dl_a else '否'} / B{'是' if dl_b else '否'}。"
        + (stem_rel_note or ("月干喜忌互益：" + "；".join(stem_notes) if stem_notes else "月干无五合，喜忌互益未命中。"))
    )
    return {
        "key": "D5m", "name": "月令协作底盘", "score": _r(score), "subtype": label, "label": label,
        "s_AB": round(s_ab, 4), "s_BA": round(s_ba, 4),
        "month_branch_relation": rel_name, "month_branch_points": rel_pts,
        "month_stem_relation": stem_rel, "month_stem_relation_points": stem_rel_pts,
        "month_stem_relation_note": stem_rel_note,
        "stem_points": stem_pts, "deling": {"A": dl_a, "B": dl_b}, "deling_points": dl_pts,
        "month_stem_tg": {"B月干对A": tg_ab, "A月干对B": tg_ba},
        "A_month": ma["gan"] + ma["zhi"], "B_month": mb["gan"] + mb["zhi"],
        "detail": detail, "plain": plain,
        "rule_id": "I-MONTH", "rule_version": K.INTRO_VERSION,
        "note": "合伙看月令/月柱（事业底盘、资源环境），不使用日支（日支属合婚视角）；公式为初筛工程口径。",
    }


# ---------------------------------------------------------------------------
# 大运流年窗口（基准年起 3 年）
# ---------------------------------------------------------------------------
def window_analysis(a: Chart, b: Chart, as_of: int) -> dict:
    prim = {id(a): list(a.primary_wuxings), id(b): list(b.primary_wuxings)}  # id 键：A/B 同名也不串扰
    side_label = {"A": f"A（{a.name}）", "B": f"B（{b.name}）"}
    rows = []
    sc_vals: list[float] = []
    for y in range(as_of, as_of + K.INTRO_WINDOW_YEARS):
        yg, yz = _year_ganzhi(y)
        da, db = _dayun_for(a, y), _dayun_for(b, y)
        row = {
            "year": y, "ganzhi": yg + yz,
            "dayun_A": da["ganzhi"] if da else None, "dayun_B": db["ganzhi"] if db else None,
            "dayun_change_A": bool(da and da["start_year"] == y),
            "dayun_change_B": bool(db and db["start_year"] == y),
            "notes": [],
        }
        yge, yze = STEM_ELEMENT[yg], BRANCH_ELEMENT[yz]
        for tag, c, d in (("A", a, da), ("B", b, db)):
            lab = side_label[tag]
            fg = _f(yge, c, prim)
            fz = _f(yze, c, prim)
            dy_st = _dayun_state(c, d)
            sc = (K.YEAR_SCORE_GAN_WEIGHT * fg + K.YEAR_SCORE_ZHI_WEIGHT * fz
                  + K.YEAR_SCORE_DAYUN_FAVOR * (1 if dy_st == "favor" else 0)
                  - K.YEAR_SCORE_DAYUN_FAVOR * (1 if dy_st == "bad" else 0))
            sc = round(sc, 2)
            row[f"score_{tag}"] = sc
            row[f"state_{tag}"] = _state(sc)
            row[f"dayun_state_{tag}"] = dy_st
            sc_vals.append(sc)
            # 流年支冲合月支（事业/格局关键柱）
            mz = c.pillars[1]["zhi"]
            if yze and frozenset((yz, mz)) in K_LIUCHONG:
                row["notes"].append(f"流年支{yz}冲{lab}月支{mz}（事业环境/资源面易有变动，需留意节奏）")
            elif yze and frozenset((yz, mz)) in K_LIUHE:
                row["notes"].append(f"流年支{yz}合{lab}月支{mz}（事业环境有合作/资源牵动的机会）")
            if yge in c.yongshen or yze in c.yongshen:
                row["notes"].append(f"流年对{lab}含喜用五行（状态偏顺）")
            elif yge in c.jishen and yze in c.jishen:
                row["notes"].append(f"流年对{lab}为忌神五行（承压，合作节奏宜放慢）")
            if row[f"dayun_change_{tag}"]:
                row["notes"].append(f"{lab} 今年换大运（{d['ganzhi'] if d else '—'}）")
        sa, sb = row["state_A"], row["state_B"]
        if sa == "旺" and sb == "旺":
            combo, combo_cls = "同步走高", "good"
        elif sa == "衰" and sb == "衰":
            combo, combo_cls = "同步承压", "bad"
        elif sa == "平" and sb == "平":
            combo, combo_cls = "双方平稳", "flat"
        else:
            combo, combo_cls = "错峰（一方顺、一方平/承压）", "mixed"
        row["combined"] = combo
        row["combined_cls"] = combo_cls
        rows.append(row)

    avg_sc = sum(sc_vals) / len(sc_vals) if sc_vals else 0.0
    score = max(0.0, min(100.0, 50.0 + K.INTRO_WINDOW_SCALE * avg_sc))

    states_a = [r["state_A"] for r in rows]
    states_b = [r["state_B"] for r in rows]
    mixed_years = sum(1 for r in rows if r["combined_cls"] == "mixed")
    if score >= 62:
        label = "窗口偏顺"
    elif score <= 38:
        label = "窗口偏承压"
    elif mixed_years >= 2:
        label = "错峰窗口"
    else:
        label = "窗口中性"

    def _cnt(states, s):
        return states.count(s)

    summary_bits = []
    for lab, st in ((side_label["A"], states_a), (side_label["B"], states_b)):
        summary_bits.append(f"{lab}：旺 {_cnt(st,'旺')} 年 / 平 {_cnt(st,'平')} 年 / 衰 {_cnt(st,'衰')} 年")
    if label == "窗口偏顺":
        advice = "未来 3 年双方大运/流年整体偏顺，适合推进深谈或小范围试合作；仍以现实核验为准，不做“必成”判断。"
    elif label == "窗口偏承压":
        advice = "未来 3 年双方同步偏承压，外部压力容易被放大；合作宜放慢绑定节奏，先定边界、分工与退出条件。"
    elif label == "错峰窗口":
        advice = "未来 3 年呈现错峰：一方顺、一方承压；适合明确主次分工，由状态更顺的一方主导推进，另一方负责稳健把关。"
    else:
        advice = "未来 3 年整体平稳，适合正常沟通、小范围验证与建立信任，不必急于一次性重绑定。"
    summary = "；".join(summary_bits) + "。"

    return {
        "as_of_year": as_of, "years_count": K.INTRO_WINDOW_YEARS, "years": rows,
        "score": _r(score), "label": label, "advice": advice, "summary": summary,
        "rule_id": "I-WIN", "rule_version": K.INTRO_VERSION,
        "note": "窗口分 = 50 + 16 × 3 年双方年度分均值（复用 L3 年度分口径简化，不做 S1—S7 与红黄绿风险分级）。",
    }


# 直接引用合冲表（避免与 ten_gods 的私有名混淆）
from .ten_gods import LIUCHONG as K_LIUCHONG, LIUHE as K_LIUHE  # noqa: E402


# ---------------------------------------------------------------------------
# 双视角对照
# ---------------------------------------------------------------------------
def _top_dir(sdir: dict) -> tuple[str, int]:
    scores = sdir.get("scores") or {}
    d = max(DIRECTIONS, key=lambda x: scores.get(x, 0))
    return d, int(scores.get(d, 0))


def intro_symmetry(a: Chart, b: Chart, pa: dict, pb: dict, sda: dict, sdb: dict,
                   d2: dict, d3: dict, month: dict, window: dict) -> dict:
    c_ba = d3.get("c_BA", 0.0)   # B 五行对 A 的净贡献（A 获得的支持 / 被消耗，取决于正负）
    c_ab = d3.get("c_AB", 0.0)   # A 五行对 B 的净贡献

    def side(x: str) -> dict:
        opp = pb if x == "A" else pa
        own = pa if x == "A" else pb
        opp_name = opp["name"]
        own_name = own["name"]
        opp_sdir = sdb if x == "A" else sda
        own_sdir = sda if x == "A" else sdb
        opp_top, opp_sc = _top_dir(opp_sdir)
        own_top, own_sc = _top_dir(own_sdir)
        opp_c = c_ba if x == "A" else c_ab   # 对方 → 己方 的五行净贡献
        own_c = c_ab if x == "A" else c_ba   # 己方 → 对方 的五行净贡献（己方的付出）
        opp_win = window["years"][0]
        opp_dy = opp_win["dayun_B"] if x == "A" else opp_win["dayun_A"]
        opp_states = [r["state_B"] if x == "A" else r["state_A"] for r in window["years"]]
        opp_ge = opp.get("geju") or "格局未明"
        opp_gs = opp.get("ge_status") or ""
        opp_risks = "、".join(s["title"] for s in opp.get("risks", [])[:2]) or "无明显高风险信号"
        return {
            "获得的支持": f"{opp_name} 五行对{own_name}净贡献 {opp_c:+.2f}（正值=对{own_name}喜用有补益）；{opp_name} 六向较强项：{opp_top} {opp_sc}（己方较强项：{own_top} {own_sc}）",
            "承受的消耗": f"{own_name} 五行对{opp_name}净贡献 {own_c:+.2f}（即{own_name}一方的输出 / 付出；负值=付出难被对方喜忌接住）；{opp_name} 主要风险信号：{opp_risks}",
            "角色适配": f"{opp_name} 角色倾向：{opp.get('role_hint', '—')}；{opp_ge}（{opp_gs}）",
            "决策关系": f"十神权力型：{d2.get('subtype')}；{opp_name} 月干为{own_name}的{month['month_stem_tg']['B月干对A' if x == 'A' else 'A月干对B']}",
            "利益关系": f"{opp_name} 比劫 {opp.get('ten_god_shares', {}).get('比劫', 0):.0%}、财星 {opp.get('ten_god_shares', {}).get('财', 0):.0%}；月令底盘：{month.get('subtype')}",
            "长期影响": f"{opp_name} 当前大运 {opp_dy or '未推排'}；未来 3 年状态：{'/'.join(opp_states)}",
        }

    sa, sb = side("A"), side("B")
    rows = [{"name": k, "a": sa[k], "b": sb[k]} for k in
            ("获得的支持", "承受的消耗", "角色适配", "决策关系", "利益关系", "长期影响")]
    return {
        "rows": rows,
        "a_view": f"{b.name}对{a.name}的意义：" + "；".join(sa[k] for k in ("获得的支持", "角色适配", "长期影响")),
        "b_view": f"{a.name}对{b.name}的意义：" + "；".join(sb[k] for k in ("获得的支持", "角色适配", "长期影响")),
    }


# ---------------------------------------------------------------------------
# 证据账本
# ---------------------------------------------------------------------------
def _ev(eid: str, claim: str, panmian: str, rule: str, interp: str, advice: str, snap: dict) -> dict:
    return {
        "id": eid, "claim": claim, "rule_id": eid.replace("E-I-", "I-"), "rule_version": K.INTRO_VERSION,
        "four": {"panmian": panmian, "rule": rule, "interpretation": interp, "advice": advice},
        "input_snapshot": snap,
    }


def _intro_ledger(result: dict) -> list[dict]:
    pa = result["single_profiles"]["A"]
    pb = result["single_profiles"]["B"]
    rel = result["relationship"]
    m = rel["month_chassis"]
    win = result["window"]
    sc = result["score"]
    cl3_rng = result.get("cl3_range") if (result.get("cl") == "CL3" and isinstance(result.get("cl3_range"), dict)) else None
    snap_base = {
        "mode": "intro", "as_of_year": result["meta"]["as_of_year"], "cl": result.get("cl", "—"),
        "A": {"name": pa["name"], "pillars": pa["pillars"], "wangshuai": pa["wangshuai_tag"], "geju": pa["geju"], "ge_status": pa["ge_status"]},
        "B": {"name": pb["name"], "pillars": pb["pillars"], "wangshuai": pb["wangshuai_tag"], "geju": pb["geju"], "ge_status": pb["ge_status"]},
    }
    cl3_note = ""
    if cl3_rng:
        snap_base["cl3_range"] = f"{cl3_rng['min']}—{cl3_rng['max']}（基准·保守端 {sc['total']}）"
        cl3_note = f"（基准·保守端；候选时辰区间 {cl3_rng['min']}—{cl3_rng['max']} 分）"
    out: list[dict] = []
    out.append(_ev("E-I-SCORE", f"初筛倾向：{sc['total']} 分{cl3_note} · {sc['level']}（{sc['title']}）",
                   "；".join(f"{k} {v['score']}×{v['weight']:.0%}" for k, v in sc["breakdown"].items() if v["weight"] > 0)
                   + (f"；CL3 候选时辰区间 {cl3_rng['min']}—{cl3_rng['max']} 分" if cl3_rng else ""),
                   "初筛综合权重：" + "、".join(f"{k} {v['weight']:.0%}" for k, v in sc["breakdown"].items() if v["weight"] > 0)
                   + ("；时辰未知按保守端（最低分候选）作基准提示" if cl3_rng else ""),
                   f"{sc['title']}；{sc['action']}" + (f"；候选时辰区间 {cl3_rng['min']}—{cl3_rng['max']} 分" if cl3_rng else ""),
                   sc["action"], snap_base))
    for code, prof in (("A", pa), ("B", pb)):
        highs = [s for s in prof["risks"] if s["severity"] == "high"]
        strs = [s for s in prof["strengths"]]
        if strs or highs:
            out.append(_ev(f"E-I-S{code}",
                           f"{prof['name']}（{code}）单人盘：{len(strs)} 项优势信号 / {len(prof['risks'])} 项风险信号",
                           f"四柱 {' '.join(prof['pillars'])}；{prof['summary']}",
                           "单人盘画像：格局成格/清纯、旺衰中和、比劫/食伤/官杀/印/财占比与透干",
                           "；".join([s["title"] for s in strs] + [s["title"] for s in highs]) or "无高优先信号",
                           "；".join(prof["verify_items"][:3]), snap_base))
    out.append(_ev("E-I-D1", f"日主关系：{rel['D1']['subtype']} {rel['D1']['score']} 分",
                   f"A 日主 {result['persons']['A']['day_master']} × B 日主 {result['persons']['B']['day_master']}",
                   "D1 日主关系基础分 + 被克方喜忌修正", rel["D1"]["detail"], "日主同气/相生/相克只作互动方向参考，不作吉凶定性。", snap_base))
    out.append(_ev("E-I-D3", f"五行供需：{rel['D3']['subtype']} {rel['D3']['score']} 分",
                   rel["D3"]["detail"], "D3 五行供需：双向喜忌净贡献 c(B→A)、c(A→B)", f"供需象限：{rel['D3']['subtype']}",
                   "互补强则多交换资源；单向耗泄则设定边界与补偿机制。", snap_base))
    out.append(_ev("E-I-MONTH", f"月令协作底盘：{m['subtype']} {m['score']} 分",
                   f"月柱 A {m['A_month']} × B {m['B_month']}；月支关系 {m['month_branch_relation']}",
                   "月支藏干互益 + 月支关系 + 月干互益 + 得令（初筛工程口径）",
                   f"{m['detail']}", "月令看事业底盘与资源环境；月令互补可多谈资源协同，月令张力明显则先小范围试合作。", snap_base))
    out.append(_ev("E-I-D4", f"刑冲合害：{rel['D4']['subtype']} {rel['D4']['score']} 分",
                   rel["D4"]["detail"], "D4 柱对加权（含喜忌修正），权重次要", f"摩擦信号：{rel['D4']['subtype']}",
                   "冲刑多不等于不能合作，提示把分歧、节奏与退出规则提前谈清。", snap_base))
    out.append(_ev("E-I-D9A", f"六向互补：{rel['D9a']['subtype']} {rel['D9a']['score']} 分",
                   rel["D9a"]["detail"], "D9a 六向互补/缺口/重叠", f"互补：{'、'.join(rel['D9a'].get('complement') or []) or '无'}",
                   "互补项可作为分工依据；共同缺口找外部角色补位。", snap_base))
    out.append(_ev("E-I-WIN", f"大运流年窗口：{win['label']} {win['score']} 分",
                   "；".join(f"{r['year']} {r['ganzhi']} A {r['state_A']} / B {r['state_B']}" for r in win["years"]),
                   "基准年起 3 年：流年干支喜忌 + 大运助用/全忌 + 月支冲合",
                   win["summary"], win["advice"], snap_base))
    out.append(_ev("E-I-D2", f"十神权力角色：{rel['D2']['subtype']}（仅角色标签，不计分）",
                   rel["D2"]["detail"], "D2 五型：共生/金字塔/依附/散沙/双头（初筛只读角色）",
                   f"合作中可能的权力结构倾向：{rel['D2']['subtype']}", rel["D2"].get("governance", ""), snap_base))
    return out


# ---------------------------------------------------------------------------
# 单次评估
# ---------------------------------------------------------------------------
def _level_of(total: float) -> tuple[str, str, str]:
    for lower, code, title, tier in K.INTRO_LEVELS:
        if total >= lower:
            return code, title, tier
    code, title, tier = K.INTRO_LEVELS[-1][1:]
    return code, title, tier


def _person_summary(c: Chart, sdir: dict, prof: dict) -> dict:
    return {
        "name": c.name,
        "sex": c.sex or "未填",
        "birth": c.birth,
        "pillars": [p["gan"] + p["zhi"] for p in c.pillars],
        "day_master": c.day_gan,
        "day_element": c.day_element,
        "yongshen": c.yongshen,
        "jishen": c.jishen,
        "primary_wuxings": c.primary_wuxings,
        "primary_gan": c.primary_gan,
        "wangshuai_tag": c.tag,
        "ten_god_shares": {k: round(v, 4) for k, v in c.shares.items()},
        "six_directions": sdir,
        "da_yun": c.da_yun,
        "cl": c.cl,
        "cl_reasons": c.cl_reasons,
        "upstream": c.upstream,
        "warnings": c.warnings,
        "profile": prof,
    }


def _action_steps(tier: str, pa: dict, pb: dict, score_total: float) -> list[str]:
    steps = []
    if tier == "deep_talk":
        steps += [
            "安排 1—2 次深谈：围绕过往成果、资源真实性、各自角色与投入方式逐项核对。",
            "选一个周期 2—4 周、投入可控的小项目试合作，观察兑现率与沟通风格。",
            "试合作顺畅后，再谈股权/长期绑定；任何分配先写书面规则。",
        ]
    elif tier == "verify_first":
        steps += [
            "先做现实核验：履历、可举证成果、资金/资源证明、过往履约记录。",
            "用短周期或小金额项目试合作，重点看对方承诺 vs 实际交付。",
            "补齐分工、分配与退出规则后，再考虑长期合作或股权安排。",
        ]
    else:
        steps += [
            "先保持联系、不急于重投入；把对方当作长期观察对象。",
            "重点复核下方风险点与对方现实记录（业绩、口碑、履约、纠纷）。",
            "若仍要合作：优先项目制/顾问制等低绑定方式，并设明确退出条款。",
        ]
    ge_hi = [p["name"] for p in (pa, pb) if p.get("ge_status") == "成格"]
    if ge_hi:
        if tier == "deep_talk":
            how = "建议保持长期联系、积极推进深谈与合作（不错过贵人）"
        elif tier == "verify_first":
            how = "建议保持长期联系，条件谈清后积极争取合作（不错过贵人）"
        else:
            how = "仍建议保持长期联系，可优先用项目制 / 顾问制等低绑定方式合作（不错过贵人），但不作为重投入或股权绑定的理由"
        steps.append(f"贵人 / 强搭档信号：{'、'.join(ge_hi)} 格局成格，{how}；仍需核验现实履历与资源，不因“格局好”直接让渡主导权。")
    return steps



def _score_position(total: float) -> dict:
    """倾向分在参考分位表中的相对水位（仅用于读分，不是成功率或人群统计）。"""
    try:
        from .intro_reference import INTRO_SCORE_REFERENCE as ref
    except Exception:
        ref = None
    if not ref:
        return {"band": "—", "percentile": None, "label": "参考分布未加载",
                "reference_version": "", "note": "参考分位表缺失"}
    q = ref["quantiles"]
    pts = [(float(q[f"P{p}"]), float(p)) for p in range(0, 101, 10)]
    if total <= pts[0][0]:
        pct = 0.0
    elif total >= pts[-1][0]:
        pct = 100.0
    else:
        pct = 100.0
        for (s0, p0), (s1, p1) in zip(pts, pts[1:]):
            if s0 <= total <= s1:
                pct = p0 if s1 == s0 else p0 + (p1 - p0) * (total - s0) / (s1 - s0)
                break
    pct = round(pct, 1)
    lo = min(90, int(pct // 10) * 10)
    hi = lo + 10
    if pct >= 80:
        label = "相对靠前"
    elif pct >= 60:
        label = "中等偏上"
    elif pct >= 40:
        label = "中等"
    elif pct >= 20:
        label = "中等偏下"
    else:
        label = "相对靠后"
    return {
        "band": f"P{lo}–P{hi}", "percentile": pct, "label": label,
        "reference_version": ref.get("version", ""), "n": ref.get("n"),
        "mean": ref.get("mean"), "sd": ref.get("sd"),
        "note": "参考分位来自固定种子的随机命盘组合（工程参照，不是人群统计、不是成功率）",
    }


def _pair_highlights(pa: dict, pb: dict) -> list[dict]:
    """把双方亮点按「同一个位置并列」配对；一方缺项时用非强项/核验项补齐，保证左右对称。"""
    def item(prof, sig, fallback=False):
        return {
            "name": prof["name"], "title": sig["title"],
            "detail": sig["detail"].split("。")[0] + "。",
            "kind": sig.get("kind", "strength"), "fallback": fallback,
        }

    def fallback(prof, used):
        for pool in (prof.get("traits") or [], prof.get("risks") or []):
            for sig in pool:
                if sig.get("code") not in used:
                    used.add(sig.get("code"))
                    return item(prof, sig, True)
        return {"name": prof["name"], "title": "暂无强优势项", "detail": "需靠现实履历、可举证成果与试合作核验。",
                "kind": "none", "fallback": True}

    a_list, b_list = list(pa.get("strengths") or []), list(pb.get("strengths") or [])
    used_a = {s.get("code") for s in a_list}
    used_b = {s.get("code") for s in b_list}
    pairs, paired_a, paired_b = [], set(), set()
    for i, sa in enumerate(a_list):
        for j, sb in enumerate(b_list):
            if j in paired_b:
                continue
            if sa.get("code") == sb.get("code"):
                pairs.append({"a": item(pa, sa), "b": item(pb, sb)})
                paired_a.add(i); paired_b.add(j)
                break
    rest_a = [s for i, s in enumerate(a_list) if i not in paired_a]
    rest_b = [s for j, s in enumerate(b_list) if j not in paired_b]
    for sa, sb in zip(rest_a, rest_b):
        pairs.append({"a": item(pa, sa), "b": item(pb, sb)})
    for sa in rest_a[len(rest_b):]:
        pairs.append({"a": item(pa, sa), "b": fallback(pb, used_b)})
    for sb in rest_b[len(rest_a):]:
        pairs.append({"a": fallback(pa, used_a), "b": item(pb, sb)})
    return pairs


def _evaluate_intro_once(a: Chart, b: Chart, raw: dict, as_of: int) -> dict:
    sda = six_direction_scores(a)
    sdb = six_direction_scores(b)

    pa = _single_profile(a, sda, as_of)
    pb = _single_profile(b, sdb, as_of)
    pa["tag"] = "A"
    pb["tag"] = "B"
    carry_a = pa.pop("carry_score")
    carry_b = pb.pop("carry_score")

    d1 = d1_pair(a, b, include_wuhe=True)
    d2 = d2_power(a, b)
    d3 = d3_supply_demand(a, b, include_plain=True)
    d4 = d4_relations(a, b)
    d9a = d9a_complement(a, b, sda, sdb)
    month = month_chassis(a, b)
    window = window_analysis(a, b, as_of)

    self_avg = _r((carry_a + carry_b) / 2.0)
    raw_parts = {
        "D9a": (d9a["score"], d9a["detail"]),
        "D3": (d3["score"], d3.get("plain") or d3["detail"]),
        "WINDOW": (window["score"], f"{window['label']}：{window['summary']}"),
        "MONTH": (month["score"], month.get("plain") or month["detail"]),
        "SELF": (self_avg, f"双方单人盘承载力均值 {self_avg}（仅作双人倾向分模块，不输出任何一方的个人分）"),
        "D1": (d1["score"], d1["detail"]),
        "D4": (d4["score"], d4["detail"]),
    }
    breakdown = {}
    total = 0.0
    for key, weight in K.INTRO_WEIGHTS.items():
        s_val, s_detail = raw_parts[key]
        contrib = round(float(s_val) * weight, 2)
        total += contrib
        breakdown[key] = {"name": {"D9a": "六向互补", "D3": "五行供需", "WINDOW": "大运流年窗口", "MONTH": "月令协作底盘",
                                     "SELF": "单人盘承载力（双方均值）", "D1": "日主关系", "D4": "刑冲合害"}[key],
                          "score": _r(s_val), "weight": weight, "contribution": contrib, "detail": s_detail}
    # D2 仅角色，不计分
    breakdown["D2"] = {"name": "十神权力角色（不计分）", "score": d2["score"], "weight": 0.0, "contribution": 0.0,
                        "detail": f"{d2['subtype']}：{d2['detail']}"}
    total = _r(total)
    code, title, tier = _level_of(total)

    # 亮点（双方对称配对；一方缺项用非强项/核验项补齐）
    highlight_pairs = _pair_highlights(pa, pb)
    highlights: list[str] = []
    for hp in highlight_pairs:
        def _fmt(x):
            tag = "（非强项）" if x.get("fallback") else ""
            return f"{x['name']}：{tag}{x['title']} — {x['detail']}"
        highlights.append(f"{_fmt(hp['a'])} ｜ {_fmt(hp['b'])}")
    shared_highlights: list[str] = []
    if d9a.get("complement"):
        shared_highlights.append("六向互补项：" + "、".join(d9a["complement"]) + "（可作为分工依据）。")
    if window["score"] >= 62:
        shared_highlights.append(f"大运流年窗口偏顺：{window['summary']}")
    highlights.extend(shared_highlights)
    # 风险摘要
    cautions: list[str] = []
    for prof in (pa, pb):
        for s in prof["risks"]:
            if s["severity"] == "high":
                cautions.append(f"{prof['name']}：{s['title']} — {s['verify']}")
    if not cautions and d4["score"] <= 40:
        cautions.append(f"双方刑冲合害偏冲（D4 {d4['score']}）：分歧与节奏差异需提前谈清。")
    if window["score"] <= 38:
        cautions.append(f"未来 3 年双方窗口偏承压：{window['advice']}")

    verify_all: list[str] = []
    for prof in (pa, pb):
        for v in prof["verify_items"]:
            if v not in verify_all:
                verify_all.append(v)
    for generic in ("核验近 3 年可举证成果与回款记录（合同、流水、客户名单）",
                    "核验资金/资源是否真实可调动（书面意向、资产或流水证明）",
                    "安排小范围试合作，观察承诺兑现率与沟通方式"):
        if generic not in verify_all:
            verify_all.append(generic)

    notes: list[str] = []
    if not raw.get("consent"):
        notes.append("未提供初筛告知/授权确认记录（程序化调用；网页版默认全选并须确认后生成）")
    if not a.da_yun or not b.da_yun:
        notes.append("至少一方未推排大运（性别未填或大运缺失），窗口分析仅基于流年")
    try:
        latest_birth_y = max(int((a.birth or {}).get("y") or 0), int((b.birth or {}).get("y") or 0))
    except (TypeError, ValueError, AttributeError):
        latest_birth_y = 0
    if latest_birth_y and as_of < latest_birth_y:
        notes.append(f"分析基准年 {as_of} 早于至少一方出生年（最晚 {latest_birth_y} 年），未来 3 年窗口仅作示意；建议把基准年改为当前或计划合作年份")
    if (a.da_yun or b.da_yun) and not any(
            _dayun_for(a, y) or _dayun_for(b, y) for y in range(as_of, as_of + K.INTRO_WINDOW_YEARS)):
        notes.append("分析基准年起 3 年不在任何一方大运覆盖范围内（早于起运或超出大运表），窗口仅基于流年")
    d4_flipped = any(rel.get("flag") for pair in (d4.get("pairs") or []) for rel in (pair.get("relations") or []))
    if d4_flipped:
        notes.append("D4 刑冲合害命中喜忌翻号（工程近似口径），初筛仅占 5% 权重")
    notes.append("初筛不使用日支（D5 日支十神仅属完整诊断的日常体感项），合伙核心改看月令/月柱")

    rel = {"D1": d1, "D2": d2, "D3": d3, "D4": d4, "D9a": d9a, "month_chassis": month}
    sym = intro_symmetry(a, b, pa, pb, sda, sdb, d2, d3, month, window)

    action = K.INTRO_LEVEL_ACTIONS[tier]
    steps = _action_steps(tier, pa, pb, total)

    result = {
        "ok": True,
        "mode": "intro",
        "status": "正常",
        "meta": _base_meta(raw, as_of),
        "calc_version": f"{__version__}/{K.INTRO_VERSION}",
        "cl": _combine_cl([a.cl, b.cl]),
        "cl_reasons": list(a.cl_reasons) + list(b.cl_reasons),
        "persons": {"A": _person_summary(a, sda, pa), "B": _person_summary(b, sdb, pb)},
        "single_profiles": {"A": pa, "B": pb},
        "score": {
            "total": total,
            "level": code,
            "level_name": K.INTRO_LEVEL_NAMES[code],
            "title": title,
            "action_tier": tier,
            "action": action,
            "breakdown": breakdown,
            "weights": dict(K.INTRO_WEIGHTS),
            "note": "倾向分只比较“这组两人在八字盘面上的互补/张力信号”，不是合作成功率，也不是任何一方的个人评分。",
            "position": _score_position(total),
        },
        "highlights": highlights,
        "highlight_pairs": highlight_pairs,
        "shared_highlights": shared_highlights,
        "cautions": cautions,
        "relationship": rel,
        "month_chassis": month,
        "window": window,
        "symmetry": sym,
        "action_plan": {"headline": K.INTRO_LEVEL_NAMES[code] + " · " + title, "steps": steps, "verify": verify_all},
        "disclaimers": list(DISCLAIMERS),
        "notes": notes,
        "consent": copy.deepcopy(raw.get("consent")) if raw.get("consent") else None,
        "param_registry": copy.deepcopy(K.INTRO_PARAM_REGISTRY),
    }
    result["evidence_ledger"] = _intro_ledger(result)
    return result


# ---------------------------------------------------------------------------
# 对外入口
# ---------------------------------------------------------------------------
AS_OF_YEAR_MIN, AS_OF_YEAR_MAX = 1900, 2200


def _parse_as_of_year(raw: dict) -> tuple[int | None, str | None]:
    """安全解析分析基准年：缺省 2026；非法或越界返回中文原因（不抛异常）。"""
    v = raw.get("as_of_year")
    if v is None or v == "":
        return 2026, None
    if isinstance(v, bool):
        return None, "分析基准年无效（需为整数年份，如 2026）"
    try:
        f = float(v.strip()) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return None, f"分析基准年无效：{v!r}（需为整数年份，如 2026）"
    if not math.isfinite(f) or f != int(f):
        return None, f"分析基准年无效：{v!r}（需为整数年份，如 2026）"
    y = int(f)
    if not (AS_OF_YEAR_MIN <= y <= AS_OF_YEAR_MAX):
        return None, f"分析基准年 {y} 超出可评估范围（{AS_OF_YEAR_MIN}—{AS_OF_YEAR_MAX}）"
    return y, None


def analyze_intro(raw_input: dict) -> dict:
    raw = copy.deepcopy(raw_input) if isinstance(raw_input, dict) else {}
    raw["mode"] = "intro"
    if not isinstance(raw.get("consent"), dict):
        raw["consent"] = None
    as_of, as_of_err = _parse_as_of_year(raw)
    if as_of_err:
        return {"ok": False, "mode": "intro", "status": "拒出报告", "code": "CL4",
                "reason": as_of_err + " → 请把分析基准年改为 1900—2200 之间的整数年份",
                "meta": _base_meta(raw, 2026)}
    persons = raw.get("persons") if isinstance(raw.get("persons"), dict) else {}
    pa = persons.get("person_a") or persons.get("A") or raw.get("person_a") or {}
    pb = persons.get("person_b") or persons.get("B") or raw.get("person_b") or {}
    pa = pa if isinstance(pa, dict) else {}
    pb = pb if isinstance(pb, dict) else {}

    reasons_refuse: list[str] = []
    for idx, p in enumerate((pa, pb)):
        b = (p or {}).get("birth") or {}
        if not isinstance(b, dict):
            b = {}
        if not (b.get("y") and b.get("m") and b.get("d")):
            who = p.get("name") or ("当事人A" if idx == 0 else "当事人B")
            reasons_refuse.append(f"{who}：出生日期缺失")
    if reasons_refuse:
        return {"ok": False, "mode": "intro", "status": "拒出报告", "code": "CL4",
                "reason": "；".join(reasons_refuse) + " → 初筛需要双方完整出生日期（年/月/日）",
                "meta": _base_meta(raw, as_of)}

    hour_unknown = _hour_missing(pa) or _hour_missing(pb)
    if hour_unknown:
        return _analyze_intro_cl3(pa, pb, raw, as_of)

    try:
        ca = build_chart(pa, as_of_year=as_of)
        cb = build_chart(pb, as_of_year=as_of)
    except RefuseAnalysis as exc:
        return {"ok": False, "mode": "intro", "status": "拒出报告", "code": exc.code, "reason": exc.message,
                "meta": _base_meta(raw, as_of)}

    result = _evaluate_intro_once(ca, cb, raw, as_of)
    return _with_digest(result)


def _analyze_intro_cl3(pa: dict, pb: dict, raw: dict, as_of: int) -> dict:
    """时辰未知：对未知方按辰/午/戌候选时辰组合评估，取最低分（保守端）为基准并给出区间。"""
    ua, ub = _hour_missing(pa), _hour_missing(pb)
    hours_a = CANDIDATE_HOURS if ua else [pa.get("birth", {}).get("h")]
    hours_b = CANDIDATE_HOURS if ub else [pb.get("birth", {}).get("h")]
    candidates = []
    errors = []
    for ha in hours_a:
        for hb in hours_b:
            try:
                ca = build_chart(pa, as_of_year=as_of, hour_override=(int(ha) if ua else None))
                cb = build_chart(pb, as_of_year=as_of, hour_override=(int(hb) if ub else None))
            except RefuseAnalysis as exc:
                errors.append(exc.message)
                continue
            res = _evaluate_intro_once(ca, cb, raw, as_of)
            res["cl"] = "CL3"
            candidates.append({
                "hours": {"A": int(ha), "B": int(hb)},
                "total": res["score"]["total"], "level": res["score"]["level"],
                "level_name": res["score"]["level_name"],
                "_result": res,
            })
    if not candidates:
        return {"ok": False, "mode": "intro", "status": "拒出报告", "code": "CL4",
                "reason": "；".join(errors) or "候选时辰均无法完成初筛", "meta": _base_meta(raw, as_of)}

    base = min(candidates, key=lambda c: (c["total"], c["hours"]["A"], c["hours"]["B"]))
    ceiling = max(candidates, key=lambda c: (c["total"], c["hours"]["A"], c["hours"]["B"]))
    primary = copy.deepcopy(base["_result"])
    base_hours = {"A": int(base["hours"]["A"]), "B": int(base["hours"]["B"])}
    unknown_sides = [t for t, flag in (("A", ua), ("B", ub)) if flag]
    raw_by_side = {"A": pa, "B": pb}
    names = {t: primary["persons"][t].get("name", t) for t in ("A", "B")}
    # 结果中回填“原始出生信息”（时辰仍为空），并把参考候选时辰单独标注，避免把假设时辰误当成用户输入
    for tag in unknown_sides:
        person = primary["persons"][tag]
        raw_birth = raw_by_side[tag].get("birth")
        person["birth"] = copy.deepcopy(raw_birth) if isinstance(raw_birth, dict) else {}
        person["cl"] = "CL3"
        person["hour_unknown"] = True
        person["hour_assumed"] = base_hours[tag]
        person["cl_reasons"] = list(person.get("cl_reasons") or []) + [
            f"出生时辰未知：时柱与涉时柱项按保守端候选时辰 {base_hours[tag]:02d}:00 暂列，CL3 区间初筛"
        ]
        prof = (primary.get("single_profiles") or {}).get(tag)
        if isinstance(prof, dict):
            prof["hour_unknown"] = True
            prof["hour_assumed"] = base_hours[tag]
    primary["cl"] = "CL3"
    primary["cl_reasons"] = primary.get("cl_reasons", []) + [
        "时辰未知（CL3）：按三候选时辰（辰 08:00 / 午 12:00 / 戌 20:00）给出初筛分数区间；以保守端（最低分）为基准提示，补时辰后可收窄"
    ]
    primary["status"] = "区间初筛（CL3）"
    same_level = base["level"] == ceiling["level"]
    base_short = K.INTRO_LEVEL_NAMES[base["level"]].split(" · ", 1)[-1]
    ceil_short = K.INTRO_LEVEL_NAMES[ceiling["level"]].split(" · ", 1)[-1]
    if same_level:
        disp = f"区间初筛：{base['total']}—{ceiling['total']} 分（{base['level']} · {base_short}，候选时辰档位一致）"
    else:
        disp = (f"区间初筛：{base['total']}—{ceiling['total']} 分（{base['level']}—{ceiling['level']}）；"
                f"以保守端 {base['level']}（{base_short}）为基准提示，建议补出生时辰后再定")
    primary["cl3_range"] = {
        "candidate_hours": list(CANDIDATE_HOURS),
        "unknown_sides": unknown_sides,
        "unknown_names": [names[t] for t in unknown_sides],
        "base_hours": base_hours,
        "min": base["total"], "max": ceiling["total"],
        "base_level": base["level"], "base_level_name": base_short,
        "ceiling_level": ceiling["level"], "ceiling_level_name": ceil_short,
        "same_level": same_level, "display_mode": "same" if same_level else "diff",
        "display_text": disp,
        "affected": ["月令协作底盘（月干/藏干随月柱不随时辰；月支固定）", "时柱相关：时干十神、时支藏干", "六向占比（含时柱藏干）", "大运起运岁数"],
        "candidates": [{k: v for k, v in c.items() if k != "_result"} for c in candidates],
        "note": "区间只由完整候选结果给出，不做端点拼接；保守端用于基准提示，不改变“不是成功率”的边界。",
    }
    # cl3_range 挂载后重建证据账本：E-I-SCORE 的结论 / 输入快照需标明“基准·保守端 + 区间”
    primary["evidence_ledger"] = _intro_ledger(primary)
    return _with_digest(primary)