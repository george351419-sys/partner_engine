# 多合伙人方案 v1.0 × partner_engine 0.7.8 算法接口级评审

- 日期：2026-12-21
- 评审对象：用户上传的《多合伙人八字分析：调研评审与技术设计（优化版 v1.0）》（以下简称 v1.0）
- 代码基线：`partner_engine 0.7.8`，`RULE_VERSION 1.7.0`，规格 `v1.7`／PRD `v3.3`；评审时全量测试 **225 passed**
- 结论：v1.0 的五层模型、证据边界、有向双人关系、治理沙盘与 MVP 边界方向正确，**可以保留**；但不能直接把 v1.0 当施工图，因为现有代码的接口语义与 v1.0 假设有 8 处需要对齐，其中 3 处是现有代码必须先修的行为问题。正确路线是「抽取公共原语 + 新增群组编排层」，不是重写排盘/十神/喜忌，也不是强行把 N 人塞进 `analyze_partnership`。

---

## 0. 评审结论摘要

### 0.1 推荐架构：保留 v1.0 五层，但在工程上拆成三条边界

```text
现有 0.7.8（双人完整诊断，冻结兼容）
  ├─ 排盘/CL：build_chart(Chart)
  ├─ 公共原语：ten_gods / HIDDEN_STEMS / SANHE_GROUPS / SANHUI_GROUPS / SANXING_PAIRS
  ├─ 个体：six_direction_scores(chart)
  ├─ 纯命盘双人规则：D1、D2、D3、D5、D9a（及修正后的 D4 关系枚举）
  └─ 治理耦合双人规则：D6、D7、D8、V、structure、grading、timeline、symmetry、report
                              │
                              │ 只复用「公共原语 + 纯命盘规则 + 现有 schema 习惯」
                              ▼
新增群组层（N≥3，独立入口 analyze_group_partnership）
  group_models → group_individual → group_pairwise → group_emergence
  → group_capability → coalition → group_sensitivity → group_evidence → group_engine/report
```

**硬边界：群组模式不调用、不继承现有双人 `grading.finalize()` 的 G1—G4 档位。** v1.0 已经定调「无团队总分、无个人排名」，因此群组模式不能复用 `analyze_partnership` 的 C/R 总分、T1—T8 模板、`compute_weights`、`evaluate_v` 封顶与 `structure` 五维枚举。

### 0.2 复用判定总表

| 现有模块/函数 | 群组 M0 判定 | 说明 |
|---|---|---|
| `bazi_adapter.build_chart` / `Chart` | **复用 + 小改** | 复用排盘、CL、十神占比、喜忌；新增性别无关群组路径与候选时辰 provider；birth 字段按现有 schema 接入 |
| `bazi_adapter.CANDIDATE_HOURS` | **改造成 provider** | 当前硬编码 `(8, 12, 20)`；群组不得在文档里假定 `3^m` |
| `ten_gods.ten_god` / `tg_cat` / `dm_relation` / `HIDDEN_STEMS` / `SANHE_GROUPS` / `SANHUI_GROUPS` / `SANXING_PAIRS` | **直接复用** | 群组有向十神与跨盘结构扫描的公共底座 |
| `ten_gods.branch_relation` / `stem_relation` | **复用 + 修参数** | 跨成员同支（辰午酉亥）当前会误算自刑；需增加 `same_chart` 参数，默认保持旧行为 |
| `dimensions_c.d1_pair` / `d2_power` / `d5_day_branch` / `d9a_complement` | **直接复用（加包装）** | 输出结构化字段已有；包装层补 `rule_id` / `hour_dependency` / 成员来源；D5 在群组报告中改称「日支关系象义观察」 |
| `dimensions_c.d3_supply_demand` | **拆核心复用** | 复用 `c_BA` / `c_AB` 与位置权重；新增「逐元素明细」公共函数；群组不展示单一 D3 总分 |
| `dimensions_c.d4_relations` | **不直接用于群组计分** | 跨盘自刑 bug、只覆盖 6 组加权柱对、把重叠关系按优先级折叠；群组关系明细改用全量关系枚举 |
| `dimensions_r.d6_wealth` / `d7_power` / `d8_peer` | **不用于群组两两矩阵** | 它们是「双人 + 治理上下文 `ctx`」耦合规则；N 人没有唯一的 pair 级 `decision_boss` / `governance`。群组 L4 用真实治理输入重写规则；旧 D6—D8 仅在双人模式保留 |
| `six_directions.six_direction_scores` | **直接复用** | 注意等级值是 `强 / 中间 / 弱`，不是 `强 / 中 / 弱`；群组覆盖矩阵统一用 `中间` |
| `marriage_dimensions.branch_relations_v2` | **抽取为公共全量关系枚举** | 保留「不删重叠关系」的优点；增加 `same_chart` 参数；婚姻模块改为调用公共函数，输出不变 |
| `marriage_dimensions.global_branch_patterns` | **重构为公共跨盘结构扫描** | 已有两盘完整三合/三刑检测，但无三会、无来源、无跨人过滤、无逐人喜忌；群组直接升级它，不另造一套 |
| `marriage_dimensions.ten_god_stance` | **只借概念，不直接调用** | 婚姻模块措辞不适合商业群组；公共层用 `ten_god()` 实现 `ten_god_view(a,b)` |
| `capability.k_capability` | **不直接调用** | 入参固定 `{A,B}`，输出 K1—K3 封顶等级；群组新增 `group_capability()`，只复用 `K_ITEMS` / `K_WEIGHTS` / `parse_capability_score` / `parse_capability_evidence` |
| `constraints.evaluate_v` | **不用于群组** | V1—V6 都是双人结构否决；群组否决/阻断由 `coalition.py` 与治理条款重算 |
| `timeline.build_timeline` | **M0 不参与** | 入参固定 `(a: Chart, b: Chart)`；群组时间轴尚未定义，不能把两两日历平均成群组日历 |
| `symmetry.build_symmetry` | **不调用** | 固定 A/B 与 C_a/C_b；群组有向矩阵直接取 D3/D5 的方向量 + 独立十神视角 |
| `evidence.build_evidence_ledger` | **不调用，复用行结构** | 强绑定 `persons.A/B`、`c_dimensions`、`grading` 等；群组新建 `group_evidence.py`，沿用四类证据与 `id/rule_id/rule_version/input_snapshot/four/impact` 风格 |
| `report.render_markdown` | **不调用** | 绑定 A/B 字段；群组新建 `group_report.py`，旧报告一字不动 |
| `structure.*` / `grading.finalize` / `engine._evaluate_once` | **不复用** | 五维是枚举（如 `50:50`），无法表达 40/30/30 与董事会/否决权；T1—T8、G1—G4 只属于双人模式 |
| `engine._analyze_cl3_range` | **不复用，只借模式** | 固定双人 3×3、输出 G 档位区间；群组做独立候选组合与稳定规则检查 |

### 0.3 必须先解决的 3 个代码事实

1. **跨盘自刑 bug**：`ten_gods.branch_relation("午", "午")` 与 `marriage_dimensions.branch_relations_v2("午", "午")` 都返回 `自刑`；`d4_relations` 跨盘调用它，所以两个不同成员的「午」会被当成自刑。群组必须用 `same_chart=False` 的路径。默认参数保持 `True`，避免破坏旧测试与旧输出。
2. **`neutral` 被并入 `jishen`**：`build_chart` 里 `jishen = disliked ∪ neutral`。现有 D3/D5/D1 都按这个口径计分；v1.0 的五行明细若直接读 `chart.jishen` 会把「中性」当「忌神」。群组必须新增 `chart_element_stance(chart, element) -> 喜用|中性|忌神|未列`，先查 `chart.neutral` 再查 `chart.jishen`；旧 D3 数值不因此改口径。
3. **性别与出生 schema 耦合**：`build_chart` 在 `sex is None` 时把 CL 降到 CL2 且不推大运；`analyze_partnership` 在股权关系成立时因缺性别直接 CL4。v1.0 希望默认移除 `gender`，则群组适配层必须提供 `skip_dayun=True` + 不因缺性别降 CL 的显式选项，不能直接调用旧入口。

---

## 1. v1.0 与现有代码/PRD 的事实核对

| v1.0 中的表述 | 0.7.8 代码事实 | 评审结论与处理 |
|---|---|---|
| 「当前代码只输出 score 和 detail，没有 subtype、互补/缺口分组」 | `dimensions_c.py` 的 D1/D2/D3/D4/D5/D9a 返回 `key/name/score/subtype/detail/label`；D3 有 `c_BA/c_AB/index`；D4 有 `pairs`；D5 有 `s_AB/s_BA`；D9a 有 `complement/gap/overlap/middle/groups/A/B`；D6—D8 有 `subtype/base/modifiers`；`engine._evaluate_once` 统一追加 `calc_version` | v1.0 此处事实有误。问题不是「没有结构化字段」，而是「结构字段不统一 + 缺 `rule_id`/`hour_dependency`/来源定位」。群组做**附加包装合同**，不要重写已有维度 |
| 「原稿漏掉子卯刑」 | `ten_gods.SANXING_PAIRS` 已含 `{子,卯}`，`branch_relation("子","卯")` 返回 `"三刑"`；`marriage_dimensions.branch_relations_v2` 会单列 `"子卯刑"` | 是旧调研文档写漏，不是 partnership 代码漏。群组关系明细用公共全量枚举返回 `子卯刑` 标签即可 |
| 「不同成员相同地支不能直接算自刑」 | **当前代码确实会算**：`branch_relation` 的 `a == b and a in ZIXING` 未区分同盘/跨盘；`d4_relations` 对 A/B 柱直接调用；`branch_relations_v2` 同样如此 | v1.0 规则判断正确，且指出了一处**现网行为缺陷**；必须新增 `same_chart` / `allow_self_punishment` 参数，群组跨人调用传 `False` |
| 「三合三会需补来源与跨人条件」 | `marriage_dimensions.global_branch_patterns(branches)` 已能检测两盘八支完整三合、两组完整三刑；但没有三会、没有来源、没有「跨至少 2 人」约束、没有逐人喜忌，且同一人原局成三支也会被算进去 | 不是从零造：把该函数升级为 `branch_patterns.py` 的公共扫描器，返回来源 `(member_id, pillar)`、跨人标记、三会、逐人喜忌立场；婚姻模块保留包装 |
| 「`gender` 默认移除，除非具体规则需要」 | `build_chart` 缺 sex 会记 CL2 与「性别缺失；未计算大运」；`analyze_partnership` 在 `equity_established` 时缺 sex 直接 CL4 | 群组必须加显式选项：不推大运时缺 sex 不降 CL、不拒出；若未来做群组时间轴（需要大运），再要求 sex |
| v1.0 示例 `birth: {date, time, timezone, city}` | `build_chart` 实际读取 `birth.y/m/d/h/minute/city/province/truesun/calendar/leap`，无 `timezone` 字段；城市表是中国城市/省会，时区口径为中国历史民用时/标准时 | 群组输入按现有 schema 接入；若要接收 v1.0 的 `date/time/timezone`，由 `group_models.py` 显式转换，并只支持现有上游能处理的时区，其余拒收而不是伪转换 |
| 「原稿 `equity_pct/voting_pct` 拆成整数基点 + 股东会/董事会」 | 现有 `structure.equity` 只有 `50:50/70:30/60:40/利润分成/收益权让渡/不确定` 枚举；没有百分比、董事会、否决权、门槛字段 | v1.0 方向正确。群组用独立 `governance` 对象，不经过 `structure.parse_structure`；M0 只做股东会，董事会需要补非成员席位的完整 body 模型 |
| 原稿把 D4 当完整柱位关系来源 | `d4_relations` 只遍历 6 组加权柱对（日-日、月-月、日-月、月-日、年-年、时-时），单支多关系按「|分|最大 + 固定优先级」只留一条；`D4_BRANCH_SCORES["三合"]` 存在但 `branch_relation` 永远不会返回「三合」 | 群组 L2 明细不要直接展示 D4 `pairs` 当全量关系；用公共全量枚举保留所有叠加关系（如寅-巳既刑又害、寅-亥既六合又相破） |
| 规格/登记表 | `constants.PARAM_REGISTRY` 的 `P-D3-W` 写「年/月/日/时 1.0/1.2/1.5/0.8」，实际 `D3_POSITION_WEIGHTS` 是年干 0.5…时支 0.6 的八项权；两处不一致 | 既有文档债。群组接口与测试一律以 `constants.py` 实际值为准；实现群组前建议同步修正登记表 |

---

## 2. 现有 0.7.8 的准确接口清单（v1.0 §14 的直接回答）

### 2.1 个体排盘：`Chart`、`build_chart`、CL 与候选时辰

**入口：**

```python
# partner_engine/bazi_adapter.py
CANDIDATE_HOURS = (8, 12, 20)  # 辰 / 午 / 戌

class Chart:  # dataclass
    name: str
    sex: str | None
    sex_assumed: bool
    birth: dict
    pillars: list[dict]        # [{gan, zhi}] × 4，年月日时
    day_gan: str
    day_element: str
    yongshen: list[str]        # 喜用
    jishen: list[str]          # disliked ∪ neutral
    neutral: list[str]
    primary_wuxings: list[str]
    primary_gan: str | None
    tag: str                   # 旺衰 tag
    wangshuai_meta: dict
    shares: dict[str, float]   # 比劫/食伤/财/官杀/印，和=1
    da_yun: list[dict]         # [{ganzhi, start_year, end_year, index}]
    cl: str                    # CL1—CL4
    cl_reasons: list[str]
    as_of_year: int
    upstream: dict
    warnings: list[str]

def build_chart(
    person: dict,
    as_of_year: int = 2026,
    hour_override: int | None = None,
    skip_dayun: bool = False,
) -> Chart: ...

def chart_for_hour(
    person: dict,
    hour: int,
    as_of_year: int = 2026,
    skip_dayun: bool = False,
) -> Chart: ...

class RefuseAnalysis(Exception):
    code: str      # CL4 / CL3-RANGE 等
    message: str
```

**输入 `person` 实际字段：**

```json
{
  "name": "可选",
  "sex": "male|female|缺省或null",
  "birth": {
    "y": 1990, "m": 5, "d": 5,
    "h": 8, "minute": 0,
    "calendar": "公历|农历|solar|lunar",
    "leap": false,
    "truesun": true,
    "city": "上海", "province": "可选", "lon": "可选",
    "time_basis": "auto|china_civil|china_standard"
  }
}
```

**CL1—CL4 在代码中的确切口径：**

| 级别 | 触发条件（`bazi_adapter.build_chart`） | 行为 |
|---|---|---|
| CL1 | 分钟已填、无经度缺失/城市推定、距时辰边界 >15 分钟、距节气边界 >24 小时、性别已填 | 正常计算 |
| CL2 | 分钟缺失；出生地经度缺失或按城市/省会推定；距时辰边界 ≤15 分钟；距节气边界 ≤24 小时；性别缺失；真太阳时差 >30 分钟只加提示不降级 | 正常计算 + `cl_reasons` 说明 |
| CL3 | `birth.h` 为空 | `analyze_partnership` 进入 `_analyze_cl3_range`：A/B 各 3 个候选时辰共 9 个完整组合，取最悲观为基准档、最乐观为上限档，禁止端点拼接 |
| CL4 | 日期缺失/非法、时辰非法、分钟非法、排盘异常、上游 `ok=False`；`analyze_partnership` 中性别缺失且股权关系成立 | 拒出报告 `{ok: False, code: "CL4", reason}` |

**喜用/忌神口径：**

- 上游：`vendor/bazixiyong/bazi_core.paipan.analyze_birth`（`UPSTREAM.txt` 记录 commit `25c16549…`）
- `yongshen = xiyong_wangshuai.favored`，空则回退 `final_xiyong.favored`
- `jishen = xiyong_wangshuai.disliked ∪ xiyong_wangshuai.neutral`（**neutral 也在 jishen 里**）
- `primary_wuxings = final_xiyong.primary_wuxings`（`final_xiyong` 仅用于展示与时间轴主用）
- 仓库内**没有**随包附带专家确认的 24 例共识集或 12 例留出集数据；`docs/spec_v1.7.md` 写了四层测试的验收标准，但当前只有 225 条工程回归测试。因此 v1.0 不能宣称「现有引擎已有专家 Golden Cases」，只能写「规格预留了共识集验收流程，尚未随仓提供」。

### 2.2 C 六维：D1/D2/D3/D4/D5/D9a

签名为 `(a: Chart, b: Chart) -> dict`；D9a 额外可传预算好的六向 `(a, b, sda=None, sdb=None)`。分数方向：**C 维均为 0—100，越高越偏正向**（D2 分值为实现自定；D4 分越高越偏合）。

| 维度 | 函数 | 主要输出字段 | 方向性 | 时辰依赖 | 群组 M0 用法 |
|---|---|---|---|---|---|
| D1 日主关系 | `d1_pair` | `score, subtype, detail, label` | 分数对称；`detail` 有 A/B 顺序；相克时按被克方喜忌 | **可能依赖**（喜忌随候选时辰） | 复用为 pair 对称项；A 看 B 用 `ten_god(a.day_gan, b.day_gan)` 另算 |
| D2 十神权力矩阵 | `d2_power` | `score, subtype(共生/金字塔/依附/散沙/双头), governance, note` | 对称 | **不依赖**（只用年月日三柱算 shares） | 仅作双人互动风格描述，**不能**当群组实际权力；实际权力归 L4 |
| D3 五行供需 | `d3_supply_demand` | `score, subtype, c_BA, c_AB, index, detail` | `score` 对称；`c_BA=B→A`、`c_AB=A→B` 有向 | **依赖**（含时柱字符；喜忌） | 不复用总分；复用 `c_BA/c_AB` 方向量与位置权重；新增逐元素表，中性单列 |
| D4 刑冲合害 | `d4_relations` | `score, subtype(偏合/中性/偏冲), pairs[{pair,chars,weight,relations[{type,raw,adjusted,flag,chars,points}],points}]` | 对称；`pairs` 仅 A/B 隐含来源 | **依赖**（时-时权重 0.10） | 群组不用其分数；明细用全量关系枚举；**若复用必须修跨盘自刑** |
| D5 日支十神 | `d5_day_branch` | `score, subtype, s_AB, s_BA`（`s_AB`=A 日支对 B 的净利；`s_BA`=B 日支对 A 的净利） | `score` 对称；两个 s 有向 | **可能依赖**（对方喜忌） | 复用 `s_AB/s_BA`；报告改称「日支关系象义观察」，不得叫商业核心利益宫 |
| D9a 六向互补 | `d9a_complement` | `score, subtype, complement, gap, overlap, middle, groups, A, B` | 分与分组对称；A/B 为各自六向结果 | **依赖**（六向读全四柱 shares 与旺衰比） | 复用 pair 互补/缺口/重叠列表；群组角色覆盖直接从每人 `six_direction_scores` 重算，不平均 D9a |

### 2.3 治理耦合双人维度、K、V、时间轴、对称、证据、结构

| 模块/函数 | 输入与输出要点 | 群组处理 |
|---|---|---|
| `dimensions_r.d6_wealth(a, b, ctx)` | 风险分，越高越差；输出 `score, subtype, base, levelA/B, typeA/B, modifiers, detail`；`ctx` 读 `eff_values, governance, decision, decision_boss, equity_established, income_mode, investment_mode, decision_status` | 不进入两两矩阵。群组若要「财务/分配风险」需按群组治理与 N 人重新定义规则 |
| `dimensions_r.d7_power(a, b, ctx)` | 风险分；`subtype 双旺/承压型/双弱/一旺一弱`；读 `decision, decision_boss, decision_status, status.decision` | 同上；双人 A/B 的 `decision_boss` 不能扩成 N 人 |
| `dimensions_r.d8_peer(a, b, ctx)` | 风险分；`subtype 共享/单损/争利/劫夺`；读 `governance.dividend_cap/vesting/equity_established` | 同上 |
| `capability.k_capability(capability, project_type)` | 入参 `capability={A:{item:{score,evidence}|int}, B:{...}}`；`project_type in P1..P8`；输出 `req, items[{item,weight,A,B,evidenceA,evidenceB,status,class,counted}], q, cov, comp, level(K1/K2/K3/待核验), cap, reason, buckets` | 新建 `group_capability(capability, members, project_type)`；复用 `K_ITEMS/K_WEIGHTS` 与解析函数；M0 不做 K 等级封顶，只做逐项能力矩阵与证据状态 |
| `constraints.evaluate_v(a, b, ctx)` | 输出 `items{V1..V6, V3_timing}, V_Cap, cap_sources`；依赖 `eff_values, governance, v4, mitigations, equity_established` | 不复用；群组结构风险由治理沙盘给出 |
| `timeline.build_timeline(a, b, planned_start_year=None, historical_lookback=0, extend_window=0, planned_events=None, as_of_year=None)` | 双人流年/大运日历，输出 `years[]`、`state_A/B`、`risk_level`、`S` 信号 | M0 明确不输出群组时间轴；不能把 pair 时间轴聚合 |
| `symmetry.build_symmetry(a, b, c_scores, r_scores, kcap, values, weights)` | 输出 `dimensions` 双视角文字、`six_rows`、`perspectives`、`C_a/C_b/asymmetry`；C_a/C_b 公式为自定 | 群组不调用；有向矩阵直接取 D3/D5 方向量；`six_rows` 的 D9a 两栏目前文本相同，不能当有向证据 |
| `evidence.build_evidence_ledger(result)` | 强绑定 `result["persons"]["A/B"]`、`c_dimensions`、`r_dimensions`、`grading`、`g_flags`、`p_adj`、`timeline`、`weights` | 新建 `group_evidence.py`；沿用 `id, claim_id, rule_id, rule_version, input_snapshot, four, evidence, impact, calc_version` 的兼容风格，但 `input_snapshot` 只放 digest 与成员 ID，避免导出原始出生数据 |
| `structure.parse_structure / effective_structure / match_template / compute_weights / evaluate_g / evaluate_p_adj` | 五维枚举 + T1—T8 模板 + 整数基点权重 + G001—G007 待定标记 + P_adj | 群组不复用；新 `governance` schema 与 `coalition.py` 独立；旧 G 规则只可作为条款清单灵感 |
| `grading.finalize(...)` | 先 C 惩罚链再 C×R 矩阵，叠加 K/V 封顶，输出 `G1—G4` | 群组禁用；不得给团队 G 档 |
| `engine.analyze_partnership(raw)` | 双人入口；输入 `persons.person_a/person_b`、`structure`、`governance`、`capability{A,B}` 等；返回含 `persons.A/B` 的完整结果与 digest | 旧入口冻结；新增 `group_engine.analyze_group_partnership(raw)`，用 `mode="business_group"` 分流，不修改旧入口的 N=2 行为 |

---

## 3. v1.0 方案中需要补成「接口级」的五处设计

### 3.1 L2 有向关系：必须明确「什么是有向的，什么是对称的」

现有代码只有 **D3（`c_BA`/`c_AB`）与 D5（`s_AB`/`s_BA`）** 是真正的数值方向量；D1/D2/D4/D9a 分数是对称的，`symmetry.build_symmetry` 的双视角主要是文字。v1.0 的有向矩阵不能声称「全部现有 D1—D9a 都有方向」。

**建议的 `PairCard` 合同：**

```json
{
  "pair": ["A", "B"],
  "symmetric": {
    "D1": {"key": "D1", "score": 75.0, "subtype": "相生", "detail": "...", "label": "日主"},
    "D2": {"key": "D2", "score": 75.0, "subtype": "金字塔", "detail": "...", "label": "金字塔"},
    "D4": {
      "relations": [
        {"from_pillar": "day", "to_pillar": "day", "source_member": "A", "target_member": "B",
         "kind": "branch", "type": "六冲", "chars": "子-午", "raw": -3.0}
      ],
      "has_self_punishment": false
    },
    "D9a": {"complement": ["..."], "gap": ["..."], "overlap": ["..."], "middle": ["..."]}
  },
  "directed": {
    "A": {
      "ten_god_of_B_day_master": {"ten_god": "正官", "category": "官杀", "other_gan": "辛"},
      "from_B_element_table": [
        {"element": "木", "source_share": 0.22, "target_stance": "喜用", "role": "补给"}
      ],
      "from_B_day_branch_net": 0.18
    },
    "B": {
      "ten_god_of_A_day_master": {"ten_god": "偏财", "category": "财", "other_gan": "甲"},
      "from_A_element_table": [],
      "from_A_day_branch_net": -0.05
    }
  },
  "rule_meta": {
    "D1": {"rule_id": "L2-D1", "rule_version": "1.7.0", "hour_dependent": true},
    "D3_element": {"rule_id": "G-PAIR-ELEM-01", "rule_version": "group-0.1", "hour_dependent": true}
  }
}
```

**必须遵守的语义：**

- `ten_god_of_B_day_master` 只用 B 的**日干**相对 A 的日主定义（`ten_god(a.day_gan, b.day_gan)`），不能把 B 整张盘压成一个十神。B 自己的 `Chart.shares` 是「B 以自己日主看自己」，与「A 看 B」是两张表；群组报告必须分开命名。
- 若展示 `A 看 B 的透干十神`，明确是「A 的日主视角下，B 各柱天干的十神清单」，且时干在 CL3 时不得进入稳定结论。
- D3 逐元素明细用 `source_share + target_stance（喜用/中性/忌神/未列）`，不生成新的单值 `A(i→j)` 总分；中性不并入忌神。
- 旧 D3 的 `c_BA/c_AB` 保留为 legacy 对照值，群组主报告不把 `D3=xx` 或 `D9a=xx` 当团队级分数。

### 3.2 L3 群体结构：复用已有组件，不重造

#### （1）跨盘分支结构扫描

现有 `marriage_dimensions.global_branch_patterns(branches: list[str])` 只有两盘、只返回 `type/group/branches`。抽取到公共 `branch_patterns.py` 后，接口建议：

```python
def scan_group_branch_patterns(
    members: list[MemberProfile],
    *,
    include_hour: bool = True,
    known_hour_only: bool = True,
) -> list[dict]:
    """返回跨盘三支共现候选；不作为合化成功结论。"""
```

每条记录至少包含：

```json
{
  "pattern_id": "PAT-SANHE-SHENZICHEN",
  "pattern_kind": "三合候选",
  "element": "水",
  "branches": ["申", "子", "辰"],
  "contributors": [{"member": "A", "pillar": "day"}, {"member": "B", "pillar": "month"}],
  "cross_person": true,
  "transformation": "未判",
  "member_stances": {"A": "喜用", "B": "中性", "C": "忌神"},
  "evidence_grade": "low",
  "label": "跨盘三支共现（三合候选；未判成化）"
}
```

**硬约束：**

- 三合用 `ten_gods.SANHE_GROUPS`；三会用 `ten_gods.SANHUI_GROUPS`（现有 `global_branch_patterns` 未用三会，群组补齐）。
- 必须 `cross_person == True` 才进入群组结构；单盘内出现的三支留在个人盘层，不重复算成群体涌现。
- 三刑：`寅巳申`、`丑戌未` 可做跨盘三支共现候选；`子卯` 保留为 pair 关系中的「子卯刑」；跨成员相同地支返回「同支」，返回 `自刑` 仅允许 `same_chart=True`。
- 不输出「完整三合局」「合化成功」「三合成局加分」。
- 记录涉及未知时辰时柱时，不进入稳定结论。
- 基率校准：v1.0 要求在保留节气月份与四柱内部相关性的真实抽样上重新模拟，不能用均匀独立抽样糊弄；M0 可先只输出低置信度候选，不设分数。

#### （2）五行群体分布

建议 `group_emergence.py` 输出：

```json
{
  "element": "木",
  "member_supply": {"A": 0.31, "B": 0.12, "C": 0.08},
  "supply_summary": {"mean": 0.17, "min": 0.08, "max": 0.31, "spread": 0.23},
  "member_stances": {"A": "喜用", "B": "喜用", "C": "中性"},
  "net_demand_count": {"喜用": 2, "中性": 1, "忌神": 0},
  "flags": ["共同需求偏集中", "供给异质性高"]
}
```

- 供给逐个成员给出，不仅均值；`supply_summary` 仅作辅助。
- 需求用 `yongshen / neutral / jishen` 三分，不用 `S_G - D_G` 单值判「缺」。
- 不使用 `A(i→j)` 单值公式。

#### （3）六向角色覆盖

`six_direction_scores(chart)` 的 `levels` 值是 `强 / 中间 / 弱`。群组覆盖四态判定改为按「强」人数和其他等级精确表述：

| 状态 | 条件 | 输出 |
|---|---|---|
| `single_source` | 恰 1 人 `强` | 单点覆盖；做该成员缺席 90 天模拟；不得自动认定该成员就是负责人 |
| `multi_source` | ≥2 人 `强` | 多点覆盖；提示职责/授权重叠需核验 |
| `gap` | 0 人 `强`，且 `中间` 也为空或全为 `弱` | 共同缺口（盘面信号） |
| `mixed_or_unverified` | 0 人 `强` 但有人 `中间`，或现实证据未填 | 待核验 |

- 保留「盘面角色信号」与「现实能力证据」双栏；`six_direction_scores` 是弱校准工程近似（见 `constants` 注释），群组文案必须标明。
- 不要直接展示旧 `l1_labels` 的「不宜作股权合伙人」「不宜担法人」作为群组结论；`l1_labels` 是双人门槛标签，群组若引用，只能改成「传统命理提示 + 需现实核验 + 不改变治理权重」的中性描述，或干脆不展示。

#### （4）摩擦网络与切割

v1.0 要求把「最大割 = faultline」改为 `friction_cut`。建议字段：

```json
{
  "metric": "friction_cut",
  "n_members": 4,
  "max_cut_partition": [["A", "B"], ["C", "D"]],
  "max_cut_score": 0.0,
  "normalized": 0.0,
  "threshold_status": "uncalibrated",
  "note": "仅命盘摩擦网络切割统计，不作为组织学断层线结论"
}
```

- N≤8 可穷举所有非平凡二分并记录返回的划分；N>8 只给基础密度/集中度，不假装算最优割。
- 断层线（组织学）如要做，M1 后按 v1.0 另行设计多维属性对齐与验证，M0 不改名混用。

### 3.3 L4 治理沙盘：精确契约与边界

**输入 schema 对齐：**

```json
{
  "mode": "business_group",
  "schema_version": "group-0.1",
  "members": [
    {
      "id": "A",
      "name": "可选",
      "sex": "male|female|缺省",
      "birth": {"y": 1990, "m": 1, "d": 1, "h": 12, "minute": 30, "city": "上海"},
      "reality": {
        "actual_role": "CEO",
        "full_time": true,
        "equity_bp": 4000,
        "voting_bp": 4000,
        "board_seats": 1,
        "veto_topics": []
      }
    }
  ],
  "decision_rules": [
    {
      "id": "ORD-1",
      "topic": "普通经营",
      "body": "shareholders",
      "weight_source": "voting_bp",
      "threshold_num": 1,
      "threshold_den": 2,
      "threshold_operator": "gt",
      "quorum_bp": 0,
      "abstention_policy": "exclude",
      "veto_topics": []
    }
  ],
  "governance_notes": null,
  "consent": {"birth_data_authorized": true}
}
```

**接口级必须钉死的语义：**

1. `equity_bp` / `voting_bp` 为整数基点，0—10000；若规则引用 `voting_bp`，所有成员 `voting_bp` 之和必须等于 10000；`equity_bp` 同理校验。不通过直接拒出该规则组，不用最不利值试算。
2. 门槛用有理数精确比较（`fractions.Fraction`），不用浮点；`gt` = 严格大于，`gte` = 大于等于。`threshold_num/den` 校验 `0 < num <= den`、`den > 0`（M0 实现要求分子为正）。
3. **M0 只实现 `body="shareholders"`。** 董事会模型需要显式包含「非成员董事/独立董事/观察员/席位总数」，v1.0 当前仅在成员上放 `board_seats` 不足以算董事会表决；M1 再定义 `board` body。
4. 否决权只有一个权威来源协议：M0 实现支持 `decision_rules[].veto_members`（成员 ID 列表）与成员 `reality.veto_topics`（议题名精确匹配，或 `"*"`），两者合并；`decision_rules[].veto_topics` 语义不明确，非空输入直接拒绝，避免两处冲突或误解。
5. `abstention_policy` 与 `quorum_bp` 语义在 v1.0 尚未形式化。**M0 实现固定二元模型：`abstention_policy="exclude"`（未投赞成即不计入通过联盟）、`quorum_bp=0`；其他取值直接拒绝，不把 `quorum_bp` 当已支持。** 三态投票（赞成/反对/弃权，3^N）与法定人数留待 M1 形式化。
6. 定义（全部用联盟子集枚举实现，N≤8 即 256 个子集，精确可靠）：
   - 获胜联盟 `W(S)`：`sum(v_i for i in S) ≥/> 门槛`，且没有未满足的否决权阻止。
   - 最小获胜联盟 MWC：`S` 获胜且任何真子集不获胜。
   - 阻断联盟 `B`：补集 `N\B` 中不存在任何获胜联盟 `X ⊆ N\B`；最小阻断联盟再要求去掉 `B` 中任何成员后补集能获胜。
   - 否决玩家 `i`：任何获胜联盟都包含 `i`（含显式否决权）。
   - 权力指数（Banzhaf / Shapley–Shubik）**M0 不做**；若未来做，必须标明「特定规则下的结构权力，不是成员价值」。
7. 旧 `structure.equity` 的 `50:50/70:30/60:40` 与 `decision` 四枚举只用于双人模式；群组不得把它们映射成 bp 后继续套 `compute_weights / evaluate_v / grading.finalize`。

**M0 必测样例：**

| 投票权 | 事项门槛 | 最小获胜联盟 | 最小阻断联盟 | 否决玩家 | 备注 |
|---|---|---|---|---|---|
| 40/30/30 | 2/3，gte | `{A,B}`, `{A,C}` | `{A}`, `{B,C}` | A | 对应 v1.0 §6.4；`{A}` 单独即阻断 |
| 40/30/30 | 1/2，gt | `{A,B}`, `{A,C}`, `{B,C}` | `{A,B}`, `{A,C}`, `{B,C}` | 无 | 任意两人可过；阻断补集为单人，不构成阻断 |
| 50/50 | 1/2，gt | `{A,B}` | `{A}`, `{B}` | A、B | 唯一获胜联盟是全员，**需全员一致而非僵局**（`effective_unanimity=True`, `deadlock=False`） |
| 60/20/20 | 1/2，gt | `{A}` | `{A}` | A | A 缺席时剩余 40% 不能获胜，故 `{A}` 单独阻断且最小 |
| 3334/3333/3333 | 2/3，gte | `{A,B}`, `{A,C}` | `{A}`, `{B,C}` | A | 因 `6667/10000 > 2/3`；若需 3 人等权且必须全员一致，改用 `67/100` 或 `3/4` 门槛 |

> 上表已按 `coalition.py` 的精确 `Fraction` 穷举修正；特别是原先把 50/50 标为“无获胜联盟/僵局”、把 40/30/30 的最小阻断写成 `{B,C}`、把 33.333 等分当作需全员一致都是数学错误。

### 3.4 CL3 与敏感性契约

**需要新增的 adapter 接口：**

```python
def candidate_hours_for(person: dict) -> tuple[int, ...]:
    """默认返回 CANDIDATE_HOURS；上游若升级候选时辰口径，群组不再改代码。"""
```

- 群组引擎不写 `3 ** m`，只用 `itertools.product(*(candidate_hours_for(p) if hour_missing(p) else [p["birth"]["h"]] for p in members))` 计算候选。
- 候选组合数上限先作为显式参数 `GROUP_CL3_COMBO_LIMIT = 500` 写入 `constants.py`（可调，不伪装成统计阈值）；超过时只跑 `hour_dependent == False` 的规则集并返回 `not_evaluated` 列表。
- 稳定判定：同一结论在所有候选组合下同方向才标 `stable`；任一翻转标 `unstable`；只出现于部分组合的直接不输出为结论。
- 依赖表需在群组规则元数据登记，至少覆盖：
  - 不依赖时柱：D2、治理沙盘、K 能力矩阵（若能力输入不含时辰）；
  - 可能依赖时柱/喜忌：D1、D3、D4、D5、D9a、D6—D8（旧双人）、跨盘三支候选（涉时支者）、五行供给表。
- 留一敏感性：`group_sensitivity.leave_one_out(members, baseline_result)` 对每个 member 调群组引擎的纯计算函数，返回每项结构变化；文案用「关键人依赖 / 备份缺口」，禁止写「可裁掉」。
- 参数扰动幅度必须进配置（如 `GROUP_SENSITIVITY_PCT = 0.20` 并注明是工程探索范围），不是统计定律。

### 3.5 证据账本与隐私

- 新建 `group_evidence.py`，行结构与现有 `evidence.py` 对齐，并加 `evidence_type`：`G-INDIVIDUAL / G-PAIR / G-EMERGE / G-COALITION / G-SENS / G-REALITY`。
- 每条至少含：`id, claim_id, claim_text, rule_id, rule_version, evidence_type, members, source_pillars, rule_type(CLASSICAL_RULE|ENGINE_RULE|GOVERNANCE_RULE|REALITY_CHECK), calculation, confidence, limitations, counter_signals, hour_dependent, real_world_check`。
- 群组输出的 `meta.input_digest_sha256` 沿用现有 `_input_digest` 逻辑；但 `input_snapshot` 不应默认包含完整出生日期/城市（隐私），建议只放 `input_digest + member_ids + schema_version`，原始数据留在本地输入层。
- 群组 `digest_sha256` 仍需确定性：成员排序后按稳定 ID 规范化再哈希；成员展示顺序不作为哈希输入顺序。

---

## 4. 需要改/新增的文件清单（按优先级）

### P0：动群组代码前先做的公共原语重构（不影响旧 225 测试）

1. **`ten_gods.py`**
   - `branch_relation(a, b, *, same_chart: bool = True)`：仅 `same_chart and a == b and a in ZIXING` 才返回 `自刑`；否则 `a == b` 返回 `无`（或新增 `同支` 语义由上层处理，建议底层返回 `("无", 0.0)` 以保持兼容）。
   - 新增 `branch_relation_types(a, b, *, same_chart: bool = True) -> list[str]` 全量枚举（六冲/六合/六害/相破/子卯刑/局部刑/半合/拱合/自刑/同支），不按优先级删除。
   - **旧 `d4_relations` 默认不改**（保留 legacy 行为与旧 digest）；群组 `group_pairwise` 使用 `branch_relation_types(..., same_chart=False)`。若产品决定把双人 D4 的跨盘自刑也修掉，必须作为规则版本升级单独记录，不能随群组实现顺手改。
2. **`marriage_dimensions.py`**
   - `branch_relations_v2(a, b, *, same_chart=True)` 委托公共枚举，保留婚姻评分映射输出不变；`marriage_engine` 中对日支跨盘调用按产品口径评估（至少群组路径显式 `False`）。
   - `global_branch_patterns` 保留旧签名并委托到新 `branch_patterns.py`，旧两盘快照不变。
3. **`dimensions_c.py`**
   - 抽取 `chart_element_contributions(src: Chart, dst: Chart) -> dict`，含逐元素 `source_share` 与 `target_stance`（喜用/中性/忌神/未列）；`d3_supply_demand` 复用其位置权重计算，但保留旧 `jishen` 口径与旧值以保证回归一致。
   - 新增 `chart_element_stance(chart, element) -> str`（先 `neutral` 后 `jishen`），供群组层使用。
4. **`bazi_adapter.py`**
   - 新增 `candidate_hours_for(person)`；`CANDIDATE_HOURS` 保留为默认值。
   - 为 `build_chart` 增加群组用选项（例如 `require_sex: bool = True` 或 `sex_missing_policy`）：`skip_dayun=True` 且 `require_sex=False` 时不因缺 sex 降 CL2、不写性别缺失原因；默认参数保持旧行为。
   - `build_chart` 内部不需要改命理计算；群组 birth 适配放在 `group_models`。
5. **新增 `branch_patterns.py`**（公共层）
   - `scan_group_branch_patterns(...)`（三合/三会候选、跨人、来源、逐人喜忌、低置信）；
   - `is_cross_person_pattern(...)`；婚姻与群组共用底层 `SANHE_GROUPS/SANHUI_GROUPS`。

### P1：新增群组模块（M0）

```text
group_models.py        # GroupInput 校验：id 唯一、N=3..5(M0)、bp 整数校验、阈值 Fraction、birth 适配
group_individual.py    # build_member_profile(person)：build_chart(skip_dayun=True, sex_optional) + six_direction_scores + chart_summary 精简字段
group_pairwise.py      # build_pair_card(i,j)：D1/D2/D5/D9a 复用；D3 元素表；全量关系枚举；有向十神；不调用 D4 分/D6-D8
group_emergence.py     # element_profile / role_coverage / branch_patterns包装 / friction_cut / leave_one_out
group_capability.py    # group_capability(capability, members, project_type)：逐项矩阵，不出 K 封顶
coalition.py           # 只做股东会；Fraction 门槛；MWC/阻断/否决/僵局；禁止输出 G 档
group_sensitivity.py   # CL3 候选组合门控、稳定/不稳定标记、留一
group_evidence.py      # 群组证据账本（G-*；默认 digest-only snapshot）
group_engine.py        # analyze_group_partnership(raw) -> group result dict + deterministic digest
group_report.py        # render_group_markdown(result)；不出现总分/排名/CEO 推荐/裁员措辞
tests/test_group_*.py  # 见 §5
```

**旧代码绝不改的契约：**

- `analyze_partnership(raw)` 的输入/输出键、`digest_sha256` 与 `examples/sample_output.json` 不变。
- `build_chart` 默认调用行为不变（CL2 缺 sex 规则等仅在新参数下改变）。
- `branch_relation` 默认 `same_chart=True` 保持旧值；D1/D2/D3/D5/D9a 旧函数数值不变。
- `render_markdown` 不新增群组分支（群组独立 render）。

### M0 不做的内容（和 v1.0 一致，并在代码上守住）

- 不做团队 G 档/总分（不 import `grading.finalize`）；
- 不做个人排名、自动 CEO/淘汰建议；
- 不做 D6—D8 的两两扩展或平均；
- 不做群组时间轴；
- 不做董事会 body（M1 补非成员席位后再说）；
- 不做 Banzhaf/Shapley–Shubik 权力指数（M0 只报 MWC/阻断/否决，指数 M1 可选）；
- 不做「三合成局/合化成功」结论；
- 不做「组织学 faultline」标签，只报 `friction_cut`。

---

## 5. 验收测试清单（M0 必须过）

1. **旧基线**：现有 225 条测试全过；`examples/sample_input.json` 输出的 `digest_sha256` 与 0.7.8 一致（重构前先记录 golden digest）。
2. **分支规则**：
   - `branch_relation("午","午", same_chart=True) == ("自刑", -1.5)`；`same_chart=False` 不返回自刑；
   - 跨盘 A 午 / B 午 → D4 群组关系明细为「同支」且不计自刑分；
   - 子卯 → `branch_relation_types` 含 `子卯刑`；寅巳 → 含 `三刑/局部刑` 与 `六害` 两条（全量枚举）；
   - `D4` 旧 `d4_relations` 数值与旧 `examples/sample_output.json` digest 不变（旧双人 D4 默认维持 legacy；群组不调用 D4 分）。
3. **元素口径**：`chart_element_stance` 对 `neutral` 元素返回「中性」而非「忌神」；旧 D3 `c_BA` 数值不变。
4. **群组模型**：N=3/4/5 时 pair 数 `N(N-1)/2`；成员置换后 pair/emergence 结果同构；重复 member id 拒出；bp 总和不等于 10000 拒出对应规则；非法阈值拒出；缺日期成员按 CL4 策略拒出。
5. **有向性**：构造 D3/D5 方向不对称样例，断言 `directed["A"]["from_B..."] != directed["B"]["from_A..."]` 或至少字段独立；有向十神 `ten_god(a.day_gan, b.day_gan)` 与反向分别校验。
6. **跨盘结构**：
   - 三人凑齐申子辰且来源跨人 → 1 条「三合候选」，`cross_person=True`，`transformation="未判"`；
   - 同一人原局有申子辰、其他人无 → 不进入群组涌现；
   - 三会 `寅卯辰` 跨人可检出；两支不输出三合；同支不输出自刑；
   - 涉及 CL3 未知时柱的候选不进入稳定结论。
7. **六向覆盖**：每个方向四态断言；`中间` 不被当作 `强`；单点覆盖进入留一后变 `gap` 标关键人依赖；不展示 L1 的「不宜作股权合伙人」原文。
8. **治理沙盘**：§3.3 的五个样例与暴力枚举结果一致；`Fraction` 边界 1/2 gt vs gte、2/3 gte、3/4 gte、1/1 一致同意；显式否决权覆盖投票结果；董事会 body 请求在 M0 返回「未支持」而不是错算。
9. **CL3**：1/2/3 个未知时辰成员分别生成 3/9/27 组候选（使用 provider，不写死）；候选数超过 `GROUP_CL3_COMBO_LIMIT` 只跑不依赖时辰规则并列出未执行项；所有 `stable` 结论在全部候选下成立；不出现候选平均。
10. **确定性与证据**：同输入同版本两次输出 byte 级 JSON 相同；证据账本每条含 `rule_id/rule_version/hour_dependent`；`meta` 不默认泄漏完整出生日期。
11. **伦理扫描**：群组报告/JSON 不出现个人总分、排名、淘汰建议、自动 CEO、成败概率、「克某人」「害群之马」等；不出现「完整三合成局」「合化成功」。

---

## 6. v1.0 §14 七个问题的明确回答

1. **CL1—CL4、D1—D9a、K/V 的准确字段和调用接口**：见本文件 §2 全表；核心入口 `bazi_adapter.build_chart`、`dimensions_c.*`、`dimensions_r.*`、`capability.k_capability`、`constraints.evaluate_v`。群组不得直接调用旧 `engine._evaluate_once`。
2. **喜用/忌神流派与 Golden Cases**：来自 `vendor/bazixiyong`（commit `25c16549…`）；`yongshen=xiyong_wangshuai.favored`，`jishen=disliked ∪ neutral`。规格写了 24 例共识集 + 12 例留出集的验收计划，但**仓库未随附这些专家数据**；当前只有 225 条工程回归测试。因此 v1.0 应写明「专家 Golden Cases 尚未落地，是 M0 前置待办」而不是假设已有。
3. **柱位与来源追踪**：D4 `pairs` 有 6 组固定加权柱对的 relation/points，但没有成员显式来源、没有全 4×4 柱对、重叠关系按优先级折叠；`global_branch_patterns` 无来源/无三会；`branch_relations_v2` 有全量关系但无成员来源。群组需用公共 `branch_relation_types` + 新 `branch_patterns.py` 包装成员/柱位来源。
4. **M0 是否只做 N=3—5、跨盘三支只作观察**：建议确认：是。跨盘三支（三合/三会/三刑）只作低置信候选/观察，不计分；N=6—8 放 M1。
5. **治理沙盘首版是否覆盖股东会和董事会，是否支持弃权/法定人数/单独否决**：建议 M0 仅股东会；支持精确门槛与显式单独否决；**弃权/法定人数先按无弃权、无 quorum 固定模型**或枚举三态后再支持，不能只写字段不实现语义；董事会 M1 需先补非成员董事席位模型。
6. **出生资料是否只在浏览器本地计算、是否需要每位成员分别授权**：现有引擎为本地 Python/单文件网页构建，命盘核心不依赖外部网络；群组建议默认浏览器本地计算、导出匿名化、`consent` 扩展为每位成员授权记录；这是产品/合规确认项，不是代码已自动保证。
7. **是否同意无团队总分、无个人排名、无自动 CEO 推荐**：同意，且应作为代码硬约束：群组入口不导入 `grading.finalize`、`report` 不渲染排名；旧双人 G1—G4 不向群组继承。

---

## 7. 最小结论

- **v1.0 可以不改方向，只需按本评审改接口假设。**
- 真正要复用的是「排盘与 CL、十神/干支公共表、六向、D1/D2/D3/D5/D9a 的纯命盘规则、全量关系枚举（从婚姻模块抽公共）、`global_branch_patterns` 的跨盘扫描思路」。
- 真正要新建的是「群组输入与治理 schema、有向 pair card、群体分布/覆盖/friction_cut、股东会 coalition 数学、CL3 候选组合门控、群组证据与报告」。
- 动工顺序必须是：**公共原语修复与 golden digest 锁定 → 群组模型/个体/两两 → 治理沙盘 → 群体涌现/敏感性 → 报告与前端**。不要先把 `analyze_partnership` 改成多人入口再补规则，否则会把双人 G1—G4、D6—D8、V 封顶和枚举 `structure` 全部带进群组，造成最难回滚的语义污染。

## 实现回填（M0）

- 实际入口：`partner_engine.group_engine.analyze_group_partnership(raw)`；群组规则 `group-0.1.0`。
- 实际签名：`group_capability(capability, members, project_type="P1")`；`project_type` 由输入透传并校验，输出 `project_name`；score 限 1—5 整数。
- `d1_pair(a, b, *, neutral_separate=False)`：旧双人默认保持历史口径；群组调用 `neutral_separate=True`，中性单列不并入忌神。
- 治理：`veto_members` 与成员 `reality.veto_topics` 合并；`decision_rules[].veto_topics` 非空拒绝；`quorum_bp` 仅 0、弃权仅 `exclude`；`threshold_num/den` 要求 `0 < num <= den`。
- 输入留档：`governance_notes` 可选字符串，进入 `meta.governance_notes` 与 L4 报告，不参与命盘或治理计算；CL3 直接门控 `pillars` / `jishen`，不稳定即置空。
- 实现口径与测试以 `docs/group_mode_design.md` 和 `tests/test_group.py` 为准（当前 40 条群组测试，全量 265 passed）。
