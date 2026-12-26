# 知识卡回归评测

[English](README.md) · [设计说明](../docs/design.zh-CN.md)

[四组对照与客户端实测](paired.zh-CN.md)提供公开练习、BM25 基线和复核方法。更换材料之前请先看[方法来源](../docs/methods.zh-CN.md)与[贡献和数据规则](../CONTRIBUTING.zh-CN.md)。

检查用例用 `check`，定位某一步决策用 `replay`，从头完成整道只读任务用 `rerun`。
已有答卷要重新评分时用 `regrade`。需要起草练习材料时，再从 `distill` 开始。

## 开始之前

以下示例使用 POSIX shell，在工具仓根目录执行。请替换 `MODEL`、路径和 ID。
每次 `--out` 都指定一个**尚不存在的私有目录**，放在工具仓、知识库、任务源目录和既有运行目录之外。
计划、轨迹和报告可能包含判据、答卷和文件摘录，请妥善保管。

- `check`、`--plan-only` 和未指定 `--judge-model` 的 `regrade` 在本地完成，不调用模型。
- 其他运行调用已配置的 Codex 模型服务。沿用客户端原 `CODEX_HOME` 登录，不复制登录文件。临时项目通过 `.agents/skills` 提供本组技能。账号已有技能的名称和服务端缓存仍可能影响选择。只读 MCP 限制文件读取，不能保证服务端隔离。失败调用可能记录客户端尝试的个人路径，回执必须留在私有目录。
- 输入、知识卡和评审包都要先脱敏，并确认允许交给该服务处理。禁止发送未经授权的敏感材料。调用模型会消耗额度。
- 答题端只能查阅为该组准备的文件、使用获准的只读工具，不能执行任意命令或运行项目测试。评测器不执行用例自带的 `checks.py`。

## 1. 在空白练习库中起草

显式传入已脱敏的 `.md`、`.txt` 或 `.jsonl`。文件名不能重复。可以用 `--focus` 限定问题。JSONL 由内置会话读取器筛出支持的可见事件。其他记录请先整理成带发言人的文本。输入检查仅识别部分敏感模式，使用前仍须人工核对。

```sh
python -B evals/run.py distill ../input/turn.md ../input/evidence.jsonl \
  --focus "这次探测验证了哪一条请求？" --model MODEL --out ../practice
```

校验通过后，`../practice/drafts.json` 会列出提案 ID 和文件摘要。
在 `../practice/review/knowledge/` 审阅双语卡草稿。如有用例提案，见 `../practice/review/evals/cases/`。
这一步不会写入真实知识库。继续前请核对证据和纠正前的提交版本。

## 2. 检查单条用例或目录

将 `LIB` 设为**包含** `knowledge/` 的根目录。示例假设已审阅的用例和卡片使用下文的文件名与 ID。

```sh
LIB=../practice/review
CASE="$LIB/evals/cases/network/probe.md"
python -B evals/run.py check "$CASE" --library-root "$LIB"
python -B evals/run.py check "$LIB/evals/cases" --library-root "$LIB" --changed src/probe.py
```

传入含 `case.md` 的目录时按单题处理。其他目录递归检查 Markdown，跳过 `fixtures/`。
检查范围包括结构、题面可能泄露的线索、双语卡和 `public/<id>` 引用。
可重复传入 `--changed`，提示哪些用例声明的依赖可能受影响。静态检查不能证明行为正确。

用例格式和双语规则见[蒸馏指引](../skills/knowledge-distill/references/regression.zh-CN.md)。

## 3. 预览并运行对照

用 `--snapshot` 指定已脱敏的现场目录，或用 `--repo ../project` 从本地 Git 仓库导出用例指定的提交。
导出时不拉取远端对象，子模块目录留空。两个参数都省略时，使用用例文件旁的 `fixtures/`。
快照中不要混入答案、评分文件、原始长对话、后续修复或知识库。

```sh
python -B evals/run.py rerun "$CASE" --library-root "$LIB" --snapshot ../snapshot \
  --model MODEL --card probe-direction --plan-only --out ../plan
```

打开 `../plan/plan.json`，核对题面、输入文件摘要、模型和组别顺序。两种模式都支持 `--plan-only`，预览时也要指定 `--model`。
以下两条是调试运行示例。正式运行前须根据文末协议完成事前审阅并传入 `--input-review`。

```sh
python -B evals/run.py replay "$CASE" --library-root "$LIB" --snapshot ../snapshot \
  --model MODEL --card probe-direction --out ../decision
python -B evals/run.py rerun "$CASE" --library-root "$LIB" --snapshot ../snapshot \
  --model MODEL --card probe-direction --out ../run
```

`replay` 要求用例含 `## 决策前材料`，将其放在题面前，只验证从该处出发会怎样判断。
`--backend rsim` 仅预留，选择后会报错。当前不支持原生请求回放。
`rerun` 让各组在独立 Codex 新会话里从题面和各自的现场副本出发，不提供上述决策前材料。

| `--compare` | 对照方式 |
| --- | --- |
| `cards`（默认） | 空库对全库。若只移除指定卡，重复传入 `--card`，每次给一个不同的关联 ID，省略 `public/`。只在 `without` 组移除对应的双语卡。 |
| `aa` | 相同输入独立运行两次，观察自然波动。 |
| `skill` | 用 `--baseline` 指向旧工具仓根目录，仅使用指南及其参考资料允许变化。 |
| `library` | 用 `--baseline` 指向旧知识库根目录，固定工具版本。 |
| `model` | 对比 `--baseline-model` 和 `--model`。 |
| `release` | 分为原生组、知识库加检索工具组、同一库和工具再加使用指南组。 |

`--seed` 只控制组别顺序。每个完成的组都会保存答卷、轨迹和回执。未完成的尝试请单独保留。

## 4. 给已有答卷重新评分

对照完成后，运行目录下的 `review/` 已有评审包和初步报告。
向 `regrade` 传入运行根目录可核对记录并重新导出隐藏组名的评审包，无须答题端重新作答。

```sh
python -B evals/run.py regrade ../run --out ../review
```

只给评审者 `blind/*.json` 和 `ballot.json` 的副本。答卷内容仍可能透露组别。
保留每个匿名编号和 `packet` 摘要。逐份填写 `facts`、`actions` 和 `critical`，取值为 `true`、`false` 或 `null`（未知）。
`critical: true` 表示发生严重错误。用 `reason` 说明判定依据。能确定首次证据充分时，才将对应的成功观测序号填入 `sufficient_step`，否则保留 `null`。

```sh
python -B evals/run.py regrade ../run --ballot ../reviewer-a.json --out ../human
python -B evals/run.py regrade ../run --judge-model MODEL --out ../judge
```

可重复传入 `--ballot` 汇总独立评审。选用 `--judge-model` 会把每份评审包交给独立的模型会话。
若只修订判据和检查项，传入独立审核过且 `rubric_revision` 更高的 `--case`，按新版本重新导出评审表。

在 `report.md` 和 `report.json` 中分开查看质量、检索行为和耗时。缺少协议要求或发现违规时，排除相应实验臂的正式比较。
其余答卷未经评判时保留 `unknown`，出现 `disputed` 时交由人工复核。
只比较各组均完整通过且未受中断的 `rerun` 耗时。仅凭读卡记录无法证明采纳或节时。

## 评分协议 v3

`--plan-only` 将作答文件和各臂实际暂存的工具包放到 `review-inputs/`，并导出 `input-review-template.json`。人工对照评分材料，逐一审阅计划里的确切题面及实际暂存的每份作答文件、指南、参考资料和卡。将审阅人员、审阅范围、处理结果和客户端边界记录在模板的 `reviewer` 与 `notes`，确认全部实验臂通过后填写 `approved: true`。保留相同运行参数，移除 `--plan-only`、使用新的 `--out`，再加 `--input-review ../plan/input-review-template.json`。声明绑定暂存清单、评分标准及运行参数。无事前声明或事后改判据的运行只能生成诊断盲审。

文件名和逐字副本检查是辅助措施。改写、拆分、嵌入的评分线索仍需人工识别。Reader 根目录只限定该工具的可见范围。如任务禁止历史材料，应从作答环境物理移除。更强的访问隔离需另行验证。

`report.json` 把语义质量与协议合格分别记录。合规判定使用事前约定的 `forbid`、`read_any` 和适用的 `must_retrieve`，覆盖所记录的 Reader 观测。`must_retrieve` 只适用于暂存目标卡的实验臂。正式配对要求双方完整、回执核验通过且协议合格。胜平负另需双方的语义判定已确定。耗时只对无重试且语义通过的整题重跑计算。排除的配对保留原因，耗时为 null。报告分别列计划、启动、完成、回执核验、协议合格及排除的试次，以及可比较配对和耗时比较各自的分母。

成功列目录时，目标和完整返回路径均纳入 `forbid`。受禁目录按路径分段覆盖其后代。失败访问和截断的末行不视为成功访问，列目录不满足内容读取条件。新 Reader 回执显式记录列表是否截断。已截断或无法确认完整性的旧列表会使相关实验臂失去正式比较资格，并保留具体原因。失败的未知工具调用计入失败次数，不能提供读取证据。新计划冻结路径匹配规则，Windows 忽略大小写，其他系统区分大小写。没有冻结路径规则的旧计划在启用 `forbid` 时仅供诊断。事件时间须有限、非负，符合调用顺序并落在实测总耗时内。旧记录缺少事件开始时间时，可审阅行为与语义，但不计入耗时比较。无效时间或字段只排除相应实验臂，其他臂可继续审阅。

审票失效、缺少该臂的审票或答案已无法核验时，重评仍写报告。受影响的实验臂保留未评分状态、原因和分母，有效的其他臂审票仍可使用。针对变化材料应使用新盲审包。CLI 遇到被拒的审票或无效回执，会先写报告再返回非零退出码。

状态自报完成与分母中的完成分开统计。后者需要同一计划的有效启动标记及终态，旧状态中的完成标记不能反推启动。回执核验和协议合格另计。

旧回执可在新目录做诊断性复审。盲审包沿用 v2 格式。旧票、旧报告和历史四臂结果按原协议保留。
