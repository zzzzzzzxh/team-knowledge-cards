## DeepSeek Harness development client

Use `/knowledge-use` or `/knowledge-distill` when the skill plugin and user invocation are enabled. Check for conflicting host commands. Automatic selection also needs model invocation enabled. If skill content was already injected, use that copy. This integration is for developers and leaves training sandboxes unchanged.

Use the current session and any authorized, enabled memory service. If the host exposes session queries, `ctx.sessionQuery.readSurface(id)` gives the effective context and `ctx.sessionQuery.readSession(id)` can verify raw events in the selected session. Otherwise use a selected export. Distinguish a training task from a developer instruction, and deduplicate compacted or streamed events. Never browse session directories or bypass disabled memory.

### Optional manual check for developers

Do not start a second client from this skill. From the toolkit root, substitute absolute paths to a trusted installed Node executable and the directory containing the DSH package's `package.json`.

```sh
python -IB adapters/dsh/preflight.py --node "/path/to/node" --dsh "/path/to/node_modules/@deepseek-ai/dsh"
```

The check compares versions in a temporary home. It runs only `--version`, starts no profile and sends no task. Exit 0 confirms the launcher. `blocked-no-default-source` means the invoking environment and directory lack [default credential sources](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/credentials/credentials-local/README.md). `unverified` means a variable name or file exists. Contents, login, custom providers and quota remain unchecked.

To reuse an existing [DSH sign-in](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/account/deepseek-account/README.md), select an account model in its approved profile. For isolation, set `DSH_HOME` and `DSH_AGENTS_HOME` to separate empty temporary directories in a test shell only. Start in an empty directory without `.env`. A fresh home lacks saved logins and skill registrations. Sign in there through DSH or use an approved [API setup under Settings → Models](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/user/guide/providers.md). Never copy credentials or borrow another client's login.

Check the provider selected for the headless profile separately. Only with approval to send a synthetic prompt and incur usage charges, run `dsh --profile headless "Reply OK without tools"` using the checked installation. If needed replace `dsh` with the same Node executable followed by the package's `lib/bin.js`. Verify the response. Stop on authentication or quota errors. Separately confirm both skills in the active catalog, then check an actual card read and verification against current evidence. Keep [headless output](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/bundle/headless/README.md) private.
