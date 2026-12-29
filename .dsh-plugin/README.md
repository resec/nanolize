# nanolize for DeepSeek Harness (dsh)

A dsh plugin bundle with the four nanolize skills (`nanolize`, `nanolize-run`,
`nanolize-product`, `simplify-code`) and the nanolize MCP server.

## Requirements

- DeepSeek Harness 0.4.0-rc.1 or later. The MCP tools need dsh's MCP manager, which the
  `web`, desktop and `sdk` profiles carry; the `headless` profile does not, so there the
  bundle adds the skills only.
- nanolize 1.2 installed and its `nanolize` command on the PATH dsh starts with:
  `uv tool install --python 3.12 git+https://github.com/NVlabs/nanolize.git`.

## Install

From the nanolize repository (replace `main` with a commit hash to pin a release;
`path:` names this directory inside it):

```bash
dsh plugin --profile web add 'git+https://github.com/NVlabs/nanolize.git#main&path:/.dsh-plugin'
```

Or from a checkout of the repository:

```bash
dsh plugin --profile web add "file:$PWD/.dsh-plugin"
```

`dsh plugin add` installs the package into the profile and enables its bundle. Start or
restart the profile afterwards.

## What it adds

- **Skills**: `/nanolize`, `/nanolize-run`, `/nanolize-product` and `/simplify-code` in
  user input, or the `skill` tool when the task matches one of them. The skills are served
  from `skills/` as bundled skills, with their references beside each `SKILL.md`.
- **MCP server**: the `nanolize` server (`mcp__nanolize__*` tools) started as
  `nanolize plugin-serve --expected-version 1.2`. The row sets `toolLoading: on-demand`
  (the agent loads a tool with `mcp__nanolize__load_tools` first) and a 30-minute call
  timeout.
- **Version check**: on load the plugin runs `nanolize --version` and logs a warning with
  the install command when the command is missing or is not nanolize 1.2. The skills still
  load; the MCP server row refuses to start on a mismatched release.
- **Language**: pass `language: "zh-CN"` to `start_execution_review` and the review page,
  the job result page and the report site open in Simplified Chinese (the pages also carry
  an EN / 中文 switch that remembers the reader's choice).

## Development

`skills/` is a mirror of `nanolize/skills` written by `scripts/sync_dsh_skills.py`. After
changing a skill or a reference run `python scripts/sync_dsh_skills.py` and commit this
directory; `python scripts/sync_dsh_skills.py --check` (run in CI) fails when the copy
drifts.
