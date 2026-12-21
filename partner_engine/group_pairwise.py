# -*- coding: utf-8 -*-
"""L2 双人有向关系网络：A 看 B / B 看 A 分别计算，保留逐元素与关系明细。

复用：D1 日主倾向、D2 十神权力五型（仅象义）、D5 日支（仅关系象义）、D9a 六向互补、
      element_contributions 逐元素立场；不复用 D3 单一总分、D4 折叠分、D6—D8 双人治理规则。
"""
from __future__ import annotations

import copy
from itertools import combinations

from . import constants as K
from .bazi_adapter import Chart
from .dimensions_c import (
    d1_pair, d2_power, d5_day_branch, d9a_complement, d3_supply_demand, element_contributions,
)
from .ten_gods import TG_CATEGORY, branch_relation_types, stem_relation_types, ten_god

PILLAR_NAMES = ("year", "month", "day", "hour")
PILLAR_INDEX = {n: i for i, n in enumerate(PILLAR_NAMES)}
PILLAR_CN = {"year": "年", "month": "月", "day": "日", "hour": "时"}

TENSION_BRANCH = {"六冲", "三刑", "局部刑", "子卯刑", "六害", "相破"}
COMPLEMENT_BRANCH = {"六合", "半合"}
TENSION_STEM = {"相冲", "相克"}
COMPLEMENT_STEM = {"五合", "相生"}


def pair_key(i: str, j: str) -> str:
    a, b = sorted((str(i), str(j)))
    return f"{a}~{b}"


def ten_god_view(source: Chart, target: Chart, *, include_hour: bool = True) -> dict:
    """以 source 日主为参照看 target 天干层面的十神映射（有向）。"""
    dg_src = source.day_gan
    tg = ten_god(dg_src, target.day_gan)
    stems = []
    for pname, p in zip(PILLAR_NAMES, target.pillars):
        if pname == "hour" and not include_hour:
            continue
        god = ten_god(dg_src, p["gan"])
        stems.append({
            "pillar": pname,
            "pillar_cn": PILLAR_CN[pname],
            "gan": p["gan"],
            "ten_god": god,
            "category": TG_CATEGORY[god],
        })
    return {
        "source_day_master": dg_src,
        "target_day_master": target.day_gan,
        "day_master_ten_god": tg,
        "day_master_category": TG_CATEGORY[tg],
        "target_visible_stems": stems,
        "note": "仅按天干层面计算；十神是相对日主定义的关系，不是固定人格或能力标签",
    }


def _pillar_pairs(include_hour: bool):
    names = [n for n in PILLAR_NAMES if include_hour or n != "hour"]
    for i in range(len(names)):
        for j in range(len(names)):
            yield names[i], names[j]


def pair_relation_details(
    i: str, a: Chart, j: str, b: Chart, *, include_hour: bool = True
) -> list[dict]:
    """全量柱对关系明细（不折叠优先级；跨成员同支不算自刑；保留叠加关系）。"""
    idx_a = {n: idx for idx, n in enumerate(PILLAR_NAMES)}
    idx_b = {n: idx for idx, n in enumerate(PILLAR_NAMES)}
    out: list[dict] = []
    kind_order = {"stem": 0, "branch": 1}
    for pa, pb in _pillar_pairs(include_hour):
        ca, cb = a.pillars[idx_a[pa]], b.pillars[idx_b[pb]]
        st = stem_relation_types(ca["gan"], cb["gan"])
        if st != ["无"] and st != ["同干"]:
            out.append({
                "source_member": i,
                "target_member": j,
                "kind": "stem",
                "source_pillar": pa,
                "target_pillar": pb,
                "source_char": ca["gan"],
                "target_char": cb["gan"],
                "relation_types": st,
                "hour_involved": pa == "hour" or pb == "hour",
            })
        bt = branch_relation_types(ca["zhi"], cb["zhi"], same_chart=False)
        if bt != ["无"]:
            out.append({
                "source_member": i,
                "target_member": j,
                "kind": "branch",
                "source_pillar": pa,
                "target_pillar": pb,
                "source_char": ca["zhi"],
                "target_char": cb["zhi"],
                "relation_types": bt,
                "hour_involved": pa == "hour" or pb == "hour",
            })
    out.sort(key=lambda x: (
        idx_a[x["source_pillar"]], idx_b[x["target_pillar"]],
        kind_order.get(x["kind"], 9), x["source_char"], x["target_char"],
    ))
    return out


def vectors_from_relations(relations: list[dict]) -> dict:
    """把关系明细压成可解释的原始计数向量（不是校准后的冲突分）。"""
    tension: dict[str, int] = {}
    complement: dict[str, int] = {}
    neutral: dict[str, int] = {}
    for rel in relations:
        for t in rel.get("relation_types") or []:
            if rel["kind"] == "branch":
                if t in TENSION_BRANCH:
                    tension[t] = tension.get(t, 0) + 1
                elif t in COMPLEMENT_BRANCH:
                    complement[t] = complement.get(t, 0) + 1
                else:
                    neutral[t] = neutral.get(t, 0) + 1
            else:
                if t in TENSION_STEM:
                    tension[t] = tension.get(t, 0) + 1
                elif t in COMPLEMENT_STEM:
                    complement[t] = complement.get(t, 0) + 1
                else:
                    neutral[t] = neutral.get(t, 0) + 1
    return {
        "tension_counts": dict(sorted(tension.items())),
        "complement_counts": dict(sorted(complement.items())),
        "neutral_counts": dict(sorted(neutral.items())),
        "tension_total": int(sum(tension.values())),
        "complement_total": int(sum(complement.values())),
        "note": "原始关系条数计数，不按权重相加、未校准；不得解释为现实冲突概率",
    }


def _snapshot_six(six: dict) -> dict:
    return copy.deepcopy(six or {})


def build_pair_card(
    i: str, chart_i: Chart, profile_i: dict,
    j: str, chart_j: Chart, profile_j: dict,
    *, include_hour: bool = True,
) -> dict:
    d1 = d1_pair(chart_i, chart_j, neutral_separate=True)
    d2 = d2_power(chart_i, chart_j)
    d5 = d5_day_branch(chart_i, chart_j)
    d9a = d9a_complement(
        chart_i, chart_j,
        sda=_snapshot_six(profile_i.get("six_directions")),
        sdb=_snapshot_six(profile_j.get("six_directions")),
    )
    d3_legacy = d3_supply_demand(chart_i, chart_j)
    relations = pair_relation_details(i, chart_i, j, chart_j, include_hour=include_hour)
    rel_non_hour = pair_relation_details(i, chart_i, j, chart_j, include_hour=False)

    directed = {
        "i_to_j": {
            "source": i, "target": j,
            "ten_god_view_of_target": ten_god_view(chart_i, chart_j, include_hour=include_hour),
            "element_support": element_contributions(chart_i, chart_j),
            "day_branch_net_to_target": d5["s_AB"],
            "day_branch_net_note": "source 日支藏干相对 target 日主净利（沿用旧 D5 符号口径，仅作关系象义）",
        },
        "j_to_i": {
            "source": j, "target": i,
            "ten_god_view_of_target": ten_god_view(chart_j, chart_i, include_hour=include_hour),
            "element_support": element_contributions(chart_j, chart_i),
            "day_branch_net_to_target": d5["s_BA"],
            "day_branch_net_note": "source 日支藏干相对 target 日主净利（沿用旧 D5 符号口径，仅作关系象义）",
        },
    }
    return {
        "pair": [i, j],
        "pair_key": pair_key(i, j),
        "members": {"i": i, "j": j},
        "symmetric": {
            "d1": d1,
            "d2": d2,
            "d5": d5,
            "d9a": d9a,
            "mapping_note": f"本对中旧接口 A 对应 {i}，B 对应 {j}；D5 的 s_AB 为 {i}→{j} 日支净利，s_BA 为 {j}→{i} 日支净利；日支仅为传统关系象义观察，不是商业核心利益宫",
        },
        "directed": directed,
        "relations": relations,
        "relations_non_hour": rel_non_hour,
        "vectors": vectors_from_relations(relations),
        "vectors_non_hour": vectors_from_relations(rel_non_hour),
        "legacy_d3_reference": {
            "c_BA": d3_legacy.get("c_BA"), "c_AB": d3_legacy.get("c_AB"),
            "score": d3_legacy.get("score"), "subtype": d3_legacy.get("subtype"),
            "note": "旧 D3 单一参考值（含 neutral 并入忌神的历史口径）；群组主结论使用 directed.element_support 逐元素明细",
        },
        "meta": {
            "rule_version": K.GROUP_RULE_VERSION,
            "include_hour": include_hour,
            "d4_legacy_score_exposed": False,
            "notes": [
                "D1 相克评分在本群组采用中性单列（不并入忌神），沿用旧 D1 分值档位",
                "D2 为十神权力象义五型，不可当作现实治理权力",
                "D5 日支仅为传统关系象义观察，不可等同商业核心利益宫",
                "跨成员同支不算自刑；三合/三会/三刑完整结构在 L3 候选层处理",
            ],
        },
    }


def build_pair_matrix(
    profiles: dict[str, dict], charts: dict[str, Chart], *, include_hour: bool = True
) -> list[dict]:
    ids = sorted(profiles.keys())
    out = []
    for i, j in combinations(ids, 2):
        out.append(build_pair_card(i, charts[i], profiles[i], j, charts[j], profiles[j], include_hour=include_hour))
    out.sort(key=lambda x: x["pair_key"])
    return out


def pair_stability_snapshot(card: dict) -> dict:
    """CL3 候选中用于判断稳定性的字段快照（整字段全量比较，避免嵌套不稳定值残留）。"""
    sym = card.get("symmetric") or {}
    return {
        "d1": copy.deepcopy(sym.get("d1")),
        "d2": copy.deepcopy(sym.get("d2")),
        "d5": copy.deepcopy(sym.get("d5")),
        # D9a 内含逐人 six_directions（A/B 含分数与等级），整字段比较避免聚合稳定但嵌套不稳定
        "d9a": copy.deepcopy(sym.get("d9a")),
        "directed": copy.deepcopy(card.get("directed")),
        "relations": copy.deepcopy(card.get("relations")),
        "vectors": copy.deepcopy(card.get("vectors")),
        "legacy_d3_reference": copy.deepcopy(card.get("legacy_d3_reference")),
    }


def gate_pair_from_candidates(cards: list[dict]) -> dict:
    """CL3 候选 pair 卡门控：全候选一致的字段保留，否则置 None 并记录 unstable_fields。"""
    if not cards:
        return {}
    first = copy.deepcopy(cards[0])
    snaps = [pair_stability_snapshot(c) for c in cards]
    keys = list(snaps[0].keys())
    stable_fields = [k for k in keys if all(s[k] == snaps[0][k] for s in snaps)]
    unstable_fields = [k for k in keys if k not in stable_fields]
    for k in unstable_fields:
        if k in ("d1", "d2", "d5", "d9a"):
            first.setdefault("symmetric", {})[k] = None
        else:
            first[k] = None
    # 非时辰柱关系与向量恒定，始终可用
    first["relations_non_hour"] = copy.deepcopy(cards[0].get("relations_non_hour"))
    first["vectors_non_hour"] = copy.deepcopy(cards[0].get("vectors_non_hour"))
    first["stability"] = {
        "stable": len(unstable_fields) == 0,
        "candidate_count": len(cards),
        "stable_fields": stable_fields,
        "unstable_fields": unstable_fields,
        "policy": "全候选取值一致才保留；不稳定字段置 null，不取候选平均",
    }
    return first