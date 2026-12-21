# partner_engine · 合伙合盘与婚恋关系观察引擎

**把关系里“说不清的感觉”，拆成可解释、可追溯、可复算、可核验的结构信号。**

![version](https://img.shields.io/badge/version-0.7.8-2563eb)
![marriage](https://img.shields.io/badge/marriage--2.0-spec%20v1.4-7c3aed)
![python](https://img.shields.io/badge/Python-3.10%2B-0f766e)
![tests](https://img.shields.io/badge/tests-225%20passed-16a34a)
![local-first](https://img.shields.io/badge/privacy-local--first-475569)

`partner_engine` 是一套**确定性规则引擎**：以中国传统命理中的干支、十神、旺衰、喜用、大运流年作为结构化语言，叠加现代产品化的治理条款、能力证据、双向视角与不确定性分级，用于观察合伙关系、初识期搭档、职场角色互动与亲密关系。

它不预测成败，不替你做决定，也不把复杂的人压缩成一个分数。

> **定位：命理提风险，条款控风险。**  
> 所有输出只是盘面结构倾向、摩擦线索、互补假设与现实核验问题，不是成功率、不是命运判决，不构成投资、法律、医疗或心理建议。

---

## 目录

- [一、我们为什么做这件事](#一我们为什么做这件事)
- [二、六条设计原则](#二六条设计原则)
- [三、四种模式：从合伙到亲密关系](#三四种模式从合伙到亲密关系)
- [四、算法总览：从出生时间到可追溯结论](#四算法总览从出生时间到可追溯结论)
- [五、完整合伙诊断：结构、治理与风险封顶](#五完整合伙诊断结构治理与风险封顶)
- [六、婚恋合盘 marriage-2.0：五维结构观察](#六婚恋合盘-marriage-20五维结构观察)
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

我们不输出“必离婚”“必发财”“天生一对”“克夫克妻”这类确定性断言。婚恋 `marriage-2.0` 甚至明确取消了主报告中的 0—100 总分与 A/B/C 档，改为五维结构观察 + 关系观察卡 + 现实沟通问题。

评分在适合它的场景里保留（例如完整合伙诊断的 G1—G4 档位、初筛的双人倾向分），但必须同时满足三个条件：

- 有公开的权重、阈值和规则登记；
- 有解释链条与证据账本；
- 明确它不是成功率、不是个人评级、不用于排名淘汰。

### 2. 双向视角，不贴标签

关系不是“一个人好、一个人差”。引擎对方向性维度分别计算：

- A 在关系中的体验与贡献；
- B 在关系中的体验与贡献；
- 两者差异形成不对称度，超过阈值时在报告中主动提示，但**不改变档位**。

婚恋 `self` 模式只做“我的婚姻底色”，不评价对方、不做多人对比、不出总分。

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
- 权重敏感性审计以固定随机种子样本验证：`marriage-2.0` 的 A/B/C 三套权重方案 Spearman 秩相关均 ≥ 0.986，50 分界翻转率 ≤ 3.45%，单维平均贡献最高 27.36%（建议门槛 ≤ 45%）。

### 6. 隐私优先与边界伦理

- **本地优先**：单文件网页版通过 Pyodide 在浏览器本地运行，不需要后端服务，出生数据不上传；
- **最少信息导出**：可隐藏姓名、出生日期与城市，删除现实备注，仅保留观察所需结构；
- **现实备注隔离**：用户填写的现实背景只作展示/核验记录，不参与命理调分；
- **关系观察卡**只提供对话问题，不替用户下关系结论；
- 婚恋报告内置禁用词扫描（如克夫克妻、二婚命、必离婚、出轨、法事化解等），避免恐吓式表达。

---

## 三、四种模式：从合伙到亲密关系

| 模式 | 面向场景 | 核心输出 | 评分与档位 | CLI / 入口 |
|---|---|---|---|---|
| **完整合伙诊断** | 已有合作意向或正在合伙，愿意补充结构、治理、能力与时间轴信息 | 五维结构、C/R/K/V/P/G 计算链、未来三年压力日历、双视角六类对比、15 行四类证据账本、13 章 Markdown 报告 | 输出 G1—G4 档位与完整封顶解释 | `analyze` / `engine.analyze_partnership` |
| **初识期八字初筛** | 刚认识潜在搭档、同时比较多个备选，只需要轻量盘面预览 | 月令协作底盘、单人盘画像、未来 3 年大运流年窗口、六类双视角、10 章轻量报告 | 输出双人盘面倾向分（0—100）与 A/B/C 行动提示；不输出个人分、不排名 | `intro` / `intro.analyze_intro` |
| **角色化关系观察** | 平级 / 领导 / 导师 / 下属 / 保姆育儿嫂等具体角色互动 | 双向线索、关系假设、证据状态、现实核验清单；B 类只做互动假设与核验，不评价候选人 | 不输出 0—100 关系指数、档位、名次或人员选择结论 | `role` / `role_engine.analyze_role` |
| **婚恋合盘 / 我的婚姻底色** | 双人合盘（`couple`）或单人自我观察（`self`） | 五维结构观察、关系观察卡、未来 5 年关系议题观察、证据账本；`self` 看夫妻宫十神、十神结构、伴侣星线索与个人议题 | **主报告不出总分与 A/B/C 档**；仅内部调试字段保留 `internal_index`；`self` 无总分、不排名 | `marriage` / `marriage_engine.analyze_marriage` |

> 所有模式共享同一套排盘、旺衰、喜用与置信度底座：`bazi_core`（vendored，固定 upstream commit）+ `lunar_python` 大运推算。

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
  └─ 婚恋 marriage-2.0：五维结构 + 关系观察卡 + 可选未来 5 年活跃度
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
| D3 五行供需 | 30% | 位置加权 + 藏干权重，计算双方净贡献 |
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

## 六、婚恋合盘 marriage-2.0：五维结构观察

`marriage-2.0`（算法规格 v1.4）是当前仓库的旗舰模式。它刻意做了一个“反行业直觉”的选择：

> **主报告不输出 0—100 总分，也不输出 A/B/C 档。**

原因不是不能加权，而是：

1. 亲密关系不是排行榜，“76 分”会制造虚假精确；
2. 同一对伴侣可能同时有强吸引与强摩擦，单一总分会把矛盾信号压扁；
3. 真正有用的是：**哪些线索可以借力、哪些议题需要谈、未来哪些年份更需要留弹性、下一次现实对话怎么开口。**

内部仍保留加权综合指数 `internal_index`（30/25/20/15/10，另登记 B/C 权重方案），只用于调试、审计与权重敏感性验证，并明确标注 `score_suppressed: true`。

### 1. 双人 `couple`：五维结构与权重

| 维度 | 权重 | 考察对象 | 是否读喜用/忌神 | 是否依赖时辰 |
|---|---:|---|---|---|
| **DAY 夫妻宫互动** | 30% | 双方日支关系（六合、半合、拱合、六冲、六害、相破、刑、自刑等全量识别） | 否 | 否 |
| **SUPPLY 五行供需** | 25% | 双方五行权重对对方喜忌的净贡献 | **是（唯一读取喜忌的维度）** | 是（依赖完整四柱） |
| **TONE 日主互动基调** | 20% | 双方日干的天干关系 | 否 | 否 |
| **FRICTION 全盘摩擦** | 15% | 年×年、时×时、日×月、月×日四组柱对 | 否 | 是（时×时） |
| **MONTH_STRUCT 月柱结构** | 10% | 月支结构 70% + 月干结构 30% | 否 | 否 |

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

这是五维中**唯一读取旺衰喜用**的维度，用来回答“谁更容易滋养谁、谁更容易消耗谁”。

**位置权重：**

| 位置 | 年干 | 年支 | 月干 | 月支 | 日干 | 日支 | 时干 | 时支 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 权重 | 0.5 | 0.6 | 0.7 | 1.0 | 0.7 | 0.8 | 0.5 | 0.6 |

藏干按本气 / 中气 / 余气折入权重 `0.6 / 0.3 / 0.1`，归一化得到每个人的五行权重分布 $W_X(e)$。对另一方定义喜忌偏好：

$$
P_Y(e)=
\begin{cases}
+1 & e \in \text{喜用}_Y\\
-1 & e \in \text{忌神}_Y\\
0 & \text{其他}
\end{cases}
$$

净贡献与合分：

$$
c(X\to Y)=\sum_e W_X(e)\,P_Y(e)
$$

$$
S=\frac{c(A\to B)+c(B\to A)}{2},\qquad
\text{SUPPLY}=\operatorname{clamp}(50+50S,\ 0,\ 100)
$$

以 $\varepsilon=0.03$ 划分象限：双向互益 / 双向消耗 / 单方得利（A 旺 B 或 B 旺 A）/ 中性；若两个方向符号相反，同时记录为反向信号（`contradicting_signals`）。

#### TONE：日主互动基调

$$
\text{TONE}=50+\text{offset}(\text{日干关系})
$$

| 天干关系 | 偏移 |
|---|---:|
| 五合 | +28 |
| 相生 | +20 |
| 同气 | +10 |
| 相克 | 0 |
| 相冲（可开关，关闭时归相克） | −10 |

#### FRICTION：全盘摩擦

只计算四组指定柱对，不读喜用与旺衰：

$$
\text{FRICTION}=\operatorname{clamp}\left(50+0.20o_{\text{年×年}}+0.20o_{\text{时×时}}+0.30o_{\text{日×月}}+0.30o_{\text{月×日}},\ 0,\ 100\right)
$$

每组柱对先合成“天干偏移 + 地支截断偏移”，再对单对截断 ±22；同时保留每组的中文议题（原生家庭、未来规划、亲密与日常衔接等）。并存的正负信号会作为反向证据记入账本。

#### MONTH_STRUCT：月柱结构互动

$$
\text{MONTH\_STRUCT}=0.7\times \text{月支结构分}+0.3\times \text{月干结构分}
$$

月支 / 月干复用日支 / 日干结构映射，只是工程统一赋值，不代表理论上与日柱等价；并存的反向信号会显式记录。

### 2. 关系观察卡与对话问题

`couple` 的主报告不靠总分说话，而输出一张可直接带进现实对话的观察卡：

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
| A/B 权重方案 Spearman 秩相关 | 0.9930 | ≥ 0.90 | 通过 |
| A/C 权重方案 Spearman 秩相关 | 0.9869 | ≥ 0.90 | 通过 |
| 以 50 为界 A/B 翻转率 | 3.45% | ≤ 10% | 通过 |
| 以 50 为界 A/C 翻转率 | 3.00% | ≤ 10% | 通过 |
| 单维平均贡献占比最大值 | 27.36% | ≤ 45% | 通过 |

- 方案 A：`30 / 25 / 20 / 15 / 10`（基线）
- 方案 B：`25 / 25 / 20 / 20 / 10`（均衡）
- 方案 C：`25 / 30 / 20 / 15 / 10`（供需优先）

审计脚本见 [`scripts/weight_sensitivity_audit.py`](scripts/weight_sensitivity_audit.py)，完整报告见 [`docs/marriage_weight_sensitivity_audit.md`](docs/marriage_weight_sensitivity_audit.md)。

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

当前版本 `0.7.8`：

- 全量 **225 passed**，其中婚恋规格测试 102 条；
- 分支覆盖率：`marriage_dimensions.py` 93% / `marriage_engine.py` 91% / `marriage_profiles.py` 100% / `report.py` 90%；
- 覆盖规格硬验收向量、五维公式、CL3 门控与 12 时辰不变性、非法输入拒出、确定性 digest、报告禁用词、前端最小信息导出等；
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

### 5. 作为 Python 库调用

```python
import json
from partner_engine.engine import analyze_partnership
from partner_engine.marriage_engine import analyze_marriage
from partner_engine.report import render_markdown, render_marriage_markdown

raw = json.load(open("examples/sample_input.json", encoding="utf-8"))
result = analyze_partnership(raw)
print(result["grading"]["final_grade"], result["grading"]["final_name"])
print(render_markdown(result))

marriage_raw = json.load(open("examples/sample_marriage_couple_input.json", encoding="utf-8"))
marriage_result = analyze_marriage(marriage_raw)
print(render_marriage_markdown(marriage_result))
```

### 6. 运行测试

```bash
PYTHONPATH=vendor/bazixiyong:. python3 -m pytest -q
```

### 7. 构建单文件网页

```bash
python3 web/build_web.py
# 生成 web/partner_engine.html（自包含单文件）
```

浏览器直接打开 `web/partner_engine.html` 即可：填写表单、查看五维观察 / 完整报告、下载 `.md` / `.json`、复制报告、最少信息导出与观察卡分享全部在本地完成。首次打开需联网加载 Pyodide 运行时。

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
│   ├── evidence.py               # 四类证据账本（15 行）
│   ├── grading.py                # C 惩罚链、档位矩阵、K/V 封顶
│   ├── l1_gates.py               # L1 标签
│   ├── engine.py                 # analyze_partnership 编排
│   ├── intro.py                  # 初识期八字初筛 intro-1.2
│   ├── role_profiles.py          # 角色配置与 B 类边界
│   ├── role_engine.py            # 角色化关系观察 role-1.0
│   ├── marriage_profiles.py      # 婚恋配置、规则/参数登记、文案库
│   ├── marriage_dimensions.py    # 婚恋五维、观察卡素材、5 年议题观察
│   ├── marriage_engine.py        # 婚恋 couple / self、CL3 门控、证据账本
│   ├── report.py                 # Markdown 报告（四种模式）
│   └── cli.py                    # analyze / intro / role / marriage
├── docs/
│   ├── spec_v1.7.md
│   ├── prd_v3.3.md
│   ├── intro_mode_design.md
│   ├── role_mode_design.md
│   ├── marriage_mode_design.md
│   ├── IMPLEMENTATION_NOTES.md
│   ├── marriage_weight_sensitivity_audit.md
│   └── CHANGELOG.md
├── examples/                     # 四种模式示例输入 / 输出 / 报告
├── scripts/weight_sensitivity_audit.py
├── tests/                        # 规则单测 + 引擎集成测试（225 条）
├── vendor/bazixiyong/            # 上游 bazi_core（固定 commit）
└── web/
    ├── app_template.html         # 前端模板
    ├── build_web.py              # 单文件网页构建脚本
    ├── build_manifest.json
    └── partner_engine.html       # 已构建的离线单文件应用
```

---

## 十、文档与版本

- 当前引擎版本：`0.7.8`
- 婚恋算法：`marriage-2.0`（规格 `v1.4`）
- 完整合伙诊断：规格 `v1.7` / PRD `v3.3` / 规则 `1.7.0`
- 初筛：`intro-1.2`
- 角色观察：`role-1.0`
- 上游：`bazixiyong` commit `25c165490491f072d651b139e4f585db4ab09091`

**示例输出摘要（v0.7.8）：**

| 示例 | 结果 | 说明 |
|---|---|---|
| 完整合伙诊断 | G3 / CL2 | `examples/sample_output.json` |
| 初筛 | C / CL2，倾向分 49.4 | `examples/sample_intro_output.json` |
| 角色平级观察 | CL2 / 线索较充分 | `examples/sample_role_output.json` |
| 婚恋合盘 `couple` | CL2 / 内部指数 54.2（不展示总分） | digest `deb13d4641b0…` |
| 我的婚姻底色 `self` | CL2 / 无总分 | digest `1884887497c3…` |

详细演进记录见 [`docs/CHANGELOG.md`](docs/CHANGELOG.md)。

---

## English Overview

**partner_engine** is a deterministic, local-first relationship analysis engine. It uses traditional Chinese calendrical structure (stems, branches, ten-gods, strength, favorable elements, luck cycles) as a structured hypothesis generator, combined with modern governance checklists, capability evidence, dual-perspective symmetry and explicit uncertainty levels (CL1–CL4).

It supports four modes:

- **Full partnership diagnosis**: structural fit + governance/capability constraints → G1–G4 decision grade with full audit trail.
- **Intro screening**: lightweight month-command collaboration base + 3-year windows + individual signals → dual tendency score (not a success probability, no personal ranking).
- **Role-based observation**: peer / leader / mentor / subordinate / nanny relationships → bidirectional clues and verification checklists, no aggregate index or ranking.
- **Marriage & relationship observation (`marriage-2.0`)**: five structural dimensions (DAY / SUPPLY / TONE / FRICTION / MONTH_STRUCT), an observation card for real conversations, and optional 5-year theme activity. **No public total score or A/B/C grade**; every claim is traceable to rules, parameters, limitations and an evidence ledger.

Everything — CLI, Python library, tests, and a single-file Pyodide web app — runs locally. Birth data never leaves the browser in the web version. The output is not a prediction, success probability, or legal/investment/medical advice; it is a structured input for reflection, conversation and real-world verification.

---

<p align="center"><sub>命理提风险，条款控风险。盘面是假设，现实才是证据。</sub></p>