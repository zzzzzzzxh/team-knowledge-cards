# 方法来源与适用边界

[English](methods.md) · [评测指南](../evals/README.zh-CN.md) · [贡献说明](../CONTRIBUTING.zh-CN.md)

核对日期为 2026 年 12 月 26 日。下表说明借鉴了哪些机制。没有复跑公开榜单，不能据此声称领先。

|来源与版本|本仓采用|可比性与取舍|
|---|---|---|
|[Agent Skills 官方规范](https://agentskills.io/specification) 与[源码快照 83021e2](https://github.com/agentskills/agentskills/tree/83021e2be457a9b6679148719c1f6074f0ad975e)|名称与目录一致，简明描述适用条件，按需读参考资料和脚本。|标准入口是 `SKILL.md`。中文副本和知识卡字段是本仓约定。|
|[Codex 官方发现规则](https://developers.openai.com/codex/skills/) 与 [Claude Code 官方文档](https://code.claude.com/docs/en/skills)，滚动版本|分开测试可见、自动选择、打开正文及显式调用。|注册成功无法保证任务一定触发。插件与链接的命令名称有差异。|
|[DeepSeek Harness e018ed8](https://github.com/deepseek-ai/deepseek-harness/tree/e018ed8b99eca2bef24dcd5299146e4e9ab002c4)|独立核对开发端启动器、配置、登录来源与技能插件。|任务镜像不代表开发端能力。|
|[BBuf 技能集合 dcc3f82](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS/tree/dcc3f82c6c6aa714acaf0cee086f81b757dfa49a)|共享技能目录，按任务查阅参考材料和领域示例。|本仓保留两个入口，领域分类独立演进。|
|[Agent Skills 评测指南](https://agentskills.io/skill-creation/evaluating-skills) 和 [Anthropic skill-creator 719bc4d](https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/SKILL.md)|区分对照、过程、耗时与独立判分。|私有题和评分票留在仓外，公开练习不能算留出测试。|
|[BEIR v4，2021](https://arxiv.org/abs/2104.08663v4)|增加仅用题面查询的 BM25 对照，把直接注入与主动选择分开。|小卡库不具备该基准的规模和相关性标注，不对比公开检索分数。|
|[ALCE v2，2023](https://arxiv.org/abs/2305.14627v2)|逐项判断依据能否支撑结论，核查引用是否真的对应原件。|程序只能核对 ID、日期和来源，语义仍要复核。|
|[LiveCodeBench v2，2024](https://arxiv.org/abs/2403.07974v2) 和 [LongMemEval v2，2025](https://arxiv.org/abs/2410.10813v2)|冻结时间窗口，分别检查检索、旧结论变化、证据不足时的行为。|无法凭历史反构排除模型早已见过的内容。过滤日期也无法撤销后续改写。|
|[Anthropic 评测实践，2026-01-09](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)|任务结果、执行轨迹、尝试次数和成本分开记，按原证据裁决分歧。|静态建议不能代表业务运行成功。|

## 名称兼容

技能名称、`tools/knowledge.py` 和 `evals/run.py` 保持不变。[日常使用](usage.zh-CN.md)说明如何试用样例。[来源索引](sources.zh-CN.md)列出固定源码行段及复核日期。历史实验绑定当时文件哈希和修订。即使 ID 相同，改过内容就是新快照。更新来源不能改写旧评分规则。
