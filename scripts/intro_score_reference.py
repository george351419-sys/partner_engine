# -*- coding: utf-8 -*-
"""生成初筛倾向分的参考分位表（intro-ref）。

用途：给「双人盘面倾向分」一个相对水位参照（例如 P50—P60 区间），
不是人群统计，也不是合作成功率；参考样本是固定随机种子的随机命盘组合，
用于让同一评分量表下的分数更易理解。

运行（仓库根目录）：
    PYTHONPATH=vendor/bazixiyong:. python3 scripts/intro_score_reference.py
"""
from __future__ import annotations

import random
import statistics
from pathlib import Path

from partner_engine import constants as K
from partner_engine.intro import analyze_intro

SEED = 20261222
N = 800
CITIES = ["北京", "上海", "广州", "深圳", "成都", "西安", "武汉", "杭州", "南京", "沈阳"]


def _person(rnd: random.Random, name: str) -> dict:
    return {
        "name": name,
        "sex": rnd.choice(["male", "female"]),
        "birth": {
            "calendar": "公历",
            "y": rnd.randint(1970, 2000),
            "m": rnd.randint(1, 12),
            "d": rnd.randint(1, 28),
            "h": rnd.randint(0, 23),
            "minute": rnd.choice([0, 15, 30, 45]),
            "truesun": True,
            "city": rnd.choice(CITIES),
        },
    }


def build() -> dict:
    rnd = random.Random(SEED)
    vals: list[float] = []
    for _ in range(N):
        raw = {
            "mode": "intro",
            "as_of_year": 2026,
            "persons": {"person_a": _person(rnd, "A"), "person_b": _person(rnd, "B")},
            "consent": {"all_confirmed": True},
        }
        res = analyze_intro(raw)
        vals.append(float(res["score"]["total"]))
    vals.sort()

    def pct(p: float) -> float:
        if not vals:
            return 0.0
        idx = (len(vals) - 1) * p / 100.0
        lo, hi = int(idx), min(len(vals) - 1, int(idx) + 1)
        frac = idx - lo
        return round(vals[lo] * (1 - frac) + vals[hi] * frac, 2)

    quantiles = {f"P{p}": pct(p) for p in range(0, 101, 10)}
    return {
        "version": "intro-ref-2026.2",
        "seed": SEED,
        "n": N,
        "sample": "1970—2000 年出生、随机日期/时辰/性别/城市（10 城）、真太阳时开启；固定种子随机配对",
        "mean": round(statistics.mean(vals), 2),
        "sd": round(statistics.pstdev(vals), 2),
        "min": round(vals[0], 2),
        "max": round(vals[-1], 2),
        "quantiles": quantiles,
        "score_rule_version": K.INTRO_VERSION,
    }


def main() -> None:
    data = build()
    out = Path(__file__).resolve().parent.parent / "partner_engine" / "intro_reference.py"
    lines = [
        "# -*- coding: utf-8 -*-",
        '"""初筛倾向分参考分位表（由 scripts/intro_score_reference.py 生成，勿手改）。"""',
        "from __future__ import annotations",
        "",
        "INTRO_SCORE_REFERENCE = " + repr(data),
        "",
    ]
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out} (N={data['n']}, mean={data['mean']}, sd={data['sd']}, min={data['min']}, max={data['max']})")
    print("quantiles:", data["quantiles"])


if __name__ == "__main__":
    main()