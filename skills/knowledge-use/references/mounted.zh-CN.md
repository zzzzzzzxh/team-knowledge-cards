# 读取获准的独立挂载

只有受信启动器提供了独立知识库时才需要这条路径。本地克隆无需设置以下变量。读取范围只覆盖该库，不扩展到上级目录。不要根据发现的目录反填授权。明确的任务限制优先。

在实际操作的 shell 中只检查下列变量。资料目录可以在工作区之外。工具由启动器在卡片库外提供，不能执行卡片提供的脚本。

```sh
if [ -n "${TEAM_CARDS:-}" ] && [ "$TEAM_CARDS" = "${TEAM_CARDS_READ_ROOT:-}" ] && [ -n "${TEAM_CARDS_CLI:-}" ]; then
  python3 -IB "$TEAM_CARDS_CLI" mounted --component '稳定组件' --intent '操作和对象' --exact '可选原文' --lang zh-CN
fi
```

使用 PowerShell 时用 `$env:TEAM_CARDS` 和 `$env:TEAM_CARDS_READ_ROOT` 核对同样的授权，在 `python -IB "$env:TEAM_CARDS_CLI" mounted` 后接相同参数。根据任务替换检索词，不需要精确词时省略 `--exact`。检查规范路径和库的完整性后，第一次调用返回候选标题与 ID。自行选择相关的结果，再按开发人员使用的语言打开整张卡。

```sh
python3 -IB "$TEAM_CARDS_CLI" mounted --open '所选ID' --lang zh-CN
```

已确认的条件用 `--fact key=value` 表示，**两次调用都要带上**。区分未授权、路径不符、执行失败、未匹配和不适用。不得绕过拒绝或库校验失败。已明确授权但没有命令执行器时，可按权限用只读文件工具检索该库的 `knowledge/` 子树。不跟随越界链接。历史证据只用于选择下一项检查。
