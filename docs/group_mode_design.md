# 多合伙人群组模式 M0 技术设计（实现版）

- 状态：M0 已实现并进入回归（`group-0.1.0`）
- 对应方案：`docs/multi_partner_research.md`、用户上传《多合伙人八字分析：调研评审与技术设计 v1.0》
- 接口评审：`docs/multi_partner_interface_review_v1.md`
- 代码基线：`partner_engine 0.7.8`；群组独立入口与独立规则版本，不改写旧双人输出

## 1. 定位与不可越过的边界

群组模式回答的是 N≥3 商业合伙人之间的**传统命理关系假设 + 现实治理结构推演**，不是科学验证的商业成功概率，也不是人员测评。

三条硬边界：

1. **命理层 ≠ 现实层**：个体命盘、双人十神/五行关系、跨盘三支共现、十神功能画像只作为关系假设与访谈问题；商业决策必须回到履历、作品、试岗、合同与治理机制。
2. **双人引擎不改造**：`analyze_partnership`、旧 D6—D8、G1—G4 档位、T1—T8 模板、V 否决、旧报告与旧示例均保持原样。群组走独立入口 `analyze_group_partnership(raw)`。
3. **不做伪整体评分**：不输出团队总分、成员排名、淘汰建议、自动 CEO 推荐、合化成功、成败概率；不做“可裁掉/不可替代”的价值判断。

## 2. 五层计算架构

```text
L1 个体命盘（group_individual）
   ↓ 独立画像；中性单列；未知时辰 CL3 候选观测
L2 双人有向网络（group_pairwise）—— 对每对成员计算 A→B 与 B→A
   ↓ 逐元素立场、十神视角、全量柱对关系、原始计数向量
L3 群体结构（group_emergence / branch_patterns）
   ↓ 五行分布、十神画像、六向候选覆盖、跨盘三支共现候选、摩擦网络
L4 股东会治理（coalition）
   ↓ 整数基点 + Fraction 精确门槛；MWC / 阻断联盟 / 否决玩家 / 僵局
L5 现实能力与敏感性（group_capability / group_sensitivity）
   ↓ 逐项能力证据状态、留一结构变化、门槛边界
证据账本（group_evidence）→ JSON + Markdown（group_report）→ digest
```

贯穿项：CL 可信度、规则版本 `group-0.1.0`、输入摘要 digest、隐私快照、输出边界声明。

## 3. 输入契约（`group-0.1`）

入口：`partner_engine.group_engine.analyze_group_partnership(raw) -> dict`。校验错误返回结构化拒出（`ok=false`、`status=拒出报告`、`code`、`reason`），不抛未捕获异常。

### 3.1 基本信息

- `mode`：缺省或 `business_group`；其他值 `GROUP_INPUT` 拒绝；
- `members`：数组，3—8 人；`id` 必填且唯一；`name` 缺省用 `id`；重复 id 拒绝；
- `project_type`：缺省 `P1`；须为 `K_WEIGHTS` 支持的项目类型（如 P1/P3），非法值 `GROUP_INPUT` 拒绝；透传到 L5 能力矩阵；
- `as_of_year`：1900—2200 的整数，缺省 2026；仅作输入记录与排盘基准，不做大运；越界/非法类型 `GROUP_INPUT` 拒绝；
- `consent.birth_data_authorized`：显式 false-like（`false/0/off/no/n/否`）直接拒出；出现但无法解析为布尔值也拒出；缺省仅在输入提醒中告警，不假装已授权；
- `governance_notes`：可选字符串协议备注；归一化后保留在 `meta.governance_notes` 并进入 L4 报告，不参与命理或治理计算；非字符串拒出；
- `schema_version`：输入可带，归一化后固定为 `group-0.1`。

### 3.2 出生信息

兼容两种写法，统一成 `build_chart` 可读结构：

- v1.0 风格：`date: "YYYY-MM-DD"`、`time: "HH:MM"`（可带秒）、`timezone`、`city`；
- 既有风格：`y/m/d`、`h`、`minute`、`city`。

约束：

- 日期、时、分严格整数解析（拒绝 bool / 非整数 / 非数字字符串），非法日期由排盘层 CL4 拒出；
- `timezone` 缺省按 `Asia/Shanghai` 并记 `timezone_assumed=true`，同时在输入提醒与 L1 出生列标注；M0 仅接受中国标准时（`Asia/Shanghai` / `UTC+8` / 北京时间等写法），其他时区 CL4 拒出，要求调用方先换算；
- `sex` 可缺省，不参与商业治理计算；缺省不因此降 CL；
- 未知时辰（`h` 为空）进入 CL3 候选路径；不计算大运。

### 3.3 现实信息与治理输入

- `reality`：`actual_role`（字符串）、`full_time`（布尔）、`equity_bp`、`voting_bp`、`board_seats`（非负整数）、`veto_topics`（字符串数组）、`verified_skills`（字符串数组）、`capability_note` / `notes`（字符串）等；现实字段不进入命盘算法；类型不符直接 `GROUP_INPUT` 拒绝；
- `equity_bp` / `voting_bp`：0—10000 整数基点；若填写必须全员填写且总和为 10000（100%）；部分填写直接 `GROUP_INPUT` 拒绝；
- `decision_rules`：数组，每条规则：
  - `id`（或 `rule_id`）、`topic`、`body`（M0 仅 `shareholders`）；
  - `weight_source`：`voting_bp` 或 `equity_bp`，并校验全员该字段存在；
  - `threshold_num` / `threshold_den`：正整数且 `0 < num <= den`；`threshold_operator`：`gt`（严格大于）或 `gte`（大于等于）；
  - `quorum_bp`：M0 必须为 0 或缺省；其他值拒绝（不假装支持法定人数）；
  - `abstention_policy`：M0 仅 `exclude`（未投赞成不计入赞成联盟）；其他值拒绝；
  - `veto_members`：显式否决成员 ID 列表；与成员 `reality.veto_topics` 合并（议题名精确匹配，或成员写 `"*"`）；
  - `decision_rules[].veto_topics` 语义不明，M0 非空直接拒绝，提示改用 `veto_members` 或成员 `reality.veto_topics`；
- `capability`：可在顶层 `{member_id: {能力项: {score, evidence}}}`，也可在成员 `reality.capability`；同一成员两处同时提供则拒绝；`score` 须为 1—5 的整数（允许字符串整数 / 整值浮点），越界、布尔、非有限数（NaN/Infinity）、小数直接 `GROUP_INPUT` 拒绝；缺省/空值视为未填；
- `board_seats`：仅记录展示，不计算董事会表决；出现时给出输入告警。

## 4. L1 个体命盘（`group_individual.py`）

- `build_member_chart(member, as_of_year)`：调用 `build_chart(..., skip_dayun=True, require_sex=False)`；
- `profile_from_chart` 输出：四柱、日主/日主五行、`yongshen`、`neutral`、`jishen_excluding_neutral`（中性单列）、`primary_wuxings`、旺衰标签、十神占比、逐元素立场 `element_stance`、逐元素供给 `element_supply`、六向分数与等级、CL 与原因；
- **不输出**旧双人 `l1_labels`（如“不宜作股权合伙人/法人”等门槛标签）；
- 不做大运、流年、双人维度分数；
- 立场函数 `chart_element_stance`：喜用优先 → 中性 → 忌神 → 未列；保留旧 `chart.jishen`（disliked ∪ neutral）字段但不用于群组新口径。

## 5. L2 双人有向网络（`group_pairwise.py`）

对每对成员 `i < j` 构造 pair card，固定排序键 `pair_key = "A~B"`：

- **有向**：
  - `i_to_j` / `j_to_i` 分别计算；
  - `ten_god_view(source, target)`：以 source 日主为参照，计算 target 日主天干与可见天干的十神及五类；
  - `element_support`：复用 `element_contributions(source, target)` 的逐元素净贡献（含中性口径明细）；
  - `day_branch_net_to_target`：沿用旧 D5 的 `s_AB` / `s_BA` 符号，但明确注为“日支关系象义观察”，**不称商业核心利益宫**；
- **对称字段**：D1 日主关系（群组调用 `d1_pair(..., neutral_separate=True)`：相克时中性单列、不并入忌神；旧双人默认行为不变）、D2 十神权力五型（仅象征义，不是现实治理权力）、D5、D9a 六向互补、映射说明；
- **关系明细**：对全部柱对枚举 `stem_relation_types` 与 `branch_relation_types(..., same_chart=False)`，不折叠优先级、保留叠加关系；跨成员同支不判自刑；子卯刑/局部刑留在 pair 层；时柱相关与去时柱明细分列；
- **原始计数向量**：`vectors` 与 `vectors_non_hour` 统计 `tension_counts / complement_counts / neutral_counts`，仅为关系条数，不加权、不校准、不解释为冲突概率；
- **保留历史参考**：`legacy_d3_reference` 仅作对照，不进入群组主结论；不暴露 D4 折叠分，不调用 D6—D8。

## 6. L3 群体结构（`group_emergence.py` / `branch_patterns.py`）

### 6.1 五行分布

每个成员按 `chart_char_weights` 归一化为五行供给占比；按五行输出：

- `member_supply` 逐人明细、`supply_min/max/spread`、辅助均值 `supply_mean_aux`；
- `member_stance` 与 `stance_members`：喜用 / 中性 / 忌神 / 未列四态；
- 说明：五行不是可转移资源；均值不替代分布；不合成单一互补分。

### 6.2 十神功能画像

将成员十神占比按五类聚合（比劫 / 食伤 / 财 / 官杀 / 印），给出每人主导大类与访谈假设；每条假设附禁用推断（如“官杀高 ≠ 天生适合 CEO”）。

### 6.3 六向候选覆盖

对六个方向，逐人取强/中间/弱/未知，按以下规则定状态：

| 状态 | 判定 |
|---|---|
| `multi_source` | 至少 2 人强信号 |
| `single_source` | 恰好 1 人强信号 |
| `gap` | 无强信号，且全员弱 |
| `mixed_or_unverified` | 其余（无强信号但非全员弱，或含未知） |

所有方向的 `reality_evidence_status` 固定为“未核验”，`current_owner` / `backup` 不自动填写，提示结合 L5 人工核验。

### 6.4 跨盘三支共现候选

- 扫描三合四组、三会四组、三刑两组（寅巳申、丑未戌）；要求三支在原局中齐全；
- 仅保留涉及至少 2 名成员的候选（`cross_person=True`）；单人原局成局不进入群组主结构；
- 输出 `pattern_kind / pattern_code / element / branches / contributors / members / member_stances`；
- `transformation="未判"`、`evidence_grade="low"`、标签写明“跨盘三支共现（三合/三会/三刑候选）”；不进任何分数；
- 未知时辰成员的时柱不参与跨盘候选（不猜时柱）；
- 跨成员同支不算自刑；自刑留在同盘规则，子卯刑留在双人 pair。

### 6.5 摩擦网络

- 汇总每对成员原始张力/互补计数，输出边列表、`total_tension`、`tension_density`、`incident_tension`；
- `friction_cut`：固定首位成员在左侧，穷举其余成员二分（消除镜像），最小化 `cross - within`（依次按 cross 与成员顺序打破并列）；
- 明确标注 `threshold_status="uncalibrated_exploratory"`：只是探索性工程指标，不是经验证的组织学断层线，不出高中低冲突结论。

## 7. L4 股东会治理沙盘（`coalition.py`）

M0 精确枚举所有非空子集（N≤8，2^N−1 ≤ 255），`Fraction` 精确比较比例，整数基点权重。

定义（设总权重 `T=10000`，显式/成员议题否决集合 `V`）：

- **获胜联盟**：`S ⊇ V` 且 `sum(w_i, i∈S)/T > 门槛`（`gt`）或 `≥ 门槛`（`gte`）；
- **最小获胜联盟 MWC**：获胜且去掉任一成员后不再获胜；
- **阻断联盟**：其补集不能获胜；**最小阻断联盟**：阻断且所有真子集均不阻断（仍按非空子集枚举）；
- **结构性否决玩家**：去掉该成员后的全体联盟不能获胜（等价于出现在所有获胜联盟中；显式否决权亦由此吸收）；
- **僵局 `deadlock`**：不存在任何获胜联盟；
- **需全员一致 `effective_unanimity`**：非僵局、MWC 唯一且等于全体成员。

输出还含：全部获胜/阻断联盟、MWC/阻断成员计数、模型说明与 `power_indices`（M0 明确 `not_implemented_M0`，不输出 Banzhaf / Shapley–Shubik）。董事会、类别股、关联回避、弃权、法定人数均不在 M0。

**关键样例（已由穷举与随机暴力测试覆盖）：**

| 权重与门槛 | MWC | 最小阻断联盟 | 否决玩家 | 其他 |
|---|---|---|---|---|
| 40/30/30，≥2/3 | `{A,B}`, `{A,C}` | `{A}`, `{B,C}` | A | 无显式否决时同样 |
| 40/30/30，>1/2 | `{A,B}`, `{A,C}`, `{B,C}` | `{A,B}`, `{A,C}`, `{B,C}`（补集不超过 1/2） | 无 | 任意两人可过 |
| 50/50，>1/2 | `{A,B}` | `{A}`, `{B}` | A、B | `effective_unanimity=true`, `deadlock=false` |
| 60/20/20，>1/2 | `{A}` | `{A}` | A | `B,C` 合计 40% 无法单独通过，A 缺席即不能获胜；`deadlock=false` |
| 3334/3333/3333，≥2/3 | `{A,B}`, `{A,C}` | `{A}`, `{B,C}` | A | 因为 `3334+3333=6667/10000 > 2/3`，任意含 A 的两人联盟可过 |

> 所有结果均由 `Fraction` 精确比较与全子集穷举得出；`test_coalition_key_scenarios_and_exact_threshold`、`test_coalition_matches_bruteforce_random` 锁定。若需 3 人等权且必须全员一致，应使用更高门槛（例如 `threshold_num=67, threshold_den=100`）而非约化小数。

**门槛边界与留一模拟**：`leave_one_out` 移除成员时保持其权重不重分配、门槛不变、显式否决同时移除、原总权重 `T` 不变，输出剩余规则的获胜联盟数、MWC、否决玩家、是否由非僵局变为僵局；只提示备份缺口，不判断成员价值。

## 8. L5 能力矩阵与留一敏感性

### 8.1 能力矩阵（`group_capability.py`）

- 复用 `K_ITEMS` 与 `K_WEIGHTS`，项目类型由输入 `project_type` 透传（缺省 P1；引擎层已校验，helper 直调非法值回落 P1）；输出 `project_type` 与 `project_name`；
- 只列该类型权重大于 0 的能力项；逐项逐人输出 `score`、`evidence_present`、状态；
- 状态规则：
  - `score ≥ 4` 且有证据 → `已核验`；
  - `score ≥ 4` 无证据 → `证据不足`；
  - `score == 3` → `中间`；
  - `score ≤ 2` → `较弱`；
  - 未填 → `未填`；
- 项目级仅给覆盖提示（多点已核验/单点已核验/仅中间分/评分高但证据不足/未填/无人已核验）；**不出 K 等级、覆盖率总评、群体能力总分**。

### 8.2 留一敏感性（`group_sensitivity.py`）

对每个成员移除后重算：

- 六向覆盖变化：原有单人强源变为 gap 的 `sole_source_dependencies`、新增 gap、multi→single；
- 失去的跨盘三支候选（按剩余成员是否仍覆盖全部三支且仍跨至少两人判断，冗余成员不误报全部丢失）；
- 重算剩余 pair 的摩擦网络与 `friction_cut`（CL3 时用 `basis="non_hour"`）；
- 治理规则退出模拟与僵局变化；
- 门槛边界：`min_winning_ratio`、`max_losing_ratio`、获胜/未获胜子集数量（`Fraction` 分子/分母与 6 位小数）。

不模拟股权回购、转让、重新分配或章程修订。

## 9. CL3 候选门控与超限降级

- 候选时辰由 `candidate_hours_for(member)` 提供，不硬编码候选数量；组合数为各未知时辰成员**实际可排盘**候选数的笛卡尔积（个别候选排盘失败不误判超限）；
- `GROUP_CL3_COMBO_LIMIT = 500`：
  - **超限**：返回 `evaluation_status="CL3_over_limit_partial"`；仅运行非时辰依赖规则（治理沙盘、能力矩阵、已知成员已排盘基础信息）；未知时辰成员保留规范化出生信息与已知三柱文本（报告显示「CL3 超限：时辰相关个体排盘未完成评估；已知三柱 …」）；`pairs=[]`、`pairs_status="not_evaluated"`、`emergence.status="not_evaluated"`、`sensitivity.status="not_evaluated"`；证据账本记录降级；
  - **未超限**：枚举全部候选组合，比较每个字段/分项在所有组合下的取值；
    - 成员画像：全候选一致的字段保留，不稳定字段置 `null` 并记 `stable_fields / unstable_fields`；提供去重后的候选观测（不是平均）；
    - 双人卡片：逐字段比较，不稳定字段置 `null`（嵌套 `symmetric` 下对应字段置 null），不稳定的 top-level 置 null；D9a 整字段（含内部逐人 `A/B` 六向分数与等级）与 `legacy_d3_reference` 一并纳入稳定性比较，避免聚合稳定但嵌套不稳定值残留；保留 `relations_non_hour` / `vectors_non_hour` 作为提示；
    - 群体涌现：`element_profile / ten_god_profile / role_coverage / branch_patterns / friction` 逐分项比较，不一致则整项置 `null` 并标 `unstable_not_evaluated`；
    - 留一敏感性：任一候选组合结果不一致则整体 `not_evaluated`，但门槛边界（不依赖时辰）仍保留；
    - 跨盘三支候选始终排除未知时辰成员的时柱；
    - `cl3` 字段记录 `evaluated`、`combo_count`、`combo_limit`、未知成员候选时辰、`unstable_sections`、`unstable_fields`、分项状态与策略说明。

## 10. 证据账本与隐私

- `group_evidence.build_group_evidence_ledger(result)` 为每个成员、每对、群体五行/十神/覆盖/跨盘候选/摩擦、每条治理规则、能力/敏感性/CL3 门限生成行；
- 每行字段：`id / claim_id / claim_text / claim / kind / rule_id / rule_version / input_snapshot / four{panmian,rule,interpretation,advice} / evidence / impact / calc_version`；
- `input_snapshot` 只含 `as_of_year / group_rule_version / group_digest / member_ids / cl`，不重复存出生原文；
- `meta.input_snapshot` 也只含成员 ID、人数、未知时辰成员、`consent`（仅保留 `birth_data_authorized` 布尔）与说明；不存出生日期/城市；
- `digest_sha256` 对去掉 digest 字段的完整结果做稳定 JSON 哈希；同输入同版本可复现；成员按 id 排序保证排列不变性；
- Markdown 报告渲染为确定性文本（无时间戳），报告摘要 digest 独立计算并随输出返回。

## 11. 模块与公共原语对应

| 模块 | 职责 | 备注 |
|---|---|---|
| `group_models.py` | 输入归一/校验/摘要 | 错误码 `GROUP_INPUT` / `CL4` |
| `group_individual.py` | L1 个体画像 | `require_sex=False`, `skip_dayun=True` |
| `group_pairwise.py` | L2 有向双人 | 复用 D1/D2/D5/D9a 与逐元素立场 |
| `branch_patterns.py` | 跨盘三支扫描 | 三合/三会/三刑候选，跨人过滤 |
| `group_emergence.py` | L3 群体结构 | 五行/十神/覆盖/摩擦 |
| `coalition.py` | L4 精确联盟 | MWC/阻断/否决/僵局/需全员 |
| `group_capability.py` | L5 能力矩阵 | 无 K 等级/总分 |
| `group_sensitivity.py` | 留一敏感性 | 单点/备份缺口 |
| `group_evidence.py` | 证据账本 | 隐私安全快照 |
| `group_engine.py` | 编排与 CL3 门控 | `analyze_group_partnership` |
| `group_report.py` | 9 章 Markdown | 无总分/排名/成败概率 |
| `cli.py` | `group` 子命令 | 复用 `--input/--out-json/--out-md` |

公共原语兼容改造（旧行为默认不变）：`ten_gods.branch_relation(..., same_chart=True)` / `branch_relation_types` / `stem_relation_types`；`dimensions_c.d1_pair(..., neutral_separate=False)` / `chart_element_stance / chart_char_weights / element_contributions`；`bazi_adapter.candidate_hours_for` 与 `build_chart(..., require_sex=True)`；`capability.parse_capability_score / parse_capability_evidence`（分数解析拒绝布尔与非有限数）。

## 12. 测试与验收

- `tests/test_group.py` 41 条：旧基线不变、示例确定性与报告、输入排列不变、拒绝分支、无治理/无能力降级、能力状态与无总分、跨成员同支不自刑、全量关系枚举、中性不并入忌神（含群组 D1 中性单列）、A/B 有向不合并、跨盘候选排除单人原局、三合/三会集成、联盟关键场景与随机暴力对拍、显式否决与议题否决、留一退出僵局与冗余跨盘候选保留、账本结构与隐私、CL3 三未知时辰、单未知时辰已知对稳定、超限部分评估与报告三柱/日期显示、D9a 嵌套门控、输入/能力极值校验、现实字段类型校验、治理备注保留与 CL3 直接字段门控、行为倾向假设边界与 CL3 门控、辅助函数直测；
- 全量 **268 passed**（旧 227 + 群组 41）；
- 旧双人样例输出与 digest 逐字节不变；群组示例：
  - 输入：`examples/sample_group_input.json`（3 人 / CL2 / P1 / 2 条规则 / 17 条证据）；
  - 输出：`examples/sample_group_output.json`（digest `e971a00696a813b6049087c2c3cf2355cd23b0f92eb71b6a73bc6cff58584029`）、`examples/sample_group_report.md`；
  - 命令：`PYTHONPATH=vendor/bazixiyong:. python3 -m partner_engine.cli group --input examples/sample_group_input.json --out-json examples/sample_group_output.json --out-md examples/sample_group_report.md`。

## 13. 不在 M0 范围（M1 及以后）

- 董事会/独立董事/观察员席位模型、类别股、关联回避、三态投票（赞成/反对/弃权）、法定人数；
- Banzhaf / Shapley–Shubik 权力指数；
- 三人及以上超边结构、子群/联盟聚类（当前仅做跨盘候选与探索性 friction cut）；
- 群组时间轴（大运/流年）与婚恋/角色群组化；
- 前端群组入口与网页构建（当前只提供 Python 引擎、CLI、报告与示例）；
- 群组维度参数的样本校准与统计验证。

> 本文件是 M0 实现口径；任何超出上表的算法能力都不得在报告或文案中暗示已支持。

## 14. 本轮自查优化（M0 代码审查回填）

1. **补齐 `project_type` 透传与校验**：此前输入即使提供 `project_type` 也总按 P1 计算能力矩阵；现已归一化到输入 digest、校验合法值、透传至 L5，并输出 `project_name`。
2. **收紧授权与输入校验**：`consent.birth_data_authorized` 的 `0/off/否` 等 false-like 值与不可解析值均拒出；`as_of_year` 限 1900—2200；能力分限 1—5 整数并拒绝 NaN/Infinity/布尔/越界，修复 `parse_capability_score` 对非有限数抛异常的问题；缺省时区给出提醒。
3. **消除 CL3 嵌套不稳定值残留**：D9a 稳定性比较覆盖内部逐人 `A/B` 六向分数/等级，`legacy_d3_reference` 也纳入比较；超限分支补全未知时辰成员的规范化出生信息，报告不再出现 `None-None-None`。
4. **修正留一敏感性误报**：移除某成员时，若其余成员仍覆盖三支且仍跨至少两人，跨盘候选不再被误报为丢失。
5. **统一群组 D1 中性口径**：新增 `d1_pair(..., neutral_separate=True)`，群组相克评分不再把中性并入忌神，旧双人默认路径与 digest 保持不变。
6. **报告细节与确定性**：L2 双人小节按 3.1/3.2/3.3 顺序编号；L1 日期补零并展示时区缺省提示；能力矩阵显示项目类型中文名；隐私快照仅保留授权布尔；嵌套 dict 统一用排序键文本输出，保证内存结果与 JSON 落盘回读后的报告逐字一致。
7. **治理备注保留**：`governance_notes` 此前仅进入输入摘要、未在结果中留档；现归一化到 `meta.governance_notes`，L4 报告展示，且不进入命盘或治理权重计算；非字符串输入拒出。
8. **CL3 直接字段门控**：稳定性快照补入 `pillars` 与 `jishen`；CL3 不再由 `pillars_text` / 派生喜忌字段间接放行详细四柱与旧忌神列表，不稳定即置空。
9. **现实字段类型加固**：`actual_role` / `capability_note` / `notes` 必须为字符串，`verified_skills` 必须为字符串数组，`full_time` 必须可解析为布尔；非法对象不再被静默 `str()` 改写。
10. **回归覆盖**：新增治理备注保留/非法类型、现实字段类型校验、CL3 直接字段门控测试；全量 **265 passed**，旧双人 digest `4289c39817d8…` 不变。
11. **能力证据与项目名收紧**：`evidence` 只接受字符串，空白按未提供；非 `K_ITEMS` 能力项拒出，避免隐藏/拼写错误项被静默忽略。
12. **董事会席位边界提示**：`board_seats` 仅记录展示，M0 不计算董事会表决；输入提醒明确标注，不把席位字段误读为董事会沙盘。
13. **CL3 超限防日主泄漏**：超限分支不再输出单一候选时辰的日主/日主五行；未知时辰成员只保留已知三柱与候选集合。
14. **三轮回归**：`tests/test_group.py` 40 条，全量 **265 passed**；旧双人 digest `4289c39817d8…` 不变，群组示例 digest `05425052529c…`。
