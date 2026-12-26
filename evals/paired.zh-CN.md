# 怎么评蒸馏和使用

[English](paired.md) · [方法依据](../docs/methods.zh-CN.md) · [既有评测接口](README.zh-CN.md)

## 先核一次来源

```sh
python -B -X utf8 tools/verify_examples.py
python -B -X utf8 tools/verify_examples.py /path/to/uni-agent
python -B -X utf8 tools/knowledge.py cite avoid-overriding-task-python --library public --date 2026-12-26 --locator 'verl-project/uni-agent@02760c3d222366d513845401833caed06be79b47:uni_agent/sandbox/base.py#L397-L417'
```

首条只对照[公开行段清单](../docs/source-digests.md)。第二条需要已有完整 Git 对象，按原始换行核对字节，不联网或切换分支。缺少版本就标记未验证。第三条把日期、来源和卡 ID 绑在一起，查询旧版本还要加 `--as-of`。有效引用也可能答非所问，请核实语义。切勿拿同一卡的两个来源拼接日期和定位。

## 评蒸馏

先由领域人员从获准记录标出独立决策、失败尝试、关键行、未证实说法、反例和过期条件，再让 Agent 看材料。不要给它参考答案。用同一输入分别运行旧版和新版。这里用内置练习演示。下一行会调用已登录 Codex，服务须有权读取材料，并可能产生费用。输出必须是仓外全新私有目录。

```sh
python -EB -X utf8 evals/run.py distill examples/observations.md --cards-only --model MODEL --out ../draft-01
```

看 `answer.md`，再看 `review/knowledge/`。按决定记录有证据且可操作的草稿数、遗漏数、额外无依据规则、错误引用、错误概括、语言不一致、需人工改写处和复核耗时。无法解析的草稿保留为失败。区分程序能核对的定位、语义支持与真实运行证据。未显示的材料不应由模型编造。只把核实过的草稿对放入独立练习库，不能直接发布。在另一个不含原始对话的会话测试复用。

## 四组静态对照

在仓库根目录执行。先将 `MODEL` 换为可用模型。第一行只生成计划。检查 `plan.json`、`inputs/` 与时间范围，确认模型能接收所有材料后才运行第二行。一个完整示例会调用 8 个新会话。要验证前一版，请把 `--previous .` 改为已审阅的旧版本目录。保持点号时新旧两组完全相同，属于 A/A 噪声对照。

```sh
python -EB -X utf8 evals/paired.py --out ../pair-01 --fixture examples/practice/project --work-file proposal.md --task examples/practice/request.md --rubric examples/practice/criteria.md --cutoff 2026-12-26 --previous . --library . --model MODEL --rounds 2 --effort low --timeout 360
python -EB -X utf8 evals/paired.py --out ../pair-01 --execute --input-review ../pair-01/input-review-template.json
```

- `none` 不提供本库或指南。`previous` 与 `current` 使用同一卡库、可执行工具、预算和领域参考，唯一有意变化是使用指南和它的参考 Markdown。旧目录的 Python 不会被执行。此设计不评估历史工具版本的影响。
- `bm25` 使用同一问题检索双语合并文档，英文标识符与中文二元组，参数 k1=1.2、b=0.75，正分前二作为引用材料注入。额外输入计入成本。直供不算自然触发。`--no-bm25-injection`（旧别名 `--restricted`）只关闭 BM25 题面注入，两个 Skill 臂仍能读取暂存的卡库。若任务禁止历史材料，必须从所有作答环境物理移除这些材料，并选用能在无历史材料下运行的实验臂。
- 每个任务单独运行。默认两轮顺序相反，四轮覆盖每个位置。会话之间不共享任务记录，可能共享服务缓存和账号级技能描述。禁止访问题外资料，工具只读。评测日志可能包含请求过的路径，必须私有。不要从他人提供的输出目录执行未经核验的计划。
- 正式留出要先冻结题、旧卡、源码、模型、判据和顺序，按问题根因与实际可见时间排重。只交付指定版本，排除 Git 历史、答案、未来修复和依赖案例。卡库须物理裁剪，传入晚于截止日或缺日期的卡会拒绝。不能把回归、同一问题改写、按现有卡挑题或从合入说明反构的题列为独立。公开练习只能验证流程。
- 每轮保留 `prompt.txt`、`trace.jsonl`、`receipt.json`、`outcome.json`、`answer.md` 及输入清单。失败可能只有部分文件。用独立编号分离答卷和组别，评审先核事实、动作、当前依据和严重错误，再按原文裁决分歧。另记入口读取、检索、正文、采用、错误引用和不该查时是否越界。按任务配对列胜平负，分组报告耗时、失败、工具调用、总输入、其中缓存和输出。没有服务账单就不换算费用。不要用单次最优结果、次数堆叠或结构校验宣布收益。

冻结时用 `--work-file` 逐个列出允许作答端读取的文件，路径相对 `--fixture`。运行第二条命令前，人工对照 `reviewer/rubric.md` 和其他评分材料，逐一审阅确切题面、所选文件、各臂暂存的指南、参考资料、卡片以及 `inputs/bm25.json` 的实际注入内容。填写审阅模板的 `reviewer` 和 `notes`，记录审阅范围、处理结果和客户端边界。全部实验臂通过时再将 `approved` 设为 `true`。计划绑定的声明会存入 `execution.json`。机器检查覆盖已知文件名和评分原文哈希。改写、嵌入、拆分的评分提示需要人工识别。Reader 只开放暂存根目录，同用户文件系统访问边界仍需另行验证。

未签审时须显式使用 `--execute --debug` 进行诊断。v3 要求新目录，旧计划及结果原样保留，不能续跑。`summary.json` 统计计划、启动、完成并保留失败原因。Runner 将全部试次排除在正式比较之外，协议合格数待独立盲审与合规复核后确认。外部报告应分别给出协议合格试次和可比配对的分母，并注明每个未完成或不合规配对的排除原因。成功列出的路径与内容读取分开记录，供外部裁定。事件时间无效时，试次保留为未完成。 `paired.py` 没有接入 `run.py regrade`，历史结果沿用原协议。

## 三端真实运行验收

在有权处理公开例子的独立开发环境中，确认实际客户端版本、启动器、登录来源、模型和工具权限。建议用空白项目、只读查看和临时练习库。首轮不点名 Skill。先问“请把这次解决问题的经验按独立决定整理成可复用的双语知识卡，先展示完整草稿”，给出选定材料。核实并批准练习副本后，全新会话只发业务问题。检查是否真的读了新卡，是否给出可核实来源，以及能否完成真实操作或指出还缺的验证。

- Codex 使用上述入口或新会话。命令行输出和工具轨迹都要留档。`--with-guidance` 是单独试验条件，会修改个人全局说明，先 dry-run。不要将这一组混为客户端默认自动触发。
- Claude Code 用 `claude --version`、`claude auth status` 核对，再以独立获准的配置运行 `claude -p --verbose --output-format stream-json --no-session-persistence --strict-mcp-config --permission-mode dontAsk --tools "Read,Glob,Grep,Skill"`，从标准输入提供任务。看初始化清单、调用结果、最终错误字段和用量。HTTP 401 或未加载技能不算成功。原始事件可能敏感。
- DSH 见[启动与登录边界](../adapters/dsh/runtime.zh-CN.md)。已配置授权的开发端可用 `dsh --profile headless --json`，从标准输入给任务。只使用独立获准的环境并保持已有权限，不能把任务镜像中的程序当作开发端模型。

最后另测纯翻译、只限给定材料、查无适用记录、同条件两条相反建议、过期记录、把一张卡的日期和另一张卡的定位拼在一起。逐例记是否打开了正文与是否误用。登录缺失时停止，不模拟补齐。
