# Reviewed public spans / 公开证据行校验

Reviewed against fixed local Git blobs for the four maintained teaching examples. Dates record span review. Hash the original Git blob lines including line endings with SHA-256. Review the content and applicability separately.

下表只绑定四张维护中的示例卡。按 Git 对象原始换行对含首尾的行段计算 SHA-256。引用支持与适用性另行核验。

Run from the toolkit / 在工具根目录执行

```sh
python -B tools/verify_examples.py /path/to/uni-agent
```

| ID | Date | Source | SHA-256 |
|---|---|---|---|
| avoid-overriding-task-python | 2026-12-26 | verl-project/uni-agent@02760c3d222366d513845401833caed06be79b47:uni_agent/sandbox/base.py#L397-L417 | b9b655cb6bdb6b520e15de25fd744bb213fb883d43060908867afae2a30a23a3 |
| avoid-overriding-task-python | 2026-12-26 | verl-project/uni-agent@78348025ac6a5383ad62f17f78e67e943472caef:docs/source/quickstart/launch-sandbox.md#L512-L512 | b98c235854f59e72a0cca2309e737fde2c112c4924faf63e602d936f1f67b4be |
| resolve-sidecar-task-image | 2026-12-26 | verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:uni_agent/sandbox/base.py#L204-L214 | 286b92452d8cb9eb1456f235e6b6df59f5b6d9a1e9e64c711d4960a41d41ff2d |
| resolve-sidecar-task-image | 2026-12-26 | verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:docs/source/concepts/sandbox.md#L52-L69 | 647455c0cb4a6e9af2d806711c59b1f3741cef975423ded590b2a6e4ad815f54 |
| verify-sidecar-payload | 2026-12-26 | verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:examples/deepseek_harness/Dockerfile.dsh-tool#L31-L43 | c1ee642fbea64a01f0c5bd821a55cdfd0f8dfa7a159823dda68a45090e7d2ab8 |
| verify-sidecar-payload | 2026-12-26 | verl-project/uni-agent@be7acb0039dc4302ceb19c1c04cf3c085641d76a:docs/source/quickstart/launch-sandbox.md#L518-L526 | a26551ef09e9daa6dc3aab63889dce2162b91a9857065bf92a5a6ed098e1537d |
| separate-swe-task-and-tool-runtimes | 2026-12-26 | verl-project/uni-agent@6d895be5bbddb0dd7c9b191b4b5aeeeddee25735:examples/mini_swe_agent/task_config_mini_swe_agent.yaml#L45-L63 | 42dd8a797b572bb967e54113e10d2f2cf263380ed2f7db5d7f60dd5c43a9ed4b |
| separate-swe-task-and-tool-runtimes | 2026-12-26 | verl-project/uni-agent@6d895be5bbddb0dd7c9b191b4b5aeeeddee25735:uni_agent/tasks/swe_bench/reward.py#L122-L144 | 5bb1b71b6749213b090827e2262330ec1ab7fbbf38977b7d8071707f665634b6 |
| separate-swe-task-and-tool-runtimes | 2026-12-26 | verl-project/uni-agent@6d895be5bbddb0dd7c9b191b4b5aeeeddee25735:uni_agent/agents/mini_swe_agent/agent.py#L40-L64 | fea7371b715e7d8efac8088c59cac4c9966ca9b4aac78f51753920463811847c |
