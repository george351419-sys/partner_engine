# -*- coding: utf-8 -*-
"""生成婚恋 / 角色 / 完整诊断的参考分位表（工程参照，不是人群统计）。

与 scripts/intro_score_reference.py 同口径：固定种子随机 800 组命盘组合，
1970—2000 年出生、随机日期/时辰/性别/城市（10 城）、真太阳时开启。
完整诊断固定使用示例业务配置（P1 / 现金为主 / 分红 / 示例治理与能力），
仅随机化双方出生盘；C 越高越好，R 越低越可控（存储原始分位，读分时按有利方向折算）。

运行（仓库根目录）：
    PYTHONPATH=vendor/bazixiyong:. python3 scripts/scoring_references.py
"""
from __future__ import annotations

import copy
import json
import random
import statistics
from pathlib import Path

from partner_engine import constants as K
from partner_engine.engine import analyze_partnership
from partner_engine.marriage_engine import analyze_marriage
from partner_engine.role_engine import analyze_role

SEED = 20261222
N = 800
CITIES = ["北京", "上海", "广州", "深圳", "成都", "西安", "武汉", "杭州", "南京", "沈阳"]
ROOT = Path(__file__).resolve().parent.parent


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


def _quantiles(vals: list[float]) -> dict:
    vals = sorted(float(v) for v in vals)

    def pct(p: float) -> float:
        if not vals:
            return 0.0
        idx = (len(vals) - 1) * p / 100.0
        lo, hi = int(idx), min(len(vals) - 1, int(idx) + 1)
        frac = idx - lo
        return round(vals[lo] * (1 - frac) + vals[hi] * frac, 2)

    return {f"P{p}": pct(p) for p in range(0, 101, 10)}


def _pack(version: str, vals: list[float], sample: str, rule_version: str) -> dict:
    return {
        "version": version,
        "seed": SEED,
        "n": N,
        "sample": sample,
        "mean": round(statistics.mean(vals), 2),
        "sd": round(statistics.pstdev(vals), 2),
        "min": round(min(vals), 2),
        "max": round(max(vals), 2),
        "quantiles": _quantiles(vals),
        "score_rule_version": rule_version,
    }


def build_marriage() -> dict:
    rnd = random.Random(SEED)
    vals = []
    for _ in range(N):
        raw = {
            "mode": "marriage", "entry": "couple", "as_of_year": 2026,
            "relationship_stage": "dating", "relationship_type": "unspecified",
            "rules": {"include_future": True},
            "persons": {"person_a": _person(rnd, "A"), "person_b": _person(rnd, "B")},
            "consent": {"mode": "marriage", "notices_confirmed": True, "notice_items": [True, True, True]},
        }
        res = analyze_marriage(raw)
        vals.append(float(res["score"]["total"]))
    return _pack(
        "marriage-ref-2026.1", vals,
        "1970—2000 年出生、随机日期/时辰/性别/城市（10 城）、真太阳时开启；固定种子随机配对；dating / 关系类型不限定 / 开启未来 5 年议题",
        K.MARRIAGE_VERSION,
    )


def build_role() -> dict:
    rnd = random.Random(SEED)
    vals = []
    for _ in range(N):
        raw = {
            "mode": "role", "role": "peer", "relation_subtype": None, "as_of_year": 2026,
            "persons": {"person_a": _person(rnd, "A"), "person_b": _person(rnd, "B")},
            "consent": {"mode": "both", "notices_confirmed": True, "notice_items": [True, True],
                        "party_a_authorized": True, "party_b_authorized": True, "all_confirmed": True},
        }
        res = analyze_role(raw)
        vals.append(float(res["score"]["total"]))
    return _pack(
        "role-ref-2026.1", vals,
        "1970—2000 年出生、随机日期/时辰/性别/城市（10 城）、真太阳时开启；固定种子随机配对；A 类评分公式（role=peer 样本，各角色共用同一评分公式）",
        K.ROLE_VERSION,
    )


def build_full() -> tuple[dict, dict]:
    base = json.loads((ROOT / "examples" / "sample_input.json").read_text(encoding="utf-8"))
    rnd = random.Random(SEED)
    c_vals, r_vals = [], []
    for _ in range(N):
        raw = copy.deepcopy(base)
        raw["persons"] = {"person_a": _person(rnd, "A"), "person_b": _person(rnd, "B")}
        raw["as_of_year"] = 2026
        res = analyze_partnership(raw)
        g = res.get("grading") or {}
        if g.get("C_adj") is not None and g.get("R") is not None:
            c_vals.append(float(g["C_adj"]))
            r_vals.append(float(g["R"]))
    sample = ("1970—2000 年出生、随机日期/时辰/性别/城市（10 城）、真太阳时开启；固定种子随机配对；"
              "业务配置固定为示例模板（P1 / 现金为主 / 分红 / 示例治理与能力）")
    return (
        _pack("full-ref-2026.1", c_vals, sample, K.RULE_VERSION),
        _pack("full-ref-2026.1", r_vals, sample, K.RULE_VERSION),
    )


def _write_module(name: str, title: str, const: str, data) -> Path:
    out = ROOT / "partner_engine" / f"{name}_reference.py"
    lines = [
        "# -*- coding: utf-8 -*-",
        f'"""{title}（由 scripts/scoring_references.py 生成，勿手改）。"""',
        "from __future__ import annotations",
        "",
        f"{const} = " + repr(data),
        "",
    ]
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def main() -> None:
    m = build_marriage()
    p = _write_module("marriage", "婚恋合盘倾向分参考分位表（marriage-ref）", "MARRIAGE_SCORE_REFERENCE", m)
    print(f"wrote {p.name}: N={m['n']} mean={m['mean']} sd={m['sd']} q={m['quantiles']}")
    r = build_role()
    p = _write_module("role", "角色互动倾向分参考分位表（role-ref）", "ROLE_SCORE_REFERENCE", r)
    print(f"wrote {p.name}: N={r['n']} mean={r['mean']} sd={r['sd']} q={r['quantiles']}")
    fc, fr = build_full()
    p = _write_module("full", "完整诊断 C / R 参考分位表（full-ref）", "FULL_SCORE_REFERENCE", {"C": fc, "R": fr})
    print(f"wrote {p.name}: C mean={fc['mean']} sd={fc['sd']} q={fc['quantiles']}")
    print(f"wrote {p.name}: R mean={fr['mean']} sd={fr['sd']} q={fr['quantiles']}")


if __name__ == "__main__":
    main()
