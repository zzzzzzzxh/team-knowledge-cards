# 离线练习 · 从起草知识卡到验证检索

[English](onboarding.md) · [日常使用](usage.zh-CN.md) · [验证记录](validation.zh-CN.md)

这份练习带你在临时知识库里起草一张双语卡，再用适用和不适用的两个场景验证检索行为。适合想了解卡片如何保存、如何被排除的开发人员。只想在对话里试用两个 Skill，可以直接看[快速开始](../README.zh-CN.md)。

在仓库根目录打开 PowerShell 7，使用 Python 3.9 或更高版本，按顺序在同一个终端执行。命令使用临时目录和独立配置，不调用模型。第 4 节另列出了真实客户端的验证要求。

## 1. 起草和复核双语卡

```powershell
$trial = Join-Path ([IO.Path]::GetTempPath()) ("tkc-onboarding-" + [guid]::NewGuid().ToString("N"))
$homeDir = Join-Path $trial "home"
$lab = Join-Path $trial "library"
$cfg = Join-Path $trial "libraries.json"
$null = New-Item -ItemType Directory -Path $trial
$null = New-Item -ItemType Directory -Path $homeDir, $lab

$PSVersionTable.PSVersion.ToString()
git rev-parse HEAD 'HEAD^{tree}'
python -IB -X utf8 --version
$null = @{knowledge_bases = @(@{id = "onboarding-lab"; root = $lab; visibility = "public"})} |
    ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $cfg -Encoding utf8
python -IB -X utf8 tools/knowledge.py --config "$cfg" libraries
```

用随仓模板作合成草稿，唯一观测写入 `probe.txt`。`preview` 从 UTF-8 标准输入读取两个分别用 Markdown 围栏包住的完整文档。预期双语稿显示 `action=create` 并退出 0，单语稿退出 1，`Test-Path` 输出 `False`。实际蒸馏时，把获准材料交给 [knowledge-distill](../skills/knowledge-distill/SKILL.zh-CN.md)，保留独立决定，逐项核实双语表述。

````powershell
$templates = "skills/knowledge-distill/templates"
$en = (([IO.File]::ReadAllText((Join-Path (Get-Location).Path "$templates/CARD.md")) -split '```markdown\r?\n', 2)[1] -split '```', 2)[0].Trim()
$zh = (([IO.File]::ReadAllText((Join-Path (Get-Location).Path "$templates/CARD.zh-CN.md")) -split '```markdown\r?\n', 2)[1] -split '```', 2)[0].Trim()
$source = ' `2026-12-01` `record:synthetic/probe.txt#L1`'
$record = Join-Path $trial "probe.txt"
'2026-12-01 synthetic probe P: client to sandbox /health returned HTTP 200; no outbound result recorded.' |
    Set-Content -LiteralPath $record -Encoding utf8
$en = $en.Replace("## What the evidence shows", "## What the evidence shows$([char]10)**Source**$source")
$zh = $zh.Replace("## 依据与判断", "## 依据与判断$([char]10)**来源**$source")
$fence = '```'
$pair = "${fence}markdown`n$en`n$fence`n${fence}markdown`n$zh`n$fence"
$OutputEncoding = [Text.UTF8Encoding]::new($false)
$preview = $pair | python -IB -X utf8 tools/knowledge.py --config "$cfg" preview --library onboarding-lab --topic networking
if ($LASTEXITCODE -ne 0) { throw "Preview rejected" }
$preview
"${fence}markdown`n$en`n$fence" | python -IB -X utf8 tools/knowledge.py --config "$cfg" preview --library onboarding-lab --topic networking
if ($LASTEXITCODE -ne 1) { throw "Expected the single-language draft to be rejected" }
Test-Path -LiteralPath (Join-Path $lab "knowledge")
````

先对照 `probe.txt` 第 1 行审核两份草稿。只观测到了入站健康响应，出站结果未知。若批准练习稿，运行下段重验审阅值并保存两份文件。草稿、目标或既有卡发生变化时重新审阅。严格检查验证结构和来源定位格式，结论是否有证据支持由评审人确认。

```powershell
$review = [regex]::Match(($preview -join "`n"), '(?m)\breview=([a-f0-9]+)\b').Groups[1].Value
if (!$review) { throw "Preview has no review value" }
$pair | python -IB -X utf8 tools/knowledge.py --config "$cfg" preview --library onboarding-lab --topic networking --expect "$review"
if ($LASTEXITCODE -ne 0) { throw "Preview changed" }
$topic = Join-Path $lab "knowledge/networking"
$null = New-Item -ItemType Directory -Path $topic
$en | Out-File -LiteralPath (Join-Path $topic "distinguish-probe-direction.md") -Encoding utf8 -NoClobber
$zh | Out-File -LiteralPath (Join-Path $topic "distinguish-probe-direction.zh-CN.md") -Encoding utf8 -NoClobber
python -IB -X utf8 tools/knowledge.py --config "$cfg" check --review --grounded --library onboarding-lab
```

## 2. 复用及反例验证

预期查到候选，并在 `BEGIN_TEAM_CARD` 和 `END_TEAM_CARD` 之间读到正文。`cite` 核对同一条观察的日期和定位。无关检索应退出 0 且标准输出为空。事实不适用或截止日早于观测时均应退出 1、无正文。任务明确禁止查历史时，直接跳过检索。条件未知或有冲突时，先看当前证据。参见 [knowledge-use](../skills/knowledge-use/SKILL.zh-CN.md)。

```powershell
python -IB -X utf8 tools/knowledge.py --config "$cfg" brief "distinguish-probe-direction" --lang zh --library onboarding-lab --fact probe=client-to-sandbox --fact goal=outbound-check
python -IB -X utf8 tools/knowledge.py --config "$cfg" open distinguish-probe-direction --lang zh --library onboarding-lab --fact probe=client-to-sandbox --fact goal=outbound-check
python -IB -X utf8 tools/knowledge.py --config "$cfg" cite distinguish-probe-direction --library onboarding-lab --date 2026-12-01 --locator 'record:synthetic/probe.txt#L1'
python -IB -X utf8 tools/knowledge.py --config "$cfg" brief "zzonboardingnomatchzz" --library onboarding-lab
python -IB -X utf8 tools/knowledge.py --config "$cfg" open distinguish-probe-direction --library onboarding-lab --fact goal=client-health-only
python -IB -X utf8 tools/knowledge.py --config "$cfg" open distinguish-probe-direction --library onboarding-lab --as-of 2026-11-30
```

## 3. 迁移既有双语卡

练习库只有一对卡，无入链。移动两份文件并保留 ID 和 domain。实际迁移参照[命名和链接规范](../skills/knowledge-distill/templates/CARD.zh-CN.md)，先保留回滚副本，由有权评审者复核，协调双语文件同时迁移。逐一更新入链的相对路径，并保留两种目标语言中受支持的显式锚点。链接报错须审阅、修复和重验。预期旧路径检查均输出 `False`，严格检查通过，`open` 返回新路径。

```powershell
$migrated = Join-Path $lab "knowledge/probes"
if (Test-Path -LiteralPath $migrated) { throw "Destination already exists" }
$null = New-Item -ItemType Directory -Path $migrated
$names = "distinguish-probe-direction.md", "distinguish-probe-direction.zh-CN.md"
$before = foreach ($name in $names) { (Get-FileHash -LiteralPath (Join-Path $topic $name)).Hash }
foreach ($name in $names) { Move-Item -LiteralPath (Join-Path $topic $name) -Destination $migrated -ErrorAction Stop }
$after = foreach ($name in $names) { (Get-FileHash -LiteralPath (Join-Path $migrated $name)).Hash }
if (Compare-Object $before $after -SyncWindow 0) { throw "Card bytes changed" }
foreach ($name in $names) { Test-Path -LiteralPath (Join-Path $topic $name) }
python -IB -X utf8 tools/knowledge.py --config "$cfg" check --review --grounded --library onboarding-lab
python -IB -X utf8 tools/knowledge.py --config "$cfg" open distinguish-probe-direction --lang en --library onboarding-lab
```

## 4. 分层验证客户端

下段只在临时 home 演练**复制注册**。首次预览后的检查应显示 `False`，然后三端状态应先显示 `installed`，移除后显示 `absent`。复制的入口仍引用检出目录。真实注册见[客户端配置](../adapters/README.zh-CN.md)。

```powershell
python -IB -X utf8 install.py install --client all --home "$homeDir" --dry-run
Test-Path -LiteralPath (Join-Path $homeDir ".codex/skills")
python -IB -X utf8 install.py install --client all --home "$homeDir"
python -IB -X utf8 install.py status --client all --home "$homeDir"
python -IB -X utf8 install.py uninstall --client all --home "$homeDir" --dry-run
python -IB -X utf8 install.py uninstall --client all --home "$homeDir"
python -IB -X utf8 install.py status --client all --home "$homeDir"
```

| 层次 | 证据 |
|---|---|
| 本地注册 | 预览目标、命令输出及退出码、各端状态。 |
| 客户端发现 | 新会话的客户端版本、启动器、扫描根目录及实际技能清单内的两个入口。单独记录按路径读和显式调用。 |
| 真实模型端到端 | 仅用获准环境和合成输入。一个新会话用 `probe.txt` 请模型起草，题面不点名 Skill。另开会话，只开放练习库，问入站健康能否证明出站访问。分别记录入口、实际正文读取、依据和答卷。另测仅翻译所给文本时是否跳过查卡。 |
| 卡片效果 | 冻结配对任务后独立评审。 |

见[配对协议与三端验收入口](../evals/paired.zh-CN.md)。Claude Code 历史实跑停在 HTTP 401，DSH 尚无真实模型推理记录，两端均未完成成功的真实端到端验证。复制注册只检查本地文件。临时 home 无原客户端配置和登录。

## 5. 离线冻结评测计划

内置虚构题与公开卡片重合，用于演练评测流程。`--previous .` 使两个 Skill 臂使用相同的 Skill 内容。占位模型名只写入计划，本命令不发请求。实跑需用实际模型另行冻结，按[配对协议](../evals/paired.zh-CN.md)复核。

```powershell
python -EB -X utf8 evals/paired.py --out (Join-Path $trial "pair-plan") --fixture examples/practice/project --work-file proposal.md --task examples/practice/request.md --rubric examples/practice/criteria.md --cutoff 2026-12-26 --previous . --library . --model plan-only-placeholder --rounds 2 --effort low --timeout 360
```

按任务和轮次配对，同一配对固定快照、题面和预算。人工对照判据审阅确切暂存输入及 BM25 注入，将审阅人、覆盖范围和审批绑定到计划。输入变化后重新审阅。自动检查无法识别所有改写或嵌入线索。禁止查历史时，从所有作答环境彻底移走历史材料。禁用 BM25 注入后 Skill 臂仍能读取暂存卡。临时目录和只读 Reader 描述本地访问路径，主机与服务端边界需另验。

分别报告计划、启动、完成、有效回执、协议合格及按原因排除的试次，再报告可比配对数与更严格的耗时分母。保留超时、回执无效、违规及应取卡而未取的记录。人工盲审核实事实、动作、依据和严重错误。四臂运行器的正式纳入需另行复核。单题报告见[评测与重评](../evals/README.zh-CN.md)。

逐项留存确切命令、输入和指纹、提交和树、版本、标准输出和错误、退出码或跳过原因。实跑另存模型配置、工具回执、答卷及审阅结论。只分享脱敏证据。[历史汇总](validation.zh-CN.md)中的自然选择 12 次均未读取卡片正文，独立自然留出 0 道。最终整合树确定后重新执行本指南。
