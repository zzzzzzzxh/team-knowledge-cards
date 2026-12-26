## DeepSeek Harness 开发客户端

启用技能插件并允许用户调用时使用 `/knowledge-use` 和 `/knowledge-distill`。检查同名宿主命令冲突。自动选择还需允许模型调用。宿主已注入正文时直接使用，避免重复加载。适配仅用于开发侧，不改动训练沙箱。

先看当前会话和获准且已启用的记忆服务。宿主提供会话查询接口时，`ctx.sessionQuery.readSurface(id)` 可读有效上下文，`ctx.sessionQuery.readSession(id)` 可核对指定会话的原始事件。否则使用指定导出。区分训练题面和开发人员指令，对压缩重发或流式重复的事件去重。禁止扫描会话目录或绕过已关闭的记忆功能。

### 仅供开发者手动验证

技能运行时不要启动第二个客户端。如需预检，在工具库根目录执行下方命令。替换为可信的本机 Node 可执行文件绝对路径和 DSH 包中 `package.json` 所在目录的绝对路径。

```sh
python -IB adapters/dsh/preflight.py --node "/path/to/node" --dsh "/path/to/node_modules/@deepseek-ai/dsh"
```

预检在临时用户目录中核对版本，仅运行 `--version`，不启动 profile，不发送任务。退出码 0 只确认启动器可用。`blocked-no-default-source` 表示启动环境和当前目录没有[默认凭据来源](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/credentials/credentials-local/README.md)。`unverified` 表示存在变量名或文件。预检不读取其内容，也不核验登录、自定义服务或额度。

复用 [DSH 已登录账号](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/account/deepseek-account/README.md)时，在获准的原 profile 中选择该账号提供的模型。需要隔离时，仅在测试终端将 `DSH_HOME` 和 `DSH_AGENTS_HOME` 分别指向两个全新的临时空目录，并从不含 `.env` 的空目录启动。新目录没有原有登录和技能注册信息。请在其中通过 DSH 登录，或使用获准的 [Settings → Models 中的 API 配置](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/user/guide/providers.md)。不要复制凭据或借用其他客户端的登录。

单独核对 headless 配置选择的模型服务。仅在获准发送合成提示词并承担可能的费用后，才使用已核对的安装运行 `dsh --profile headless "Reply OK without tools"`。必要时将 `dsh` 替换为上述 Node 可执行文件及包内的 `lib/bin.js` 两项路径。核对响应，认证或额度异常时停止。再单独确认两个技能在当前清单中，并检查是否实际读卡、用当前证据核实结论。请勿公开 [headless 输出](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/bundle/headless/README.md)。
