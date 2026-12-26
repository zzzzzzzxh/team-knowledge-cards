# Offline walkthrough for drafting and retrieving a card

[简体中文](onboarding.zh-CN.md) · [Daily workflow](usage.md) · [Validation record](validation.md)

Draft a bilingual card in a temporary library, then check when a search should return it and when it should be excluded. To try the skills directly in a conversation, start with the [quick start](../README.md).

Open PowerShell 7 in the repository root and use Python 3.9 or later. Run the blocks in order in the same terminal. They use temporary directories and isolated configuration without calling a model. Section 4 also explains how to verify a real client separately.

## 1. Draft and review a pair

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

Use the templates as a synthetic draft, with the sole observation recorded in `probe.txt`. `preview` reads two separately fenced complete Markdown documents from UTF-8 stdin. Expect `action=create` and exit 0, then exit 1 for the single-language input. `Test-Path` should print `False`. For actual distillation, supply approved evidence to [knowledge-distill](../skills/knowledge-distill/SKILL.md), preserve distinct decisions and verify each claim in both languages.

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

Compare both languages with line 1 of `probe.txt` before approving. It documents one inbound health response. Outbound access is unknown. If you approve this synthetic pair for the practice library, recheck the review value and save both files. A changed draft, destination or existing card calls for a fresh review. A successful strict check verifies structure and locator format. The reviewer confirms claim support.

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

## 2. Reuse and test negative cases

Expect a candidate and a body between `BEGIN_TEAM_CARD` and `END_TEAM_CARD`. `cite` checks one exact observation date and locator. Expect empty stdout and exit 0 for the nonsense query. Expect exit 1 and no body for an excluded fact or pre-observation cutoff. If the task forbids lookup, skip the lookup itself. For unknown or conflicting conditions, check current evidence before acting. See [knowledge-use](../skills/knowledge-use/SKILL.md).

```powershell
python -IB -X utf8 tools/knowledge.py --config "$cfg" brief "distinguish-probe-direction" --lang zh --library onboarding-lab --fact probe=client-to-sandbox --fact goal=outbound-check
python -IB -X utf8 tools/knowledge.py --config "$cfg" open distinguish-probe-direction --lang zh --library onboarding-lab --fact probe=client-to-sandbox --fact goal=outbound-check
python -IB -X utf8 tools/knowledge.py --config "$cfg" cite distinguish-probe-direction --library onboarding-lab --date 2026-12-01 --locator 'record:synthetic/probe.txt#L1'
python -IB -X utf8 tools/knowledge.py --config "$cfg" brief "zzonboardingnomatchzz" --library onboarding-lab
python -IB -X utf8 tools/knowledge.py --config "$cfg" open distinguish-probe-direction --library onboarding-lab --fact goal=client-health-only
python -IB -X utf8 tools/knowledge.py --config "$cfg" open distinguish-probe-direction --library onboarding-lab --as-of 2026-11-30
```

## 3. Move an existing pair

This scratch library contains one card and has no inbound links. Move both languages together and retain the ID and domain. For a real migration, use the [card naming and link contract](../skills/knowledge-distill/templates/CARD.md), preserve a rollback copy, check links in both languages and coordinate the pair move with an authorized reviewer. Where linked, update the relative paths and preserve supported explicit anchors. A rejected link needs review and repair before acceptance. The check below should pass, the old file checks should both print `False`, and `open` should return the new path.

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

## 4. Verify client layers separately

Rehearse **copy registration** in the temporary home. Expect `False` after the first dry run, then `installed` and finally `absent` for all three clients. The copies refer back to the checkout. For actual registration use the [client setup](../adapters/README.md).

```powershell
python -IB -X utf8 install.py install --client all --home "$homeDir" --dry-run
Test-Path -LiteralPath (Join-Path $homeDir ".codex/skills")
python -IB -X utf8 install.py install --client all --home "$homeDir"
python -IB -X utf8 install.py status --client all --home "$homeDir"
python -IB -X utf8 install.py uninstall --client all --home "$homeDir" --dry-run
python -IB -X utf8 install.py uninstall --client all --home "$homeDir"
python -IB -X utf8 install.py status --client all --home "$homeDir"
```

| Layer | Evidence |
|---|---|
| Local registration | Preview paths, command outputs and exit codes, and status for each client. |
| Client discovery | In a fresh session, record the client version, launcher, scan root and both names in the active skill list. Record explicit path reads and named invocations separately. |
| Live model end-to-end | Use an approved environment and synthetic inputs. Ask one fresh session to draft from `probe.txt` without naming a Skill. In another session expose only the practice library and ask whether inbound health proves outbound access. Record Skill entry, actual card-body read, evidence and final answer separately. Include a translation limited to supplied text to check that lookup is skipped. |
| Effect | Freeze paired tasks and review them as below. |

See the [paired protocol and live steps](../evals/paired.md). The recorded Claude Code attempt stopped at HTTP 401. DSH has no recorded real model inference. Successful live end-to-end checks remain outstanding for both. Copy registration alone only exercises local files. The temporary home contains no existing client configuration or login.

## 5. Freeze an evaluation plan offline

This bundled fictional task overlaps a public card. It rehearses planning. Two Skill arms use identical Skill content with `--previous .`. The placeholder model is recorded in the plan and no request is sent. For live evaluation, freeze a fresh plan with the actual model and follow the [paired protocol](../evals/paired.md).

```powershell
python -EB -X utf8 evals/paired.py --out (Join-Path $trial "pair-plan") --fixture examples/practice/project --work-file proposal.md --task examples/practice/request.md --rubric examples/practice/criteria.md --cutoff 2026-12-26 --previous . --library . --model plan-only-placeholder --rounds 2 --effort low --timeout 360
```

Pair runs by task and round using the same snapshot, prompt and budget. Independently read the exact staged inputs, including any BM25 injection, against the rubric. Record the reviewer, scope and approval bound to the plan, and repeat review after changes. Automatic checks cannot recognize all paraphrases or embedded clues. For no-history tasks, physically remove history from all answering environments. Disabling BM25 injection leaves the Skill arms' staged cards available. Temporary directories and a read-only Reader define local access paths. Host and service boundaries need separate verification.

Report counts for planned, started, completed, valid receipts, protocol-eligible and excluded trials with reasons, then the comparable pairs and narrower timing denominator. Retain timeouts, invalid receipts, violations and missing required reads. Use blind human review for facts, actions, evidence and severe errors. The four-arm runner leaves formal inclusion pending independent review. See [single-case evaluation and regrade](../evals/README.md).

Keep exact commands, inputs and hashes, commit/tree, versions, stdout, stderr, exit codes and skipped reasons. For live work also keep model settings, tool receipts, answers and review decisions. Share only redacted evidence. The [historical summary](validation.md) reports 0 card-body reads in 12 natural-selection attempts and 0 independent natural holdout tasks. Re-run this walkthrough on the final integrated tree.
