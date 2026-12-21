# -*- coding: utf-8 -*-
"""K 能力覆盖（7.7.3 + 8.3）：有效项门槛、缺口度 q、覆盖率 cov、封顶 K_Cap。"""
from __future__ import annotations

import math

from . import constants as K


def parse_capability_score(v):
    """解析能力分；非法 / 布尔 / 非有限数值返回 None（不抛异常）。"""
    if v is None:
        return None
    if isinstance(v, dict):
        v = v.get("score")
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        return int(v) if math.isfinite(v) else None
    if isinstance(v, str):
        s = v.strip()
        if s == "":
            return None
        try:
            fv = float(s)
        except (ValueError, OverflowError):
            return None
        return int(fv) if math.isfinite(fv) else None
    return None


def parse_capability_evidence(v) -> str:
    if isinstance(v, dict):
        ev = v.get("evidence")
        return (str(ev).strip() if ev is not None else "")
    return ""


# 兼容旧内部调用名
_parse_score = parse_capability_score
_parse_evidence = parse_capability_evidence


def k_capability(capability: dict | None, project_type: str) -> dict:
    capability = capability or {}
    weights = K.K_WEIGHTS.get(project_type, {})
    req_items = [it for it in K.K_ITEMS if weights.get(it, 0) > 0]
    capA = (capability.get("A") or {})
    capB = (capability.get("B") or {})
    items = []
    w_req = sum(weights.get(it, 0.0) for it in req_items)
    w_ver = 0.0
    w_gap = 0.0
    w_comp = 0.0
    n_unfilled = 0

    for it in req_items:
        w = weights[it]
        a_raw, b_raw = capA.get(it), capB.get(it)
        sa, sb = _parse_score(a_raw), _parse_score(b_raw)
        eva, evb = _parse_evidence(a_raw), _parse_evidence(b_raw)

        # ---- 有效项判定 ----
        reasons = []
        if sa is None or sb is None:
            status = "未填"
            cls = "中间"
        else:
            if (sa >= 4 and not eva) or (sb >= 4 and not evb):
                status = "证据不足"
            elif sa == 3 or sb == 3:
                status = "中间"
            else:
                status = "有效"
            if status != "有效":
                cls = "中间"
            elif sa >= 4 and sb <= 2:
                cls = "互补"
            elif sb >= 4 and sa <= 2:
                cls = "互补"
            elif sa >= 4 and sb >= 4:
                cls = "重叠"
            elif sa <= 2 and sb <= 2:
                cls = "缺口"
            else:  # 理论到不了（3 已被剔除）
                cls = "中间"
        counted = status == "有效"
        if counted:
            w_ver += w
            if cls == "缺口":
                w_gap += w
            elif cls == "互补":
                w_comp += w
        else:
            n_unfilled += 1
        items.append({
            "item": it, "weight": round(w, 4), "A": sa, "B": sb, "evidenceA": bool(eva), "evidenceB": bool(evb),
            "status": status, "class": cls, "counted": counted,
        })

    w_req = w_req or 1.0
    cov = w_ver / w_req
    q = (w_gap / w_ver) if w_ver > 0 else 1.0
    comp = (w_comp / w_ver) if w_ver > 0 else 0.0

    # ---- 判定优先序：待核验 → K1 → K3 → K2（与 7.7.3 文字等价）----
    if w_ver <= 0:
        level = "待核验"
        reason = "必需项未填或双方评分不完整 → 待核验"
    elif cov < K.K_COV_MIN:
        level = "待核验"
        reason = f"已核验覆盖率 cov={cov:.1%} < 50% → 待核验"
    elif q <= K.K_Q_K1_MAX and cov >= K.K_COV_K1_MIN:
        level = "K1"
        reason = f"缺口度 q={q:.1%} ≤ 20% 且 cov={cov:.1%} ≥ 80% → K1"
    elif q > K.K_Q_K3_MIN:
        level = "K3"
        reason = f"缺口度 q={q:.1%} > 50% 且 cov={cov:.1%} ≥ 50% → K3"
    else:
        level = "K2"
        parts = []
        if q > K.K_Q_K1_MAX:
            parts.append(f"存在部分缺口 q={q:.1%} ∈ (20%,50%]")
        if cov < K.K_COV_K1_MIN:
            parts.append(f"覆盖率 cov={cov:.1%} 不足 80%（覆盖不足）")
        reason = "；".join(parts) + " → K2"

    filled_a = any(_parse_score((capA.get(it))) is not None for it in req_items)
    filled_b = any(_parse_score((capB.get(it))) is not None for it in req_items)
    one_sided_incomplete = filled_a != filled_b
    if one_sided_incomplete:
        level = "待核验"
        reason = "能力问卷仅一方填写：按 L0-06 记 K 待核验；数据不完整，未启用 K 封顶豁免"
    cap = K.K_CAP[level]
    missing_items = [i["item"] for i in items if not i["counted"]]
    return {
        "project_type": project_type,
        "project_name": K.K_PROJECT_NAMES.get(project_type, project_type),
        "req": req_items,
        "items": items,
        "w_req": round(w_req, 4), "w_verified": round(w_ver, 4), "w_gap": round(w_gap, 4), "w_complement": round(w_comp, 4),
        "q": round(q, 4), "cov": round(cov, 4), "comp": round(comp, 4),
        "level": level, "cap": cap, "reason": reason,
        "pending_items": n_unfilled,
        "missing_items": missing_items,
        "one_sided_incomplete": one_sided_incomplete,
        "one_sided_note": ("能力数据仅一方填写：标注数据不完整，未启用 K 封顶豁免，建议双方分别完成打分与举证" if one_sided_incomplete else ""),
        "buckets": {
            "互补": [i["item"] for i in items if i["counted"] and i["class"] == "互补"],
            "重叠": [i["item"] for i in items if i["counted"] and i["class"] == "重叠"],
            "缺口": [i["item"] for i in items if i["counted"] and i["class"] == "缺口"],
            "无效或未填": [i["item"] for i in items if not i["counted"]],
        },
    }