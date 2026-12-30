# partner_engine · 合伙合盘与婚恋关系观察引擎

**把关系里“说不清的感觉”，拆成可解释、可追溯、可复算、可核验的结构信号。**

![version](https://img.shields.io/badge/version-0.8.2-2563eb)
![group](https://img.shields.io/badge/group--M0-3%E2%80%948%20partners-0ea5e9)
![marriage](https://img.shields.io/badge/marriage--2.1-spec%20v1.5-7c3aed)
![python](https://img.shields.io/badge/Python-3.10%2B-0f766e)
![tests](https://img.shields.io/badge/tests-295%20passed-16a34a)
![local-first](https://img.shields.io/badge/privacy-local--first-475569)

`partner_engine` 是一套**确定性规则引擎**：以中国传统命理中的干支、十神、旺衰、喜用、大运流年作为结构化语言，叠加现代产品化的治理条款、能力证据、双向视角与不确定性分级，用于观察合伙关系、初识期搭档、职场角色互动与亲密关系。

它不预测成败，不替你做决定，也不把复杂的人压缩成一个分数。

> **定位：命理提风险，条款控风险。**  
> 所有输出只是盘面结构倾向、摩擦线索、互补假设与现实核验问题，不是成功率、不是命运判决，不构成投资、法律、医疗或心理建议。

---

## 目录

- [一、我们为什么做这件事](#一我们为什么做这件事)
- [二、六条设计原则](#二六条设计原则)
- [三、五种模式：从合伙到亲密关系](#三五种模式从合伙到亲密关系)
- [四、算法总览：从出生时间到可追溯结论](#四算法总览从出生时间到可追溯结论)
- [五、完整合伙诊断：结构、治理与风险封顶](#五完整合伙诊断结构治理与风险封顶)
- [六、婚恋合盘 marriage-2.1：五维结构观察](#六婚恋合盘-marriage-21五维结构观察)
- [六·补、多人合伙群组模式 M0：五层计算体系](#六补多人合伙群组模式-m0五层计算体系)
- [七、不确定性、隐私与工程可信度](#七不确定性隐私与工程可信度)
- [八、快速开始](#八快速开始)
- [九、目录结构](#九目录结构)
- [十、文档与版本](#十文档与版本)
- [English Overview](#english-overview)

---

## 一、我们为什么做这件事

市面上的“关系判断”通常落在两个极端：

- 一边是玄学叙事：话很满、结论很重，却缺少边界、证据和可复盘的推理过程；
- 另一边是纯清单工具：有治理条款和能力问卷，却看不见两个人互动里的节奏、吸引、摩擦与能量补给。

`partner_engine` 试图把两者接起来：

1. **把命盘当作结构化假设生成器，而不是判决书。**  
   干支关系、十神结构、旺衰与喜用，提供一套高密度的关系语言：哪里容易共鸣，哪里容易摩擦，什么样的支持方式更容易被接住。  
2. **把结论拆成“盘面 → 规则 → 解释 → 建议 → 核验”。**  
   每一条观察都必须能回到规则 ID、输入快照、证据账本与限制条件；不允许只给一句没有出处的断语。  
3. **把不确定性放在一等内容里。**  
   时辰未知、经度推定、关系类型不详、未来观察未开启、日期非法——每一种不确定都必须显式进入结果，而不是靠默认值假装确定。  
4. **把“接下来做什么”落到现实核验与条款。**  
   盘面只负责提出假设和风险提示；真正的决定，要靠现实履历、资金与资源证明、沟通实验、责任边界和书面条款来确认。

一句话：

> **盘面负责提问，规则负责暴露结构，证据负责让你复核，现实负责最终验证。**

---

## 二、六条设计原则

### 1. 结构化，不断命

我们不输出“必离婚”“必发财”“天生一对”“克夫克妻”这类确定性断言。婚恋 `marriage-2.1` 以 0—100「合盘倾向分」作初期筛选参考，角色 A / B 类均以 0—100「互动倾向分」作关系级盘面初筛参考（透明权重、不设 A/B/C 档）；两者都必须同时给出结构线索、行动与相处建议及现实核验问题，避免单一分数替代结构解释。B 类亦展示个人喜用 / 忌神，但不生成个人画像、不排名或做人员选择评价。

评分在适合它的场景里保留（例如完整合伙诊断的 G1—G4 档位、初筛的双人倾向分、婚恋双人的合盘倾向分），但必须同时满足三个条件：

- 有公开的权重、阈值和规则登记；
- 有解释链条与证据账本；
- 明确它不是成功率、不是个人评级、不用于排名淘汰。

### 2. 双向视角，不贴标签

关系不是“一个人好、一个人差”。引擎对方向性维度分别计算：

- A 在关系中的体验与贡献；
- B 在关系中的体验与贡献；
- 两者差异形成不对称度，超过阈值时在报告中主动提示，但**不改变档位**。

婚恋 `couple` 模式展示 0—100「合盘倾向分」作为初期筛选与横向比较参考（不设 A/B/C 档，不是成功率）；婚恋 `self` 模式只做“我的婚姻底色”，不评价对方、不出总分。

### 3. 不确定性必须显式分级

引擎对输入质量使用 CL1—CL4 四级口径：

| 级别 | 含义 | 典型场景 | 输出策略 |
|---|---|---|---|
| **CL1** | 输入完整 | 公历/农历、日期、时辰、分钟、精确经度齐全 | 完整计算 |
| **CL2** | 存在推定或缺失但可降级 | 只填出生城市（城市中心经度）、只填省份（省会粗校正）、分钟不详、性别缺失但非股权关系 | 继续计算，显式标注降级原因 |
| **CL3** | 关键字段缺失，只能给出稳定线索 | 出生时辰未知 | 不伪造时柱、不取平均、不输出受影响维度分值；只输出不依赖时辰的稳定关系与定性线索 |
| **CL4** | 无法诚实评估，拒出报告 | 缺出生日期、非法日期、非法时辰/分钟、非法基准年等 | 返回中文拒出原因与可修复提示 |

**CL3 的核心处理：**

- 不把候选时辰（辰/午/戌）混进结果里“算平均”；
- 用静态依赖门控（fail-closed）：读取时柱、完整喜用或大运的规则在 CL3 一律关闭；
- 对全部公开结构字段做 12 时辰不变性回归；
- 补时辰后通过 `previous_result` 输出 `kept / added / changed / removed` 差异报告，而不是悄悄改口。

### 4. 证据可追溯

每个结果都尽量回答四个问题：

1. **盘面是什么**（输入快照、四柱、十神、旺衰、喜用）；
2. **触发了什么规则**（规则 ID、版本、参数、公式）；
3. **为什么这样解释**（自然语言解释与限制）；
4. **接下来怎么核验**（现实核验清单、条款清单、沟通问题）。

婚恋与角色模式使用 v2 依据账本，条目包含 `layer / claim_type / certainty_scope / limitations / contradicting_signals / evidence_status / validation_level / source_signal_ids / hour_dependency` 等字段，并标注 `rule_only_not_empirical`：**规则可追溯不等于经验已被实证验证**。

### 5. 可复算、可审计

- 同一输入、同一版本 → 同一输出，`sort_keys` 序列化后逐字节稳定；
- 结果包含 `input_digest_sha256`、`digest_sha256` 与完整 `input_snapshot`；
- 规则、参数集中登记在 `constants.py` 与 `marriage_profiles.py`；
- 没有隐式调用大模型“自由发挥”，算法结果在离线环境可复现；
- 权重敏感性审计以固定随机种子样本验证：`marriage-2.1` 的 A/B/C 三套权重方案 Spearman 秩相关均 ≥ 0.979，50 分界翻转率 ≤ 4.4%，单维平均贡献最高 28.45%（建议门槛 ≤ 45%）。

### 6. 隐私优先与边界伦理

- **本地优先**：单文件网页版通过 Pyodide 在浏览器本地运行，不需要后端服务，出生数据不上传；
- **PWA 轻量入口**：提供 manifest、桌面图标、maskable 图标与本地 Service Worker，可添加到手机桌面；SW 只缓存应用外壳与图标，不缓存出生记录，Pyodide/PDF 等 CDN 运行时暂不纳入全量离线包；
- **最少信息导出**：可隐藏姓名、出生日期与城市，删除现实备注，仅保留观察所需结构；`.md` / `.json` / PDF 导出遵循同一匿名化勾选；
- **现实备注隔离**：用户填写的现实背景只作展示/核验记录，不参与命理调分；
- **私密报告直接表述**：报告由使用者本人查看时，可直接指出谁补谁、谁耗谁、分权/分利/分工缺口与结构张力，不为对方情面使用缓冲词；行为倾向只作为待核验的命理线索，不直接定人品、信用、现实能力或可靠性，不出单人排名、淘汰建议或成败概率；
- **关系观察卡**只提供对话问题，不替用户下关系结论；
- 婚恋报告内置禁用词扫描（如克夫克妻、二婚命、必离婚、出轨、法事化解等），避免恐吓式表达。

---

## 三、五种模式：从合伙到亲密关系

| 模式 | 面向场景 | 核心输出 | 评分与档位 | CLI / 入口 |
|---|---|---|---|---|
| **完整合伙诊断** | 已有合作意向或正在合伙，愿意补充结构、治理、能力与时间轴信息 | 开头「诊断速览」Hero（G 档位 + C/R 双量表与参考分位 + 六向雷达 + 优先动作）、五维结构、C/R/K/V/P/G 计算链、未来三年压力日历、双视角六类对比、15 行四类证据账本、13 章 Markdown 报告 | 输出 G1—G4 档位与完整封顶解释；三轴不可通约，不是成功率 | `analyze` / `engine.analyze_partnership` |
| **初识期八字初筛** | 刚认识潜在搭档、同时比较多个备选，只需要轻量盘面预览 | 月令协作底盘、单人盘行为倾向假设、未来 3 年大运流年窗口、六向雷达、对称亮点、参考分位水位、10 章轻量报告 | 输出双人盘面倾向分（0—100）与 A/B/C 行动提示；不输出个人分、不排名 | `intro` / `intro.analyze_intro` |
| **角色化关系观察** | 平级 / 领导 / 导师 / 下属 / 保姆育儿嫂等具体角色互动 | A 类：互动倾向分（结论先行 Hero + 参考分位）、双方喜用 / 共同喜用与双向补给 / 消耗、对称亮点、双向线索、行为倾向假设、证据状态、行动与相处建议、核验清单；B 类：互动倾向分 Hero（含参考分位）+ 双方喜用 / 忌神供需 + 关系级线索重点 + 行动与相处建议 + 核验清单，不生成个人画像、不评价候选人 | A / B 类均展示 0—100「互动倾向分」（D1 20% + D3 25% + 月令 25% + D4 15% + 流年窗口 15%）作关系级初筛参考，不设 A/B/C 档、不排名；CL3 与未授权不出分；B 类亦展示个人喜用 / 忌神、不生成个人画像；所有角色均给行动与相处建议；不作人员选择结论 | `role` / `role_engine.analyze_role` |
| **婚恋合盘 / 我的婚姻底色** | 双人合盘（`couple`）或单人自我观察（`self`） | 合盘倾向分（双人，含参考分位）、五维结构观察、双方/单人相处倾向假设、关系观察卡、未来 5 年关系议题观察、证据账本；`self` 看夫妻宫十神、十神结构、伴侣星线索与个人议题 | 双人展示 0—100「合盘倾向分」作初筛比较，**不设 A/B/C 档**，不是成功率；`self` 无总分、不排名；行为线索不判定人品、忠诚度、能力或可靠性 | `marriage` / `marriage_engine.analyze_marriage` |
| **多人合伙（群组 M0）** | 3 人及以上商业合伙人，需要看有向关系、群体结构、角色覆盖与股东会治理 | L1 个体（含行为倾向假设）/ L2 双人有向 / L3 群体涌现 / L4 股东会联盟沙盘 / L5 现实能力与留一敏感性；CL3 候选门控；证据账本与 Markdown 报告 | **不输出团队总分、成员排名、淘汰建议、自动 CEO 推荐或成败概率**；引擎支持 3—8 人，产品 M0 建议 3—5 人 | `group` / `group_engine.analyze_group_partnership` |

> 所有模式共享同一套排盘、旺衰、喜用与置信度底座：`bazi_core`（vendored，固定 upstream commit）+ `lunar_python` 大运推算。群组 M0 使用独立入口与独立规则版本 `group-0.1.0`；双人引擎版本号仍为 `0.8.2`，各模式结果 digest 由自身规则与公开字段决定。

---

## 四、算法总览：从出生时间到可追溯结论

```text
出生信息（公历/农历、闰月、城市/经度、时辰、分钟、时制）
        │
        ▼
输入归一化与严格校验 ── 非法日期/时辰/参数 ──► CL4 拒出（中文原因）
        │
        ▼
排盘适配（bazi_core + lunar_python）
  ├─ 四柱、藏干、十神、旺衰、喜用/忌神、大运
  ├─ 真太阳时与民用时校正、城市/省会经度推定
  └─ CL1 / CL2 / CL3 分级
        │
        ▼
模式维度计算
  ├─ 完整合伙：D1–D9a（C）+ D6–D8（R）+ 结构/治理/能力/约束/时间轴
  ├─ 初筛：月令底盘 + 单人画像 + 3 年窗口 + 双人倾向分
  ├─ 角色观察：分角色维度（内部计算）+ 双向线索 + 现实核验
  └─ 婚恋 marriage-2.1：五维结构 + 相处倾向假设 + 关系观察卡 + 可选未来 5 年活跃度
        │
        ▼
规则与参数登记（rule_registry / param_registry）
        │
        ▼
证据账本（盘面 / 规则 / 解释 / 建议 + 限制与反向信号）
        │
        ▼
报告渲染（Markdown）+ 结构化 JSON + digest + 最少信息导出
```

### 1. 命理底座：固定上游、只做适配

- 排盘、旺衰、格局、调候、喜用直接复用 [`bazixiyong`](https://github.com/george351419-sys/bazixiyong) 的 `bazi_core`，固定 commit `25c165490491f072d651b139e4f585db4ab09091`；
- `lunar_python==1.4.9` 负责农历转换与大运推排；
- 本仓库的 `bazi_adapter.py` 只做三件事：输入翻译、输出归一、置信度标注；
- 对非法输入做严格校验：拒绝布尔值冒充整数、非整数浮点、非数字字符串、不存在的公历日期与农历闰月，避免上游静默归一造成“算错但看不出来”。

### 2. 输入歧义如何处理

| 场景 | 处理 |
|---|---|
| 只填出生城市 | 使用城市中心经度做真太阳时校正，降为 CL2 并记录推定来源 |
| 只填省份 | 使用省会经度粗校正，降为 CL2 |
| 经度、城市、省份都未填 | 不进行经度校正，按默认时区处理，标 CL2 |
| 分钟不详 | 按 0 分参与排盘但记录缺失，标 CL2 |
| 时辰未知 | 进入 CL3：只输出不依赖时柱的稳定关系，不伪造时柱 |
| 性别缺失 | 不推大运；若股权关系成立则 CL4 拒出；否则占位排盘并标 CL2 |
| 关系类型未填 | 婚恋默认 `unspecified`（不限定），不默认推异性，不默认启用传统配偶星 |
| 未来议题观察未开启 | 婚恋规格 §7.1：不计算流年支与换大运信号，不输出未来活跃度 |

---

## 五、完整合伙诊断：结构、治理与风险封顶

完整合伙诊断以《合伙合盘系统 PRD 与规则引擎规格 v1.7》为开发依据，围绕两条主线：

- **C 维（合作结构）**：两人是否“合得来、补得上”；
- **R 维（利益风险）**：分配、权力、退出、治理是否有条款兜底。

### 1. 权重结构

**C 六维基准权重（和 = 100%）：**

| 维度 | 权重 | 说明 |
|---|---:|---|
| D1 日主关系 | 10% | 同气、相生、相克；被克方喜忌决定约束是否“成器” |
| D2 十神权力结构 | 16% | 共生、金字塔、依附、散沙、双头五型 |
| D3 五行供需 | 30% | bazixiyong 成熟喜用 + 气候能量；先看目标方喜用，再看对方在该组五行上相对 20% 中性基准偏多/偏少 |
| D4 关系互动 | 14% | 合冲刑害、互动模式 |
| D5 日支互补 | 4% | 夫妻/搭档底盘互补 |
| D9a 六向互补 | 26% | 经营、创意、决策、资源、行动、风险六向 |

**R 三维基准权重：**

| 维度 | 权重 | 说明 |
|---|---:|---|
| D6 利益分配 | 40% | 出资、股权、分红、退出与 vesting |
| D7 决策权 | 35% | 共同决策 / 单方主导 / 分域授权 |
| D8 风险缓冲 | 25% | 协议缺位与风险敞口 |

### 2. 计算链与封顶

```text
D1–D9a 加权 → C_weighted
C_weighted − 0.8 × max(0, 50 − D3) → C_pen
clamp(C_pen + P_adj, 0, 100) → C_adj

R_dimensions 加权 → R_final

(C_adj 区间 × R_final 区间) → 基础档位矩阵 G1—G4
→ K 能力封顶 → V 治理/信息封顶 → 最终档位
```

**档位定义：**

- `G1` 建议合伙
- `G2` 有条件合伙
- `G3` 建议调整结构
- `G4` 不建议按当前结构合作

**封顶规则（示例）：**

- `V1` 触犯 → 最高 `G4`；
- `V2 / V5 / V6` 未缓解 → 最高 `G3`；
- `V4` 未补充 / 仅声明 → 最高 `G2`；
- K 能力封顶：`K1` 无、`K2` 至 `G2`、`K3` 至 `G3`、待核验至 `G2`；
- `G` 规则只记账，不直接改档，避免“暗改分”。

### 3. 对称性、时间轴与证据

- **双视角六类对比**：支持 / 消耗 / 角色 / 决策 / 利益 / 长期影响分别按 A、B 两栏展示；
- **不对称度**：方向性维度分别计算 C_a、C_b，`asymmetry = |C_a − C_b|`，超过 25 时在结论卡强制提示，但不改档位；
- **时间轴**：以基准年为起点构造未来三年窗口，叠加流年、大运、计划事件与九态统计，给出合作压力日历；
- **证据账本**：15 行四类证据（盘面 / 规则 / 解释 / 建议），支持按六个类别筛选与展开。

> 完整算法、D 维细节、模板 T1—T8、参数表与自定项清单见 [`docs/spec_v1.7.md`](docs/spec_v1.7.md)、[`docs/prd_v3.3.md`](docs/prd_v3.3.md) 与 [`docs/IMPLEMENTATION_NOTES.md`](docs/IMPLEMENTATION_NOTES.md)。

---

## 六、婚恋合盘 marriage-2.1：五维结构观察

`marriage-2.1`（算法规格 v1.5）是当前仓库的旗舰模式。按最新用户体验口径：

> **双人合盘展示 0—100「合盘倾向分」，用于初期筛选和横向比较；不设 A/B/C 档。**

倾向分复用五维加权 `internal_index`（v2.1 信息量重估：**DAY 20% / SUPPLY 23% / TONE 26% / FRICTION 17% / MONTH_STRUCT 14%**），同时保留：

1. 五维子分、**维度内 5 档分区**与相对强项 / 优先磨合维度，避免单一总分把“高吸引 + 高摩擦”压扁；
2. **总分 7 档分区**（互补偏多 / 偏互补 / 略偏互补 / 中性均衡 / 略偏磨合 / 偏磨合 / 张力偏多）与参考分位 P 档；
3. 关系观察卡（互补线索、待沟通议题、对话问题）与未来 5 年议题观察；
4. 明确的“初筛比较参考”口径：同一对伴侣可以前后复查，不同对象可比较倾向分，但分数不构成排名、淘汰或去留判决，也不是结婚成功率。

JSON 中 `score` 输出 `{label, total, max, band, summary, breakdown, weights, note}`，`score_suppressed: false`；`internal_index` 保留用于审计与敏感性验证。`self` 与 CL3 时辰未知分支仍为 `score: null / score_suppressed: true`，不出总分。

婚恋模式同样挂载 `behavior-0.1` 相处倾向假设：`couple` 在 A/B 双方命盘摘要下分别展示，`self` 在个人命盘摘要下展示。条目只覆盖相处节奏、表达与回应、边界感、承压状态、现实安排与相处方向等待核验线索；不生成个人评分、排名、淘汰建议、成败概率，也不把命理线索包装成人品、忠诚度、现实能力或可靠性证明。CL3 时辰未知分支不挂载相处倾向假设，也不登记 `behavior` 计算版本，避免用占位时柱生成十神占比或承诺类判断。

### 1. 双人 `couple`：五维结构与权重

| 维度 | 权重 | 考察对象 | 是否读喜用/忌神 | 是否依赖时辰 |
|---|---:|---|---|---|
| **DAY 夫妻宫互动** | 20% | 双方日支关系（六合、半合、拱合、六冲、六害、相破、刑、自刑等全量识别） | 否 | 否 |
| **SUPPLY 五行供需** | 23% | 目标方 `final_xiyong` 喜用/忌神 × 来源方 `climate_energy_raw` 五行能量（相对每行 20% 中性基准） | **是（唯一读取喜忌的维度）** | 是（依赖完整四柱） |
| **TONE 日主互动基调** | 26% | 双方日干的天干关系 | 否 | 否 |
| **FRICTION 外围摩擦** | 17% | 年×年（原生家庭）+ 时×时（未来规划）两组同类柱对 | 否 | 是（时×时） |
| **MONTH_STRUCT 月柱互助（事业与生活）** | 14% | 月×月直接相配：月支结构 70% + 月干结构 30% | 否 | 否 |

> **v2.1 权重依据（信息量重估）**：N=3000 随机盘上五维两两相关最大 |r|≈0.03（近似独立），实测标准差约 TONE 13.7 / SUPPLY 11.9 / DAY 10.3 / FRICTION 9.9 / MONTH_STRUCT 8.2；权重按离散度方向取整并做 1% 工程平衡。没有真实关系结果标签，权重只反映各维自身信息量，不宣称为预测效度校准。旧权重下 DAY+SUPPLY 贡献约 72% 总分方差，v2.1 把权重更多分给被旧方案低估的 TONE。

#### 维度内 5 档分区 + 总分 7 档分区（只改解释标签，不改公式）

| 维度 | 5 档分区阈值 | 标签 |
|---|---|---|
| DAY / FRICTION / MONTH_STRUCT | ≥65 / 55—65 / 45—55 / 35—45 / <35 | 明显偏合 / 偏合 / 混合或中性 / 偏冲 / 明显偏冲 |
| TONE | ≥65 / 55—65 / 45—55 / 40—45 / <40 | 明显偏合 / 偏合 / 中性 / 偏冲 / 明显偏冲 |
| SUPPLY | ≥65 / 55—65 / 45—55 / 35—45 / <35 | 明显互益 / 轻度互益 / 中性 / 轻度偏耗 / 明显偏耗 |

| 总分区间 | 档位标签 | 参考定位（N=800 固定种子） |
|---|---|---|
| ≥62 | 互补偏多 | 约前 7%（P93 以上） |
| 58—62 | 偏互补 | 约 P74—P93 |
| 55—58 | 略偏互补 | 约 P54—P74 |
| 52—55 | 中性均衡 | 约 P33—P54 |
| 49—52 | 略偏磨合 | 约 P16—P33 |
| 45—49 | 偏磨合 | 约 P4—P16 |
| <45 | 张力偏多 | 约后 4% |

> 旧版 45—58 单档覆盖约 75% 样本；v2.1 拆成 4 档后，每个标签都能对应到更具体的盘面位置。N=800 固定种子实测七档占比约为 7.1% / 18.9% / 19.6% / 21.5% / 17.3% / 12.1% / 3.5%。分区只是展示标签，不改变任何维度的得分公式。

#### DAY：夫妻宫互动

单对地支先穷举全部关系并逐项累加偏移，再对单对做 ±22 截断：

$$
\text{DAY} = \operatorname{clamp}\left(50 + \operatorname{clamp}\left(\sum_i \text{offset}_i,\ -22,\ +22\right),\ 0,\ 100\right)
$$

| 地支关系 | 偏移 |
|---|---:|
| 六合 | +20 |
| 半合 | +12 |
| 拱合（两支均非旺支） | +4 |
| 六冲 | −20 |
| 六害 | −12 |
| 相破 | −8 |
| 子卯刑 | −16 |
| 局部刑 | −10 |
| 自刑 | −12 |
| 同支 / 无明显关系 | 0 |

- 多重关系并存时**全部保留并相加**（例如“既合又刑”不会只取一个）；
- 跨盘八支出现完整三合 / 三刑时只进入叙事与观察卡，**不计分**；
- 叙事标签区分“合与磨并存 / 合类信号为主 / 冲刑类信号为主 / 无明显合冲”。

#### SUPPLY：五行供需

这是五维中**唯一读取喜用 / 忌神**的维度，回答“目标方需要什么五行、对方盘面在这组五行上是否偏多”，不再另写一套位置权重占比。

- **喜用 / 忌神**：取 bazixiyong 三派融合 `final_xiyong.favored / disliked`；其余五行为中性，**中性不再并入忌神**（`final_xiyong.caution` 与 favored 可重叠，只作慎用提示，不直接当忌神）。
- **来源方五行能量**：取上游 `wangshuai.climate_energy_raw` 归一化得到 $W_X(e)$（ΣW=1）；与 `direction_fusion.climate_proxy.shares` 同源。仅旧缓存 / 测试手工 Chart 无该字段时，才回退旧的位置权重 + 藏干 0.6/0.3/0.1。
- **中性基准**：五行均分时每行 20%，因此目标方 $Y$ 的喜用合计基准为 $0.2|Y|$，忌神合计基准为 $0.2|J|$。

设目标方 $Y$ 的喜用集合为 $F$、忌神集合为 $J$，来源方为 $X$，先算净超额：

$$
\text{raw}(X\to Y)=\big(W_X(F)-0.2|F|\big)-\big(W_X(J)-0.2|J|\big)
$$

再按可达到的正 / 负端归一化到 $[-1,1]$：正端用 $1-0.2(|F|-|J|)$；负端有真正忌神时用 $1+0.2(|F|-|J|)$，无忌神时用 $0.2|F|$（即来源方完全不含目标方喜用五行对应 $-1$）。

$$
c(X\to Y)=\operatorname{clamp}\left(\frac{\text{raw}(X\to Y)}{\text{scale}},\ -1,\ +1\right)
$$

$$
S=\frac{c(A\to B)+c(B\to A)}{2},\qquad
\text{SUPPLY}=\operatorname{clamp}(50+50S,\ 0,\ 100)
$$

以 $\varepsilon=0.03$ 划分象限：双向互益 / 双向消耗 / 单方得利（A 旺 B 或 B 旺 A）/ 中性；若两个方向符号相反，同时记录为反向信号（`contradicting_signals`）。

输出保留 `views.A_to_B / views.B_to_A` 目标方视角明细（目标方喜用 / 忌神、来源方在喜用上的合计占比、20% 基准、超额百分点、逐行能量占比与立场）；报告第 5 章不再只列双方五行占比与 $P$ 公式，而是按“A 的视角（B→A） / B 的视角（A→B）”展开，再附原始能量占比。

#### TONE：日主互动基调

$$
\text{TONE}=50+\text{offset}(\text{日干关系})
$$

| 天干关系 | 偏移 |
|---|---:|
| 五合 | +28（78 分） |
| 相生 | +20（70 分） |
| 同气 | +10（60 分） |
| 相克 | −8（42 分，与结构中性基线分开） |
| 相冲（可开关，关闭时归相克） | −14（36 分） |

> v2.1 把“相克”“相冲”从中性 50 分中分离出来，避免 TONE 过度集中在 50 分附近；旧版 50/40 使大量相克关系被记为中性。

#### FRICTION：外围摩擦

只计算两组同类柱对，不读喜用与旺衰：

$$
\text{FRICTION}=\operatorname{clamp}\left(50+0.50o_{\text{年×年}}+0.50o_{\text{时×时}},\ 0,\ 100\right)
$$

传统四柱合婚为同类柱相配（年×年、月×月、日×日、时×时）。日干×日干归入日主互动（TONE）、日支×日支归入夫妻宫互动（DAY），月×月归入月柱互助（MONTH_STRUCT），不重复计分；本维度只保留年×年（原生家庭、成长背景）与时×时（未来规划、私人空间）。日×月 / 月×日交叉没有直接经典依据，已移除。每组柱对先合成“天干偏移 + 地支截断偏移”，再对单对截断 ±22；并存的正负信号会作为反向证据记入账本。

#### MONTH_STRUCT：月柱互助（事业与生活）

$$
\text{MONTH\_STRUCT}=0.7\times \text{月支结构分}+0.3\times \text{月干结构分}
$$

月柱×月柱直接相配，传统上属“同类柱相配”，现代转译为事业节奏、资源协作与家庭生活安排的互助线索；只是盘面结构假设，**不代表现实事业能力、收入、晋升或必然旺夫 / 旺妻**。月支 / 月干复用日支 / 日干结构映射，只是工程统一赋值，不代表理论上与日柱等价；并存的反向信号会显式记录。

### 2. 关系观察卡与对话问题

`couple` 的主报告除合盘倾向分外，还会输出一张可直接带进现实对话的观察卡：

- **互补线索**：0—3 条，不足时不强行凑数；
- **待沟通议题**：0—3 条，来自冲刑、供需消耗、月柱摩擦、较高活跃年份等；
- **对话问题**：1—3 个，要求具体、可回答、指向现实核验；
- **`limited` 标记**：当可识别线索有限时明确说明，而不是用低质量内容填满。

### 3. 未来 5 年关系议题观察

由 `rules.include_future: true` 显式开启（默认关闭，符合规格 §7.1）：

- 观察基准年起 5 年：流年支与夫妻宫日支的引动，以及当年是否换大运；
- 信号权重：六冲 `3`；子卯刑 / 局部刑 / 自刑 / 六害 `2`；相破 / 六合 / 半合 / 拱合 `1`；换大运 `2`；
- 活跃度阈值：低 `≤ 1`，中 `2—4`，高 `≥ 5`；
- 同年同侧同规则同关系类型去重；跨年不累计；
- `couple` 同时给出双方同步度：无明显引动 / 单方活跃 / 双方同时活跃；
- 明确声明：**不预测结婚、分手、遇到正缘**，只提示哪些年份更值得留出沟通与弹性。

### 4. `self`：我的婚姻底色

`self` 是单人观察，不出总分、不排名，包含：

- 夫妻宫（日支）本气十神与关系需求假设；
- 十神大类占比对应的关系模式线索（高占比才触发，附沟通建议）；
- 传统配偶星（男命看财 / 女命看官杀）仅在“性别完整 + 关系类型明确为异性”时作为辅助叙事启用，不计分；
- 五行偏好、未来 5 年议题观察（若开启）、现实核验清单；
- CL3（时辰未知）下只展示夫妻宫与十神结构等稳定线索。

### 5. CL3 静态门控与补时辰差异

婚恋 CL3 使用静态依赖声明与 fail-closed 门控：

- 禁用依赖：`hour_gan / hour_zhi / hour_present / yongshen_full / dayun`；
- CL3 下只允许：`TONE`、`DAY`、`MONTH_STRUCT`、已知三柱夫妻宫、`DAY_NARRATIVE` 等不依赖禁用项的规则；
- 隐藏：`SUPPLY`、`FRICTION`、未来议题观察、十神占比、配偶星；
- 若双人只有一方时辰未知：未知方屏蔽占位时柱 / 旺衰 / 喜忌 / 占比，**已知方保留真实四柱、旺衰与喜用**；
- 12 个时辰变形回归 + 全部公开结构字段比较，确保占位时辰不会泄漏；
- 补时辰后输出 `cl3_supplement_diff`，逐项列出哪些线索被保留、新增、改变或撤回。

### 6. 权重敏感性审计

规格 §3.8 / §8.2 要求验证权重方案的稳定性。固定随机种子 `20261221`、2000 例合法四柱样本的审计结果：

| 指标 | 结果 | 门槛 | 判定 |
|---|---:|---:|---|
| A/B 权重方案 Spearman 秩相关 | 0.9797 | ≥ 0.90 | 通过 |
| A/C 权重方案 Spearman 秩相关 | 0.9805 | ≥ 0.90 | 通过 |
| 以 50 为界 A/B 翻转率 | 4.20% | ≤ 10% | 通过 |
| 以 50 为界 A/C 翻转率 | 4.40% | ≤ 10% | 通过 |
| 单维平均贡献占比最大值 | 28.45% | ≤ 45% | 通过 |

- 方案 A：`20 / 23 / 26 / 17 / 14`（v2.1 信息量重估基线）
- 方案 B：`20 / 20 / 20 / 20 / 20`（均衡）
- 方案 C：`24 / 28 / 22 / 15 / 11`（结构 / 供需优先）

审计脚本见 [`scripts/weight_sensitivity_audit.py`](scripts/weight_sensitivity_audit.py)，完整报告见 [`docs/marriage_weight_sensitivity_audit.md`](docs/marriage_weight_sensitivity_audit.md)。

---

## 六·补、多人合伙群组模式 M0：五层计算体系

对应设计依据：[`docs/multi_partner_research.md`](docs/multi_partner_research.md)、[`docs/multi_partner_interface_review_v1.md`](docs/multi_partner_interface_review_v1.md) 与 [`docs/group_mode_design.md`](docs/group_mode_design.md)。入口为 `partner_engine.group_engine.analyze_group_partnership(raw)`，**不修改旧 `analyze_partnership`**。

### 1. 为什么要独立入口

双人引擎的核心契约是 A/B 对称比较、D6—D8 双人治理耦合、G1—G4 档位与封顶、以及 K/V 体系；这些不能直接推广成 N 人。群组模式采用“**命理层提出可核验假设，治理层计算结构性权力，现实层负责确认**”的分层，不把八字直接说成“谁适合当老板”“谁会拖累团队”。

### 2. 五层计算

| 层级 | 计算内容 | 边界与关键口径 |
|---|---|---|
| **L1 个体命盘** | 每人独立排盘、日主、旺衰、喜用/中性/忌神、十神占比、六向信号、CL | 中性单列（`chart_element_stance`）；不输出双人门槛标签“不宜作股权合伙人/法人”；不计算大运；不将现实职位/股权输入命盘算法 |
| **L2 双人有向网络** | 对每对成员分别计算 `i→j` 与 `j→i`：日主十神、可见干十神、逐元素供给与喜忌立场、日支净利（旧 D5 符号）；复用 D1/D2/D5/D9a 与全量柱对关系枚举（`branch_relation_types` + `stem_relation_types`） | A 看 B 与 B 看 A 不合并成一个对称结论；D1 相克评分在群组采用中性单列（不并入忌神）；D2 仅十神结构象义，不代表现实治理权力；D5 日支只作关系象义观察，不称“商业核心利益宫”；跨成员同支不判自刑；三合/三会进 L3 候选层，不压成单一边权/总分 |
| **L3 群体涌现** | 群体五行分布（成员供给 + 喜用/中性/忌神名单、辅助均值与极差）、十神大类画像、六向盘面候选覆盖（`single_source` / `multi_source` / `gap` / `mixed_or_unverified`）、跨盘三支共现候选、摩擦计数与探索性 `friction_cut` | 五行不是可转移资源；十神仅作访谈假设；跨盘三合/三会只称“三支共现候选”，`transformation="未判"`，不进分数、不判合化成功；三刑只作三支候选；子卯刑留在双人 pair；摩擦是原始关系条数计数，未加权未校准；`friction_cut` 是探索性工程指标，不是经验证的组织学断层线 |
| **L4 股东会治理沙盘** | 按 `decision_rules` 精确枚举：获胜联盟、最小获胜联盟（MWC）、阻断联盟与最小阻断、结构性否决玩家、僵局、需全员一致；权重用整数基点，门槛用 `fractions.Fraction` 精确比较 | M0 只支持股东会 `body="shareholders"`；不计算董事会/类别股/关联回避；不实现 Banzhaf / Shapley–Shubik；二元赞成/反对模型，不建模弃权与法定人数；结构性权力 ≠ 个人能力或价值；不替代法律意见 |
| **L5 现实验证与决策支持** | 现实能力矩阵（按 `project_type` 选用 K_ITEMS/K_WEIGHTS，逐项逐人证据状态）、留一敏感性（六向覆盖/跨盘候选/摩擦切分/治理退出与僵局/门槛边界） | 能力分限 1—5 整数（允许字符串整数/整值浮点）；不输出 K 等级或群体能力总分；留一只提示单点依赖与备份缺口，不表示成员可裁掉或价值排序；商业决策以现实能力、合同与治理机制为依据 |

### 3. 贯穿五层的约束

- **规则版本**：群组规则 `group-0.1.0`，Schema `group-0.1`，与双人引擎 v0.8.2 / 规则 1.8.0 分开登记；
- **输入约束**：`project_type` 缺省 P1（非法值拒出）；`as_of_year` 须为 1900—2200 的整数；`capability` 每项 score 须为 1—5 的整数（允许字符串整数/整值浮点），非法/NaN/Infinity/越界直接拒出；成员缺 `timezone` 时按 Asia/Shanghai 处理并写入输入提醒；
- **可信度 CL**：出生日期非法、时区不支持（M0 仅中国标准时 UTC+8）、时区/日期格式错误 → CL4 拒出；未知时辰走 CL3 候选网格（来自 `candidate_hours_for`，不硬编码 `3^m`；组合数按实际可排盘候选重算），全候选一致才保留稳定结论，不做候选平均；候选数超过 `GROUP_CL3_COMBO_LIMIT=500` 时只运行非时辰依赖规则（治理/能力/基础成员信息），其余标记 `not_evaluated`；CL3 比较覆盖 D9a 内部逐人六向与 legacy D3 参考，防止嵌套不稳定值残留；
- **现实字段类型**：`actual_role` / `capability_note` / `notes` 限字符串，`verified_skills` 限字符串数组，`full_time` 限可解析布尔；`governance_notes` 为可选字符串，保留至 `meta` 与 L4 报告，不参与命盘或治理计算；`board_seats` 仅记录展示，M0 不计算董事会表决；
- **证据账本**：每条结论带 `rule_id / rule_version / input_snapshot / four{盘面,规则,解释,建议}`；输入快照只存摘要与成员 ID，不重复存出生原文；`meta.input_snapshot.consent` 仅保留授权布尔；
- **隐私**：需 `consent.birth_data_authorized=true`；显式 false-like（false/0/no/off/否）或非法值拒出；缺省给出输入提示；
- **确定性**：同输入同版本逐字节同输出，排序成员/规则/关系，`digest_sha256` 可复算。

### 4. 群组输入示例（`examples/sample_group_input.json`，下方为字段节选）

```json
{
  "mode": "business_group",
  "project_type": "P1",
  "members": [
    {
      "id": "A",
      "name": "林川",
      "birth": {"date": "1990-05-05", "time": "08:00", "timezone": "Asia/Shanghai", "city": "徐州"},
      "reality": {"actual_role": "CEO", "equity_bp": 4000, "voting_bp": 4000, "board_seats": 1, "veto_topics": []}
    }
  ],
  "decision_rules": [
    {
      "id": "R2", "topic": "重大事项", "body": "shareholders", "weight_source": "voting_bp",
      "threshold_num": 2, "threshold_den": 3, "threshold_operator": "gte",
      "quorum_bp": 0, "abstention_policy": "exclude"
    }
  ],
  "capability": {"A": {"产品研发": {"score": 4, "evidence": "主导两款企业服务产品 0→1"}}},
  "consent": {"birth_data_authorized": true}
}
```

说明：同时兼容 v1.0 的 `date/time/timezone/city` 与既有 `y/m/d/h/minute/city`；`equity_bp` / `voting_bp` 若填写则全员必填且各总和为 10000；`project_type` 缺省 P1，`as_of_year` 默认 2026；`threshold_operator` 支持 `gt`（严格大于）与 `gte`（大于等于）；`decision_rules[].veto_topics` 因语义不明确在 M0 返回明确报错，请用 `veto_members`（成员 ID）或成员 `reality.veto_topics`（议题名）；`body` 非 `shareholders`、`quorum_bp>0` 或非 `exclude` 弃权模型在 M0 明确拒出/报错，不做错误近似。

### 5. 治理示例（40/30/30 股东会）

- `≥ 2/3`：MWC = `{A,B}`, `{A,C}`；最小阻断联盟 = `{A}`, `{B,C}`；否决玩家 = `A`；
- `> 1/2`：任意两人可过（MWC 三组），无单个否决玩家；
- `60/20/20` 且 `> 50%`：`A` 单人即可通过；
- `50/50` 且 `> 1/2`：唯一获胜联盟为全体，需全员一致（`effective_unanimity=true`），任何一人单独即可阻断；注意这不是“无获胜联盟”的 `deadlock`；
- 精确门槛用 `Fraction` 比较，因此 `3334/3333/3333` 基点 + `≥2/3` 时 `3334+3333=6667/10000 > 2/3`，任意含 `A` 的两人联盟可过；若要严格需全员，应使用更高门槛（如 `67/100`）而不是粗略小数。

### 6. 群组输出示例

`examples/sample_group_input.json` 的示例输出为 `examples/sample_group_output.json` 与 `examples/sample_group_report.md`（3 人，CL2，3 对双人组合，2 条股东会规则；17 条证据账本；含能力矩阵与留一敏感性）。报告 9 章：结构化摘要 → L1 个体 → L2 有向网络 → L3 群体结构 → L4 治理沙盘 → L5 能力矩阵 → 留一敏感性 → 证据账本 → 边界说明（CL3 门控提示置顶）；**没有团队总分、成员排名、淘汰建议、自动 CEO 推荐或成败概率**。

---

## 七、不确定性、隐私与工程可信度

### 1. 确定性输出与 digest

- JSON 使用 `sort_keys=True` 序列化；
- 结果包含 `meta.input_digest_sha256` 与 `digest_sha256`；
- 输入快照完整保留，便于复核“当时到底算了什么”；
- 版本升级会改变 `meta`，从而改变 digest，这是预期行为。

### 2. 规则登记与参数登记

- **规则登记表**记录每条规则的 `rule_id / effective_version / calculation_enabled / input_deps / parameters`；
- **参数登记表**记录每个参数的来源、取值与理论/工程口径；
- 已禁用的旧版规则仍保留登记并标注 `calculation_enabled: false`，避免历史结果不可解释；
- 未在规格中明确给出的产品参数，均在 `docs/IMPLEMENTATION_NOTES.md` 标为“自定 / 待校准 / 待产品确认”，不冒充定稿理论。

### 3. 隐私设计

- **零后端**：单文件网页内嵌 Python 引擎 + `bazi_core` + `lunar_python`，通过 Pyodide 在浏览器本地执行；
- **最少信息导出**：导出时可隐藏姓名、出生日期、城市并删除现实备注；
- **观察卡分享**：只输出结构标签与对话问题，不含出生信息与原始分数；
- 出生输入不写入 URL / hash / 日志；清空表单同时清理当前结果与本机记录；
- 首次打开页面需要从 jsDelivr CDN 加载 Pyodide 运行时（之后走浏览器缓存），不涉及出生数据上传。

### 4. 测试与质量

当前版本 `0.8.2`：

- 全量 **295 passed**：双人引擎 / 规则 / 初筛 106 条（引擎 46 + 规则 26 + 初筛 34）+ 角色关系观察 34 条 + 婚恋规格测试 110 条 + 群组 M0 `tests/test_group.py` 41 条 + PWA 资产与接入 4 条；角色示例（peer CL2，互动倾向分 65.7，参考 P50–P60）digest `35c33bdc3c0a…`；
- 各模式顶部总结得分统一展示参考分位 Pxx–Pxx 与约 P 值（工程参照：固定种子 N=800 随机样本，不是人群统计或成功率；完整诊断 C / R 在示例业务配置下生成、R 按越低越可控折算）；输出新增 `score.position` / `grading.C_position` / `grading.R_position` 与 CL3 区间分位，完整 / 婚恋 / 角色的结果 digest 因此更新；
- 婚恋参考分位表已按 v2.1 重生成：`marriage-ref-2026.4`（N=800 固定种子，mean 54.28 / sd 5.30，P10 47.39 / P50 54.3 / P90 61.0）；示例 couple 60.6 分对应 P80–P90；
- 分支覆盖率（婚恋基线）：`marriage_dimensions.py` 93% / `marriage_engine.py` 91% / `marriage_profiles.py` 100% / `report.py` 90%；
- 覆盖规格硬验收向量、五维公式、CL3 门控与 12 时辰不变性、非法输入拒出、确定性 digest、报告禁用词、群组有向网络 / 跨盘候选边界 / 精确联盟枚举 / CL3 超限降级 / 留一敏感性等；
- 输入边界加固：非法日期、非法闰月、布尔/浮点冒充整数、非法枚举对象等不再崩溃或静默改写盘面。

> 说明：本项目仍处于规则产品化与评审阶段。正式推广前仍需完成 Pyodide 全量自托管、用户安全验证、独立工程师复算与法务/隐私数据流评审。

---

## 八、快速开始

环境要求：Python 3.10+。

```bash
git clone https://github.com/george351419-sys/partner_engine.git
cd partner_engine
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

> 仓库已 vendored `bazi_core` 所需源码，运行时请设置 `PYTHONPATH=vendor/bazixiyong:.`。

### 1. 完整合伙诊断

```bash
PYTHONPATH=vendor/bazixiyong:. python3 -m partner_engine.cli analyze \
  --input examples/sample_input.json \
  --out-json examples/sample_output.json \
  --out-md examples/sample_report.md
```

### 2. 初识期八字初筛

```bash
PYTHONPATH=vendor/bazixiyong:. python3 -m partner_engine.cli intro \
  --input examples/sample_intro_input.json \
  --out-json examples/sample_intro_output.json \
  --out-md examples/sample_intro_report.md
```

### 3. 角色化关系观察

```bash
PYTHONPATH=vendor/bazixiyong:. python3 -m partner_engine.cli role \
  --input examples/sample_role_input.json \
  --out-json examples/sample_role_output.json \
  --out-md examples/sample_role_report.md
```

### 4. 婚恋合盘与我的婚姻底色

```bash
PYTHONPATH=vendor/bazixiyong:. python3 -m partner_engine.cli marriage \
  -i examples/sample_marriage_couple_input.json \
  -j examples/sample_marriage_couple_output.json \
  -m examples/sample_marriage_couple_report.md

PYTHONPATH=vendor/bazixiyong:. python3 -m partner_engine.cli marriage \
  -i examples/sample_marriage_self_input.json \
  -j examples/sample_marriage_self_output.json \
  -m examples/sample_marriage_self_report.md
```

婚恋输入可通过 `{"rules": {"include_future": true}}` 开启大运 / 未来 5 年议题观察；不填默认关闭。网页版对应“开启大运 / 未来 5 年议题观察”勾选框。

### 5. 多人合伙群组模式（M0）

```bash
PYTHONPATH=vendor/bazixiyong:. python3 -m partner_engine.cli group \
  --input examples/sample_group_input.json \
  --out-json examples/sample_group_output.json \
  --out-md examples/sample_group_report.md
```

### 6. 作为 Python 库调用

```python
import json
from partner_engine.engine import analyze_partnership
from partner_engine.marriage_engine import analyze_marriage
from partner_engine.group_engine import analyze_group_partnership
from partner_engine.group_report import render_group_markdown
from partner_engine.report import render_markdown, render_marriage_markdown

raw = json.load(open("examples/sample_input.json", encoding="utf-8"))
result = analyze_partnership(raw)
print(result["grading"]["final_grade"], result["grading"]["final_name"])
print(render_markdown(result))

marriage_raw = json.load(open("examples/sample_marriage_couple_input.json", encoding="utf-8"))
marriage_result = analyze_marriage(marriage_raw)
print(render_marriage_markdown(marriage_result))

group_raw = json.load(open("examples/sample_group_input.json", encoding="utf-8"))
group_result = analyze_group_partnership(group_raw)
print(group_result["digest_sha256"])
print(render_group_markdown(group_result))
```

### 7. 运行测试

```bash
PYTHONPATH=vendor/bazixiyong:. python3 -m pytest -q
```

### 8. 构建单文件网页

```bash
python3 web/build_web.py
# 生成 web/partner_engine.html（自包含单文件）
```

浏览器直接打开 `web/partner_engine.html` 即可：填写表单、查看五维观察 / 完整报告、下载 `.md` / `.json`、导出 PDF、复制报告、最少信息导出与观察卡分享全部在本地完成；PDF 生成库按需从 jsDelivr CDN 加载，出生数据不上传，首次打开需联网加载 Pyodide 运行时。

---

## 九、目录结构

```text
partner_engine/
├── README.md
├── requirements.txt
├── requirements.lock
├── partner_engine/
│   ├── constants.py              # 所有阈值 / 权重 / 映射表（集中可调）
│   ├── ten_gods.py               # 干支五行、藏干、十神、合冲刑害
│   ├── bazi_adapter.py           # bazi_core 适配、严格输入校验、大运、CL 分级
│   ├── six_directions.py         # 六向能力信号
│   ├── dimensions_c.py           # D1/D2/D3/D4/D5/D9a
│   ├── dimensions_r.py           # D6/D7/D8
│   ├── capability.py             # K 能力覆盖
│   ├── structure.py              # 五维结构、模板、权重、G、P_adj、待澄清
│   ├── timeline.py               # 合作压力日历、S1—S7、九态
│   ├── constraints.py            # V1—V6、V_Cap、V3 提示
│   ├── scenario.py               # 事件-压力叠加
│   ├── symmetry.py               # 双视角、六类双栏、不对称度
│   ├── behavior_profile.py       # 行为倾向假设 behavior-0.1
│   ├── evidence.py               # 四类证据账本（15 行）
│   ├── grading.py                # C 惩罚链、档位矩阵、K/V 封顶
│   ├── l1_gates.py               # L1 标签
│   ├── engine.py                 # analyze_partnership 编排
│   ├── intro.py                  # 初识期八字初筛 intro-1.2（2026-12 体验修订）
│   ├── intro_reference.py        # 初筛倾向分参考分位表（N=800，固定种子，由 scripts/intro_score_reference.py 生成）
│   ├── reference.py              # 共享参考分位换算（score_position / score_position_range；R 按低风险方向折算）
│   ├── marriage_reference.py     # 婚恋合盘倾向分参考分位表（N=800，固定种子）
│   ├── role_reference.py         # 角色互动倾向分参考分位表（N=800，固定种子，A 类共用评分公式）
│   ├── full_reference.py         # 完整诊断 C / R 参考分位表（N=800，固定种子，业务配置固定为示例模板）
│   ├── role_profiles.py          # 角色配置与 B 类边界
│   ├── role_engine.py            # 角色化关系观察 role-1.0
│   ├── marriage_profiles.py      # 婚恋配置、规则/参数登记、文案库
│   ├── marriage_dimensions.py    # 婚恋五维、观察卡素材、5 年议题观察
│   ├── marriage_engine.py        # 婚恋 couple / self、CL3 门控、证据账本
│   ├── group_models.py           # 群组输入归一 / 校验 / 摘要
│   ├── group_individual.py       # L1 个体画像
│   ├── group_pairwise.py         # L2 双人有向关系网络
│   ├── branch_patterns.py        # 跨盘三支共现候选识别
│   ├── group_emergence.py        # L3 群体涌现 / 摩擦网络
│   ├── coalition.py              # L4 股东会加权投票精确枚举
│   ├── group_capability.py       # L5 能力矩阵
│   ├── group_sensitivity.py      # 留一敏感性
│   ├── group_evidence.py         # 群组证据账本
│   ├── group_engine.py           # analyze_group_partnership 与 CL3 门控
│   ├── group_report.py           # 群组 Markdown 报告
│   ├── report.py                 # Markdown 报告（四种双人/单人模式）
│   └── cli.py                    # analyze / intro / role / marriage / group
├── docs/
│   ├── spec_v1.7.md
│   ├── prd_v3.3.md
│   ├── intro_mode_design.md
│   ├── role_mode_design.md
│   ├── marriage_mode_design.md
│   ├── multi_partner_research.md
│   ├── multi_partner_interface_review_v1.md
│   ├── group_mode_design.md
│   ├── IMPLEMENTATION_NOTES.md
│   ├── marriage_weight_sensitivity_audit.md
│   └── CHANGELOG.md
├── examples/                     # 各模式示例输入 / 输出 / 报告（含 sample_group_*）
├── scripts/weight_sensitivity_audit.py
├── tests/                        # 规则单测 + 引擎集成测试 + PWA 回归（295 条）
├── vendor/bazixiyong/            # 上游 bazi_core（固定 commit）
└── web/
    ├── app_template.html         # 前端模板
    ├── build_web.py              # 单文件网页与 PWA 站点构建脚本
    ├── build_pwa_icons.py        # PWA 图标生成脚本
    ├── pwa/                       # manifest、Service Worker 与图标源资产
    ├── pwa_site/                 # 构建出的可整目录发布站点
    ├── build_manifest.json
    └── partner_engine.html       # 已构建的离线单文件应用
```

---

## 十、文档与版本

- 当前引擎版本：`0.8.2`
- 婚恋算法：`marriage-2.1`（规格 `v1.5`）
- 完整合伙诊断：规格 `v1.7` / PRD `v3.3` / 规则 `1.8.0`
- 初筛：`intro-1.2`（2026-12 体验与可读性修订：置信度中文化、参考分位 P0—P100、对称亮点、六向雷达、日主 / 月干五合纳入初筛）
- 角色观察：`role-1.0`
- 行为倾向假设：`behavior-0.1`
- 多人合伙群组 M0：`group-0.1.0` / Schema `group-0.1`（引擎版本随主包 `0.8.2` 登记）
- 上游：`bazixiyong` commit `25c165490491f072d651b139e4f585db4ab09091`

**示例输出摘要（v0.8.2）：**

| 示例 | 结果 | 说明 |
|---|---|---|
| 完整合伙诊断 | G2 / CL2，C 50.1（参考 P40–P50）/ R 39.9（参考 P80–P90） | `examples/sample_output.json`，digest `0894cc70bc6a…` |
| 初筛 | B / CL2，倾向分 60.5（P50–P60） | `examples/sample_intro_output.json`，digest `b1f76aef5f61…` |
| 角色平级观察 | CL2 / 线索较充分，互动倾向分 65.7（参考 P50–P60） | `examples/sample_role_output.json`，digest `35c33bdc3c0a…` |
| 婚恋合盘 `couple` | CL2 / 合盘倾向分 60.6（偏互补，参考 P80–P90，约 P88） | digest `a0b0814abf4f…` |
| 我的婚姻底色 `self` | CL2 / 无总分 | digest `b7bc24c72039…` |
| 多人合伙群组 `group` | 3 人 / CL2 / 2 条治理规则 / 17 条证据 | `examples/sample_group_output.json`，digest `4e2d452a6ea8…` |

详细演进记录见 [`docs/CHANGELOG.md`](docs/CHANGELOG.md)。

---

## English Overview

**partner_engine** is a deterministic, local-first relationship analysis engine. It uses traditional Chinese calendrical structure (stems, branches, ten-gods, strength, favorable elements, luck cycles) as a structured hypothesis generator, combined with modern governance checklists, capability evidence, dual-perspective symmetry and explicit uncertainty levels (CL1–CL4).

It supports four modes:

- **Full partnership diagnosis**: structural fit + governance/capability constraints → G1–G4 decision grade with full audit trail.
- **Intro screening**: lightweight month-command collaboration base + 3-year windows + individual signals → dual tendency score (not a success probability, no personal ranking).
- **Role-based observation**: peer / leader / mentor / subordinate / nanny relationships → A/B classes show a 0—100 relationship-level interaction tendency score with reference percentile; CL3 or unauthorized cases do not score; no personal ranking or candidate-selection conclusion.
- **Marriage & relationship observation (`marriage-2.1`)**: five structural dimensions (DAY / SUPPLY / TONE / FRICTION / MONTH_STRUCT), individual behavior-tendency hypotheses, an observation card for real conversations, and optional 5-year theme activity. The couple mode shows a 0—100 relationship tendency score for initial comparison (no A/B/C grade or success probability); self mode has no total score. Every claim is traceable to rules, parameters, limitations and an evidence ledger.

Everything — CLI, Python library, tests, and a single-file Pyodide web app — runs locally. Birth data never leaves the browser in the web version. The output is not a prediction, success probability, or legal/investment/medical advice; it is a structured input for reflection, conversation and real-world verification.

---

<p align="center"><sub>命理提风险，条款控风险。盘面是假设，现实才是证据。</sub></p>