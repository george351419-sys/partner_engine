# -*- coding: utf-8 -*-
"""marriage-2.1 权重敏感性审计（规格 v1.5 §3.8 / §8.2；A 为信息量重估基线）。

固定随机种子生成 2000 例合法四柱（公历 1960—2005，合法日期，随机时辰），
按 A/B/C 三组权重计算内部 RULE_MODEL，输出：
- A/B、A/C Spearman 秩相关；
- 以 50 为界的高于 / 低于翻转率；
- 单维加权贡献占比（w_k * dim_k / RULE_MODEL）分布；
- 各维度极端值（≤20 / ≥80）占比；
- 对照规格建议门槛给出是否可冻结权重的结论。

用法：python3 scripts/weight_sensitivity_audit.py [--n 2000] [--seed 20261221]
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from partner_engine import constants as K  # noqa: E402
from partner_engine.bazi_adapter import build_chart  # noqa: E402
from partner_engine.marriage_dimensions import (  # noqa: E402
    day_dimension_v2, friction_dimension_v2, month_struct_dimension_v2,
    supply_dimension_v2, tone_dimension_v2,
)

DIMS = ("DAY", "SUPPLY", "TONE", "FRICTION", "MONTH_STRUCT")
SEED = 20261221


def _r1(x: float) -> float:
    return math.floor(float(x) * 10.0 + 0.5 + 1e-9) / 10.0


def _birth(rng: random.Random) -> dict:
    y = rng.randint(1960, 2005)
    m = rng.randint(1, 12)
    d = rng.randint(1, 28)
    h = rng.randint(0, 23)
    minute = rng.choice((0, 15, 30, 45))
    return {"calendar": "公历", "y": y, "m": m, "d": d, "h": h, "minute": minute, "truesun": False}


def _chart(person_birth: dict, sex: str):
    return build_chart({"sex": sex, "birth": person_birth}, as_of_year=2026)


def _spearman(xs: list[float], ys: list[float]) -> float:
    """纯 Python 秩相关（平均秩处理并列），避免审计脚本强依赖 scipy。"""
    def ranks(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        r = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return num / (dx * dy) if dx and dy else 1.0


def _quantile(vals: list[float], q: float) -> float:
    s = sorted(vals)
    if not s:
        return 0.0
    idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[idx]


def _sign50(v: float) -> int:
    if v > 50.0:
        return 1
    if v < 50.0:
        return -1
    return 0


def run_audit(n: int = 2000, seed: int = SEED) -> dict:
    rng = random.Random(seed)
    plans = {k: dict(v) for k, v in K.MARRIAGE_WEIGHT_PLANS.items()}
    rows = []
    for i in range(n):
        ca = _chart(_birth(rng), "male" if i % 2 == 0 else "female")
        cb = _chart(_birth(rng), "female" if i % 2 == 0 else "male")
        dims = {
            "DAY": day_dimension_v2(ca, cb)["score"],
            "SUPPLY": supply_dimension_v2(ca, cb)["score"],
            "TONE": tone_dimension_v2(ca, cb)["score"],
            "FRICTION": friction_dimension_v2(ca, cb)["score"],
            "MONTH_STRUCT": month_struct_dimension_v2(ca, cb)["score"],
        }
        models = {p: _r1(sum(plans[p][k] * dims[k] for k in DIMS)) for p in ("A", "B", "C")}
        contrib = {k: plans["A"][k] * dims[k] / models["A"] if models["A"] else 0.0 for k in DIMS}
        rows.append({"dims": dims, "models": models, "contrib_A": contrib})
    models_by_plan = {p: [r["models"][p] for r in rows] for p in ("A", "B", "C")}
    dim_vals = {k: [r["dims"][k] for r in rows] for k in DIMS}
    # 1) Spearman
    spearman = {
        "A_vs_B": round(_spearman(models_by_plan["A"], models_by_plan["B"]), 4),
        "A_vs_C": round(_spearman(models_by_plan["A"], models_by_plan["C"]), 4),
    }
    # 2) 50 分界翻转率（严格高于 / 低于二分；等于 50 不计翻转）
    flips = {}
    for p in ("B", "C"):
        flip = sum(1 for a, b in zip(models_by_plan["A"], models_by_plan[p])
                   if _sign50(a) * _sign50(b) < 0)
        flips[f"A_vs_{p}"] = round(flip / n, 4)
    # 3) 单维贡献占比
    max_share_per_case = [max(r["contrib_A"].values()) for r in rows]
    avg_share_by_dim = {
        k: round(sum(r["contrib_A"][k] for r in rows) / n, 4) for k in DIMS
    }
    contrib_stats = {
        "by_dimension_avg": avg_share_by_dim,
        "by_dimension_max_share": max(avg_share_by_dim.values()),
        "per_case_max_share": {
            "mean": round(sum(max_share_per_case) / n, 4),
            "median": round(_quantile(max_share_per_case, 0.5), 4),
            "p95": round(_quantile(max_share_per_case, 0.95), 4),
            "max": round(max(max_share_per_case), 4),
        },
    }
    # 4) 极端值占比（≤20 / ≥80）
    extremes = {}
    for k in DIMS:
        vals = dim_vals[k]
        low = sum(1 for v in vals if v <= 20.0) / n
        high = sum(1 for v in vals if v >= 80.0) / n
        extremes[k] = {
            "le_20": round(low, 4), "ge_80": round(high, 4), "extreme_total": round(low + high, 4),
            "mean": round(sum(vals) / n, 2), "median": round(_quantile(vals, 0.5), 1),
            "p05": round(_quantile(vals, 0.05), 1), "p95": round(_quantile(vals, 0.95), 1),
        }
    # 门槛：中位 Spearman ≥0.90（此处两两 Spearman 均视为门槛），翻转率 ≤10%，单维平均贡献占比 ≤45%
    thresholds = {"median_spearman_min": 0.90, "flip_rate_max": 0.10, "single_dim_avg_contribution_max": 0.45}
    checks = {
        "spearman_AB_pass": spearman["A_vs_B"] >= thresholds["median_spearman_min"],
        "spearman_AC_pass": spearman["A_vs_C"] >= thresholds["median_spearman_min"],
        "flip_B_pass": flips["A_vs_B"] <= thresholds["flip_rate_max"],
        "flip_C_pass": flips["A_vs_C"] <= thresholds["flip_rate_max"],
        "contribution_pass": contrib_stats["by_dimension_max_share"] <= thresholds["single_dim_avg_contribution_max"]
                             and contrib_stats["per_case_max_share"]["mean"] <= thresholds["single_dim_avg_contribution_max"],
    }
    weights_frozen = all(checks.values())
    return {
        "spec": "marriage-2.1 v1.5 §3.8 / §8.2",
        "script": "scripts/weight_sensitivity_audit.py",
        "seed": seed, "n": n, "plans": plans,
        "spearman": spearman, "flip_rate": flips,
        "contribution": contrib_stats, "extremes": extremes,
        "thresholds": thresholds, "checks": checks,
        "weights_frozen": weights_frozen,
        "conclusion": (
            "全部建议门槛通过：可按方案 A（" + "/".join(f"{round(plans['A'][k] * 100):d}" for k in DIMS)
            + "）作为基线权重进入冻结评审。"
            if weights_frozen else
            "存在门槛未通过：按规格 v1.5 §3.8 不得冻结权重，只能继续作为试运行参数。"
        ),
        "model_summary": {
            p: {"mean": round(sum(models_by_plan[p]) / n, 2), "median": round(_quantile(models_by_plan[p], 0.5), 1),
                "min": min(models_by_plan[p]), "max": max(models_by_plan[p])}
            for p in ("A", "B", "C")
        },
    }


def to_markdown(res: dict) -> str:
    L = []
    L.append("# marriage-2.1 权重敏感性审计报告")
    L.append("")
    L.append(f"- 规格：{res['spec']}")
    L.append(f"- 样本：{res['n']} 例合法四柱（固定随机种子 `{res['seed']}`；脚本 `{res['script']}`；1960—2005 公历合法日期 + 随机时辰）")
    L.append(f"- 权重方案：A 信息量基线 `{res['plans']['A']}`；B 均衡 `{res['plans']['B']}`；C 结构/供需优先 `{res['plans']['C']}`")
    L.append("")
    L.append("## 1. 指标结果")
    L.append("")
    L.append("| 指标 | 结果 | 建议门槛 | 判定 |")
    L.append("|---|---|---|---|")
    sp = res["spearman"]; fl = res["flip_rate"]; c = res["contribution"]; ck = res["checks"]
    L.append(f"| A/B Spearman 秩相关 | {sp['A_vs_B']:.4f} | ≥ 0.90 | {'通过' if ck['spearman_AB_pass'] else '未通过'} |")
    L.append(f"| A/C Spearman 秩相关 | {sp['A_vs_C']:.4f} | ≥ 0.90 | {'通过' if ck['spearman_AC_pass'] else '未通过'} |")
    L.append(f"| 以 50 为界 A/B 翻转率 | {fl['A_vs_B']:.2%} | ≤ 10% | {'通过' if ck['flip_B_pass'] else '未通过'} |")
    L.append(f"| 以 50 为界 A/C 翻转率 | {fl['A_vs_C']:.2%} | ≤ 10% | {'通过' if ck['flip_C_pass'] else '未通过'} |")
    L.append(f"| 单维平均贡献占比最大值 | {c['by_dimension_max_share']:.2%} | ≤ 45% | {'通过' if ck['contribution_pass'] else '未通过'} |")
    L.append(f"| 单例最大贡献占比均值 | {c['per_case_max_share']['mean']:.2%} | ≤ 45%（参考） | — |")
    L.append("")
    L.append("## 2. 单维加权贡献占比（方案 A）")
    L.append("")
    L.append("| 维度 | 平均贡献占比 |")
    L.append("|---|---|")
    for k in DIMS:
        L.append(f"| {k} | {c['by_dimension_avg'][k]:.2%} |")
    L.append("")
    L.append(f"单例最大贡献占比分布：中位 {c['per_case_max_share']['median']:.2%}，P95 {c['per_case_max_share']['p95']:.2%}，最大 {c['per_case_max_share']['max']:.2%}。")
    L.append("")
    L.append("## 3. 各维度极端值占比（≤20 / ≥80）")
    L.append("")
    L.append("| 维度 | 均值 | 中位 | P05 | P95 | ≤20 占比 | ≥80 占比 | 极端值合计 |")
    L.append("|---|---|---|---|---|---|---|---|")
    for k in DIMS:
        e = res["extremes"][k]
        L.append(f"| {k} | {e['mean']} | {e['median']} | {e['p05']} | {e['p95']} | {e['le_20']:.2%} | {e['ge_80']:.2%} | {e['extreme_total']:.2%} |")
    L.append("")
    L.append("## 4. 结论")
    L.append("")
    L.append(f"- 是否达到权重冻结门槛：**{'是' if res['weights_frozen'] else '否'}**")
    L.append(f"- {res['conclusion']}")
    L.append("- 说明：该门槛是产品审计线，不是传统理论标准；审计用于验证权重稳定性，不构成对现实婚恋结果的预测。")
    L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--json-out", default=str(ROOT / "docs" / "marriage_weight_sensitivity_audit.json"))
    ap.add_argument("--md-out", default=str(ROOT / "docs" / "marriage_weight_sensitivity_audit.md"))
    args = ap.parse_args()
    res = run_audit(args.n, args.seed)
    Path(args.json_out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(args.md_out).write_text(to_markdown(res), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("n", "seed", "spearman", "flip_rate", "checks", "weights_frozen")}, ensure_ascii=False, indent=2))
    print("contribution max avg:", res["contribution"]["by_dimension_max_share"], "per-case mean:", res["contribution"]["per_case_max_share"]["mean"])
    print("extremes:", {k: v["extreme_total"] for k, v in res["extremes"].items()})


if __name__ == "__main__":
    main()
