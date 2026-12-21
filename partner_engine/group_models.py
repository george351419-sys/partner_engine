# -*- coding: utf-8 -*-
"""群组多人合伙模式（M0）：输入归一化、校验与边界。

原则：
- 命盘（birth/chart）与现实（reality/governance）分开存储与校验；
- 不把职位、股权、投票权输入命理算法；
- 缺失现实治理输入时允许只做命理结构，但不假装能算联盟；
- 出生时区 M0 仅支持中国标准时（UTC+8 / Asia/Shanghai）；
- 所有校验错误用中文明确原因，CL4 类出生信息错误由引擎统一拒出。
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from typing import Any

from . import constants as K


class GroupValidationError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code or "GROUP_INPUT"
        self.message = message


_CN_TZ = {
    "asia/shanghai", "utc+8", "utc+08:00", "utc+08", "+08:00", "+0800", "+8",
    "北京时间", "中国标准时", "中国标准时间", "prc", "asia/chongqing", "asia/harbin",
}
_DATE_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::\d{2})?$")


def _error(code: str, msg: str):
    raise GroupValidationError(code, msg)


def _parse_int_strict(v: Any) -> int | None:
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str):
        s = v.strip()
        if re.fullmatch(r"[+-]?\d+", s):
            try:
                return int(s)
            except ValueError:
                return None
    return None


def _parse_bool(v: Any) -> bool | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)) and v in (0, 1):
        return bool(v)
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("true", "1", "yes", "y", "on", "是"):
            return True
        if s in ("false", "0", "no", "n", "off", "否"):
            return False
    return None


def _clean_text(label: str, field: str, v: Any) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str):
        _error("GROUP_INPUT", f"{label}：{field} 须为字符串")
    s = v.strip()
    return s or None


def normalize_birth(birth: Any, label: str) -> dict:
    """把 v1.0 的 date/time/timezone/city 或旧的 y/m/d/h/minute 统一成 build_chart 可读结构。"""
    if not isinstance(birth, dict):
        birth = {}
    out = copy.deepcopy(birth)
    date_s = out.pop("date", None)
    time_s = out.pop("time", None)

    if date_s is not None and str(date_s).strip() != "":
        m = _DATE_RE.match(str(date_s).strip())
        if not m:
            _error("CL4", f"{label}：出生日期格式应为 YYYY-MM-DD")
        out["y"], out["m"], out["d"] = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        # 旧 schema：保留 y/m/d，缺失留给引擎按 CL4 处理
        for key in ("y", "m", "d"):
            v = out.get(key)
            if v is not None and not (isinstance(v, str) and not v.strip()):
                iv = _parse_int_strict(v)
                if iv is None:
                    _error("CL4", f"{label}：出生日期非法（年 / 月 / 日须为整数）")
                out[key] = iv

    if time_s is not None and str(time_s).strip() != "":
        tm = _TIME_RE.match(str(time_s).strip())
        if not tm:
            _error("CL4", f"{label}：出生时间格式应为 HH:MM 或 HH:MM:SS")
        hh, mm = int(tm.group(1)), int(tm.group(2))
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            _error("CL4", f"{label}：出生时间超出范围（时 0—23，分 0—59）")
        out["h"], out["minute"] = hh, mm
    else:
        h_raw = out.get("h")
        if h_raw is not None and not (isinstance(h_raw, str) and not h_raw.strip()):
            hh = _parse_int_strict(h_raw)
            if hh is None or not (0 <= hh <= 23):
                _error("CL4", f"{label}：出生时辰非法（须为 0—23 的整数）")
            out["h"] = hh
        else:
            out["h"] = None
        minute_raw = out.get("minute")
        if minute_raw is not None and not (isinstance(minute_raw, str) and not minute_raw.strip()):
            mm = _parse_int_strict(minute_raw)
            if mm is None or not (0 <= mm <= 59):
                _error("CL4", f"{label}：出生分钟非法（须为 0—59 的整数）")
            out["minute"] = mm
        else:
            out["minute"] = None

    if out.get("h") is None:
        out["minute"] = None

    tz = out.get("timezone")
    if tz is None or (isinstance(tz, str) and not tz.strip()):
        out["timezone"] = "Asia/Shanghai"
        out["timezone_assumed"] = True
    else:
        tzs = str(tz).strip()
        if tzs.lower() not in _CN_TZ:
            _error("CL4", f"{label}：M0 仅支持中国标准时区（Asia/Shanghai / UTC+8），收到「{tzs}」；请先换算为北京时间")
        out["timezone"] = "Asia/Shanghai"
        out["timezone_assumed"] = False

    if not (out.get("y") and out.get("m") and out.get("d")):
        _error("CL4", f"{label}：出生日期缺失")
    return out


def _normalize_bp(v: Any, label: str, field: str) -> int | None:
    if v is None:
        return None
    iv = _parse_int_strict(v)
    if iv is None or not (0 <= iv <= 10000):
        _error("GROUP_INPUT", f"{label}：{field} 须为 0—10000 的整数（基点，如 40% = 4000）")
    return iv


def normalize_member(raw: Any, index: int) -> dict:
    if not isinstance(raw, dict):
        _error("GROUP_INPUT", f"members[{index}] 须为对象")
    mid = str(raw.get("id") or "").strip()
    if not mid:
        _error("GROUP_INPUT", f"members[{index}] 缺少 id")
    name = str(raw.get("name") or mid).strip() or mid
    raw_sex = raw.get("sex")
    sex = None
    if raw_sex is not None and str(raw_sex).strip() != "":
        sx = str(raw_sex).strip().lower()
        sex = {"male": "male", "female": "female", "男": "male", "女": "female"}.get(sx)
        if sex is None:
            _error("GROUP_INPUT", f"成员 {mid}：sex 须为 male/female（可缺省，不参与商业治理计算）")
    birth = normalize_birth(raw.get("birth"), f"成员 {mid}")

    r_in = raw.get("reality") or {}
    if not isinstance(r_in, dict):
        _error("GROUP_INPUT", f"成员 {mid}：reality 须为对象")
    reality: dict = {}
    reality["actual_role"] = _clean_text(f"成员 {mid}", "actual_role", r_in.get("actual_role"))
    ft = r_in.get("full_time")
    if ft is not None:
        ft_bool = _parse_bool(ft)
        if ft_bool is None:
            _error("GROUP_INPUT", f"成员 {mid}：full_time 须为 true/false")
        reality["full_time"] = ft_bool
    else:
        reality["full_time"] = None
    reality["equity_bp"] = _normalize_bp(r_in.get("equity_bp"), f"成员 {mid}", "equity_bp")
    reality["voting_bp"] = _normalize_bp(r_in.get("voting_bp"), f"成员 {mid}", "voting_bp")
    bs = r_in.get("board_seats")
    if bs is not None:
        ibs = _parse_int_strict(bs)
        if ibs is None or ibs < 0:
            _error("GROUP_INPUT", f"成员 {mid}：board_seats 须为非负整数")
        reality["board_seats"] = ibs
    else:
        reality["board_seats"] = None
    vt = r_in.get("veto_topics")
    if vt is None:
        reality["veto_topics"] = []
    elif isinstance(vt, str):
        reality["veto_topics"] = [vt.strip()] if vt.strip() else []
    elif isinstance(vt, list):
        if not all(isinstance(x, str) for x in vt):
            _error("GROUP_INPUT", f"成员 {mid}：veto_topics 须为字符串数组")
        reality["veto_topics"] = sorted({x.strip() for x in vt if x.strip()})
    else:
        _error("GROUP_INPUT", f"成员 {mid}：veto_topics 须为字符串数组")
    vs = r_in.get("verified_skills")
    if vs is not None:
        if not isinstance(vs, list) or not all(isinstance(x, str) for x in vs):
            _error("GROUP_INPUT", f"成员 {mid}：verified_skills 须为字符串数组")
        reality["verified_skills"] = sorted({x.strip() for x in vs if x.strip()})
    reality["capability_note"] = _clean_text(f"成员 {mid}", "capability_note", r_in.get("capability_note"))
    reality["notes"] = _clean_text(f"成员 {mid}", "notes", r_in.get("notes"))

    out = {
        "id": mid,
        "name": name,
        "sex": sex,
        "birth": birth,
        "reality": reality,
    }
    if r_in.get("capability") is not None:
        out["_member_capability"] = copy.deepcopy(r_in.get("capability"))
    return out


def _validate_capability_map(mid: str, cap: Any) -> None:
    """群组能力输入校验：分数须为 1—5 的整数（允许字符串整数 / 整值浮点）；非法值拒出。"""
    if not isinstance(cap, dict):
        _error("GROUP_INPUT", f"成员 {mid} 的 capability 须为对象")
    for item, raw in cap.items():
        if item not in K.K_ITEMS:
            _error("GROUP_INPUT", f"成员 {mid} 能力项「{item}」不在 K_ITEMS 支持列表中")
        if raw is None:
            continue
        if isinstance(raw, bool) or not isinstance(raw, (dict, int, float, str)):
            _error("GROUP_INPUT", f"成员 {mid} 能力项「{item}」：score 须为 1—5 的整数或 {{score, evidence}} 对象")
        if isinstance(raw, dict):
            score = raw.get("score")
            evidence = raw.get("evidence")
            if evidence is not None and not isinstance(evidence, str):
                _error("GROUP_INPUT", f"成员 {mid} 能力项「{item}」：evidence 须为字符串")
        else:
            score = raw
        if score is None or (isinstance(score, str) and not score.strip()):
            continue
        if isinstance(score, bool) or not isinstance(score, (int, float, str)):
            _error("GROUP_INPUT", f"成员 {mid} 能力项「{item}」：score 须为 1—5 的整数")
        try:
            fv = float(score)
        except (TypeError, ValueError, OverflowError):
            _error("GROUP_INPUT", f"成员 {mid} 能力项「{item}」：score 须为 1—5 的整数")
        if not math.isfinite(fv) or not fv.is_integer() or not (1 <= fv <= 5):
            _error("GROUP_INPUT", f"成员 {mid} 能力项「{item}」：score 须为 1—5 的整数")


def _normalize_capability(cap: Any, member_ids: list[str]) -> dict:
    if cap is None:
        return {}
    if not isinstance(cap, dict):
        _error("GROUP_INPUT", "capability 须为对象：{member_id: {能力项: {score, evidence}}}")
    out: dict = {}
    for k, v in cap.items():
        ks = str(k)
        if ks not in member_ids:
            _error("GROUP_INPUT", f"capability 中出现未知成员 id：{ks}")
        if not isinstance(v, dict):
            _error("GROUP_INPUT", f"capability[{ks}] 须为对象")
        out[ks] = copy.deepcopy(v)
    return out


def _normalize_decision_rules(raw_rules: Any, members: list[dict]) -> list[dict]:
    if raw_rules is None:
        return []
    if not isinstance(raw_rules, list):
        _error("GROUP_INPUT", "decision_rules 须为数组")
    ids = {m["id"] for m in members}
    out: list[dict] = []
    seen_ids: set[str] = set()
    for idx, rr in enumerate(raw_rules):
        if not isinstance(rr, dict):
            _error("GROUP_INPUT", f"decision_rules[{idx}] 须为对象")
        rid = str(rr.get("id") or rr.get("rule_id") or f"R{idx + 1}").strip()
        if not rid:
            _error("GROUP_INPUT", f"decision_rules[{idx}] 缺少 id")
        if rid in seen_ids:
            _error("GROUP_INPUT", f"decision_rules 中 id 重复：{rid}")
        seen_ids.add(rid)
        topic = str(rr.get("topic") or "").strip()
        if not topic:
            _error("GROUP_INPUT", f"决策规则 {rid}：缺少 topic")
        body = str(rr.get("body") or "shareholders").strip()
        if body != "shareholders":
            _error("GROUP_INPUT", f"决策规则 {rid}：M0 仅支持股东会（body=shareholders），不支持「{body}」")
        ws = str(rr.get("weight_source") or "voting_bp").strip()
        if ws not in ("voting_bp", "equity_bp"):
            _error("GROUP_INPUT", f"决策规则 {rid}：weight_source 仅支持 voting_bp / equity_bp")
        num = _parse_int_strict(rr.get("threshold_num"))
        den = _parse_int_strict(rr.get("threshold_den"))
        if num is None or den is None or den <= 0 or num <= 0 or num > den:
            _error("GROUP_INPUT", f"决策规则 {rid}：threshold_num/threshold_den 须为满足 0 < num ≤ den 的整数")
        op = str(rr.get("threshold_operator") or "gte").strip().lower()
        if op not in ("gt", "gte"):
            _error("GROUP_INPUT", f"决策规则 {rid}：threshold_operator 仅支持 gt / gte")
        qb = rr.get("quorum_bp")
        if qb is not None:
            iqb = _parse_int_strict(qb)
            if iqb is None or iqb != 0:
                _error("GROUP_INPUT", f"决策规则 {rid}：M0 尚未实现法定人数（quorum_bp 须为 0 或缺省）")
        ap = str(rr.get("abstention_policy") or "exclude").strip().lower()
        if ap != "exclude":
            _error("GROUP_INPUT", f"决策规则 {rid}：M0 二元表决模型仅支持 abstention_policy=exclude（未投赞成不计入赞成联盟）；其他弃权模型 M1 再扩展")
        raw_vt = rr.get("veto_topics")
        if raw_vt not in (None, []):
            _error("GROUP_INPUT", f"决策规则 {rid}：decision_rules[].veto_topics 语义不明确；M0 请改用 veto_members 或在成员 reality.veto_topics 声明否决议题")
        vm_raw = rr.get("veto_members") or []
        if isinstance(vm_raw, str):
            vm_raw = [vm_raw]
        if not isinstance(vm_raw, list) or not all(isinstance(x, str) for x in vm_raw):
            _error("GROUP_INPUT", f"决策规则 {rid}：veto_members 须为成员 id 字符串数组")
        veto_members = {x.strip() for x in vm_raw if x.strip()}
        for mid in veto_members:
            if mid not in ids:
                _error("GROUP_INPUT", f"决策规则 {rid}：veto_members 含未知成员 {mid}")
        for m in members:
            topics = m["reality"].get("veto_topics") or []
            if topic in topics or "*" in topics:
                veto_members.add(m["id"])
        out.append({
            "id": rid,
            "topic": topic,
            "body": "shareholders",
            "weight_source": ws,
            "threshold_num": num,
            "threshold_den": den,
            "threshold_operator": op,
            "quorum_bp": 0,
            "abstention_policy": "exclude",
            "veto_members": sorted(veto_members),
            "veto_topics": [],
        })
    return out


def validate_group_input(raw: Any) -> dict:
    """校验并归一化群组输入；失败抛 GroupValidationError。"""
    if not isinstance(raw, dict):
        _error("GROUP_INPUT", "群组输入须为 JSON 对象")
    mode = raw.get("mode")
    if mode is not None and mode != "business_group":
        _error("GROUP_INPUT", f"M0 群组模式仅支持 mode=business_group，收到「{mode}」")
    members_raw = raw.get("members")
    if not isinstance(members_raw, list):
        _error("GROUP_INPUT", "members 须为数组（3—8 人）")
    if len(members_raw) < K.GROUP_MIN_MEMBERS or len(members_raw) > K.GROUP_MAX_MEMBERS:
        _error("GROUP_INPUT", f"群组模式成员数须为 {K.GROUP_MIN_MEMBERS}—{K.GROUP_MAX_MEMBERS} 人；当前 {len(members_raw)} 人")
    members: list[dict] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for idx, rm in enumerate(members_raw):
        m = normalize_member(rm, idx)
        if m["id"] in seen:
            _error("GROUP_INPUT", f"成员 id 重复：{m['id']}")
        seen.add(m["id"])
        if m["reality"].get("board_seats") is not None:
            warnings.append("board_seats 仅记录展示；M0 不计算董事会席位与董事会表决")
        members.append(m)

    member_ids = [m["id"] for m in members]
    member_caps: dict[str, dict] = {}
    for m in members:
        if "_member_capability" in m:
            member_caps[m["id"]] = m.pop("_member_capability")
    top_cap = _normalize_capability(raw.get("capability"), member_ids)
    for mid, cap in member_caps.items():
        if not isinstance(cap, dict):
            _error("GROUP_INPUT", f"成员 {mid} 的 reality.capability 须为对象")
        if mid in top_cap:
            _error("GROUP_INPUT", f"成员 {mid} 同时提供了顶层 capability 与 reality.capability，请只保留一处")
        top_cap[mid] = cap
    for mid, cap in top_cap.items():
        _validate_capability_map(mid, cap)

    raw_proj = raw.get("project_type")
    if raw_proj is None or (isinstance(raw_proj, str) and not raw_proj.strip()):
        project_type = "P1"
    else:
        project_type = str(raw_proj).strip()
        if project_type not in K.K_WEIGHTS:
            _error("GROUP_INPUT", f"project_type 非法：{project_type}（可选 {' / '.join(K.K_PROJECT_TYPES)}）")

    members.sort(key=lambda x: x["id"])
    member_ids = [m["id"] for m in members]

    rules = _normalize_decision_rules(raw.get("decision_rules"), members)

    # ---- 权重总量校验 ----
    for m in members:
        if m["birth"].get("timezone_assumed"):
            warnings.append(f"成员 {m['id']}：未提供 timezone，默认按 Asia/Shanghai（中国标准时）处理。")
    for field in ("equity_bp", "voting_bp"):
        vals = [m["reality"].get(field) for m in members]
        n_present = sum(v is not None for v in vals)
        if 0 < n_present < len(members):
            missing = [m["id"] for m in members if m["reality"].get(field) is None]
            _error("GROUP_INPUT", f"{field} 须全员填写或全员留空；缺失成员：{'、'.join(missing)}")
        if n_present == len(members):
            total = sum(vals)
            if total != 10000:
                _error("GROUP_INPUT", f"{field} 总和须为 10000 基点（100%），当前为 {total}")
    for rule in rules:
        field = rule["weight_source"]
        missing = [m["id"] for m in members if m["reality"].get(field) is None]
        if missing:
            _error("GROUP_INPUT", f"决策规则 {rule['id']} 引用 {field}，但成员 {'、'.join(missing)} 未填")
    if not rules:
        warnings.append("未提供 decision_rules：治理沙盘状态为「未提供决策规则」，不计算联盟/否决权。")
    if all(m["reality"].get("voting_bp") is None for m in members):
        warnings.append("未提供 voting_bp：无法计算股东会表决结构。")

    consent = raw.get("consent")
    if consent is not None:
        if not isinstance(consent, dict):
            _error("GROUP_INPUT", "consent 须为对象")
        if "birth_data_authorized" in consent:
            auth = _parse_bool(consent.get("birth_data_authorized"))
            if auth is False:
                _error("GROUP_INPUT", "未取得出生数据授权（consent.birth_data_authorized=false），按隐私约束拒出")
            if auth is not True:
                _error("GROUP_INPUT", "consent.birth_data_authorized 须为布尔值 true/false")
        else:
            warnings.append("未明确出生数据授权（consent.birth_data_authorized 非 true）。")
    else:
        warnings.append("未提供 consent.birth_data_authorized；请确认已取得成员出生信息使用授权。")

    as_of = raw.get("as_of_year")
    if as_of is None:
        as_of_year = 2026
    else:
        ia = _parse_int_strict(as_of)
        if ia is None or not (1900 <= ia <= 2200):
            _error("GROUP_INPUT", "as_of_year 须为 1900—2200 的整数")
        as_of_year = ia

    governance_notes = raw.get("governance_notes")
    if governance_notes is not None:
        if not isinstance(governance_notes, str):
            _error("GROUP_INPUT", "governance_notes 须为字符串")
        governance_notes = governance_notes.strip() or None

    normalized = {
        "mode": "business_group",
        "schema_version": K.GROUP_SCHEMA_VERSION,
        "group_rule_version": K.GROUP_RULE_VERSION,
        "project_type": project_type,
        "members": members,
        "decision_rules": rules,
        "capability": top_cap,
        "consent": copy.deepcopy(consent) if isinstance(consent, dict) else None,
        "governance_notes": governance_notes,
        "as_of_year": as_of_year,
        "input_warnings": sorted(set(warnings)),
    }
    return normalized


def group_input_digest(normalized: dict) -> str:
    payload = json.dumps(normalized or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()