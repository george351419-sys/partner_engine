# -*- coding: utf-8 -*-
"""角色化关系观察引擎（role-1.0，2026-12 体验修订）。

边界：
- A / B 类均输出 0—100「互动倾向分」作盘面初筛参考（无 A/B/C 档、不评价个人能力），并给双向线索、喜用供需、证据状态与现实核验；
- B 类展示双方个人喜用 / 忌神与关系级初筛分，但不生成个人画像、不做排名或人员选择结论；
- CL3 时辰未知不出互动倾向分，只保留候选盘条件性线索；
- 命理模块不读取现实背景备注调分。
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re

from . import __version__, SPEC_VERSION, PRD_VERSION, constants as K
from .bazi_adapter import Chart, RefuseAnalysis, build_chart, CANDIDATE_HOURS
from .behavior_profile import behavior_tendencies
from .dimensions_c import d1_pair, d2_power, d3_supply_demand, d4_relations, d9a_complement
from .intro import _stem_ten_gods, month_chassis, window_analysis, _person_summary
from .role_profiles import (
    ROLE_PROFILES, SUBTYPE_LABELS, TEN_GOD_HYPOTHESES, DISCLAIMERS, validate_subtype,
    ROLE_TENDENCY_WEIGHTS, ROLE_TENDENCY_NAMES, ROLE_TENDENCY_BANDS,
)
from .six_directions import six_direction_scores
from .role_reference import ROLE_SCORE_REFERENCE
from .reference import score_position
from .ten_gods import SHENG_BY, ten_god

AS_OF_YEAR_MIN, AS_OF_YEAR_MAX = 1900, 2200


def _r(x: float, nd: int = 2) -> float:
    return round(float(x) + 0.0, nd)


def _input_digest(raw: dict) -> str:
    payload = json.dumps(raw or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _with_digest(result: dict) -> dict:
    if isinstance(result, dict) and result.get("ok") and "action_advice" not in result:
        result["action_advice"] = _role_action_advice(result)
    payload = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    result["digest_sha256"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return result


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


def _as_bool(v) -> bool | None:
    """宽容解析授权布尔值；无法识别的取值返回 None（按未授权兜底，不默认放行）。"""
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("true", "1", "yes", "y", "是", "已授权", "同意"):
            return True
        if s in ("false", "0", "no", "n", "否", "未授权", "不同意"):
            return False
    return None


def _authorization(raw: dict) -> tuple[str, bool, bool]:
    """授权状态归一（失败即关闭）：布尔项优先，mode 仅在未给出布尔项时作为兜底声明。

    缺失授权、无法识别的 mode 或无法解析的布尔值一律按未授权处理，不再默认双方已授权。
    """
    auth = raw.get("authorization") if isinstance(raw.get("authorization"), dict) else raw.get("consent") if isinstance(raw.get("consent"), dict) else {}
    declared = str(auth.get("mode") or "").strip().lower()
    if declared not in ("both", "self_only", "unknown"):
        declared = ""
    if declared == "both":
        da, db = True, True
    elif declared == "self_only":
        da, db = True, False
    else:
        da, db = False, False
    has_a = "party_a_authorized" in auth or "a_authorized" in auth
    has_b = "party_b_authorized" in auth or "b_authorized" in auth
    ea = _as_bool(auth.get("party_a_authorized", auth.get("a_authorized"))) if has_a else None
    eb = _as_bool(auth.get("party_b_authorized", auth.get("b_authorized"))) if has_b else None
    a = da if ea is None else ea
    b = db if eb is None else eb
    if a and b:
        mode = "both"
    elif a or b:
        mode = "self_only"
    else:
        mode = "unknown"
    return mode, a, b


def _reality_record(raw: dict) -> dict:
    """现实背景备注：只进入独立现实核验记录，不参与命理计算。"""
    note = raw.get("note")
    note_txt = note.strip() if isinstance(note, str) else ""
    return {
        "user_note": note_txt,
        "source": "用户填写（仅展示）",
        "included_in_calculation": False,
        "note": "现实背景备注独立留存，不参与命理计算（排盘、规则命中、证据状态与窗口判断均不读取该备注）。",
    }


def _extract_persons(raw: dict) -> tuple[dict, dict]:
    persons = raw.get("persons") if isinstance(raw.get("persons"), dict) else {}
    pa = persons.get("person_a") or persons.get("A") or raw.get("person_a") or {}
    pb = persons.get("person_b") or persons.get("B") or raw.get("person_b") or {}
    return (pa if isinstance(pa, dict) else {}, pb if isinstance(pb, dict) else {})


def _birth_missing(p: dict) -> str | None:
    b = p.get("birth") if isinstance(p, dict) else {}
    b = b if isinstance(b, dict) else {}
    if not (b.get("y") and b.get("m") and b.get("d")):
        return p.get("name") or "未命名"
    return None


def _hour_missing(p: dict) -> bool:
    b = (p if isinstance(p, dict) else {}).get("birth")
    if not isinstance(b, dict):
        return True
    return b.get("h") is None or b.get("h") == ""


def _base_meta(raw: dict, as_of: int, role: str, subtype: str | None) -> dict:
    return {
        "engine_version": __version__,
        "rule_version": K.RULE_VERSION,
        "spec_version": SPEC_VERSION,
        "prd_version": PRD_VERSION,
        "role_version": K.ROLE_VERSION,
        "mode": "role",
        "role": role,
        "subtype": subtype,
        "as_of_year": as_of,
        "input_digest_sha256": _input_digest(raw),
        "input_snapshot": copy.deepcopy(raw),
        "calc_versions": {k: copy.deepcopy(K.CALC_VERSIONS[k]) for k in
                          ("pillars", "wangshuai", "dayun", "six_directions", "dimensions", "role")},
    }


def _safe_text(text: str) -> str:
    """角色模式对外文本：去掉内部模块分值/指数，并中性化合伙表述。"""
    if not isinstance(text, str):
        return text
    out = text.replace("合伙", "协作").replace("股权", "分工").replace("分红", "回报规则").replace("退出", "边界安排")
    out = re.sub(r"，?Index=[^，。；；]*", "", out)
    out = re.sub(r"，?D4=[\d.\-]+", "", out)
    out = re.sub(r"，?D9a=[\d.\-]+", "", out)
    out = re.sub(r"→\s*[\d.\-]+", "", out)
    out = re.sub(r"加权合计[^，；。]*", "关系条目以方向计数为主", out)
    out = out.replace("合作节奏", "协作节奏").replace("合作中", "协作中").replace("合作", "协作")
    return out.strip()


_NANNY_WORDING = (
    ("分工边界", "职责边界"),
    ("协作节奏", "相处节奏"),
    ("协作", "相处"),
    ("分工", "职责安排"),
    ("共事", "相处"),
)


def _role_text(text: str, role: str | None = None) -> str:
    """角色措辞归一：保姆/育儿嫂为同住场景，把职场式“协作/分工”改为“相处/职责安排”。"""
    out = _safe_text(text)
    if role == "nanny" and isinstance(out, str):
        for a, b in _NANNY_WORDING:
            out = out.replace(a, b)
    return out


def _role_sanitize(obj, role: str | None):
    if isinstance(obj, str):
        return _role_text(obj, role)
    if isinstance(obj, list):
        return [_role_sanitize(x, role) for x in obj]
    if isinstance(obj, dict):
        return {k: _role_sanitize(v, role) for k, v in obj.items()}
    return obj


def _role_param_registry(role: str | None) -> list[dict]:
    return _role_sanitize(copy.deepcopy(K.ROLE_PARAM_REGISTRY), role)


def _sanitize_strings(obj):
    if isinstance(obj, str):
        return _safe_text(obj)
    if isinstance(obj, list):
        return [_sanitize_strings(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _sanitize_strings(v) for k, v in obj.items()}
    return obj


def _safe_sdir(sdir: dict) -> dict:
    """单人六向：角色模式只保留事项级信息，去掉个人强弱档与原始分值，避免被读成个人能力评级。"""
    safe = copy.deepcopy(sdir)
    for drop in ("raw", "scores", "note", "levels"):
        safe.pop(drop, None)
    return safe


def _strip_internal_numbers(obj):
    """递归剥离内部模块分值、权重、系数与修正项（保留方向/标签等定性字段）。"""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            key = str(k)
            if key in ("score", "scores", "index", "governance", "note", "rule_id", "rule_version",
                       "raw", "adjusted", "points", "weight", "score_A", "score_B", "flag",
                       "c_AB", "c_BA", "s_AB", "s_BA"):
                continue
            if key.endswith("_points") or key.endswith("_score") or key.endswith("_weight"):
                continue
            out[k] = _strip_internal_numbers(v)
        return out
    if isinstance(obj, list):
        return [_strip_internal_numbers(x) for x in obj]
    return obj


def _safe_rel(item: dict) -> dict:
    safe = _strip_internal_numbers(copy.deepcopy(item))
    for ab in ("A", "B"):
        if isinstance(safe.get(ab), dict):
            safe[ab] = _safe_sdir(safe[ab])
    # 六向互补只保留双方互补/缺口/重叠的议题分组，不保留按人拆分的方向强弱档
    if "groups" in safe or "complement" in safe:
        for key in ("A", "B"):
            safe.pop(key, None)
    # 保留有信息量的盘面事实说明（如“相生（己→庚）”）；缺失时才回退到标签
    qual = safe.get("subtype") or safe.get("label") or ""
    if safe.get("month_branch_relation"):
        qual = f"月支关系：{safe['month_branch_relation']}"
    if safe.get("detail"):
        safe["detail"] = _safe_text(safe["detail"])
    else:
        safe["detail"] = _safe_text(qual)
    return safe


def _role_month_view(month: dict, role: str | None = None) -> dict:
    """月令底盘的角色模式视图：标签与月支关系一致，避免出现“月支关系无、标签却是月令张力”。"""
    rel = month.get("month_branch_relation") or "无"
    if rel in ("六合", "半合", "拱合"):
        label = "月令和合"
    elif rel in ("六冲", "三刑", "六害", "相破"):
        label = "月令张力"
    else:
        label = "月令中性"
    view = copy.deepcopy(month)
    for drop in ("score", "s_AB", "s_BA", "month_branch_points", "stem_points", "deling_points",
                 "rule_id", "rule_version", "note"):
        view.pop(drop, None)
    view["name"] = "月令相处底盘" if role == "nanny" else "月令协作底盘"
    view["label"] = label
    view["subtype"] = label
    view["detail"] = f"月柱 A {month.get('A_month')} × B {month.get('B_month')}；月支关系：{rel}"
    return view


def _evidence(ledger: list[dict], eid: str, title: str, fact: str, rule: str, hypothesis: str, verify: str, snap: dict,
              role: str | None = None) -> None:
    ledger.append({
        "id": eid,
        "claim": _role_text(title, role),
        "panmian": _role_text(fact, role),
        "rule": _role_text(rule, role),
        "hypothesis": _role_text(hypothesis, role),
        "verification": _role_text(verify, role),
        "snapshot": snap,
    })


_STRENGTH_MAP = {"high": "strong", "med": "medium", "medium": "medium", "low": "weak", "weak": "weak"}


def _signal(store: dict, side: str, dim: str, direction: str, strength: str, title: str, detail: str, verify: str, rule_id: str,
            role: str | None = None) -> None:
    item = {
        "rule_id": rule_id,
        "dimension": dim,
        "direction": direction,
        "strength": _STRENGTH_MAP.get(strength, strength),
        "title": _role_text(title, role),
        "detail": _role_text(detail, role),
        "verification": _role_text(verify, role),
    }
    if side == "both":
        store["BA"]["signals"].append(item)
        store["AB"]["signals"].append(copy.deepcopy(item))
    else:
        store[side]["signals"].append(item)


def _ten_god_label(role: str, god: str) -> str:
    return TEN_GOD_HYPOTHESES.get(role, {}).get(god, "")


def _role_profile(c: Chart) -> dict:
    """角色模式单人盘：只给中性盘面观察，不沿用合伙/股权/贵人等解释。"""
    shares = c.shares
    up = c.upstream or {}
    ge = up.get("geju") or ""
    ge_status = up.get("ge_status") or ""
    clean = up.get("clean_level") or ""
    tag = c.tag or ""
    stems = _stem_ten_gods(c)
    stem_names = {x["ten_god"] for x in stems}
    stem_cats = {x["category"] for x in stems}

    signals: list[dict] = []

    def add(code: str, kind: str, severity: str, title: str, detail: str, verify: str = ""):
        signals.append({"code": code, "kind": kind, "severity": severity,
                        "title": title, "detail": detail, "verify": verify})

    if ge_status == "成格":
        add("R-GEJU", "strength", "med", f"格局结构相对清晰（{ge or '成格'}）",
            "盘面显示成格" + ("且清纯不杂" if clean == "清纯" else "") +
            "，可作为观察其现实履历、成果与表达方式的线索；不代表现实能力高低。",
            "核验可举证成果、过往反馈与现实案例。")
    elif ge_status in ("成中有败", "败中有救"):
        add("R-GEJU", "trait", "low", f"格局{ge_status}（{ge or '格局'}）",
            "盘面结构有潜力也有牵制，发挥可能受环境与分工影响；现实表现需通过具体互动观察。",
            "用短周期任务或具体场景验证其稳定发挥情况。")
    elif ge_status == "真破格":
        add("R-GEJU", "risk", "med", f"格局真破格（{ge or '格局'}）",
            "盘面显示现有资源或环境可能压制优势，现实稳定性与兑现情况需要单独核验，不宜由单一盘面线索判断。",
            "核验近期可举证成果、所处平台与长期反馈。")

    if "中和" in tag:
        add("R-BAL", "strength", "weak", "旺衰中和",
            "盘面显示节奏与承压相对中和；现实互动中的稳定性仍需观察。", "")
    elif any(x in tag for x in ("无根", "极弱", "极旺")):
        add("R-EXTREME", "risk", "med", f"旺衰{tag}：承压状态需观察",
            "日主强弱偏于一端，压力期与顺境中的表现可能不同；需通过现实经历核验。",
            "观察其过去在压力阶段的实际应对方式。")
    elif tag:
        add("R-WS", "trait", "low", f"旺衰{tag}", "日主强弱偏于一端，协作方式与互补条件需要现实观察。", "")

    yin = shares["印"]
    yin_el = SHENG_BY[c.day_element]
    shishang = shares["食伤"]
    bij = shares["比劫"]
    cai = shares["财"]
    guansha = shares["官杀"]

    if "劫财" in stem_names:
        add("R-JIECAI", "risk", "med", "竞争与边界感需要先说清",
            f"天干透出劫财，比劫占比 {bij:.0%}、财星占比 {cai:.0%}：独立意识与边界话题较明显，分工、资源与决策边界宜提前明确。",
            "核验过往协作中边界、分工与反馈方式。")
    elif len([x for x in stems if x["category"] == "比劫"]) >= K.INTRO_BIJIE_STEM_MULTI:
        bijie_names = "、".join(x for x in ("比肩", "劫财") if x in stem_names)
        add("R-BIJIE-STEM", "trait", "low", "独立意识较强，边界宜明确",
            f"天干比劫多透（{bijie_names}），比劫占比 {bij:.0%}：自主意识较强，适合边界清晰的协作。",
            "明确各自负责领域、沟通渠道与决策边界。")
    elif "比肩" in stem_names:
        add("R-BIJIAN", "trait", "low", "比肩透干：独立意识较强",
            "天干透出比肩：自尊心与自主意识较强，协作中需要清楚的分工与边界。",
            "明确各自负责的领域与反馈方式。")

    if "伤官" in stem_names:
        add("R-SHANGUAN", "trait", "low", "表达活跃、想法较多",
            "天干透出伤官：表达直接、有主见，规则与反馈方式值得观察。",
            "重要事项以书面或记录方式确认。")
    if shishang >= K.INTRO_SHISHANG_STRONG or ("食伤" in stem_cats and shishang >= 0.20):
        add("R-SHISHANG", "risk", "med", "表达活跃，承诺宜用现实记录核验",
            f"食伤占比 {shishang:.0%}：想法与表达较多，关键承诺需要对照过往成果与记录核验。",
            "核验近 3 年交付记录、反馈与可举证案例。")

    if yin >= K.INTRO_YIN_STRONG:
        if yin_el in c.jishen:
            add("R-YIN", "risk", "low", "印旺为忌：决策节奏可能偏慢",
                f"印星占比 {yin:.0%} 且为忌：可能想得多、推进慢，需要观察执行力与独立承担情况。",
                "观察其做决定和交付的速度，约定明确节点。")
        else:
            add("R-YIN", "trait", "low", "印星偏旺：思考型、节奏偏稳",
                f"印星占比 {yin:.0%}：重视信息、学习与规则意识，决策可能偏谨慎。",
                "给足信息与准备时间，同时约定交付节点。")

    if ("正官" in stem_names and "七杀" in stem_names) or guansha >= K.INTRO_GUANSHAN_STRONG:
        add("R-GUANMIX", "trait", "low", "秩序与压力感可能偏强",
            "官杀占比偏高：对秩序、权责和结果要求可能较高，沟通方式与压力边界值得观察。",
            "明确决策权、自主空间与分歧处理方式。")

    if bij >= K.INTRO_BIJIE_STRONG or yin >= K.INTRO_YIN_STRONG or guansha >= K.INTRO_GUANSHAN_STRONG:
        add("R-STUBBORN", "trait", "low", "主见较强，决策弹性需观察",
            "比劫/印/官杀占比较高：原则性较强，适合用数据、书面方案和分阶段方式推进。",
            "先约定试点期、复盘节点与书面沟通方式。")

    strengths = [s for s in signals if s["kind"] == "strength"]
    risks = [s for s in signals if s["kind"] == "risk"]
    traits = [s for s in signals if s["kind"] == "trait"]
    verify_items: list[str] = []
    for s in signals:
        if s.get("verify") and s["verify"] not in verify_items:
            verify_items.append(s["verify"])
    if not verify_items:
        verify_items.append("核验可举证成果、过往反馈与现实协作记录")

    behavior = behavior_tendencies(c, mode="role")
    return {"strengths": strengths, "traits": traits, "risks": risks, "verify_items": verify_items,
            "wangshuai_tag": tag, "geju": ge, "ge_status": ge_status, "behavior": behavior}


def _collect(role: str, subtype: str | None, a: Chart, b: Chart, pa: dict, pb: dict,
             d1: dict, d2: dict, d3: dict, d4: dict, d9a: dict, month: dict, window: dict) -> dict:
    prof = ROLE_PROFILES[role]
    tier = prof["tier"]
    is_nanny = role == "nanny"
    is_b = tier == "B"
    rhythm_word = "日常相处节奏" if is_nanny else "日常协作节奏"
    context_word = "日常相处" if is_nanny else "日常任务配合"
    store = {
        "BA": {"label": prof["direction_labels"]["BA"], "signals": []},
        "AB": {"label": prof["direction_labels"]["AB"], "signals": []},
    }
    ledger: list[dict] = []
    hypotheses: list[str] = []
    verify: list[str] = []
    snap = {"A": a.name, "B": b.name, "month": month.get("A_month"), "month_b": month.get("B_month")}

    # D1 日主关系（维度按角色归属：平级=平等与分工方向；领导=权责与压力边界；导师=指导与依赖边界）
    d1_dir = "complementary" if d1["subtype"] in ("同气_比肩", "相生") else "tension"
    d1_dim = {"peer": "equality_style", "leader": "authority_boundary", "mentor": "dependency_boundary"}.get(role, "boundary_topic")
    d1_verify = ("通过日常相处观察沟通方式与彼此边界。" if is_nanny
                 else ("通过日常任务沟通观察配合方式与汇报反馈。" if is_b
                       else "观察双方在分工、权责或目标上的配合方式。"))
    d1_hyp = ("日主同气/相生多作为相处节奏线索；相克多提示沟通方式差异，需现实观察。" if is_nanny
              else ("日主同气/相生多作为配合线索；相克多提示沟通或任务边界话题，需现实观察。" if is_b
                    else "日主同气/相生多为配合线索；相克多为权责或目标话题，需现实观察。"))
    d1_ev_verify = ("观察日常沟通方式与相处边界。" if is_nanny
                    else ("观察日常任务沟通、反馈方式与边界。" if is_b else "核验分工边界、决策方式与目标一致性。"))
    _signal(store, "both", d1_dim, d1_dir, "weak",
            f"日主关系：{d1['subtype']}", d1["detail"], d1_verify, "ROLE-D1", role=role)
    _evidence(ledger, "ROLE-D1", "日主关系线索", d1["detail"], "日主关系分类规则（同气 / 相生 / 相克）",
              d1_hyp, d1_ev_verify, snap, role=role)

    # D3 五行供需（双向）
    if is_b:
        _d3_ba_pos = ("五行供需方向偏补益（B → A）", f"盘面显示 B 的五行对 A 偏补益方向；是否形成实际支持仍需在{context_word}中观察。",
                      f"观察{context_word}中是否形成自然配合。")
        _d3_ba_neg = ("五行供需方向偏弱（B → A）", f"盘面显示 B 的五行对 A 补益方向偏弱；{context_word}中的节奏差异需观察。",
                      f"观察{context_word}中节奏与需求是否匹配。")
        _d3_ab_pos = ("五行供需方向偏补益（A → B）", f"盘面显示 A 的五行对 B 偏补益方向；是否贴合对方需要仍需在{context_word}中观察。",
                      f"观察{context_word}中需求是否被回应。")
        _d3_ab_neg = ("五行供需方向偏弱（A → B）", f"盘面显示 A 的五行对 B 补益方向偏弱；能否回应对方需要需在{context_word}中观察。",
                      f"观察{context_word}中需求是否被回应。")
        _d3_hyp = f"五行供需只作为{('相处' if is_nanny else '互动')}话题线索，不推断能力、照料或可靠性。"
        _d3_ev_verify = "以日常相处观察为准，不据盘面下结论。" if is_nanny else "以日常任务配合观察为准，不据盘面下结论。"
    else:
        _d3_ba_pos = ("B 五行对 A 呈补益方向线索", "盘面五行供需方向偏补益；是否现实互补仍需核验资源、经验与权限。", "观察资源或能力互补议题，不等同现实协作结果。")
        _d3_ba_neg = ("B 五行对 A 补益方向偏弱", "盘面五行供需补益方向偏弱；资源或节奏互补是否不足需现实观察。", "观察是否存在资源或节奏互补不足。")
        _d3_ab_pos = ("A 五行对 B 呈补益方向线索", "盘面五行供需方向偏补益；我方可以补位的议题需结合现实条件核验。", "观察我方可以补位的议题。")
        _d3_ab_neg = ("A 五行对 B 补益方向偏弱", "盘面五行供需补益方向偏弱；我方是否能提供对方需要的条件需现实核验。", "观察我方是否能提供对方需要的条件。")
        _d3_hyp = "五行供需只作为互补议题线索，不推断能力或可靠性。"
        _d3_ev_verify = "核验现实资源、经验与权限是否互补。"
    if d3["c_BA"] > 0.03:
        _signal(store, "BA", "element_topic", "complementary", "weak", *_d3_ba_pos, "ROLE-D3-BA", role=role)
    elif d3["c_BA"] < -0.03:
        _signal(store, "BA", "element_topic", "tension", "weak", *_d3_ba_neg, "ROLE-D3-BA", role=role)
    if d3["c_AB"] > 0.03:
        _signal(store, "AB", "element_topic", "complementary", "weak", *_d3_ab_pos, "ROLE-D3-AB", role=role)
    elif d3["c_AB"] < -0.03:
        _signal(store, "AB", "element_topic", "tension", "weak", *_d3_ab_neg, "ROLE-D3-AB", role=role)
    _evidence(ledger, "ROLE-D3", "五行供需线索", d3["subtype"], "五行供需方向（补益 / 消耗）分类规则",
              _d3_hyp, _d3_ev_verify, snap, role=role)

    # 月令底盘
    rel = month.get("month_branch_relation") or "无"
    if rel in ("六合", "半合", "拱合"):
        _signal(store, "both", "month_rhythm", "complementary", "medium", "月令和合线索",
                f"月支关系为{rel}：{rhythm_word}可能较容易对齐。",
                ("观察作息安排、沟通频率与边界约定。" if is_nanny else "观察对接节奏、分工与同步机制。"),
                "ROLE-MONTH", role=role)
    elif rel in ("六冲", "三刑", "六害", "相破"):
        _signal(store, "both", "month_rhythm", "tension", "medium", "月令张力线索",
                f"月支关系为{rel}：{rhythm_word}或彼此边界可能需要提前说清。",
                "观察分歧处理、沟通频率与边界约定。", "ROLE-MONTH", role=role)
    else:
        _signal(store, "both", "month_rhythm", "neutral", "weak", "月令中性线索",
                f"月支关系为{rel}：{rhythm_word}需通过现实互动观察。",
                ("观察日常沟通与相处节奏。" if is_nanny else "观察日常对接与交付节奏。"),
                "ROLE-MONTH", role=role)
    _evidence(ledger, "ROLE-MONTH", "月令协作底盘",
               f"月柱 {month.get('A_month')} × {month.get('B_month')}；月支关系 {rel}",
               "月支关系分类规则（和合 / 张力 / 中性）",
               ("月令只用于观察相处节奏，不代表现实配合结果。" if is_nanny else "月令用于观察共事节奏，不代表现实配合结果。"),
               ("观察作息安排、沟通频率与边界约定。" if is_nanny else "核验分工、节点与沟通机制。"), snap, role=role)

    # D4 刑冲合害
    pos = neg = 0
    for pair in d4.get("pairs") or []:
        for rel_item in pair.get("relations") or []:
            if rel_item["adjusted"] > 0:
                pos += 1
            elif rel_item["adjusted"] < 0:
                neg += 1
    if neg > pos:
        _signal(store, "both", "friction", "tension", "weak", "刑冲摩擦话题",
                (f"负向关系 {neg} 条 / 正向关系 {pos} 条：相处中的摩擦话题需要提前说清边界。" if is_nanny
                 else f"负向关系 {neg} 条 / 正向关系 {pos} 条：摩擦话题需要提前明确边界。"),
                ("观察分歧处理与沟通约定。" if is_nanny else "观察分歧处理、反馈方式与书面约定。"),
                "ROLE-D4", role=role)
    elif pos > neg:
        _signal(store, "both", "friction", "complementary", "weak", "合害配合线索",
                (f"正向关系 {pos} 条 / 负向关系 {neg} 条：相处中存在较多缓和互动线索。" if is_nanny
                 else f"正向关系 {pos} 条 / 负向关系 {neg} 条：存在较多缓和互动线索。"),
                "观察协作中的配合方式。", "ROLE-D4", role=role)
    _evidence(ledger, "ROLE-D4", "刑冲合害线索", f"正向关系 {pos} 条 / 负向关系 {neg} 条",
               "刑冲合害关系计数规则（正负条目对照）",
               "刑冲只作为摩擦话题线索，不预测冲突成败。", "核验分歧升级路径与沟通记录。", snap, role=role)

    # D9a 独立分工议题（仅 A 类；B 类不输出六向互补，避免被读成胜任力/照料能力判断）
    if not is_b:
        groups = d9a.get("groups") or {}
        complements = groups.get("互补") or []
        if complements:
            _signal(store, "both", "division_topic", "complementary", "weak", "可能存在的分工互补议题",
                    "六向互补项：" + "、".join(complements) + "；能否实际互补仍需职责、经验、权限与认可机制核验。",
                    "观察双方是否愿意承担对应职责、是否具备相关经验与权限。", "ROLE-D9A", role=role)
        _evidence(ledger, "ROLE-D9A", "六向互补线索",
                   f"{d9a.get('subtype') or '六向分工议题'}；互补项：{'、'.join(complements) or '无'}",
                   "六向互补仅作分工议题，不作适配或能力判定",
                   "六向倾向只作为分工议题，不直接判定现实协作适配。", "核验职责、经验、权限与成果分配机制。", snap, role=role)

    # 十神方向（A 类角色假设；B 类不生成评价性维度）
    if not is_b:
        god_ba = ten_god(a.day_gan, b.day_gan)
        god_ab = ten_god(b.day_gan, a.day_gan)
        hyp_ba = _ten_god_label(role, god_ba)
        hyp_ab = _ten_god_label(role, god_ab)
        tg_dim = {"peer": "interaction_style", "mentor": "insight_style"}.get(role, "guidance_style")
        if hyp_ba:
            _signal(store, "BA", tg_dim, "neutral", "weak",
                    f"B 对 A 为 {god_ba}", hyp_ba, "结合现实沟通观察，不据此定性。", "ROLE-TG-BA", role=role)
        if hyp_ab:
            _signal(store, "AB", tg_dim, "neutral", "weak",
                    f"A 对 B 为 {god_ab}", hyp_ab, "结合现实沟通观察，不据此定性。", "ROLE-TG-AB", role=role)
        _evidence(ledger, "ROLE-TG", "十神方向线索", f"B 日干 {b.day_gan} 对 A 日主 {a.day_gan} 为 {god_ba}；反向为 {god_ab}",
                   "日干十神方向规则", "十神仅形成待核验假设，不推导能力、人品或服从度。", "核验现实互动与沟通记录。", snap, role=role)

    # 单人盘观察线索（仅 A 类；不产生个人分。B 类为高敏观察，不输出单人人格/能力线索）
    if not is_b:
        for side, prof_side, other_name in (("BA", pb, a.name), ("AB", pa, b.name)):
            for s in prof_side.get("strengths") or []:
                _signal(store, side, "interaction_risk", "complementary", s["severity"], s["title"], s["detail"],
                        s.get("verify") or "核验现实履历、成果与口碑。", s["code"], role=role)
            for s in prof_side.get("traits") or []:
                _signal(store, side, "interaction_risk", "neutral", s["severity"], s["title"], s["detail"],
                        s.get("verify") or "通过具体互动观察。", s["code"], role=role)
            for s in prof_side.get("risks") or []:
                _signal(store, side, "interaction_risk", "tension", s["severity"], s["title"], s["detail"],
                        s.get("verify") or "安排现实核验，不据此做淘汰判断。", s["code"], role=role)
            for v in prof_side.get("verify_items") or []:
                if v not in verify:
                    verify.append(v)

    # 窗口节奏
    for row in window.get("years") or []:
        for note in row.get("notes") or []:
            hypotheses.append(_role_text(f"{row['year']}（{row['ganzhi']}）：{note}", role))
    _evidence(ledger, "ROLE-WIN", "大运流年节奏线索", window["summary"], "大运流年年度节奏与组合规则",
               "窗口只提示互动节奏变化，不预测离职、留存、健康或成败。", "提前沟通阶段目标、节奏与边界。", snap, role=role)

    prof_verify = prof["verification"]
    if isinstance(prof_verify, dict):
        subtype = subtype or "housekeeping"
        prof_verify = prof_verify.get(subtype, [])
    for v in prof_verify:
        if v not in verify:
            verify.append(v)

    for side_d in store.values():
        for s in side_d["signals"]:
            s["rule_id"] = f"ROLE-{role}-{s['rule_id'].replace('ROLE-', '')}"
    for e in ledger:
        e["id"] = f"ROLE-{role}-{e['id'].replace('ROLE-', '')}"

    d3_view = copy.deepcopy(d3)
    d3_view["detail"] = f"供需象限：{d3.get('subtype') or d3.get('label') or '—'}"
    d4_view = copy.deepcopy(d4)
    d4_view["detail"] = f"正向关系 {pos} 条 / 负向关系 {neg} 条"
    month_view = _role_month_view(month, role)
    relationship_view = {"D1": d1, "D3": d3_view, "D4": d4_view, "month_chassis": month_view}
    if not is_b:
        d9a_view = copy.deepcopy(d9a)
        d9a_view["detail"] = d9a.get("subtype") or "六向互补"
        relationship_view["D9a"] = d9a_view

    return {
        "directions": store,
        "hypotheses": hypotheses,
        "verification": verify,
        "evidence_ledger": ledger,
        "relationship": relationship_view,
        "window": window,
    }



def _evidence_status(result: dict, hour_unknown: bool) -> str:
    signals = [s for d in result["directions"].values() for s in d["signals"]]
    if not signals:
        return "uncovered"
    if hour_unknown:
        return "partial"
    if len(signals) >= 3:
        return "sufficient"
    return "partial"


_ROLE_WINDOW_ADVICE = {
    "窗口偏顺": "未来 3 年双方流年节奏整体偏顺，可作为推进沟通与协作议题的窗口；仍以现实核验为准，不做结果预测。",
    "窗口偏承压": "未来 3 年双方同步偏承压，外部压力容易被放大；宜放慢推进节奏，提前沟通边界、各自职责与复盘节点。",
    "错峰窗口": "未来 3 年双方节奏不完全同步（部分年份一方偏顺、另一方偏平或承压）；可提前沟通阶段目标与各自职责，节奏较顺的一方多承担推进，另一方侧重把关。",
    "窗口中性": "未来 3 年整体平稳，适合正常沟通与分阶段验证，不必急于一次性做长期绑定。",
}


_ROLE_BAND_SUMMARIES = {
    "complement": "盘面互补线索相对较多，值得进一步接触了解；仍需通过真实协作或相处验证。",
    "lean_complement": "盘面略偏互补，可作为优先观察对象；关键仍看现实沟通、边界与履约记录。",
    "mixed": "互补与张力并存：既有可借力处，也有需要提前说清的边界与节奏差异。",
    "tension": "盘面张力线索偏多，建议放慢投入，先核验分歧处理、边界与真实协作记录。",
}


def _role_tendency_score(d1: dict, d3: dict, month: dict, d4: dict, window: dict) -> dict:
    """A 类互动倾向分：仅使用双人盘面模块，不纳入任何单人画像分。"""
    parts = {"D1": d1.get("score"), "D3": d3.get("score"), "MONTH": month.get("score"),
             "D4": d4.get("score"), "WINDOW": window.get("score")}
    breakdown: dict = {}
    total_raw = 0.0
    for key, weight in ROLE_TENDENCY_WEIGHTS.items():
        raw_val = parts.get(key)
        val = float(raw_val) if isinstance(raw_val, (int, float)) else 50.0
        contrib = val * weight
        total_raw += contrib
        breakdown[key] = {"name": ROLE_TENDENCY_NAMES[key], "score": _r(val),
                          "weight": weight, "contribution": _r(contrib)}
    total = _r(max(0.0, min(100.0, total_raw)), 1)
    band_key = "tension"
    band = "张力偏多"
    for lo, key, label in ROLE_TENDENCY_BANDS:
        if total >= lo:
            band_key, band = key, label
            break
    return {
        "label": "互动倾向分",
        "total": total,
        "max": 100,
        "band": band,
        "band_key": band_key,
        "summary": _ROLE_BAND_SUMMARIES.get(band_key, ""),
        "plan": "role-A",
        "position": score_position(total, ROLE_SCORE_REFERENCE, higher_is_better=True),
        "breakdown": breakdown,
        "weights": dict(ROLE_TENDENCY_WEIGHTS),
        "note": ("互动倾向分仅作双人盘面初筛参考：D1 日主关系 20% + D3 五行供需 25% + 月令互动 25% + "
                 "D4 刑冲合害 15% + 大运流年窗口 15%；不评价个人能力、人品或现实适配。"),
    }


def _supply_level(c: float) -> tuple[str, str]:
    if c > 0.35:
        return "supply", "明显补给"
    if c > 0.03:
        return "supply", "轻微补给"
    if c < -0.35:
        return "drain", "明显消耗"
    if c < -0.03:
        return "drain", "轻微消耗"
    return "neutral", "基本中性"


def _build_yongshen_supply(a: Chart, b: Chart, d3: dict, tier: str, cl3: bool = False) -> dict:
    """喜用供需：先看目标方喜用/忌神，再看来源方五行能量相对 20% 中性基准偏多/偏少；A / B 类均展示双方个人喜用 / 忌神。"""
    quad = d3.get("subtype") or d3.get("label") or "—"
    if cl3:
        return {
            "available": False,
            "visible_personal": False,
            "quad": quad,
            "b_to_a": None,
            "a_to_b": None,
            "common_yongshen": [],
            "plain": "",
            "note": "时辰未知（CL3）：双方喜用与五行供需可能随时辰变化，补时辰后再展开。",
        }
    name_a = a.name or "A"
    name_b = b.name or "B"
    st_ba, lv_ba = _supply_level(float(d3.get("c_BA") or 0.0))
    st_ab, lv_ab = _supply_level(float(d3.get("c_AB") or 0.0))
    views = d3.get("views") or {}
    def _view_text(view: dict, src: str, dst: str, level: str) -> str:
        if not view:
            return f"{src} 的命局五行对 {dst}：{level}"
        ys = "、".join(view.get("yongshen") or []) or "—"
        share = round(float(view.get("favored_share") or 0.0) * 100)
        base = round(float(view.get("favored_baseline") or 0.0) * 100)
        diff = round(float(view.get("favored_excess") or 0.0) * 100)
        tilt = f"偏多 {diff} 个百分点" if diff > 0 else (f"偏少 {abs(diff)} 个百分点" if diff < 0 else "持平")
        return f"{dst} 喜用 {ys}，{src} 在该组五行上合计 {share}%（中性基准 {base}%，{tilt}）→ {level}"
    out: dict = {
        "available": True,
        "quad": quad,
        "b_to_a": {"from": "B", "to": "A", "status": st_ba, "level": lv_ba,
                   "text": _view_text(views.get("B_to_A") or {}, name_b, name_a, lv_ba),
                   "view": views.get("B_to_A")},
        "a_to_b": {"from": "A", "to": "B", "status": st_ab, "level": lv_ab,
                   "text": _view_text(views.get("A_to_B") or {}, name_a, name_b, lv_ab),
                   "view": views.get("A_to_B")},
        "plain": d3.get("plain") or "",
        "note": ("供需口径：先看目标方喜用/忌神，再看来源方 bazixiyong 成熟五行能量（climate_energy_raw 归一）"
                 "在该组五行上相对每行 20% 中性基准是否偏多；不是直接比双方五行占比，也不是对方喜用本身能否补你；"
                 "共同喜用只说明双方都需要这类五行，不等于互相补给。"),
    }
    if tier in ("A", "B"):
        a_y, b_y = list(a.yongshen or []), list(b.yongshen or [])
        out.update({
            "visible_personal": True,
            "yongshen": {"A": a_y, "B": b_y},
            "jishen": {"A": list(a.jishen or []), "B": list(b.jishen or [])},
            "common_yongshen": [el for el in a_y if el in b_y],
        })
        if tier == "B":
            out["note"] += " B 类个人喜用 / 忌神仅作关系级供需阅读，不生成个人画像或人员选择结论。"
    else:
        out.update({
            "visible_personal": False,
            "yongshen": None,
            "jishen": None,
            "common_yongshen": [],
            "note": "时辰未知或信息不足时不展开个人喜用 / 忌神，仅保留已确认的关系级线索。",
        })
    return out


def _role_highlights(result: dict, tier: str) -> dict | None:
    """A 类双人对称亮点：双方各列 1 条可借力点 + 1 条需留意，缺项用核验提示补位。"""
    if tier != "A":
        return None
    out: dict = {}
    for tag in ("A", "B"):
        p = result["persons"].get(tag, {})
        prof = p.get("profile") or {}
        strengths = prof.get("strengths") or []
        risks = prof.get("risks") or []
        st = strengths[0] if strengths else None
        rk = risks[0] if risks else None
        out[tag] = {
            "name": p.get("name") or tag,
            "strength": {
                "title": (st or {}).get("title") or "暂无明显强项线索",
                "detail": (st or {}).get("detail") or "盘面未命中强项信号，结合现实观察与过往记录核验。",
                "verify": (st or {}).get("verify") or "结合过往协作与相处反馈核验。",
                "is_fallback": st is None,
            },
            "risk": {
                "title": (rk or {}).get("title") or "暂无明显张力线索",
                "detail": (rk or {}).get("detail") or "盘面未命中明显张力信号，仍需在现实中观察边界与分歧处理。",
                "verify": (rk or {}).get("verify") or "观察分歧处理与边界约定。",
                "is_fallback": rk is None,
            },
        }
    return out


def _role_signal_summary(result: dict) -> dict:
    counts = {"complementary": 0, "neutral": 0, "tension": 0}
    for d in (result.get("directions") or {}).values():
        for s in d.get("signals") or []:
            key = s.get("direction")
            if key in counts:
                counts[key] += 1
    total = sum(counts.values())
    if total == 0:
        label = "暂无明显信号"
        one_liner = "当前盘面线索不足，先按现实履历、试岗 / 试工与日常互动观察核验。"
    elif counts["complementary"] > counts["tension"]:
        label = "互补线索偏多"
        one_liner = (f"双向线索以互补偏多（互补 {counts['complementary']} · 中性 {counts['neutral']} · "
                     f"张力 {counts['tension']}）；可借力处可作为现实观察方向，边界与节奏仍需核验。")
    elif counts["tension"] > counts["complementary"]:
        label = "张力线索偏多"
        one_liner = (f"双向线索以张力偏多（互补 {counts['complementary']} · 中性 {counts['neutral']} · "
                     f"张力 {counts['tension']}）；建议先围绕边界、节奏与反馈方式做现实核验。")
    else:
        label = "互补与张力并存"
        one_liner = (f"双向线索互补与张力并存（互补 {counts['complementary']} · 中性 {counts['neutral']} · "
                     f"张力 {counts['tension']}）；既有可借力处，也有需要提前说清的事项。")
    return {**counts, "total": total, "label": label, "one_liner": one_liner}


def _role_relationship_highlights(result: dict) -> dict | None:
    """B 类关系级重点：只聚合已有的双向关系线索，不做个人画像或人员评价。"""
    comp: list[dict] = []
    ten: list[dict] = []
    seen_c: set[str] = set()
    seen_t: set[str] = set()
    for side in ("BA", "AB"):
        d = (result.get("directions") or {}).get(side) or {}
        for s in d.get("signals") or []:
            direction = s.get("direction")
            key = str(s.get("rule_id") or s.get("title") or "")
            item = {"title": s.get("title") or "关系线索", "detail": s.get("detail") or "",
                    "verification": s.get("verification") or ""}
            if direction == "complementary" and key not in seen_c:
                seen_c.add(key)
                comp.append(item)
            elif direction == "tension" and key not in seen_t:
                seen_t.add(key)
                ten.append(item)
    return {"complementary": comp[:2], "tension": ten[:2],
            "note": "关系级线索摘要，不做个人画像评价；对应现实核验见清单。"}


def _role_action_words(role: str | None) -> dict:
    if role == "nanny":
        return {"boundary": "照护范围、作息安排与沟通边界", "task": "试工任务", "review": "家庭复盘",
                "resource": "家庭支持"}
    if role == "subordinate":
        return {"boundary": "岗位职责、汇报关系与反馈时限", "task": "试岗任务", "review": "试用期复盘",
                "resource": "资源与授权"}
    if role in ("leader", "mentor"):
        return {"boundary": "权责边界、沟通权限与反馈期望", "task": "小范围尝试任务", "review": "阶段复盘",
                "resource": "资源与支持"}
    return {"boundary": "职责分工、决策权限与反馈时限", "task": "小范围试点任务", "review": "阶段复盘",
            "resource": "资源与支持"}


def _role_action_advice(result: dict) -> dict:
    """所有角色场景的落地行动与相处建议：只根据盘面线索与现实核验清单生成，不替代现实判断。"""
    role = result.get("role")
    cl = result.get("cl") or ""
    words = _role_action_words(role)
    items: list[dict] = []

    def add(topic: str, text: str) -> None:
        items.append({"topic": topic, "text": _role_text(text, role)})

    if result.get("status") == "信息不足":
        add("先补齐授权与信息", "先确认双方授权与基本出生信息；未授权方不生成盘面画像，不用猜测代替真实资料。")
        vlist = result.get("verification_checklist") or []
        if vlist:
            clean_v = [str(x).strip().rstrip("。；; ") for x in vlist[:2] if str(x).strip()]
            if clean_v:
                add("先核验事实", "先核验：" + "；".join(clean_v) + "。")
        return {"items": items, "note": "行动建议用于现实核验与沟通安排，不替代专业意见。"}

    if cl == "CL3":
        add("先补时辰", "时辰未知，当前只按候选盘给条件性线索；补时辰后再确定互动节奏与供需，不用当前结果做定论。")

    rel = result.get("relationship") or {}
    month = rel.get("month_chassis") or {}
    ms = month.get("subtype") or month.get("label") or "中性"
    if "中性" in ms:
        rhythm = f"月令互动为「{ms}」：节奏主要靠现实磨合，先约定固定同步频率、响应时限和{words['review']}节点。"
    else:
        rhythm = f"月令互动为「{ms}」：按盘面偏性调整相处节奏，先约定同步频率、响应时限和{words['review']}节点。"
    add("沟通节奏", rhythm)

    rh = result.get("relationship_highlights") or {}
    ten_titles = [x.get("title", "") for x in (rh.get("tension") or []) if x.get("title")]
    if not ten_titles:
        for d in (result.get("directions") or {}).values():
            for s in d.get("signals") or []:
                if s.get("direction") == "tension" and s.get("title") and s["title"] not in ten_titles:
                    ten_titles.append(s["title"])
    if ten_titles:
        add("边界约定", f"把{words['boundary']}写成可检查的清单；围绕「{ten_titles[0]}」提前约定分歧处理与升级路径，不靠口头默认。")
    else:
        add("边界约定", f"把{words['boundary']}写成可检查的清单；定期检查模糊地带，出现分歧时按约定路径处理。")

    sup = result.get("yongshen_supply") or {}
    comp_titles = [x.get("title", "") for x in (rh.get("complementary") or []) if x.get("title")]
    if not comp_titles and isinstance(result.get("highlights"), dict):
        for tag in ("A", "B"):
            st = (result["highlights"].get(tag) or {}).get("strength") or {}
            if st.get("title") and st["title"] not in comp_titles:
                comp_titles.append(st["title"])
    if sup.get("available"):
        ba = (sup.get("b_to_a") or {}).get("status")
        ab = (sup.get("a_to_b") or {}).get("status")
        if "supply" in (ba, ab):
            supply_txt = f"把补给方向落到具体事项：明确谁提供信息、{words['resource']}与推进支持，先从小范围验证。"
        elif "drain" in (ba, ab):
            supply_txt = f"{words['resource']}要提前说清由谁提供，不默认对方主动补位；先从小范围试点验证，再逐步加深。"
        else:
            supply_txt = f"供需整体中性：双方更依赖明确约定而非天然互补，先约定{words['resource']}的提供方式。"
        if comp_titles:
            supply_txt += f"可借力处「{comp_titles[0]}」可放进{words['task']}中先试。"
        add("借力与补给", supply_txt)
    else:
        add("借力与补给", f"先通过小范围任务观察彼此能补什么、会在哪里消耗，再调整{words['resource']}安排。")

    win = result.get("window") or {}
    vlist = result.get("verification_checklist") or []
    action_parts: list[str] = []
    if win.get("label"):
        if "错峰" in str(win.get("label")):
            action_parts.append("未来 3 年属错峰窗口：按年度提前对齐目标与承担，顺的一方多推进、另一方把关，重要节点留复盘")
        elif win.get("advice"):
            action_parts.append(str(win["advice"]))
    if vlist:
        clean_v = [str(x).strip().rstrip("。；; ") for x in vlist[:2] if str(x).strip()]
        if clean_v:
            action_parts.append("先核验：" + "；".join(clean_v))
    if action_parts:
        add("近期行动", "；".join(action_parts).rstrip("。；; ") + "。")
    else:
        add("近期行动", "按核验清单安排一次小范围试点与复盘，再决定下一步投入。")
    return {"items": items[:5],
            "note": "行动建议基于盘面线索与现实核验清单，落地方式以实际反馈调整；不替代履历、背调、试岗 / 试工与专业意见。"}


def _evaluate_once(a: Chart, b: Chart, raw: dict, as_of: int, role: str, subtype: str | None) -> dict:
    sda = six_direction_scores(a)
    sdb = six_direction_scores(b)
    pa = _role_profile(a)
    pb = _role_profile(b)

    d1 = d1_pair(a, b)
    d2 = d2_power(a, b)
    d3 = d3_supply_demand(a, b, include_plain=True)
    if d3.get("plain"):
        d3["plain"] = _role_text(d3["plain"], role)
    d4 = d4_relations(a, b)
    d9a = d9a_complement(a, b, sda, sdb)
    month = month_chassis(a, b)
    window = window_analysis(a, b, as_of)

    collected = _collect(role, subtype, a, b, pa, pb, d1, d2, d3, d4, d9a, month, window)
    safe_window = _role_sanitize(collected["window"], role)
    for drop in ("score", "rule_id", "rule_version", "note"):
        safe_window.pop(drop, None)
    for y in safe_window.get("years") or []:
        for drop in ("score_A", "score_B", "raw", "adjusted"):
            y.pop(drop, None)
    safe_window["advice"] = _role_text(
        _ROLE_WINDOW_ADVICE.get(safe_window.get("label"), _ROLE_WINDOW_ADVICE["窗口中性"]), role)
    result = {
        "ok": True,
        "mode": "role",
        "status": "正常",
        "meta": _base_meta(raw, as_of, role, subtype),
        "role": role,
        "role_label": ROLE_PROFILES[role]["label"],
        "subtype": subtype,
        "subtype_label": (SUBTYPE_LABELS.get(role, {}).get(subtype) if subtype else None),
        "tier": ROLE_PROFILES[role]["tier"],
        "cl": _combine_cl([a.cl, b.cl]),
        "cl_reasons": list(a.cl_reasons) + list(b.cl_reasons),
        "persons": {"A": _person_summary(a, _safe_sdir(sda), pa), "B": _person_summary(b, _safe_sdir(sdb), pb)},
        "directions": collected["directions"],
        "hypotheses": list(collected["hypotheses"]),
        "verification_checklist": collected["verification"],
        "verification": collected["verification"],
        "relationship": {k: _safe_rel(v) for k, v in collected["relationship"].items() if k != "D2"},
        "window": safe_window,
        "reality_record": _reality_record(raw),
        "evidence_ledger": collected["evidence_ledger"],
        "notes": [],
        "disclaimers": list(DISCLAIMERS[ROLE_PROFILES[role]["tier"]]),
        "param_registry": _role_param_registry(role),
    }
    if result["tier"] == "B":
        # B 类高敏观察：单人盘只保留姓名 / 四柱 / 日主 / 喜用忌神等盘面事实，
        # 不输出旺衰、十神占比、大运、单人画像或行为倾向，避免被读成对候选人 / 服务者的健康、性格或能力判断
        keep_keys = ("name", "pillars", "day_master", "day_element", "yongshen", "jishen", "birth", "cl")
        result["persons"] = {tag: {k: p[k] for k in keep_keys if k in p} for tag, p in result["persons"].items()}
    else:
        for p in result["persons"].values():
            p["da_yun"] = [{kk: vv for kk, vv in y.items() if kk != "index"} for y in (p.get("da_yun") or [])]
            p.pop("six_directions", None)
    result["evidence_status"] = _evidence_status(result, _hour_missing(_extract_persons(raw)[0]) or _hour_missing(_extract_persons(raw)[1]))
    for d in result["directions"].values():
        d["evidence_status"] = result["evidence_status"]
    result["yongshen_supply"] = _build_yongshen_supply(a, b, d3, result["tier"])
    result["highlights"] = _role_highlights(result, result["tier"])
    if result["tier"] == "B":
        result["relationship_highlights"] = _role_relationship_highlights(result)
    result["signal_summary"] = _role_signal_summary(result)
    if result["tier"] in ("A", "B"):
        result["score"] = _role_tendency_score(d1, d3, month, d4, window)
        result["score_suppressed"] = False
        if result["tier"] == "B":
            result["score"]["note"] = ("互动倾向分仅作关系级盘面初筛参考；不设 A/B/C 档，"
                                       "不评价个人能力、人品或现实适配。")
            result["score_note"] = ("B 类高敏观察：互动倾向分仅作关系级初筛参考；展示个人喜用/忌神仅作关系级供需阅读，"
                                    "不生成个人画像、不做人员选择结论或横向排序。")
        else:
            result["score_note"] = result["score"]["note"]
    else:
        result["score"] = None
        result["score_suppressed"] = True
        result["score_note"] = "B 类高敏观察不出互动倾向分；只展示双向线索与现实核验。"
    result["asymmetry"] = {"status": "pending_calibration", "note": "双向差异待案例集校准，不构成适配或短板判断"}
    if result["tier"] == "B":
        result["observations"] = copy.deepcopy(result["directions"]["BA"]["signals"])
        result["boundary_hypotheses"] = copy.deepcopy(result["directions"]["AB"]["signals"])
    result["meta"]["confidence"] = result["cl"]
    auth_mode, a_auth, b_auth = _authorization(raw)
    result["authorization"] = {"mode": auth_mode, "a_authorized": a_auth, "b_authorized": b_auth}
    if not a.da_yun or not b.da_yun:
        result["notes"].append("至少一方未推排大运（性别未填或大运缺失），窗口分析仅基于流年")
    return result


def _combine_cl(cls: list[str]) -> str:
    order = {"CL1": 1, "CL2": 2, "CL3": 3, "CL4": 4}
    return max(cls, key=lambda c: order.get(c, 9)) if cls else "CL1"


def analyze_role(raw_input: dict) -> dict:
    raw = copy.deepcopy(raw_input) if isinstance(raw_input, dict) else {}
    role = raw.get("role")
    subtype, sub_err = validate_subtype(role, raw.get("relation_subtype") or raw.get("subtype"))
    as_of, as_of_err = _parse_as_of_year(raw)
    if as_of_err:
        return {"ok": False, "mode": "role", "status": "拒出报告", "code": "CL4",
                "reason": as_of_err, "meta": _base_meta(raw, 2026, role or "", None)}
    if sub_err:
        return {"ok": False, "mode": "role", "status": "拒出报告", "code": "CL4",
                "reason": sub_err, "meta": _base_meta(raw, as_of, role or "", None)}

    pa, pb = _extract_persons(raw)
    missing = []
    for tag, p in (("A", pa), ("B", pb)):
        if _birth_missing(p):
            nm = (p.get("name") if isinstance(p, dict) else None) or f"当事人{tag}"
            missing.append(nm)
    if missing:
        return {"ok": False, "mode": "role", "status": "拒出报告", "code": "CL4",
                "reason": "；".join(f"{n}：出生日期缺失" for n in missing) + " → 角色观察需要双方完整出生日期（年/月/日）",
                "meta": _base_meta(raw, as_of, role, subtype)}

    auth_mode, a_auth, b_auth = _authorization(raw)
    if not a_auth or not b_auth:
        prof = ROLE_PROFILES[role]
        missing_parties = [name for ok, name in ((a_auth, "A"), (b_auth, "B")) if not ok]
        auth_note = "、".join(missing_parties) + " 未明确授权：不生成该方盘面画像，也不作确定性描述。"
        blocked = {
            "ok": True,
            "mode": "role",
            "status": "信息不足",
            "code": "CL3",
            "cl": "CL3",
            "meta": _base_meta(raw, as_of, role, subtype),
            "role": role,
            "role_label": prof["label"],
            "subtype": subtype,
            "subtype_label": (SUBTYPE_LABELS.get(role, {}).get(subtype) if subtype else None),
            "tier": prof["tier"],
            "evidence_status": "insufficient",
            "directions": {
                side: {"label": prof["direction_labels"][side], "evidence_status": "insufficient", "signals": []}
                for side in ("BA", "AB")
            },
            "verification_checklist": prof["verification"] if isinstance(prof["verification"], list) else prof["verification"].get(subtype or "housekeeping", []),
            "verification": [],
            "hypotheses": [],
            "relationship": {},
            "window": {},
            "reality_record": _reality_record(raw),
            "evidence_ledger": [],
            "notes": [auth_note],
            "disclaimers": list(DISCLAIMERS[prof["tier"]]),
            "asymmetry": {"status": "pending_calibration", "note": "双向差异待案例集校准，不构成适配或短板判断"},
            "score": None,
            "score_suppressed": True,
            "score_note": "未授权或信息不足，不出互动倾向分",
            "yongshen_supply": {"available": False, "visible_personal": False, "quad": "—",
                                "b_to_a": None, "a_to_b": None, "common_yongshen": [], "plain": "",
                                "note": "未授权或信息不足，暂不展示喜用供需。"},
            "highlights": None,
            "signal_summary": {"complementary": 0, "neutral": 0, "tension": 0, "total": 0,
                               "label": "暂无明显信号",
                               "one_liner": "当前盘面线索不足，先按现实履历、试岗 / 试工与日常互动观察核验。"},
            "authorization": {"mode": auth_mode, "a_authorized": a_auth, "b_authorized": b_auth},
            "param_registry": _role_param_registry(role),
        }
        blocked["meta"]["confidence"] = "CL3"
        if prof["tier"] == "B":
            # 与正常出结果保持同一结构骨架，便于前端 / 导出统一消费
            blocked["observations"] = []
            blocked["boundary_hypotheses"] = []
        blocked["verification"] = blocked["verification_checklist"]
        return _with_digest(blocked)

    hour_unknown = _hour_missing(pa) or _hour_missing(pb)
    if hour_unknown:
        return _analyze_role_cl3(pa, pb, raw, as_of, role, subtype)

    try:
        ca = build_chart(pa, as_of_year=as_of)
        cb = build_chart(pb, as_of_year=as_of)
    except RefuseAnalysis as exc:
        return {"ok": False, "mode": "role", "status": "拒出报告", "code": exc.code, "reason": exc.message,
                "meta": _base_meta(raw, as_of, role, subtype)}

    result = _evaluate_once(ca, cb, raw, as_of, role, subtype)
    return _with_digest(result)


def _analyze_role_cl3(pa: dict, pb: dict, raw: dict, as_of: int, role: str, subtype: str | None) -> dict:
    ua, ub = _hour_missing(pa), _hour_missing(pb)
    hours_a = CANDIDATE_HOURS if ua else [pa.get("birth", {}).get("h")]
    hours_b = CANDIDATE_HOURS if ub else [pb.get("birth", {}).get("h")]
    candidates: list[dict] = []
    errors: list[str] = []
    for ha in hours_a:
        for hb in hours_b:
            try:
                ca = build_chart(pa, as_of_year=as_of, hour_override=(int(ha) if ua else None))
                cb = build_chart(pb, as_of_year=as_of, hour_override=(int(hb) if ub else None))
            except RefuseAnalysis as exc:
                errors.append(exc.message)
                continue
            res = _evaluate_once(ca, cb, raw, as_of, role, subtype)
            res["cl"] = "CL3"
            res["meta"]["confidence"] = "CL3"
            sig_key = {side: sorted(s["rule_id"] for s in d["signals"]) for side, d in res["directions"].items()}
            candidates.append({"hours": {"A": int(ha), "B": int(hb)}, "result": res, "signals": sig_key})

    if not candidates:
        return {"ok": False, "mode": "role", "status": "拒出报告", "code": "CL4",
                "reason": "；".join(errors) or "候选时辰均无法完成角色观察", "meta": _base_meta(raw, as_of, role, subtype)}

    primary = copy.deepcopy(candidates[0]["result"])
    primary["cl"] = "CL3"
    primary["meta"]["confidence"] = "CL3"
    primary["score"] = None
    primary["score_suppressed"] = True
    primary["score_note"] = "时辰未知（CL3）：不出互动倾向分；补时辰后再看完整盘面。"
    primary["yongshen_supply"] = {"available": False, "visible_personal": False,
                                  "quad": (primary.get("relationship") or {}).get("D3", {}).get("subtype") or "—",
                                  "b_to_a": None, "a_to_b": None, "common_yongshen": [], "plain": "",
                                  "note": "时辰未知（CL3）：双方喜用与五行供需可能随时辰变化，补时辰后再展开。"}
    primary["highlights"] = None
    primary["cl_reasons"].append("时辰未知（CL3）：按辰 08:00 / 午 12:00 / 戌 20:00 候选盘分别观察；候选方向不一致时结论标记为不稳定。")
    signal_sets = [c["signals"]["BA"] + c["signals"]["AB"] for c in candidates]
    if len(set(tuple(x) for x in signal_sets)) > 1:
        primary["notes"].append("三候选时辰命中的观察信号不完全一致，部分线索仅为条件性信号；补齐出生时辰后可收窄。")
        primary["evidence_status"] = "insufficient"
        for d in primary["directions"].values():
            d["evidence_status"] = "insufficient"
    primary["cl3_candidates"] = [{"hours": c["hours"], "signal_rules": c["signals"]} for c in candidates]
    return _with_digest(primary)
