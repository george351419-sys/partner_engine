# -*- coding: utf-8 -*-
"""9 L3 合作压力日历：大运/流年年度分、九态、S1—S7 信号、年风险红黄绿。"""
from __future__ import annotations

from . import constants as K
from .bazi_adapter import Chart
from .ten_gods import (
    STEM_ELEMENT, BRANCH_ELEMENT, LIUCHONG, SANHE_GROUPS, SANHUI_GROUPS,
    branch_stimulated, branch_chong,
)


def _year_ganzhi(year: int) -> tuple[str, str]:
    try:
        from lunar_python import Solar
        gz = Solar.fromYmd(int(year), 6, 1).getLunar().getYearInGanZhiByLiChun()
        if gz and len(gz) == 2:
            return gz[0], gz[1]
    except Exception:
        pass
    # 兜底：1984 甲子锚点
    idx = (int(year) - 1984) % 60
    return "甲乙丙丁戊己庚辛壬癸"[idx % 10], "子丑寅卯辰巳午未申酉戌亥"[idx % 12]


def _dayun_for(chart: Chart, year: int) -> dict | None:
    for d in chart.da_yun:
        if d["start_year"] <= year <= d["end_year"]:
            return d
    return None


def _f(element: str, chart: Chart, is_primary_by_element: dict) -> int:
    # 先判喜用/忌神：只有“主用且同时在 yongshen 内”才给 +2，避免把中性/忌神的主用误加分
    # 主用映射优先按对象身份（id(chart)）取，避免 A/B 同名时串用对方主用；旧的名称为键的映射保留兼容
    prim = is_primary_by_element.get(id(chart))
    if prim is None:
        prim = is_primary_by_element.get(chart.name, [])
    if element in chart.yongshen:
        if element in prim:
            return 2
        return 1
    if element in chart.jishen:
        return -2
    return 0


def _state(score: float) -> str:
    if score >= K.SINGLE_STATE_HIGH:
        return "旺"
    if score <= K.SINGLE_STATE_LOW:
        return "衰"
    return "平"


def _nine(a: str, b: str) -> tuple[str, str]:
    if a == "旺" and b == "旺":
        return "同步走高", "同步走高"
    if a == "衰" and b == "衰":
        return "同步承压", "同步承压"
    if a == "平" and b == "平":
        return "双方平稳", "平稳"
    # 其余为错峰，九态名保留方向
    names = {"旺": "旺", "平": "平", "衰": "衰"}
    return f"A{names[a]} B{names[b]}", "错峰"


def _s_signals(a: Chart, b: Chart, year: int, gz: tuple[str, str], da: dict | None, db: dict | None) -> list[dict]:
    yg, yz = gz
    signals: list[dict] = []
    yge, yze = STEM_ELEMENT[yg], BRANCH_ELEMENT[yz]

    # S1 流年同时引动双方日支（冲或合）
    if branch_stimulated(yz, a.pillars[2]["zhi"]) and branch_stimulated(yz, b.pillars[2]["zhi"]):
        signals.append({"id": "S1", "weight": K.S_SIGNAL_WEIGHTS["S1"], "group": "interaction_activation",
                        "detail": f"流年支{yz}同时引动双方日支（{a.pillars[2]['zhi']}、{b.pillars[2]['zhi']}）"})
    # S2 流年冲原局关键柱（月支或日支）
    hit2 = []
    for c in (a, b):
        for pos, label in ((1, "月支"), (2, "日支")):
            if branch_chong(yz, c.pillars[pos]["zhi"]):
                hit2.append(f"{c.name}{label}{c.pillars[pos]['zhi']}")
    if hit2:
        signals.append({"id": "S2", "weight": K.S_SIGNAL_WEIGHTS["S2"], "group": None,
                        "detail": "流年支冲关键柱：" + "、".join(hit2)})
    # S3 流年与一方用神同气
    hit3 = [c.name for c in (a, b) if yge in c.yongshen or yze in c.yongshen]
    if hit3:
        signals.append({"id": "S3", "weight": K.S_SIGNAL_WEIGHTS["S3"], "group": None,
                        "detail": "流年五行属用神：" + "、".join(hit3)})
    # S4 流年与一方忌神同气
    hit4 = [c.name for c in (a, b) if yge in c.jishen or yze in c.jishen]
    if hit4:
        signals.append({"id": "S4", "weight": K.S_SIGNAL_WEIGHTS["S4"], "group": None,
                        "detail": "流年五行属忌神：" + "、".join(hit4)})
    # S5 流年形成跨盘三合（流年支 + A 一支 + B 一支 组成三合局）
    hit5 = []
    for ju, (members, _wang) in SANHE_GROUPS.items():
        if yz in members:
            need = members - {yz}
            a_has = [p["zhi"] for p in a.pillars if p["zhi"] in need]
            b_has = [p["zhi"] for p in b.pillars if p["zhi"] in need]
            if a_has and b_has and (len(set(a_has) | set(b_has)) >= 2):
                hit5.append(f"{ju}局")
    if hit5:
        signals.append({"id": "S5", "weight": K.S_SIGNAL_WEIGHTS["S5"], "group": None,
                        "detail": "流年形成跨盘三合：" + "、".join(sorted(set(hit5)))})
    # S6 岁运并临（仅当两人同年触发才计组合风险）
    bing = []
    for c, d in ((a, da), (b, db)):
        if d and d.get("ganzhi") == yg + yz:
            bing.append(c.name)
    if len(bing) == 2:
        signals.append({"id": "S6", "weight": K.S_SIGNAL_WEIGHTS["S6"], "group": None,
                        "detail": "双方同年岁运并临"})
    # S7 原局冲被流年补成三合或三会（v0.1 代理：两盘合并存在六冲对，且流年支 + 两盘各一支成三合/三会）
    all_b = [(c.name, p["zhi"]) for c in (a, b) for p in c.pillars]
    has_chong = any(branch_chong(x[1], y[1]) and x[0] != y[0] for i, x in enumerate(all_b) for y in all_b[i + 1:])
    if has_chong:
        hit7 = []
        groups = {f"三合{k}": v[0] for k, v in SANHE_GROUPS.items()}
        groups.update({f"三会{k}": v for k, v in SANHUI_GROUPS.items()})
        for gname, members in groups.items():
            if yz in members:
                need = members - {yz}
                has = {z for _, z in all_b}
                if need <= has:
                    hit7.append(gname)
        if hit7:
            signals.append({"id": "S7", "weight": K.S_SIGNAL_WEIGHTS["S7"], "group": "interaction_activation",
                            "detail": "原局有冲，流年补成：" + "、".join(hit7) + "（v0.1 近似判定）"})
    return signals


def _risk_level(risk: float) -> str:
    if risk > K.S_RISK_RED_GT:
        return "红"
    if risk >= K.S_RISK_YELLOW_GE:
        return "黄"
    return "绿"


def _normalize_event(ev: str) -> str | None:
    ev = str(ev or "")
    alias = {
        "启动": "启动", "注册": "启动",
        "扩张": "扩张", "加杠杆": "扩张",
        "融资": "融资", "对外承诺": "融资",
        "签协议": "签协议", "协议": "签协议", "固化条款": "签协议",
        "退出": "退出", "拆分": "退出",
    }
    for k, v in alias.items():
        if k in ev:
            return v
    return None


def build_timeline(a: Chart, b: Chart, planned_start_year: int | None = None,
                   historical_lookback: int = 0, extend_window: int = 0,
                   planned_events: list[dict] | None = None, as_of_year: int | None = None) -> dict:
    as_of = int(as_of_year or a.as_of_year or 2026)
    base_end = as_of + K.ANALYSIS_WINDOW_YEARS - 1
    extend = max(0, min(K.EXTEND_YEARS, int(extend_window or 0)))
    window_start, window_end = as_of, base_end + extend
    lookback = max(0, min(K.LOOKBACK_YEARS, int(historical_lookback or 0)))

    # 启动点与未来三年
    out_of_window = False
    future_three: list[int] = []
    if planned_start_year is not None:
        py = int(planned_start_year)
        if py > window_end:
            out_of_window = True
        else:
            start3 = max(py, as_of)
            future_three = [y for y in range(start3, start3 + 3) if window_start <= y <= window_end]

    years_range = list(range(window_start - lookback, window_end + 1))
    events_by_year: dict[int, list[str]] = {}
    for e in (planned_events or []):
        try:
            y = int(e.get("year"))
        except Exception:
            continue
        t = _normalize_event(e.get("type"))
        if t and window_start <= y <= window_end:
            events_by_year.setdefault(y, []).append(t)

    prim = {id(c): list(c.primary_wuxings) for c in (a, b)}  # id 键：A/B 同名也不串扰
    rows = []
    for y in years_range:
        gz = _year_ganzhi(y)
        yg, yz = gz
        da, db = _dayun_for(a, y), _dayun_for(b, y)
        row = {"year": y, "gz": yg + yz, "phase": ("未来三年" if y in future_three else
                                                   ("历史回溯" if y < window_start else "窗口内")),
               "dayun_A": da["ganzhi"] if da else None, "dayun_B": db["ganzhi"] if db else None}
        for tag, c, d in (("A", a, da), ("B", b, db)):
            fg = _f(STEM_ELEMENT[yg], c, prim)
            fz = _f(BRANCH_ELEMENT[yz], c, prim)
            binglin = bool(d and d.get("ganzhi") == yg + yz)
            dy_fav = bool(d and (STEM_ELEMENT[d["ganzhi"][0]] in c.yongshen or BRANCH_ELEMENT[d["ganzhi"][1]] in c.yongshen))
            sc = K.YEAR_SCORE_GAN_WEIGHT * fg + K.YEAR_SCORE_ZHI_WEIGHT * fz \
                + K.YEAR_SCORE_BINGLIN * (1 if binglin else 0) + K.YEAR_SCORE_DAYUN_FAVOR * (1 if dy_fav else 0)
            sc = round(sc, 2)
            row[f"score_{tag}"] = sc
            row[f"state_{tag}"] = _state(sc)
            row[f"dayun_favor_{tag}"] = dy_fav
            row[f"suiyun_binglin_{tag}"] = binglin
            row[f"dayun_change_{tag}"] = bool(d and d["start_year"] == y)
        nine, disp = _nine(row["state_A"], row["state_B"])
        row["nine_state"], row["display_class"] = nine, disp

        signals = _s_signals(a, b, y, gz, da, db)
        # 分组取大：interaction_activation 组内取最大
        risk = 0.0
        group_max: dict[str, float] = {}
        for s in signals:
            if s.get("group"):
                group_max[s["group"]] = max(group_max.get(s["group"], float("-inf")), s["weight"])
            else:
                risk += s["weight"]
        risk += sum(v for v in group_max.values() if v != float("-inf"))
        row["signals"] = [{"id": s["id"], "weight": s["weight"], "detail": s["detail"]} for s in signals]
        row["risk"] = round(risk, 2)
        row["risk_level"] = _risk_level(risk)
        row["dayun_change"] = row["dayun_change_A"] or row["dayun_change_B"]
        row["events"] = events_by_year.get(y, [])
        rows.append(row)

    # 统计
    counts: dict[str, int] = {}
    for r in rows:
        if r["phase"] == "历史回溯":
            continue
        counts[r["nine_state"]] = counts.get(r["nine_state"], 0) + 1
    longest, cur = 0, 0
    for r in rows:
        if r["phase"] == "历史回溯":
            continue
        if r["display_class"] == "同步承压":
            cur += 1
            longest = max(longest, cur)
        else:
            cur = 0
    sync_n = sum(1 for r in rows if r["phase"] != "历史回溯" and r["display_class"] in ("同步走高", "同步承压"))
    total_n = sum(1 for r in rows if r["phase"] != "历史回溯") or 1
    kv = []
    for r in rows:
        if r["events"]:
            kv.append({"year": r["year"], "events": r["events"], "display_class": r["display_class"],
                       "nine_state": r["nine_state"], "risk_level": r["risk_level"]})
    return {
        "window": {"start": window_start, "end": window_end, "base_end": base_end, "extended_years": extend},
        "future_three": future_three,
        "planned_start_year": planned_start_year,
        "start_year_out_of_window": out_of_window,
        "extend_hint": ("该年份超出可评估范围，是否扩展窗口（最多 +5 年）" if out_of_window else ""),
        "historical_lookback": lookback,
        "years": rows,
        "summary": {
            "nine_state_counts": counts,
            "longest_consecutive_sync_pressure": longest,
            "sync_ratio": round(sync_n / total_n, 3),
            "sync_ratio_note": "同向率＝（同步走高＋同步承压）占比，仅作派生描述，不参与任何判定",
            "key_event_years": kv,
            "double_decline_signal": longest >= 2,
            "double_decline_note": ("存在连续两年及以上同步承压信号：只作用于谨慎程度，不作用于档位" if longest >= 2 else "无连续两年同步承压"),
        },
        "caveats": [
            "年度分是同一人不同年份的相对高低，不是人与人之间的强弱排序；跨人比较只在同一套参数与同一规则版本下成立。",
            "同步承压 ≠ 不适合合作：仅为压力提示，建议降低扩张节奏、避免同时加码。",
            "同步走高 不推出适合加杠杆/扩张/融资：运势不构成对项目现金流、市场需求或偿债能力的判断。",
            "大运换运年单独标注，不进档位。",
        ],
    }