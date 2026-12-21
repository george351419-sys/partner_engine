# -*- coding: utf-8 -*-
"""L5 现实能力矩阵：复用现有项目能力项 K_ITEMS / K_WEIGHTS，不输出 K 等级或群体总分。

M0 只做逐项、逐人证据状态：
- score ≥ 4 且提供 evidence → 已核验；
- score ≥ 4 无证据 → 评分高但证据不足；
- score == 3 → 中间（待试岗/访谈）；
- score ≤ 2 → 较弱；
- 未填 → 未填。
"""
from __future__ import annotations

from . import constants as K
from .capability import parse_capability_evidence, parse_capability_score


def group_capability(capability: dict | None, members: list[dict], project_type: str = "P1") -> dict:
    ids = sorted(m["id"] for m in members)
    if project_type not in K.K_WEIGHTS:
        project_type = "P1"
    weights = K.K_WEIGHTS.get(project_type, {})
    req_items = [it for it in K.K_ITEMS if weights.get(it, 0.0) > 0]
    cap = capability or {}
    has_any = any(bool(cap.get(mid)) for mid in ids)
    if not has_any:
        return {
            "status": "未提供",
            "present": False,
            "project_type": project_type,
            "project_name": K.K_PROJECT_NAMES.get(project_type, project_type),
            "member_ids": ids,
            "required_items": req_items,
            "matrix": [],
            "notes": [
                "未提供现实能力评分/证据：本报告只给命理结构观察，不对现实能力下结论。",
                "现实能力请用履历、作品、试岗、绩效和团队反馈另行核验；不把命理信号当能力证据。",
            ],
        }

    matrix: list[dict] = []
    for item in req_items:
        rows: list[dict] = []
        for mid in ids:
            raw = (cap.get(mid) or {}).get(item)
            score = parse_capability_score(raw)
            ev = parse_capability_evidence(raw)
            if score is None:
                st = "未填"
            elif score >= 4:
                st = "已核验" if ev else "证据不足"
            elif score == 3:
                st = "中间"
            else:
                st = "较弱"
            rows.append({
                "member": mid,
                "score": score,
                "evidence_present": bool(ev),
                "status": st,
            })
        verified = [r["member"] for r in rows if r["status"] == "已核验"]
        pending = [r["member"] for r in rows if r["status"] == "证据不足"]
        middle = [r["member"] for r in rows if r["status"] == "中间"]
        weak = [r["member"] for r in rows if r["status"] == "较弱"]
        unfilled = [r["member"] for r in rows if r["status"] == "未填"]
        if len(verified) >= 2:
            cover = "多点已核验"
        elif len(verified) == 1:
            cover = "单点已核验"
        elif middle:
            cover = "仅中间分/待试岗"
        elif pending:
            cover = "评分高但证据不足"
        elif unfilled:
            cover = "未填"
        else:
            cover = "无人已核验"
        matrix.append({
            "item": item,
            "weight": weights.get(item, 0.0),
            "members": rows,
            "verified_members": verified,
            "high_without_evidence_members": pending,
            "middle_members": middle,
            "weak_members": weak,
            "unfilled_members": unfilled,
            "coverage_note": cover,
        })
    return {
        "status": "ok",
        "present": True,
        "project_type": project_type,
        "project_name": K.K_PROJECT_NAMES.get(project_type, project_type),
        "member_ids": ids,
        "required_items": req_items,
        "matrix": matrix,
        "notes": [
            "M0 不输出 K 等级、覆盖率总评或群体能力总分；仅展示逐项、逐人的现实能力证据状态。",
            "≥4 分须有证据才视为已核验；3 分需试岗/访谈；≤2 分标记较弱；未填不当作缺口。",
            "能力项按项目类型权重排序展示；权重本身来自既有 K_WEIGHTS，未针对群组重新校准。",
        ],
    }