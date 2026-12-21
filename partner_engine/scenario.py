# -*- coding: utf-8 -*-
"""9.5 事件-压力叠加提示（v1.6：只描述叠加提示，不判断事件可行性）。"""
from __future__ import annotations

from . import constants as K


def event_overlays(timeline: dict) -> list[dict]:
    out = []
    for row in timeline.get("years", []):
        for ev in row.get("events", []) or []:
            if ev not in K.EVENT_OVERLAY:
                continue
            dc = row.get("display_class")
            if dc == "平稳":
                note = "双方平稳（常态年）：无额外同步信号"
            else:
                note = K.EVENT_OVERLAY[ev].get(dc, "")
            out.append({
                "year": row["year"], "event": ev, "display_class": dc,
                "nine_state": row.get("nine_state"), "risk_level": row.get("risk_level"),
                "note": note,
            })
    return out


def overlay_header() -> str:
    return "事件-压力叠加提示：本表只描述叠加提示，不判断事件可行性（不做成败预测）。"