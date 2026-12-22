# -*- coding: utf-8 -*-
"""婚恋合盘模式（marriage-2.1）：双人合盘 couple + 我的婚姻底色 self。

实现依据：《marriage-2.1 五维算法规则规格书（评审稿 v1.5）》
  - 双人合盘对外展示 0—100「合盘倾向分」（五维盘面结构初筛参考，不设 A/B/C 档）；
  - 五维：夫妻宫互动 DAY、五行供需 SUPPLY、日主互动 TONE、外围摩擦 FRICTION、月柱互助 MONTH_STRUCT；
  - 只有 SUPPLY 读取 yongshen / jishen；
  - 夫妻宫多重关系全量保留，分量求和后单对 ±22 截断；
  - CL3 静态依赖门控 + 12 时辰变形回归测试；补时辰差异由 marriage_cl3_diff 提供；
  - 依据账本 5 类 claim_type + limitations / contradicting_signals / evidence_status。
"""
from __future__ import annotations

import copy
import hashlib
import json
import math

from . import __version__, SPEC_VERSION, constants as K
from .bazi_adapter import CANDIDATE_HOURS, Chart, RefuseAnalysis, build_chart
from .behavior_profile import BEHAVIOR_VERSION, behavior_tendencies
from .six_directions import six_direction_scores
from .marriage_reference import MARRIAGE_SCORE_REFERENCE
from .reference import score_position
from .marriage_dimensions import (
    ACTIVITY_THRESHOLDS, ACTIVITY_WEIGHTS, CL3_FORBIDDEN_DEPS, CL3_RULE_GATE, RULE_INPUT_DEPS, _r1,
    day_dimension_v2, day_pillar_narrative, element_shares, friction_dimension_v2,
    global_branch_patterns, marriage_activity_couple, marriage_activity_single,
    month_struct_dimension_v2, rule_allowed_in_cl3, share_signals, single_relationship_profile, spouse_palace,
    spouse_star, spouse_star_category, supply_dimension_v2, ten_god_stance, tone_dimension_v2,
)
from .marriage_profiles import (
    ADVICE_BY_TEN_GOD_MAIN, DEFAULT_STAGE, DISCLAIMERS, FOCUS_CHAPTER_HINTS, FOCUS_LABELS,
    GENERAL_ADVICE, MARRIAGE_PARAM_REGISTRY, MARRIAGE_RULE_REGISTRY, MARRIAGE_VERSION, REL_TYPE_LABELS,
    STAGE_ADVICE, STAGE_LABELS, VERIFY_CHECKLIST,
)

AS_OF_YEAR_MIN, AS_OF_YEAR_MAX = 1900, 2200
STEM_CHONG_DEFAULT = True
ALL_12_BRANCHES = ("子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥")
CL3_PLACEHOLDER_HOUR = 12  # 正午占位：确保 CL3 已知年 / 月 / 日柱不因真太阳时或夏令时跨日
_STEMS = "甲乙丙丁戊己庚辛壬癸"
_HOUR_START_GAN = {"甲": "甲", "己": "甲", "乙": "丙", "庚": "丙", "丙": "戊", "辛": "戊",
                   "丁": "庚", "壬": "庚", "戊": "壬", "癸": "壬"}


def _vary_hour_branch(c: Chart, zhi: str) -> Chart:
    """保持年 / 月 / 日柱不动，只把时柱替换为指定地支（时干按五鼠遁），用于 CL3 12 时辰变形回归测试。"""
    cc = copy.deepcopy(c)
    idx = ALL_12_BRANCHES.index(zhi)
    start = _HOUR_START_GAN.get(cc.pillars[2]["gan"], "甲")
    gan = _STEMS[(_STEMS.index(start) + idx) % 10]
    cc.pillars[3] = {"gan": gan, "zhi": zhi}
    return cc
FULL_ONLY_FIELDS_COUPLE = ["SUPPLY", "FRICTION", "ACTIVITY", "SHARES_A", "SHARES_B", "STAR_A", "STAR_B"]
FULL_ONLY_FIELDS_SELF = ["SHARES", "STAR", "ACTIVITY"]


def _input_digest(raw: dict) -> str:
    payload = json.dumps(raw or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _with_digest(result: dict) -> dict:
    # 可重复调用（例如补时辰 diff 注入后重算），摘要不把旧 digest 字段计入载荷
    result.pop("digest_sha256", None)
    payload = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    result["digest_sha256"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return result


def _combine_cl(cls: list[str]) -> str:
    order = {"CL1": 1, "CL2": 2, "CL3": 3, "CL4": 4}
    return max(cls, key=lambda c: order.get(c, 9)) if cls else "CL1"


def _parse_as_of_year(raw: dict) -> tuple[int | None, str | None]:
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


def _hour_missing(p: dict | None) -> bool:
    b = (p if isinstance(p, dict) else {}).get("birth")
    if not isinstance(b, dict):
        return True
    return b.get("h") is None or b.get("h") == ""


def _base_meta(raw: dict, as_of_year: int, entry: str) -> dict:
    return {
        "engine_version": __version__,
        "rule_version": K.RULE_VERSION,
        "spec_version": SPEC_VERSION,
        "marriage_spec_version": K.MARRIAGE_SPEC_VERSION,
        "marriage_version": K.MARRIAGE_VERSION,
        "mode": "marriage",
        "entry": entry,
        "as_of_year": as_of_year,
        "input_digest_sha256": _input_digest(raw),
        "input_snapshot": copy.deepcopy(raw),
        "calc_versions": {
            **{k: copy.deepcopy(K.CALC_VERSIONS[k]) for k in ("pillars", "wangshuai", "dayun", "dimensions", "marriage")},
        },
    }


def _behavior_calc_version() -> dict:
    return {"label": "相处倾向假设", "source": "partner_engine", "version": BEHAVIOR_VERSION}


def _norm_entry(raw: dict) -> str:
    v = raw.get("entry")
    if isinstance(v, str) and v in ("couple", "self"):
        return v
    if raw.get("mode") == "self":
        return "self"
    return "couple"


def _norm_stage(raw: dict, entry: str) -> str:
    v = raw.get("relationship_stage")
    if isinstance(v, str) and v in STAGE_LABELS and (entry != "couple" or v != "single"):
        return v
    return DEFAULT_STAGE.get(entry, "dating")


def _norm_rel_type(raw: dict, entry: str) -> str:
    v = raw.get("relationship_type")
    if isinstance(v, str) and v in REL_TYPE_LABELS:
        return v
    # 规格 v1.4 §7.1：关系类型可选，默认不限定；不默认推断异性关系。
    return "unspecified"


def _flag_value(v) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on", "y")
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    return False


def _future_enabled(raw: dict) -> bool:
    """规格 v1.4 §7.1：排盘规则参数可选；未显式开启时关闭大运 / 未来议题观察。

    优先级：rules 内任一兼容字段 > 顶层兼容字段；显式 false / "false" / "0" 一律视为关闭。
    """
    rules = raw.get("rules") if isinstance(raw.get("rules"), dict) else {}
    keys = ("include_future", "future_observation", "include_dayun", "include_activity")
    for k in keys:
        if k in rules:
            return _flag_value(rules[k])
    for k in keys:
        if k in raw:
            return _flag_value(raw[k])
    return False


def _norm_focus(raw: dict) -> list[str]:
    v = raw.get("focus")
    if isinstance(v, str):
        v = [x.strip() for x in v.replace("，", ",").split(",") if x.strip()]
    if not isinstance(v, list):
        return []
    out = []
    for x in v:
        if isinstance(x, str) and x in FOCUS_LABELS and x not in out:
            out.append(x)
    return out


def _fallback_name(p: dict | None, tag: str) -> str:
    return str((p if isinstance(p, dict) else {}).get("name") or "").strip() or ("当事人A" if tag == "A" else "当事人B")


def _sex_label(sex: str | None) -> str:
    return {"male": "男", "female": "女"}.get(sex or "", "未填")


def _pillars(c: Chart) -> list[str]:
    return [p["gan"] + p["zhi"] for p in c.pillars]


def _snap_person_from_summary(p: dict) -> dict:
    return {"name": p.get("name"), "pillars": p.get("pillars"), "day_master": p.get("day_master_label"),
            "day_branch": p.get("day_branch"), "wangshuai": p.get("wangshuai_tag"), "yongshen": p.get("yongshen")}


def _person_summary(c: Chart, palace: dict, star: dict | None, el: dict | None,
                    hour_unknown: bool = False, cl3: bool = False) -> dict:
    """人物摘要。

    CL3 占位盘只用于复用不读时柱的纯结构函数：
    - 时辰未知的一侧：屏蔽占位时柱、旺衰、喜用 / 忌神与十神占比；
    - 同为 CL3 但时辰已知的一侧：保留本人真实四柱 / 旺衰 / 喜忌，但按 §5.1 统一
      隐藏十神占比与五行占比（SUPPLY 维度隐藏），且不展示任何占位结论。
    """
    shares = {k: round(v, 4) for k, v in c.shares.items()} if not hour_unknown and not cl3 else {}
    pillars = _pillars(c)
    if hour_unknown:
        pillars = pillars[:3] + ["时柱未知"]
    out = {
        "name": c.name, "sex": c.sex, "sex_label": _sex_label(c.sex), "birth": c.birth,
        "pillars": pillars, "day_master": c.day_gan, "day_element": c.day_element,
        "day_master_label": f"{c.day_gan}{c.day_element}", "day_pillar": f"{c.day_gan}{c.pillars[2]['zhi']}",
        "day_branch": c.pillars[2]["zhi"],
        "wangshuai_tag": None if hour_unknown else c.tag,
        "yongshen": [] if hour_unknown else list(c.yongshen),
        "jishen": [] if hour_unknown else list(c.jishen),
        "ten_god_shares": shares,
        "element_shares": {} if cl3 else ((el or {}).get("shares") or {}),
        "element_top": [] if cl3 else ((el or {}).get("top") or []),
        "spouse_palace": palace, "spouse_star": star,
        "cl": "CL3" if hour_unknown else c.cl,
        "cl_reasons": (["时辰未知（CL3）：时柱不展示；不展示旺衰、喜忌与十神占比"]
                       if hour_unknown else list(c.cl_reasons or [])),
        "hour_unknown": hour_unknown, "hour_assumed": None,
    }
    if hour_unknown:
        out["pillars_note"] = "时辰未知：时柱不展示；占位计算不参与任何结论"
    return out


def _focus_info(raw: dict) -> dict:
    keys = _norm_focus(raw)
    return {"keys": keys, "labels": [FOCUS_LABELS[k] for k in keys],
            "hints": [{"key": k, "label": FOCUS_LABELS[k], "chapter": FOCUS_CHAPTER_HINTS[k]} for k in keys]}


def _dedupe(items: list[str]) -> list[str]:
    out = []
    for x in items:
        x = (x or "").strip()
        if x and x not in out:
            out.append(x)
    return out


def _internal_index(dims: dict, plan: str = "A") -> dict:
    weights = K.MARRIAGE_WEIGHT_PLANS[plan]
    breakdown = {}
    raw_contributions = []
    for key in ("DAY", "SUPPLY", "TONE", "FRICTION", "MONTH_STRUCT"):
        d = dims.get(key) or {}
        if not d.get("available", True) or d.get("score") is None:
            continue
        w = float(weights[key])
        s = float(d["score"])
        raw = s * w
        raw_contributions.append(raw)
        breakdown[key] = {"key": key, "name": d["name"], "score": _r1(s), "weight": round(w, 2),
                          "contribution": round(raw, 2)}
    # 规格 §3.8：用未提前舍入的加权和计算，最后统一四舍五入到 1 位小数
    total = _r1(max(0.0, min(100.0, sum(raw_contributions)))) if len(breakdown) == 5 else None
    return {
        "plan": plan, "total": total, "breakdown": breakdown,
        "weights": dict(weights),
        "note": "五维盘面结构加权的 0—100 初筛参考分；无 A/B/C 档，不代表成功率或现实结局。",
        "rule_id": "M-W", "rule_version": MARRIAGE_VERSION,
    }


# 合盘倾向分 7 档分区（v2.1 细化：旧版 45—58 区间覆盖约 75% 样本，现拆为 4 档）
SCORE_BANDS = [
    (62.0, "high", "互补偏多", "盘面互补信号相对较多，可作为优先了解对象；仍需现实相处核验。"),
    (58.0, "lean_high", "偏互补", "盘面互补略多于磨合点，可继续接触，重点核验低分维度。"),
    (55.0, "slight_high", "略偏互补", "盘面略偏互补，但仍有两处以上需要现实核验的议题。"),
    (52.0, "balanced", "中性均衡", "盘面互补与张力接近均衡，初筛先看具体维度，不急着定论。"),
    (49.0, "slight_low", "略偏磨合", "盘面磨合信号略多，建议放慢节奏，先核对沟通与边界。"),
    (45.0, "lean_low", "偏磨合", "盘面张力偏多，建议优先核查摩擦来源与现实相处记录。"),
    (0.0, "low", "张力偏多", "盘面磨合点偏多，初筛建议放慢节奏，重点核验摩擦与沟通议题。"),
]


def _score_band(total: float) -> dict:
    """合盘倾向分 7 档分区（只描述盘面结构，不作关系去留判断）。"""
    t = float(total)
    for lo, key, label, summary in SCORE_BANDS:
        if t >= lo:
            return {"key": key, "label": label, "summary": summary}
    return {"key": "low", "label": "张力偏多", "summary": SCORE_BANDS[-1][3]}


def _public_score(internal: dict) -> dict | None:
    total = internal.get("total")
    if total is None:
        return None
    band = _score_band(float(total))
    return {
        "label": "合盘倾向分", "total": total, "max": 100,
        "band": band["label"], "band_key": band["key"], "summary": band["summary"],
        "plan": internal.get("plan", "A"),
        "breakdown": copy.deepcopy(internal.get("breakdown") or {}),
        "weights": dict(internal.get("weights") or {}),
        "position": score_position(float(total), MARRIAGE_SCORE_REFERENCE, higher_is_better=True),
        "note": "按五维盘面结构加权的 0—100 初筛参考分，便于初期筛选与横向比较；不是婚姻成功率，也不是任何一方的个人评分。",
    }


# ---------------------------------------------------------------------------
# 观察卡（最多 3 互补线索 / 最多 3 待沟通议题 / 1—3 对话问题）
# ---------------------------------------------------------------------------
def _build_observation_card(result: dict, names: dict, cl3: bool = False) -> dict:
    dims = result.get("dimensions") or {}
    clues: list[str] = []
    topics: list[str] = []
    questions: list[str] = []
    day = dims.get("DAY") or {}
    tone = dims.get("TONE") or {}
    supply = dims.get("SUPPLY") or {}
    fr = dims.get("FRICTION") or {}
    month = dims.get("MONTH_STRUCT") or {}
    activity = result.get("relationship_activity")

    def _rel_sign(r: dict) -> int:
        if isinstance(r.get("offset"), (int, float)):
            return 1 if r["offset"] > 0 else (-1 if r["offset"] < 0 else 0)
        if r.get("type") in ("六合", "半合", "拱合"):
            return 1
        if r.get("type") in ("六冲", "子卯刑", "局部刑", "自刑", "六害", "相破"):
            return -1
        return 0

    if day.get("available"):
        for r in day.get("relations") or []:
            if r["type"] == "无明显关系":
                continue
            sign = _rel_sign(r)
            if sign > 0:
                if isinstance(r.get("offset"), (int, float)):
                    clues.append(f"夫妻宫日支：{r['type']}（{r['offset']:+g}），可作为关系的黏合线索；是否落到日常仍看现实相处。")
                else:
                    clues.append(f"夫妻宫日支：{r['type']}，可作为关系的黏合线索；是否落到日常仍看现实相处。")
            elif sign < 0:
                topics.append(f"夫妻宫日支出现「{r['type']}」：提示在节奏或边界上需要更明确的沟通规则。")
        signs = [_rel_sign(r) for r in day.get("relations") or []]
        if any(x > 0 for x in signs) and any(x < 0 for x in signs):
            topics.insert(0, "夫妻宫同时有合类与冲刑类关系：不是单向“好 / 坏”，需要同时看到吸引与磨合。")
    if tone.get("available"):
        st = tone.get("stem_relation")
        if st in ("五合", "相生", "同气"):
            clues.append(f"日主关系为「{st}」：互动基调上有支持或同频线索（传统框架下的观察假设）。")
        else:
            topics.append(f"日主关系为「{st}」：表达或决定方式可能不同，重要事项先对齐目标再谈做法。")
    if supply.get("available"):
        if supply.get("score", 0) >= 62 or supply.get("subtype") == "双向互益":
            clues.append(f"五行供需偏互益（{supply.get('subtype')}）：c(A→B) {supply.get('c_AB'):+.2f} / c(B→A) {supply.get('c_BA'):+.2f}。")
        elif supply.get("subtype") == "双向消耗" or supply.get("score", 50) <= 38:
            topics.append(f"五行供需偏耗（{supply.get('subtype')}）：长期相处要核对压力点与补给方式，别把付出当理所当然。")
        elif str(supply.get("subtype", "")).startswith("单方得利"):
            topics.append(f"五行供需呈「{supply.get('subtype')}」：一方付出更容易被接住，需要核对付出是否被看见与回应。")
    if fr.get("available"):
        pos_pairs, neg_pairs = [], []
        for p in fr.get("pairs") or []:
            if p["offset"] > 0:
                pos_pairs.append(p)
            elif p["offset"] < 0:
                neg_pairs.append(p)
        for p in neg_pairs[:2]:
            topics.append(f"外围柱对「{p['pair']}」偏冲刑（{p['offset']:+g}）：可把「{p['topic']}」提前谈清楚。")
        if len(clues) < 3 and pos_pairs:
            p = pos_pairs[0]
            clues.append(f"外围柱对「{p['pair']}」偏合（{p['offset']:+g}）：在「{p['topic']}」上有可借力的默契线索。")
    if month.get("available"):
        m_zone = month.get("zone_key")
        m_label = month.get("zone_label") or month.get("label") or "混合或中性"
        if m_zone in ("strong_positive", "mild_positive"):
            clues.append(f"月柱互助分区「{m_label}」：在事业节奏、资源协作与家庭生活安排上更容易找到共同点（盘面结构线索，不等于现实一定互助）。")
        elif m_zone in ("strong_negative", "mild_negative"):
            topics.append(f"月柱互助分区「{m_label}」：事业节奏、工作安排与家庭生活分工需要更明确地约定优先级和决策方式。")
    if activity:
        high_years = [str(r["year"]) for r in activity.get("years") or [] if r.get("level") == "高"]
        if high_years:
            topics.append(f"未来 5 年中 {'、'.join(high_years)} 的议题活跃度较高：适合提前留出沟通与弹性，不代表分手或必须推进。")

    # 夫妻宫需求线索作为补充（最多 3 条）
    for tag in ("A", "B"):
        if len(clues) >= 3:
            break
        sp = (result.get("spouse_palaces") or {}).get(tag)
        if sp:
            clues.append(f"{names.get(tag, tag)} 夫妻宫本气 {sp['main_ten_god']}：{sp['main_keyword']}（亲密关系需求假设）。")

    # 对话问题：1—3 个，来自现实核验
    topic_text = " ".join(topics)
    if "冲刑" in topic_text or "夫妻宫" in topic_text:
        questions.append("当你们在节奏或边界上意见不同时，通常是谁先停下来？你们怎么约定复谈时间？")
    if "供需" in topic_text or "付出" in topic_text:
        questions.append("最近一个月，你们各自为对方做过哪些事？哪些让你觉得被看见，哪些还没有被回应？")
    if "全盘柱对" in topic_text or "月柱" in topic_text:
        questions.append("在金钱、家务、与父母距离或未来安排中，你们各自最在意的一条规则是什么？")
    if tone.get("stem_relation") in ("相克", "相冲") or len(questions) == 0:
        questions.append("意见不同时，你们如何确保双方都能把理由说完，再一起决定下一步？")
    for tag in ("A", "B"):
        sp = (result.get("spouse_palaces") or {}).get(tag)
        if sp and len(questions) < 3:
            questions.append(sp["main_verify"])
    if not questions:
        questions.append("这周你们能做的一件具体小调整是什么？做完后彼此感觉如何？")

    clues = _dedupe(clues)[:3]
    topics = _dedupe(topics)[:3]
    questions = _dedupe(questions)[:3] or ["最近一次小分歧后，你们是怎么修复的？"]
    limited = len(clues) == 0
    return {
        "complementary": clues,
        "topics": topics,
        "questions": questions,
        "limited": limited,
        "limited_text": "当前可识别的线索有限，不为了凑数而降低触发门槛。" if limited else "",
        "max_counts": {"complementary": 3, "topics": 3, "questions": 3},
        "min_questions": 1,
        "note": "互补线索 0—3 条、待沟通议题 0—3 条、对话问题 1—3 条；不足时不强行凑数。",
    }


def _advice_couple(stage: str, sp_a: dict, sp_b: dict, pa_name: str, pb_name: str,
                   activity: dict | None) -> list[str]:
    out = [STAGE_ADVICE.get(stage, "")]
    for name, sp in ((pa_name, sp_a), (pb_name, sp_b)):
        adv = ADVICE_BY_TEN_GOD_MAIN.get(sp.get("main_ten_god"))
        if adv:
            out.append(f"{name}：{adv}")
    if activity:
        high_years = [str(r["year"]) for r in activity.get("years") or [] if r.get("level") == "高"]
        if high_years:
            out.append(f"未来 5 年中 {'、'.join(high_years)} 的议题活跃度较高：搬家、异地、换工作、家庭事务等变化尽量提前沟通，留出缓冲。")
    for g in GENERAL_ADVICE:
        if len(out) < 5:
            out.append(g)
    return _dedupe(out)[:5]


def _verify_list(stage: str) -> list[str]:
    if stage in ("premarital", "married"):
        idx = [0, 1, 2, 3, 4, 5, 6]
    elif stage == "talking":
        idx = [0, 2, 3, 4, 6]
    else:
        idx = [0, 1, 2, 3, 4, 6]
    return [VERIFY_CHECKLIST[i] for i in idx]


# ---------------------------------------------------------------------------
# 依据账本（v2）
# ---------------------------------------------------------------------------
def _ledger_entry(eid: str, rule_id: str, claim: str, panmian: str, rule: str, interp: str, advice: str,
                  snap: dict, *, layer: str, claim_type: str, certainty_scope: str,
                  limitations: list[str] | None = None, contradicting_signals: list[dict] | None = None,
                  evidence_status: str = "complete_rule_trace", source_signal_ids: list[str] | None = None,
                  hour_dependency: str = "none", impact: dict | None = None) -> dict:
    e = {
        "id": eid, "rule_id": rule_id, "rule_version": MARRIAGE_VERSION,
        "layer": layer, "claim_type": claim_type, "claim": claim,
        "certainty_scope": certainty_scope,
        "limitations": list(limitations or []),
        "contradicting_signals": list(contradicting_signals or []),
        "evidence_status": evidence_status,
        "validation_level": "rule_only_not_empirical",
        "source_signal_ids": list(source_signal_ids or []),
        "hour_dependency": hour_dependency,
        "hour_independent": hour_dependency == "none",
        "four": {"panmian": panmian, "rule": rule, "interpretation": interp, "advice": advice},
        "input_snapshot": snap,
    }
    if impact:
        e["impact"] = impact
    return e


def _couple_snap(result: dict) -> dict:
    pa, pb = result["persons"]["A"], result["persons"]["B"]
    return {"mode": "marriage", "entry": "couple", "as_of_year": result["meta"]["as_of_year"], "cl": result.get("cl", "—"),
            "stage": result.get("stage_label", "—"), "rel_type": result.get("rel_type_label", "—"),
            "A": _snap_person_from_summary(pa), "B": _snap_person_from_summary(pb)}


def _self_snap(result: dict) -> dict:
    p = result["persons"]["A"]
    return {"mode": "marriage", "entry": "self", "as_of_year": result["meta"]["as_of_year"], "cl": result.get("cl", "—"),
            "stage": result.get("stage_label", "—"), "A": _snap_person_from_summary(p)}


def _couple_ledger(result: dict, only_independent: bool = False) -> list[dict]:
    snaps = _couple_snap(result)
    dims = result.get("dimensions") or {}
    pa, pb = result["persons"]["A"], result["persons"]["B"]
    ev_status = "partial_hour_missing" if result.get("cl") == "CL3" else "complete_rule_trace"
    out: list[dict] = []
    sp = result["spouse_palaces"]
    for tag, p in (("A", pa), ("B", pb)):
        palace = sp[tag]
        hidden_txt = "、".join(f"{h['gan']}（{h['ten_god']}{'，本气' if h['is_main'] else ''}）" for h in palace["hidden"])
        lim = ["本气十神只作亲密关系需求假设，不判断具体某个人", "十神解释不用于判断人品、忠诚度或外貌"]
        if palace.get("own_relations_scope") == "year_month_only":
            if p.get("hour_unknown"):
                lim.append("CL3：原局引动仅在已知三柱内（年 / 月支，日支为本宫）；时支未知未纳入")
            else:
                lim.append("CL3：仅展示已知三柱内（年 / 月支，日支为本宫）；时支未纳入")
        out.append(_ledger_entry(
            f"E-M-PALACE-{tag}", "M-SPOUSE-01",
            f"{p['name']} 夫妻宫 {palace['day_branch']}（本气 {palace['main_ten_god']}）：{palace['main_keyword']}",
            f"日支 {palace['day_branch']} 藏干：{hidden_txt}；原局关系：{palace['own_relations_text']}",
            "日支藏干十神 → 亲密关系需求线索（L2 观察假设）",
            palace["main_need"], palace["main_verify"], snaps,
            layer="calculation", claim_type="chart_fact", certainty_scope="date_structural",
            limitations=lim, source_signal_ids=[f"SIG-PALACE-{tag}"], hour_dependency="none",
            evidence_status=ev_status, impact={"dimension": "夫妻宫互动"}))

    def _score_txt(d: dict) -> str:
        sc = d.get("score")
        return f"{sc:.1f}" if isinstance(sc, (int, float)) else "定性"

    def add_pair(key: str, fact_eid: str, hyp_eid: str, hyp_type: str, fact_claim: str,
                 fact_text: str, rule_text: str, hyp_text: str, hyp_advice: str, scope: str,
                 hour_dep: str, limitations: list[str], signal_prefix: str):
        d = dims.get(key) or {}
        if not d.get("available"):
            return
        contra = d.get("contradicting_signals") or []
        sig_ids = [x.get("signal_id") for x in contra if x.get("signal_id")]
        if key == "DAY":
            sig_ids += [f"SIG-DAY-{r['type']}" for r in (d.get("relations") or [])]
        elif key == "SUPPLY":
            sig_ids += ["SIG-SUPPLY-AB", "SIG-SUPPLY-BA"]
        elif key == "FRICTION":
            sig_ids += [f"SIG-FR-{p['code']}" for p in (d.get("pairs") or [])]
        elif key == "MONTH_STRUCT":
            sig_ids += ["SIG-MONTH"]
        sig_ids = _dedupe(sig_ids) or [signal_prefix]
        zone = d.get("zone_label")
        direction_label = d.get("label") or d.get("subtype") or "—"
        public_label = f"{direction_label} · {zone}" if zone else direction_label
        out.append(_ledger_entry(
            fact_eid, d["rule_id"], fact_claim, fact_text, rule_text,
            f"{d['name']} = {_score_txt(d)}（{public_label}）；只描述结构线索。", hyp_advice, snaps,
            layer="calculation", claim_type="rule_trigger", certainty_scope=scope,
            limitations=limitations, contradicting_signals=contra, evidence_status=ev_status,
            source_signal_ids=sig_ids,
            hour_dependency=hour_dep,
            impact={"score": d["score"], "dimension": d["name"]}))
        out.append(_ledger_entry(
            hyp_eid, d["rule_id"], f"{d['name']}互动假设：{public_label}", fact_text, rule_text,
            hyp_text, hyp_advice, snaps, layer="hypothesis", claim_type=hyp_type,
            certainty_scope=scope, limitations=limitations, contradicting_signals=contra,
            evidence_status=ev_status, source_signal_ids=[f"{signal_prefix}-H"], hour_dependency=hour_dep))

    day = dims.get("DAY") or {}
    day_zone = day.get("zone_label")
    day_public = f"{day.get('label', '—')} · {day_zone}" if day_zone else day.get("label", "—")
    add_pair(
        "DAY", "E-M-DAY-TRIGGER", "E-M-DAY-H", "interaction_hypothesis",
        f"夫妻宫互动：{day_public}（{_score_txt(day)}）",
        f"日支 {day.get('chars', '—')}：{day.get('detail', '—')}",
        "DAY = clamp(50 + clamp(Σ地支结构分量, −22, +22), 0, 100)；不读喜忌；完整三合 / 三刑不计日支分",
        "传统框架下，合类可作黏合线索，冲刑害破可作边界与沟通议题线索；多重关系并存时不能只取单边结论。",
        "把对应结构当作观察假设，用现实相处核验；同时看到相反方向信号。",
        "date_structural", "none",
        ["只衡量双方日支两支结构关系", "不包含藏干供需、原局旺衰与外部引动"],
        "SIG-DAY",
    )
    tone = dims.get("TONE") or {}
    tone_zone = tone.get("zone_label")
    tone_public = f"{tone.get('stem_relation', '—')} · {tone_zone}" if tone_zone else tone.get("stem_relation", "—")
    add_pair(
        "TONE", "E-M-TONE-TRIGGER", "E-M-TONE-H", "rule_interpretation",
        f"日主互动：{tone_public}（{_score_txt(tone)}）",
        tone.get("detail", "—"),
        "TONE = 50 + stem_offset(stem_rel(A.day_gan, B.day_gan))；可配置天干相冲开关",
        "结构类型、传统解释方向与产品内部赋值三者分离；78 / 70 / 60 / 42 / 36 为产品内部排序值，不是传统理论分或统计。",
        "把互动基调作为沟通方式的观察假设，不评价任何一方人品。",
        "date_structural", "none",
        ["只读日干结构，不含喜忌修正", "相克 = 42、相冲 = 36，已与中性基线分开；负值只表示结构张力方向，不评价个人"],
        "SIG-TONE",
    )
    sup = dims.get("SUPPLY") or {}
    sup_zone = sup.get("zone_label")
    sup_public = f"{sup.get('subtype', '—')} · {sup_zone}" if sup_zone else sup.get("subtype", "—")
    add_pair(
        "SUPPLY", "E-M-SUPPLY-TRIGGER", "E-M-SUPPLY-H", "interaction_hypothesis",
        f"五行供需：{sup_public}（{_score_txt(sup)}）",
        sup.get("detail", "—"),
        "W=bazixiyong climate_energy_raw 归一（ΣW=1）；P∈{+1,0,−1}（喜用/中性/忌神）；先看目标方喜用，再看来源方在该组五行上相对每行 20% 基准的净超额；SUPPLY=50+50×(c_AB+c_BA)/2",
        "供需象限表示盘面五行对彼此喜用 / 忌神的净贡献方向；c 为正不等于现实一定受益，需核对付出是否被看见。",
        "互补强的部分多交换支持；单向或消耗时把压力点与补给方式说出来。",
        "full_chart_supply", "full",
        ["唯一读取喜用 / 忌神的维度", "c ∈ [−1,+1] 为归一化权重结果，不代表现实事件概率"],
        "SIG-SUPPLY",
    )
    fr = dims.get("FRICTION") or {}
    fr_zone = fr.get("zone_label")
    fr_public = f"{fr.get('label', '—')} · {fr_zone}" if fr_zone else fr.get("label", "—")
    add_pair(
        "FRICTION", "E-M-FRICTION-TRIGGER", "E-M-FRICTION-H", "interaction_hypothesis",
        f"外围摩擦：{fr_public}（{_score_txt(fr)}）",
        fr.get("detail", "—"),
        "FRICTION = clamp(50 + 0.50×年×年 offset + 0.50×时×时 offset, 0, 100)；无喜忌修正",
        "外围摩擦只描述年×年（原生家庭、成长背景）与时×时（未来规划、私人空间）两组同类柱相配；日干×日干归 TONE、日支×日支归 DAY，月×月单列月柱互助，不重复计分；日×月 / 月×日交叉无直接经典依据，已移除。",
        "冲刑信号多不等于不能在一起；把原生家庭边界与未来规划提前说清规则。",
        "full_chart_structural", "full",
        ["仅计算年×年与时×时两组同类柱对，不重复计分日柱与月柱", "不读取喜用 / 忌神 / 旺衰", "不是完整传统婚配法"],
        "SIG-FR",
    )
    month = dims.get("MONTH_STRUCT") or {}
    month_zone = month.get("zone_label")
    month_public = f"{month.get('label', '—')} · {month_zone}" if month_zone else month.get("label", "—")
    add_pair(
        "MONTH_STRUCT", "E-M-MONTH-TRIGGER", "E-M-MONTH-H", "interaction_hypothesis",
        f"月柱互助：{month_public}（{_score_txt(month)}）",
        month.get("detail", "—"),
        "MONTH_STRUCT = 0.7×月支结构分 + 0.3×月干结构分；月×月直接相配，不读喜忌 / 得令",
        "月柱×月柱是传统四柱合婚的同类柱相配；现代转译为事业节奏、资源协作与家庭生活安排的互助线索，不代表现实事业能力、收入或必然旺夫 / 旺妻。",
        "把彼此的工作节奏、资源边界、家务分工与居住安排说清楚；事业互助看现实履历、资源与履约。",
        "date_structural", "none",
        ["只读月干 / 月支结构", "月支 / 月干复用日支 / 日干映射仅为工程统一赋值，理论上不等价", "事业互助是解释假设，不是现实能力或收入评价"],
        "SIG-MONTH",
    )
    act = result.get("relationship_activity")
    if act:
        tr = "；".join(f"{r['year']} {r['ganzhi']} {r['level']}活跃/{r['sync_label']}（{r['total_points']}分）" for r in act["years"])
        out.append(_ledger_entry(
            "E-M-ACTIVITY-TRIGGER", "M-ACTIVITY-01", "未来 5 年关系议题观察（活跃度 + 同步度）",
            tr, "年度信号：流年支与夫妻宫全部结构关系 + 换大运；权重 六冲3 / 刑害2 / 合破1 / 换运2；低≤1、中2—4、高≥5",
            "只描述结构性议题活跃度与双方同步度，不预测结婚 / 分手，不使用配偶星与喜忌计分。",
            "高活跃年份提前沟通、留出弹性；低活跃年份按日常节奏经营。", snaps,
            layer="calculation", claim_type="rule_trigger", certainty_scope="time_window",
            limitations=["阈值与权重为暂定产品参数", "不构成吉凶、婚期或脱单预测"],
            source_signal_ids=["SIG-ACTIVITY"], hour_dependency="full", impact={"dimension": "关系议题观察"}))
        out.append(_ledger_entry(
            "E-M-ACTIVITY-H", "M-ACTIVITY-01", "议题活跃年份是沟通安排提示，不是结局预测",
            tr, "同一年同侧同规则类型去重；跨年不累积；大运切换与流年引动分开计信号",
            "活跃度只表示该年夫妻宫被结构关系引动的数量与强度；同步度只表示双方是否同年被引动。",
            "把高活跃年份当成提前安排沟通的提醒，而不是等待事件发生。", snaps,
            layer="hypothesis", claim_type="interaction_hypothesis", certainty_scope="time_window",
            limitations=["未使用现实事件样本验证"], source_signal_ids=["SIG-ACTIVITY-H"], hour_dependency="full"))

    stars = result.get("spouse_stars") or {}
    for tag, star in stars.items():
        if not star:
            continue
        out.append(_ledger_entry(
            f"E-M-STAR-{tag}", "M-STAR-01",
            f"{result['persons'][tag]['name']} 的伴侣星（辅助）：{star['label']}占比 {round(star['share'] * 100)}%",
            star["summary"], "传统参考：男命财星、女命官杀为伴侣星（仅明确异性关系；不计分、不进入议题观察）",
            "伴侣星只提示亲密关系里关注什么、容易被什么特质吸引，不用于判断对方长相、身份或人品。",
            "把伴侣星当自我理解的辅助线索，具体仍看真实相处与承诺兑现。", snaps,
            layer="hypothesis", claim_type="rule_interpretation", certainty_scope="full_chart_structural",
            limitations=["传统口径，非现实统计", "仅辅助叙事，不计分"], source_signal_ids=[f"SIG-STAR-{tag}"],
            hour_dependency="full", impact={"dimension": "各自婚姻底色"}))

    card = result.get("observation_card") or {}
    for i, q in enumerate(card.get("questions") or [], 1):
        out.append(_ledger_entry(
            f"E-M-ASK-{i}", "M-CARD-01", q, "由观察卡触发的现实沟通问题", "L3 现实确认问题：由双方共同讨论，不设计单方面测试",
            "对话问题用于核实彼此的真实感受与安排，不是测试伴侣、设套或判断人品的工具。",
            "找一个双方都不疲惫的时间，各自回答并复述对方在意的点。", snaps,
            layer="verification", claim_type="reality_question", certainty_scope="reality_prompt",
            limitations=["不是心理测评或关系诊断", "若存在暴力 / 控制，优先安全与专业支持"],
            evidence_status=ev_status, source_signal_ids=["SIG-CARD-Q"], hour_dependency="none"))

    if result.get("cl") == "CL3":
        out.append(_ledger_entry(
            "E-M-CL3", "M-CL3", "时辰未知（CL3）：仅显示静态依赖不读取时柱的线索",
            "；".join(f"{t} 时辰未知" for t in (result.get("cl3") or {}).get("unknown_sides", [])),
            "CL3 静态依赖门控：TONE / DAY / MONTH_STRUCT / 夫妻宫本气与已知三柱原局关系可展示；SUPPLY / FRICTION / 议题观察 / 十神占比 / 配偶星隐藏",
            "不借候选时辰补零或取平均，不输出任何综合指数；12 时辰只作变形回归测试。",
            "补出生时辰（精确到 2 小时内）后可获得完整观察。", snaps,
            layer="calculation", claim_type="rule_trigger", certainty_scope="date_structural",
            limitations=["时柱未知：完整三合 / 三刑与部分原局引动未纳入", "候选时辰不构成结论依据"],
            evidence_status=ev_status, source_signal_ids=["SIG-CL3"], hour_dependency="none"))

    if only_independent:
        out = [e for e in out if e.get("hour_dependency") == "none"]
    return out


def _self_ledger(result: dict, only_independent: bool = False) -> list[dict]:
    snaps = _self_snap(result)
    prof = result["self_profile"]
    palace = prof["spouse_palace"]
    p = result["persons"]["A"]
    ev_status = "partial_hour_missing" if result.get("cl") == "CL3" else "complete_rule_trace"
    out: list[dict] = []
    hidden_txt = "、".join(f"{h['gan']}（{h['ten_god']}{'，本气' if h['is_main'] else ''}）" for h in palace["hidden"])
    lim = ["本气十神只作亲密关系需求假设，不判断具体某个人", "不评价人品、忠诚度或外貌"]
    if palace.get("own_relations_scope") == "year_month_only":
        lim.append("CL3：原局引动仅在已知三柱内（年 / 月支，日支为本宫），时支未知未纳入")
    out.append(_ledger_entry(
        "E-M-S-PALACE", "M-SPOUSE-01", f"夫妻宫 {palace['day_branch']}（本气 {palace['main_ten_god']}）：{palace['main_keyword']}",
        f"日支 {palace['day_branch']} 藏干：{hidden_txt}；原局关系：{palace['own_relations_text']}",
        "日支藏干十神 → 亲密关系需求线索（L2 观察假设）", palace["main_need"], palace["main_verify"], snaps,
        layer="calculation", claim_type="chart_fact", certainty_scope="date_structural",
        limitations=lim, source_signal_ids=["SIG-S-PALACE"], hour_dependency="none",
        evidence_status=ev_status, impact={"dimension": "夫妻宫"}))
    star = prof.get("spouse_star")
    if star:
        out.append(_ledger_entry(
            "E-M-S-STAR", "M-STAR-01", f"伴侣星（辅助）：{star['label']}占比 {round(star['share'] * 100)}%",
            star["summary"], "传统参考：男命财星、女命官杀为伴侣星（仅明确异性关系；不计分）",
            "伴侣星只提示亲密关系里关注什么、容易被什么特质吸引，不用于判断对方长相或人品。",
            "把伴侣星当自我理解的线索，具体仍看真实相处与承诺兑现。", snaps,
            layer="hypothesis", claim_type="rule_interpretation", certainty_scope="full_chart_structural",
            limitations=["传统口径，非现实统计", "仅辅助叙事"], source_signal_ids=["SIG-S-STAR"],
            hour_dependency="full"))
    shares = prof.get("share_signals") or []
    if shares:
        out.append(_ledger_entry(
            "E-M-S-SHARES", "M-SHARE-01",
            "十神结构：" + "；".join(f"{s['category']} {round(s['share'] * 100)}%（{s['title']}）" for s in shares[:3]),
            "十神占比：" + " ｜ ".join(f"{k} {round(v * 100)}%" for k, v in p["ten_god_shares"].items()),
            "十神大类占比阈值（比劫/食伤/官杀 28%、印 30%、财 32%；财 <10% 提示补位）",
            "；".join(s["detail"] for s in shares[:2]), "；".join(s["advice"] for s in shares[:2]), snaps,
            layer="calculation", claim_type="rule_trigger", certainty_scope="full_chart_structural",
            limitations=["十神占比依赖完整四柱与旺衰口径", "阈值仅作观察提示，不是人格评级"],
            source_signal_ids=["SIG-S-SHARES"], hour_dependency="full"))
        out.append(_ledger_entry(
            "E-M-S-SHARES-H", "M-SHARE-01",
            "十神结构是关系模式假设：" + "；".join(s["title"] for s in shares[:3]),
            "十神占比：" + " ｜ ".join(f"{k} {round(v * 100)}%" for k, v in p["ten_god_shares"].items()),
            "十神大类占比阈值只用于提示观察方向，不作人格标签或关系结局判断",
            "；".join(s["detail"] for s in shares[:2]), "；".join(s["advice"] for s in shares[:2]), snaps,
            layer="hypothesis", claim_type="interaction_hypothesis", certainty_scope="full_chart_structural",
            limitations=["十神占比依赖完整四柱口径", "需要结合现实相处核验"],
            source_signal_ids=["SIG-S-SHARES-H"], hour_dependency="full"))
    act = prof.get("activity")
    if act:
        tr = "；".join(f"{r['year']} {r['ganzhi']} {r['level']}活跃（{r['points']}分）" for r in act["years"])
        out.append(_ledger_entry(
            "E-M-S-ACTIVITY", "M-ACTIVITY-SELF", "未来 5 年关系议题观察（活跃度）",
            tr, "年度信号：流年支与夫妻宫结构关系 + 换大运；权重与阈值同双人版",
            "只描述关系议题活跃度，不预测是否遇到正缘、是否结婚或分手。",
            "活跃年份可多主动社交或表达心意；平稳年份按自己的节奏生活。", snaps,
            layer="calculation", claim_type="rule_trigger", certainty_scope="time_window",
            limitations=["阈值与权重为暂定产品参数", "不使用配偶星与喜忌计分"],
            source_signal_ids=["SIG-S-ACTIVITY"], hour_dependency="full"))
    card = result.get("observation_card") or {}
    for i, q in enumerate(card.get("questions") or [], 1):
        out.append(_ledger_entry(
            f"E-M-S-ASK-{i}", "M-CARD-SELF", q, "由自我观察卡触发的现实核验问题",
            "L3 现实确认问题：个人自查或与可信任的人讨论，不用于测试他人",
            "现实确认问题用于核对自身需求与相处模式，不判断结局。",
            "选一个具体场景回想，并写下一个可执行的小调整。", snaps,
            layer="verification", claim_type="reality_question", certainty_scope="reality_prompt",
            limitations=["不是心理测评", "若存在暴力 / 控制，优先安全与专业支持"],
            evidence_status=ev_status, source_signal_ids=["SIG-S-CARD-Q"], hour_dependency="none"))
    if result.get("cl") == "CL3":
        out.append(_ledger_entry(
            "E-M-S-CL3", "M-CL3", "时辰未知（CL3）：仅展示不读取时柱的夫妻宫与已知三柱线索",
            "A 时辰未知", "CL3 静态依赖门控：夫妻宫本气与已知三柱关系可展示；十神占比、伴侣星、议题观察隐藏",
            "不借候选时辰补零或取平均；12 时辰只作变形回归测试。",
            "补出生时辰（精确到 2 小时内）后可获得完整自我观察。", snaps,
            layer="calculation", claim_type="rule_trigger", certainty_scope="date_structural",
            limitations=["时柱未知：十神占比、伴侣星与议题观察不可用", "候选时辰不构成结论依据"],
            evidence_status=ev_status, source_signal_ids=["SIG-S-CL3"], hour_dependency="none"))
    if only_independent:
        out = [e for e in out if e.get("hour_dependency") == "none"]
    return out


# ---------------------------------------------------------------------------
# 单次评估：双人合盘
# ---------------------------------------------------------------------------
def _evaluate_couple_once(a: Chart, b: Chart, raw: dict, as_of: int, chong_enabled: bool = STEM_CHONG_DEFAULT) -> dict:
    entry = "couple"
    stage = _norm_stage(raw, entry)
    rel_type = _norm_rel_type(raw, entry)
    focus = _focus_info(raw)
    note = str(raw.get("note") or "").strip()

    day = day_dimension_v2(a, b)
    day.update({"available": True, "weight": K.MARRIAGE_WEIGHTS["DAY"]})
    supply = supply_dimension_v2(a, b)
    supply.update({"available": True, "weight": K.MARRIAGE_WEIGHTS["SUPPLY"]})
    tone = tone_dimension_v2(a, b, chong_enabled=chong_enabled)
    tone.update({"available": True, "weight": K.MARRIAGE_WEIGHTS["TONE"]})
    friction = friction_dimension_v2(a, b, chong_enabled=chong_enabled)
    friction.update({"available": True, "weight": K.MARRIAGE_WEIGHTS["FRICTION"]})
    month = month_struct_dimension_v2(a, b, chong_enabled=chong_enabled)
    month.update({"available": True, "weight": K.MARRIAGE_WEIGHTS["MONTH_STRUCT"]})
    dims = {"DAY": day, "SUPPLY": supply, "TONE": tone, "FRICTION": friction, "MONTH_STRUCT": month}

    stance = ten_god_stance(a, b)
    sp_a, sp_b = spouse_palace(a), spouse_palace(b)
    el_a, el_b = element_shares(a), element_shares(b)
    narrative = day_pillar_narrative(a, b, chong_enabled=chong_enabled)
    patterns = global_branch_patterns([p["zhi"] for p in a.pillars] + [p["zhi"] for p in b.pillars])
    future_enabled = _future_enabled(raw)
    activity = marriage_activity_couple(a, b, as_of) if future_enabled else None

    star_enabled = (rel_type == "opposite" and a.sex in ("male", "female") and b.sex in ("male", "female")
                    and a.sex != b.sex)
    star_a = spouse_star(a) if star_enabled else None
    star_b = spouse_star(b) if star_enabled else None
    if star_enabled:
        star_note = "已启用：传统参考（男命看财、女命看官杀），仅作 L2 辅助叙事，不计分、不进入议题观察。"
    elif rel_type == "same":
        star_note = "未启用：关系类型为同性，不启用传统“男财女官”配偶星模块。"
    elif rel_type == "unspecified":
        star_note = "未启用：关系类型为不限定 / 不说明，不启用传统配偶星模块。"
    elif rel_type == "opposite":
        star_note = "未启用：关系类型为异性，但双方性别信息不完整或相同，不启用传统配偶星模块。"
    else:
        star_note = "未启用：性别信息不全，不启用传统配偶星模块。"

    six_a = six_direction_scores(a)
    six_b = six_direction_scores(b)
    persons = {
        "A": {**_person_summary(a, sp_a, star_a, el_a), "behavior": behavior_tendencies(a, six_a, mode="marriage")},
        "B": {**_person_summary(b, sp_b, star_b, el_b), "behavior": behavior_tendencies(b, six_b, mode="marriage")},
    }
    cl = _combine_cl([a.cl, b.cl])
    cl_reasons = _dedupe([f"A：{x}" for x in (a.cl_reasons or [])] + [f"B：{x}" for x in (b.cl_reasons or [])])
    meta = _base_meta(raw, as_of, entry)
    meta["calc_versions"]["behavior"] = _behavior_calc_version()
    internal = _internal_index(dims, plan="A")
    public_score = _public_score(internal)
    result = {
        "ok": True, "mode": "marriage", "entry": entry, "status": "完成",
        "cl": cl, "cl_reasons": cl_reasons,
        "stage": stage, "stage_label": STAGE_LABELS.get(stage, stage),
        "relationship_type": rel_type, "rel_type_label": REL_TYPE_LABELS.get(rel_type, rel_type),
        "focus": focus, "note": note, "star_enabled": star_enabled, "star_note": star_note,
        "future_enabled": future_enabled, "stem_chong_enabled": bool(chong_enabled),
        "persons": persons,
        "dimensions": dims,
        "relationship": {
            "DAY": day, "TONE": tone, "TONE_TG": stance, "SUPPLY": supply,
            "FRICTION": friction, "MONTH_STRUCT": month,
            "DAY_NARRATIVE": narrative, "GLOBAL_PATTERNS": patterns,
        },
        "spouse_palaces": {"A": sp_a, "B": sp_b},
        "spouse_stars": {"A": star_a, "B": star_b},
        "elements": {"A": el_a, "B": el_b},
        "relationship_activity": activity,
        "internal_index": internal,
        "score": public_score, "score_suppressed": False, "cl3": None, "cl3_supplement_diff": None,
        "meta": meta, "disclaimers": list(DISCLAIMERS),
        "param_registry": copy.deepcopy(MARRIAGE_PARAM_REGISTRY),
        "rule_registry": copy.deepcopy(MARRIAGE_RULE_REGISTRY),
        "notes": [],
    }
    result["observation_card"] = _build_observation_card(result, {"A": a.name, "B": b.name})
    result["highlights"] = list(result["observation_card"]["complementary"])
    result["cautions"] = list(result["observation_card"]["topics"])
    result["advice"] = _advice_couple(stage, sp_a, sp_b, a.name, b.name, activity)
    result["verify"] = _verify_list(stage)
    if star_note:
        result["notes"].append(star_note)
    if future_enabled:
        result["notes"].append("marriage-2.1：合盘倾向分为五维盘面结构初筛参考（0—100，不设 A/B/C 档）；五维结构观察 + 关系议题观察 + 现实确认问题。")
    else:
        result["notes"].append("marriage-2.1：合盘倾向分为五维盘面结构初筛参考（0—100，不设 A/B/C 档）；五维结构观察 + 现实确认问题。")
        result["notes"].append("未开启大运 / 未来议题观察：未计算流年支与换大运信号，不输出未来 5 年活跃度。")
    if cl == "CL2":
        result["notes"].append("置信度 CL2：" + "；".join(cl_reasons[:3]) + (" 等" if len(cl_reasons) > 3 else ""))
    result["evidence_ledger"] = _couple_ledger(result)
    return _with_digest(result)


# ---------------------------------------------------------------------------
# 单次评估：我的婚姻底色（单人）
# ---------------------------------------------------------------------------
def _evaluate_self_once(c: Chart, raw: dict, as_of: int) -> dict:
    entry = "self"
    stage = _norm_stage(raw, entry)
    rel_type = _norm_rel_type(raw, entry)
    focus = _focus_info(raw)
    note = str(raw.get("note") or "").strip()

    palace = spouse_palace(c)
    el = element_shares(c)
    shares = share_signals(c)
    prof0 = single_relationship_profile(c)
    keywords = list(prof0["keywords"])
    future_enabled = _future_enabled(raw)
    activity = marriage_activity_single(c, as_of) if future_enabled else None

    star_enabled = rel_type == "opposite" and c.sex in ("male", "female")
    star = spouse_star(c) if star_enabled else None
    if star_enabled and star:
        star_note = "已启用：传统参考（" + ("男命看财" if c.sex == "male" else "女命看官杀") + "），仅作 L2 辅助叙事，不计分。"
        attraction = ("相处中，你更容易注意到务实、会生活、行动力强、愿意一起把日子过好的人。"
                      if star["category"] == "财" else
                      "相处中，你更容易注意到有担当、有主见、关键时刻能拿主意、让你有安全感的人。")
    elif rel_type == "same":
        star_note = "未启用：关系类型为同性，不启用传统“男财女官”配偶星模块。"
        attraction = f"相处中，能给你「{palace['main_keyword']}」的人更容易打动你。"
    elif rel_type == "unspecified":
        star_note = "未启用：关系类型为不限定 / 不说明，不启用传统配偶星模块。"
        attraction = f"相处中，能给你「{palace['main_keyword']}」的人更容易打动你。"
    else:
        star_note = "未启用：性别未填，不启用传统配偶星模块。"
        attraction = f"相处中，能给你「{palace['main_keyword']}」的人更容易打动你。"

    advice = [STAGE_ADVICE.get(stage, "")]
    adv_main = ADVICE_BY_TEN_GOD_MAIN.get(palace["main_ten_god"])
    if adv_main:
        advice.append(adv_main)
    for s in shares[:2]:
        advice.append(s["advice"])
    for g in GENERAL_ADVICE:
        if len(advice) < 4:
            advice.append(g)
    advice = _dedupe(advice)[:5]
    verify = _dedupe([palace["main_verify"], VERIFY_CHECKLIST[4], VERIFY_CHECKLIST[0], VERIFY_CHECKLIST[1], VERIFY_CHECKLIST[6]])[:6]

    cl = c.cl
    meta = _base_meta(raw, as_of, entry)
    meta["calc_versions"]["behavior"] = _behavior_calc_version()
    six = six_direction_scores(c)
    prof = {
        "keywords": keywords, "spouse_palace": palace, "spouse_star": star, "star_enabled": star_enabled,
        "star_note": star_note, "attraction": attraction, "share_signals": shares,
        "element_top": el["top"], "activity": activity, "advice": advice, "verify": verify,
        "behavior": behavior_tendencies(c, six, mode="marriage"),
    }
    persons = {"A": _person_summary(c, palace, star, el)}
    result = {
        "ok": True, "mode": "marriage", "entry": entry, "status": "完成",
        "cl": cl, "cl_reasons": list(c.cl_reasons or []),
        "stage": stage, "stage_label": STAGE_LABELS.get(stage, stage),
        "relationship_type": rel_type, "rel_type_label": REL_TYPE_LABELS.get(rel_type, rel_type),
        "focus": focus, "note": note, "star_enabled": star_enabled, "star_note": star_note,
        "future_enabled": future_enabled, "persons": persons, "self_profile": prof,
        "dimensions": {}, "relationship_activity": None,
        "internal_index": None, "score": None, "score_suppressed": True, "cl3": None,
        "meta": meta, "disclaimers": list(DISCLAIMERS),
        "param_registry": copy.deepcopy(MARRIAGE_PARAM_REGISTRY),
        "rule_registry": copy.deepcopy(MARRIAGE_RULE_REGISTRY),
        "notes": [("“我的婚姻底色”为单人模式：不打分、不排名；只呈现夫妻宫、十神结构与未来 5 年关系议题观察。"
                   if future_enabled else
                   "“我的婚姻底色”为单人模式：不打分、不排名；只呈现夫妻宫与十神结构。")],
    }
    result["disclaimers"][1] = "“我的婚姻底色”为单人模式，不打分、不排名；不预测结婚 / 离婚，也不评价任何人的人品、忠诚度或外貌。"
    # 单人观察卡
    card_q = [palace["main_verify"], VERIFY_CHECKLIST[0], VERIFY_CHECKLIST[4]]
    if shares:
        card_q.insert(0, f"最近一个月，你在亲密关系里最常出现的「{shares[0]['title']}」模式是什么？它给你和对方分别带来什么？")
    result["observation_card"] = {
        "complementary": [],
        "topics": [f"夫妻宫本气 {palace['main_ten_god']}：{palace['main_keyword']}（亲密关系需求假设）"],
        "questions": _dedupe(card_q)[:3],
        "limited": True, "limited_text": "单人模式不计算双人五维互补线索；当前展示夫妻宫与现实确认问题。",
        "max_counts": {"complementary": 3, "topics": 3, "questions": 3}, "min_questions": 1,
        "note": "单人模式仅展示夫妻宫需求假设与现实核验问题，不强行凑互补线索。",
    }
    result["highlights"] = []
    result["cautions"] = list(result["observation_card"]["topics"])
    if not future_enabled:
        result["notes"].append("未开启大运 / 未来议题观察：未计算流年支与换大运信号，不输出未来 5 年活跃度。")
    if cl == "CL2":
        result["notes"].append("置信度 CL2：" + "；".join((c.cl_reasons or [])[:3]) + (" 等" if len(c.cl_reasons or []) > 3 else ""))
    if star_note:
        result["notes"].append(star_note)
    result["evidence_ledger"] = _self_ledger(result)
    return _with_digest(result)


# ---------------------------------------------------------------------------
# CL3：静态依赖门控（只展示不读时柱的规则）
# ---------------------------------------------------------------------------
def _cl3_couple_core(ca: Chart, cb: Chart, raw: dict, as_of: int, chong_enabled: bool,
                     unknown_sides: tuple[str, ...] = ("A", "B"),
                     raw_births: dict | None = None) -> dict:
    stage = _norm_stage(raw, "couple")
    rel_type = _norm_rel_type(raw, "couple")
    focus = _focus_info(raw)
    note = str(raw.get("note") or "").strip()
    ua, ub = "A" in unknown_sides, "B" in unknown_sides
    day = day_dimension_v2(ca, cb)
    day.update({"available": True, "weight": K.MARRIAGE_WEIGHTS["DAY"]})
    tone = tone_dimension_v2(ca, cb, chong_enabled=chong_enabled)
    tone.update({"available": True, "weight": K.MARRIAGE_WEIGHTS["TONE"]})
    month = month_struct_dimension_v2(ca, cb, chong_enabled=chong_enabled)
    month.update({"available": True, "weight": K.MARRIAGE_WEIGHTS["MONTH_STRUCT"]})
    dims = {
        "DAY": day,
        "SUPPLY": {"key": "SUPPLY", "name": "五行供需", "score": None, "available": False,
                   "weight": K.MARRIAGE_WEIGHTS["SUPPLY"], "detail": "时辰未知：需完整四柱与喜忌，暂不评估。"},
        "TONE": tone,
        "FRICTION": {"key": "FRICTION", "name": "外围摩擦", "score": None, "available": False,
                     "weight": K.MARRIAGE_WEIGHTS["FRICTION"], "detail": "时辰未知：含时×时柱对，暂不评估。"},
        "MONTH_STRUCT": month,
    }
    # 夫妻宫原局引动按 §5.1 在 CL3 统一只读已知三柱（年 / 月支，日支为本宫）：
    # 时辰未知方文案写“时支未知未纳入”；时辰已知方也遵守同一规则范围，但明确写“时支未纳入”而非“未知”。
    sp_a = spouse_palace(ca, include_hour=False, hour_unknown=ua)
    sp_b = spouse_palace(cb, include_hour=False, hour_unknown=ub)
    stance = ten_god_stance(ca, cb)
    star_note = "时辰未知：不启用配偶星与十神占比。"
    pa_sum = _person_summary(ca, sp_a, None, None, hour_unknown=ua, cl3=True)
    pb_sum = _person_summary(cb, sp_b, None, None, hour_unknown=ub, cl3=True)
    raw_births = raw_births or {}
    for tag, person, unknown in (("A", pa_sum, ua), ("B", pb_sum, ub)):
        if unknown and isinstance(raw_births.get(tag), dict):
            person["birth"] = copy.deepcopy(raw_births[tag])
    persons = {"A": pa_sum, "B": pb_sum}
    meta = _base_meta(raw, as_of, "couple")
    result = {
        "ok": True, "mode": "marriage", "entry": "couple", "status": "信息不足（时辰未知）",
        "cl": "CL3", "cl_reasons": ["时辰未知（CL3）：不出综合指数；仅展示静态依赖不读取时柱的线索（日主互动、夫妻宫、月柱互助）"],
        "stage": stage, "stage_label": STAGE_LABELS.get(stage, stage),
        "relationship_type": rel_type, "rel_type_label": REL_TYPE_LABELS.get(rel_type, rel_type),
        "focus": focus, "note": note, "star_enabled": False, "star_note": star_note,
        "future_enabled": False, "stem_chong_enabled": bool(chong_enabled),
        "persons": persons, "dimensions": dims,
        "relationship": {"DAY": day, "TONE": tone, "TONE_TG": stance, "MONTH_STRUCT": month,
                         "SUPPLY": None, "FRICTION": None, "DAY_NARRATIVE": day_pillar_narrative(ca, cb, chong_enabled),
                         "GLOBAL_PATTERNS": []},
        "spouse_palaces": {"A": sp_a, "B": sp_b}, "spouse_stars": {"A": None, "B": None},
        "elements": {"A": None, "B": None}, "relationship_activity": None,
        "internal_index": None, "score": None, "score_suppressed": True, "cl3": None,
        "meta": meta, "disclaimers": list(DISCLAIMERS),
        "param_registry": copy.deepcopy(MARRIAGE_PARAM_REGISTRY),
        "rule_registry": copy.deepcopy(MARRIAGE_RULE_REGISTRY),
        "notes": ["时辰未知（CL3）：静态依赖门控已启用；SUPPLY / FRICTION / 议题观察 / 十神占比 / 配偶星暂不展示。"],
    }
    # 先统一去数值（含 relationship.DAY_NARRATIVE、夫妻宫 own_relations 等独立对象），再生成观察卡，
    # 保证 12 时辰回归比较的是全部公开结构结果，而不仅是维度关系类型。
    _mask_cl3_dimension_numbers(result)
    result["observation_card"] = _build_observation_card(result, {"A": ca.name, "B": cb.name}, cl3=True)
    result["highlights"] = list(result["observation_card"]["complementary"])
    result["cautions"] = list(result["observation_card"]["topics"]) + [
        "时辰未知：五行供需、外围摩擦、完整原局引动与未来 5 年关系议题观察暂不评估；补时辰后再看。"]
    result["advice"] = _dedupe(["先补上出生时辰（精确到 2 小时内即可），再做完整观察。", GENERAL_ADVICE[0],
                                "在补时辰前，只把日主、月柱与夫妻宫已知结构当作初步线索，不用来下重大决定。"])
    result["verify"] = _verify_list(stage)
    return result


def _cl3_stability_key(result: dict) -> dict:
    """12 时辰变形回归比较：全部公开结构结果（去掉版本 / 输入快照 / 规则登记等静态外壳）。"""
    out = copy.deepcopy(result)
    for k in ("meta", "rule_registry", "param_registry", "disclaimers",
              "cl3", "cl3_supplement_diff", "evidence_ledger", "digest_sha256"):
        out.pop(k, None)
    return out


def _mask_cl3_dimension_numbers(result: dict) -> None:
    """CL3 只展示关系清单 / 定性层级 / 结构描述：对外结果中不保留维度分值与偏移。"""
    dims = result.get("dimensions") or {}
    for key in ("DAY", "TONE", "MONTH_STRUCT"):
        d = dims.get(key)
        if not isinstance(d, dict) or not d.get("available"):
            continue
        d["score"] = None
        d.pop("zone_key", None)
        d.pop("zone_label", None)
        for k in ("offset", "raw_offset", "stem_offset", "month_branch_score", "month_stem_score"):
            d.pop(k, None)
        if isinstance(d.get("relations"), list):
            d["relations"] = [{k: v for k, v in r.items() if k != "offset"} for r in d["relations"]]
        if isinstance(d.get("month_branch_relations"), list):
            d["month_branch_relations"] = [{k: v for k, v in r.items() if k != "offset"} for r in d["month_branch_relations"]]
        if isinstance(d.get("contradicting_signals"), list):
            d["contradicting_signals"] = [{k: v for k, v in x.items() if k != "offset"} for x in d["contradicting_signals"]]
        if key == "DAY":
            rels = [r.get("type") for r in d.get("relations") or [] if r.get("type")]
            d["detail"] = "、".join(rels) if rels else "无明显关系"
        elif key == "TONE":
            d["detail"] = f"{d.get('chars', '—')}：{d.get('stem_relation', '—')}"
        elif key == "MONTH_STRUCT":
            mp = d.get("month_pillars") or {}
            rels = [r.get("type") for r in d.get("month_branch_relations") or [] if r.get("type")]
            d["detail"] = f"月支 {mp.get('A', '—')}—{mp.get('B', '—')}：{'、'.join(rels) if rels else '无明显关系'}；月干关系：{d.get('month_stem_relation', '—')}"
    # DAY_NARRATIVE 是独立对象（不在 dimensions 内），其 detail 默认含日支分量，CL3 必须改为纯定性
    rel = result.get("relationship") or {}
    narr = rel.get("DAY_NARRATIVE")
    if isinstance(narr, dict):
        day = dims.get("DAY") or {}
        names = [r.get("type") for r in (day.get("relations") or []) if r.get("type")]
        branch_txt = "、".join(names) if names else "无明显关系"
        narr["day_branch_detail"] = branch_txt
        narr["detail"] = f"日干关系：{narr.get('stem_relation', '—')}；日支 {branch_txt}"
        narr["note"] = "组合标签仅作叙事，不进入五维计分；CL3 仅展示关系定性，不展示内部数值。"


def _analyze_couple_cl3(pa: dict, pb: dict, raw: dict, as_of: int, chong_enabled: bool) -> dict:
    ua, ub = _hour_missing(pa), _hour_missing(pb)
    unknown_sides = tuple(t for t, flag in (("A", ua), ("B", ub)) if flag)
    raw_births = {"A": pa.get("birth"), "B": pb.get("birth")}
    try:
        ca = build_chart(pa, as_of_year=as_of, hour_override=(CL3_PLACEHOLDER_HOUR if ua else None), skip_dayun=True)
        cb = build_chart(pb, as_of_year=as_of, hour_override=(CL3_PLACEHOLDER_HOUR if ub else None), skip_dayun=True)
    except RefuseAnalysis as exc:
        return {"ok": False, "mode": "marriage", "entry": "couple", "status": "拒出报告", "code": exc.code,
                "reason": exc.message, "meta": _base_meta(raw, as_of, "couple")}
    ca.name, cb.name = _fallback_name(pa, "A"), _fallback_name(pb, "B")
    result = _cl3_couple_core(ca, cb, raw, as_of, chong_enabled, unknown_sides, raw_births)
    # 12 时辰变形回归测试：比较全部公开结果（非仅维度类型），作为静态门控之外的防回归检查
    invariant_ok = True
    candidate_count = 0
    baseline = _cl3_stability_key(result)
    hours_a = ALL_12_BRANCHES if ua else [ca.pillars[3]["zhi"]]
    hours_b = ALL_12_BRANCHES if ub else [cb.pillars[3]["zhi"]]
    try:
        for ha in hours_a:
            for hb in hours_b:
                ca2, cb2 = _vary_hour_branch(ca, ha), _vary_hour_branch(cb, hb)
                key2 = _cl3_stability_key(_cl3_couple_core(ca2, cb2, raw, as_of, chong_enabled, unknown_sides, raw_births))
                candidate_count += 1
                if key2 != baseline:
                    invariant_ok = False
    except RefuseAnalysis:
        invariant_ok = False

    result["cl_reasons"] = _dedupe(list(result.get("cl_reasons") or []) + [
        "时辰未知（CL3）：不出综合指数；候选时辰仅用于 12 时辰变形回归测试，不展示候选分数或平均"])
    result["cl3"] = {
        "unknown_sides": list(unknown_sides),
        "unknown_names": [result["persons"][t]["name"] for t in unknown_sides],
        "candidate_branches": list(ALL_12_BRANCHES), "candidate_count": candidate_count,
        "static_dependency_gate": True,
        "dependency_matrix": {k: list(v) for k, v in RULE_INPUT_DEPS.items()},
        "dependency_gate": dict(CL3_RULE_GATE),
        "available_fields": ["TONE", "DAY", "MONTH_STRUCT", "PALACE_MAIN", "PALACE_OWN_RELATIONS_KNOWN_3_PILLARS"],
        "suppressed_fields": ["综合指数", "SUPPLY 五行供需", "FRICTION 外围摩擦", "关系议题观察", "十神占比", "配偶星"],
        "invariance_test": {"passed": invariant_ok, "candidates_tested": candidate_count,
                            "scope": "all_public_structural_fields"},
        "note": "CL3：静态依赖门控为主判据；12 时辰变形测试只作回归验证，不借候选时辰补零或取平均。",
    }
    result["cl3_supplement_diff"] = None
    result["evidence_ledger"] = _couple_ledger(result, only_independent=True)
    return _with_digest(result)


def _cl3_self_core(c: Chart, raw: dict, as_of: int, raw_birth: dict | None) -> dict:
    stage = _norm_stage(raw, "self")
    rel_type = _norm_rel_type(raw, "self")
    focus = _focus_info(raw)
    palace = spouse_palace(c, include_hour=False, hour_unknown=True)
    person = _person_summary(c, palace, None, None, hour_unknown=True, cl3=True)
    person["birth"] = copy.deepcopy(raw_birth) if isinstance(raw_birth, dict) else {}

    prof = {
        "keywords": [palace["main_keyword"], "先看清自己的需要", "节奏可以慢慢来"][:3],
        "spouse_palace": palace, "spouse_star": None, "star_enabled": False,
        "star_note": "时辰未知：暂不评估十神占比、伴侣星与关系议题观察，补时辰后再看。",
        "attraction": f"相处中，能给你「{palace['main_keyword']}」的人更容易打动你。",
        "share_signals": [], "element_top": [], "activity": None,
        "advice": _dedupe(["先补上出生时辰（精确到 2 小时内即可），再看十神占比与未来 5 年关系议题观察。",
                           ADVICE_BY_TEN_GOD_MAIN.get(palace["main_ten_god"], ""), GENERAL_ADVICE[0]]),
        "verify": _dedupe([palace["main_verify"], VERIFY_CHECKLIST[4], VERIFY_CHECKLIST[0], VERIFY_CHECKLIST[6]]),
    }
    meta = _base_meta(raw, as_of, "self")
    result = {
        "ok": True, "mode": "marriage", "entry": "self", "status": "信息不足（时辰未知）",
        "cl": "CL3", "cl_reasons": ["时辰未知（CL3）：不出十神占比、伴侣星与关系议题观察；仅展示夫妻宫本气与已知三柱线索"],
        "stage": stage, "stage_label": STAGE_LABELS.get(stage, stage),
        "relationship_type": rel_type, "rel_type_label": REL_TYPE_LABELS.get(rel_type, rel_type),
        "focus": focus, "note": str(raw.get("note") or "").strip(),
        "star_enabled": False, "star_note": prof["star_note"], "future_enabled": False, "persons": {"A": person},
        "self_profile": prof, "dimensions": {}, "relationship_activity": None,
        "internal_index": None, "score": None, "score_suppressed": True,
        "meta": meta, "disclaimers": list(DISCLAIMERS),
        "param_registry": copy.deepcopy(MARRIAGE_PARAM_REGISTRY),
        "rule_registry": copy.deepcopy(MARRIAGE_RULE_REGISTRY),
        "notes": ["时辰未知（CL3）：静态依赖门控已启用；十神占比、伴侣星、关系议题观察暂不展示。"],
    }
    card_q = [palace["main_verify"], VERIFY_CHECKLIST[4], VERIFY_CHECKLIST[0]]
    result["observation_card"] = {
        "complementary": [], "topics": [f"夫妻宫本气 {palace['main_ten_god']}：{palace['main_keyword']}（亲密关系需求假设）"],
        "questions": _dedupe(card_q)[:3], "limited": True,
        "limited_text": "时辰未知：只展示不读取时柱的夫妻宫线索，不强行凑互补线索。",
        "max_counts": {"complementary": 3, "topics": 3, "questions": 3}, "min_questions": 1,
        "note": "CL3：仅展示静态依赖无时柱线索。",
    }
    result["highlights"] = []
    result["cautions"] = list(result["observation_card"]["topics"])
    return result


def _analyze_self_cl3(pa: dict, raw: dict, as_of: int) -> dict:
    try:
        c = build_chart(pa, as_of_year=as_of, hour_override=CL3_PLACEHOLDER_HOUR, skip_dayun=True)
    except RefuseAnalysis as exc:
        return {"ok": False, "mode": "marriage", "entry": "self", "status": "拒出报告", "code": exc.code,
                "reason": exc.message, "meta": _base_meta(raw, as_of, "self")}
    c.name = _fallback_name(pa, "A")
    raw_birth = pa.get("birth")
    result = _cl3_self_core(c, raw, as_of, raw_birth)
    # 12 时辰变形测试：比较全部公开结构结果，不只比较夫妻宫单一字段
    invariant_ok, n = True, 0
    baseline = _cl3_stability_key(result)
    for h in ALL_12_BRANCHES:
        c2 = _vary_hour_branch(c, h)
        n += 1
        if _cl3_stability_key(_cl3_self_core(c2, raw, as_of, raw_birth)) != baseline:
            invariant_ok = False
    person = result["persons"]["A"]
    result["cl3"] = {
        "unknown_sides": ["A"], "unknown_names": [person["name"]],
        "candidate_branches": list(ALL_12_BRANCHES), "candidate_count": n,
        "static_dependency_gate": True,
        "dependency_matrix": {k: list(v) for k, v in RULE_INPUT_DEPS.items()},
        "dependency_gate": dict(CL3_RULE_GATE),
        "available_fields": ["PALACE_MAIN", "PALACE_OWN_RELATIONS_KNOWN_3_PILLARS"],
        "suppressed_fields": ["十神占比", "伴侣星", "关系议题观察"],
        "invariance_test": {"passed": invariant_ok, "candidates_tested": n,
                            "scope": "all_public_structural_fields"},
        "note": "CL3：静态依赖门控为主判据；12 时辰只作变形回归测试。",
    }
    result["cl3_supplement_diff"] = None
    result["evidence_ledger"] = _self_ledger(result, only_independent=True)
    return _with_digest(result)


# ---------------------------------------------------------------------------
# 补时辰差异报告（CL3 -> CL1/CL2）
# ---------------------------------------------------------------------------
def _obs_from_result(result: dict) -> dict:
    """CL3 -> 完整观察的对比对象：只比较页面 / 报告会展示的定性展示项。"""
    out = {}
    dims = result.get("dimensions") or {}
    if result.get("entry") == "couple":
        for key, label, rule_id, fn in (
            ("TONE", "日主互动", "M-TONE-01", lambda d: f"{d.get('stem_relation')}"),
            ("DAY", "夫妻宫互动", "M-DAY-01", lambda d: "、".join(x["type"] for x in d.get("relations") or [])),
            ("MONTH_STRUCT", "月柱互助", "M-MONTH-01", lambda d: f"{d.get('month_stem_relation')} / {'、'.join(x['type'] for x in d.get('month_branch_relations') or [])}"),
        ):
            d = dims.get(key) or {}
            if d.get("available"):
                out[key] = {"label": label, "rule_id": rule_id, "value": fn(d)}
        for tag in ("A", "B"):
            sp = (result.get("spouse_palaces") or {}).get(tag)
            if sp:
                out[f"PALACE_{tag}"] = {"label": f"当事人{tag}夫妻宫本气", "rule_id": "M-SPOUSE-01", "value": f"{sp['day_branch']} · {sp['main_ten_god']}"}
                out[f"PALACE_{tag}_OWN"] = {"label": f"当事人{tag}夫妻宫原局引动", "rule_id": "M-SPOUSE-01", "value": sp["own_relations_text"]}
    else:
        sp = ((result.get("self_profile") or {}).get("spouse_palace")) or {}
        if sp:
            out["PALACE_A"] = {"label": "夫妻宫本气", "rule_id": "M-SPOUSE-01", "value": f"{sp['day_branch']} · {sp['main_ten_god']}"}
            out["PALACE_A_OWN"] = {"label": "夫妻宫原局引动", "rule_id": "M-SPOUSE-01", "value": sp["own_relations_text"]}
    return out


def _semantic_own_text(value: str) -> str:
    """去掉 CL3 展示范围前后缀，只比较原局引动语义，避免“仅文案包装变化”被误报为规则变化。"""
    t = str(value or "")
    for wrap in ("（已知年 / 月柱内）", "（已知三柱内：年 / 月支；日支为本宫）",
                 "（CL3 仅展示已知三柱内：年 / 月支；日支为本宫）", "；时支未知未纳入", "；时支未纳入"):
        t = t.replace(wrap, "")
    return t.strip()


def marriage_cl3_diff(prev_result: dict, curr_result: dict) -> dict | None:
    """补时辰后的差异报告：kept / added / changed / removed，不静默覆盖。"""
    if not prev_result or prev_result.get("cl") != "CL3" or not curr_result or not curr_result.get("ok"):
        return None
    if curr_result.get("cl") == "CL3":
        return None
    if prev_result.get("mode") != "marriage" or curr_result.get("mode") != "marriage":
        return None
    if prev_result.get("entry") != curr_result.get("entry"):
        return None
    entry = curr_result.get("entry")
    prev_obs = _obs_from_result(prev_result)
    curr_obs = _obs_from_result(curr_result)
    kept, added, changed, removed = [], [], [], []
    for k, v in prev_obs.items():
        if k not in curr_obs:
            removed.append({"id": k, "label": v["label"], "before": v["value"], "reason": "补时辰后不再展示"})
            continue
        same = curr_obs[k]["value"] == v["value"]
        if not same and k.endswith("_OWN"):
            same = _semantic_own_text(curr_obs[k]["value"]) == _semantic_own_text(v["value"])
        if same:
            # 展示值以完整结果为准；语义相同但包装不同（例如去掉 CL3 范围前缀）不记为规则变化
            kept.append({"id": k, "label": v["label"], "rule_id": v.get("rule_id"), "value": curr_obs[k]["value"]})
        else:
            if k.endswith("_OWN"):
                tag = k.split("_")[1]
                unknown_sides = (prev_result.get("cl3") or {}).get("unknown_sides") or []
                if tag in unknown_sides:
                    reason = "原 CL3 展示项变化：补充时辰后纳入时支原局引动（不得静默覆盖）"
                else:
                    reason = "原 CL3 展示项变化：CL3 统一仅展示已知三柱内；完整结果恢复时支原局引动（非时柱变更）"
            else:
                reason = "原 CL3 展示项变化：补充时辰后规则结果发生变化，请复核（不得静默覆盖）"
            changed.append({"id": k, "label": v["label"], "rule_id": v.get("rule_id"), "before": v["value"], "after": curr_obs[k]["value"],
                            "reason": reason})
    for k, v in curr_obs.items():
        if k not in prev_obs:
            added.append({"id": k, "label": v["label"], "value": v["value"]})
    # 完整模块新增
    full_add = (["SUPPLY", "FRICTION", "ACTIVITY", "SHARES_A", "SHARES_B", "STAR_A", "STAR_B"]
                if entry == "couple" else ["SHARES", "STAR", "ACTIVITY"])
    labels = {
        "SUPPLY": "五行供需", "FRICTION": "外围摩擦", "ACTIVITY": "未来 5 年关系议题观察",
        "SHARES_A": "当事人A十神占比", "SHARES_B": "当事人B十神占比", "STAR_A": "当事人A伴侣星",
        "STAR_B": "当事人B伴侣星", "SHARES": "十神占比", "STAR": "伴侣星",
    }
    for k in full_add:
        if k.startswith("STAR") and not curr_result.get("star_enabled"):
            continue
        # 仅当完整结果确实包含该模块
        if k == "ACTIVITY" and not curr_result.get("relationship_activity"):
            continue
        if k.startswith("SHARES"):
            if entry == "couple":
                has_shares = bool((curr_result.get("persons") or {}).get(k[-1], {}).get("ten_god_shares"))
            else:
                prof0 = curr_result.get("self_profile") or {}
                has_shares = bool((curr_result.get("persons") or {}).get("A", {}).get("ten_god_shares") or prof0.get("share_signals"))
            if not has_shares:
                continue
        added.append({"id": k, "label": labels[k], "rule_id": None, "value": "补时辰后新增完整观察"})
    return {
        "kept": kept, "added": added, "changed": changed, "removed": removed,
        "summary": f"补时辰后：保持不变 {len(kept)} 项；新增 {len(added)} 项；已更新 {len(changed)} 项；已撤回 {len(removed)} 项。",
        "note": "原 CL3 展示项若变化必须显式列出原因，不得静默覆盖；时支原局引动增加属预期扩展。",
    }


# ---------------------------------------------------------------------------
# 对外入口
# ---------------------------------------------------------------------------
def _finalize_marriage_result(result: dict, previous_result: dict | None) -> dict:
    """补时辰对比：仅当上次为 CL3、本次为完整结果时注入 cl3_supplement_diff 并重算 digest。"""
    if not isinstance(result, dict) or not result.get("ok") or not isinstance(previous_result, dict):
        return result
    if result.get("cl") == "CL3":
        return result
    diff = marriage_cl3_diff(previous_result, result)
    if diff is not None:
        result["cl3_supplement_diff"] = diff
        result = _with_digest(result)
    return result


def analyze_marriage(raw_input: dict, previous_result: dict | None = None) -> dict:
    raw = copy.deepcopy(raw_input) if isinstance(raw_input, dict) else {}
    raw["mode"] = "marriage"
    entry = _norm_entry(raw)
    raw["entry"] = entry
    if not isinstance(raw.get("consent"), dict):
        raw["consent"] = None
    chong_raw = raw.get("stem_chong_enabled", STEM_CHONG_DEFAULT)
    if chong_raw is None:
        chong_enabled = STEM_CHONG_DEFAULT
    elif isinstance(chong_raw, bool):
        chong_enabled = chong_raw
    elif isinstance(chong_raw, (int, float)):
        chong_enabled = chong_raw != 0
    elif isinstance(chong_raw, str):
        s_chong = chong_raw.strip().lower()
        chong_enabled = (s_chong not in ("false", "0", "off", "no")) if s_chong else STEM_CHONG_DEFAULT
    else:
        chong_enabled = STEM_CHONG_DEFAULT
    as_of, as_of_err = _parse_as_of_year(raw)
    if as_of_err:
        return {"ok": False, "mode": "marriage", "entry": entry, "status": "拒出报告", "code": "CL4",
                "reason": as_of_err + " → 请把分析基准年改为 1900—2200 之间的整数年份",
                "meta": _base_meta(raw, 2026, entry)}
    persons = raw.get("persons") if isinstance(raw.get("persons"), dict) else {}
    pa = persons.get("person_a") or persons.get("A") or raw.get("person_a") or {}
    pb = persons.get("person_b") or persons.get("B") or raw.get("person_b") or {}
    pa = pa if isinstance(pa, dict) else {}
    pb = pb if isinstance(pb, dict) else {}

    need = [("A", pa)] if entry == "self" else [("A", pa), ("B", pb)]
    missing = []
    for tag, p in need:
        b = (p or {}).get("birth") or {}
        if not isinstance(b, dict) or not (b.get("y") and b.get("m") and b.get("d")):
            missing.append(f"{'当事人A' if tag == 'A' else '当事人B'}（{(p or {}).get('name') or '未命名'}）：出生日期缺失")
    if missing:
        return {"ok": False, "mode": "marriage", "entry": entry, "status": "拒出报告", "code": "CL4",
                "reason": "；".join(missing) + (" → “我的婚姻底色”需要完整的出生日期（年/月/日）" if entry == "self" else " → 双人合盘需要双方完整的出生日期（年/月/日）"),
                "meta": _base_meta(raw, as_of, entry)}

    future_enabled = _future_enabled(raw)
    if entry == "self":
        if _hour_missing(pa):
            return _finalize_marriage_result(_analyze_self_cl3(pa, raw, as_of), previous_result)
        try:
            ca = build_chart(pa, as_of_year=as_of, skip_dayun=not future_enabled)
        except RefuseAnalysis as exc:
            return {"ok": False, "mode": "marriage", "entry": entry, "status": "拒出报告", "code": exc.code,
                    "reason": exc.message, "meta": _base_meta(raw, as_of, entry)}
        ca.name = _fallback_name(pa, "A")
        try:
            return _finalize_marriage_result(_evaluate_self_once(ca, raw, as_of), previous_result)
        except ValueError as exc:
            return {"ok": False, "mode": "marriage", "entry": entry, "status": "拒出报告", "code": "CL4",
                    "reason": str(exc), "meta": _base_meta(raw, as_of, entry)}

    if _hour_missing(pa) or _hour_missing(pb):
        return _finalize_marriage_result(_analyze_couple_cl3(pa, pb, raw, as_of, chong_enabled), previous_result)
    try:
        ca = build_chart(pa, as_of_year=as_of, skip_dayun=not future_enabled)
        cb = build_chart(pb, as_of_year=as_of, skip_dayun=not future_enabled)
    except RefuseAnalysis as exc:
        return {"ok": False, "mode": "marriage", "entry": entry, "status": "拒出报告", "code": exc.code,
                "reason": exc.message, "meta": _base_meta(raw, as_of, entry)}
    ca.name, cb.name = _fallback_name(pa, "A"), _fallback_name(pb, "B")
    try:
        return _finalize_marriage_result(_evaluate_couple_once(ca, cb, raw, as_of, chong_enabled=chong_enabled), previous_result)
    except ValueError as exc:
        return {"ok": False, "mode": "marriage", "entry": entry, "status": "拒出报告", "code": "CL4",
                "reason": str(exc), "meta": _base_meta(raw, as_of, entry)}