# -*- coding: utf-8 -*-
"""11 档位矩阵与最终计算链：C_pen → C_adj → 矩阵 → K 封顶 → V 封顶。"""
from __future__ import annotations

from . import constants as K


def c_band(c: float) -> str:
    if c >= 78:
        return "C1"
    if c >= 65:
        return "C2"
    if c >= 50:
        return "C3"
    return "C4"


def r_band(r: float) -> str:
    if r < 40:
        return "R1"
    if r < 65:
        return "R2"
    if r < 80:
        return "R3"
    return "R4"


def matrix_grade(c: float, r: float) -> str:
    return K.GRADE_MATRIX[c_band(c)][r_band(r)]


def ord_of(grade: str | None) -> int | None:
    return K.GRADE_ORD.get(grade) if grade else None


def apply_d3_penalty(c_weighted: float, d3: float, k: float = K.D3_PENALTY_K_DEFAULT) -> tuple[float, float]:
    pen = k * max(0.0, K.D3_PENALTY_START - d3)
    return c_weighted - pen, pen


def clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def finalize(c_weighted: float, d3: float, p_adj: float, r_final: float,
             k_level: str, v_cap: str | None, k: float = K.D3_PENALTY_K_DEFAULT) -> dict:
    c_pen, pen = apply_d3_penalty(c_weighted, d3, k)
    c_adj = clamp(c_pen + p_adj)
    c_b, r_b = c_band(c_adj), r_band(r_final)
    base = K.GRADE_MATRIX[c_b][r_b]
    k_cap_grade = K.K_CAP.get(k_level)
    step1_ord = max(ord_of(base), ord_of(k_cap_grade) or 1)
    step1 = K.GRADE_ORD_TO_CODE[step1_ord]
    final_ord = max(step1_ord, ord_of(v_cap) or 1)
    final = K.GRADE_ORD_TO_CODE[final_ord]

    caps = []
    if k_cap_grade and ord_of(k_cap_grade) > ord_of(base):
        caps.append({"source": f"K_Cap（{k_level}）", "cap": k_cap_grade,
                     "before": base, "after": step1})
    if v_cap and ord_of(v_cap) > step1_ord:
        caps.append({"source": "V_Cap", "cap": v_cap, "before": step1, "after": final})
    capped = final != base
    return {
        "C_weighted": round(c_weighted, 4),
        "D3_penalty": round(pen, 4),
        "C_pen": round(c_pen, 4),
        "P_adj": round(p_adj, 4),
        "C_adj": round(c_adj, 4),
        "C_band": c_b,
        "R": round(r_final, 4),
        "R_band": r_b,
        "matrix_grade": base,
        "after_k_grade": step1,
        "K_Cap": k_cap_grade,
        "V_Cap": v_cap,
        "final_grade": final,
        "final_name": K.GRADE_NAMES[final],
        "capped": capped,
        "caps": caps,
        "downgraded_by_cap": (ord_of(final) > ord_of(base)),
        "note": "档位按未舍入值判定，展示保留一位小数",
        "k": k,
    }