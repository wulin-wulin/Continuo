<p align="center"><img src="assets/continuo.svg" width="314" alt="Continuo"></p>

# Continuo · Pick up where you left off

**0.5.2** · [Download the latest release](https://github.com/wulin-wulin/Continuo/releases/latest) · [简体中文](README.md) · [Review hooks](docs/hooks.md) · [Workspace guide](docs/guide.md) · [Runtime](docs/runtime.md) · [Memory](docs/memory.md) · [Task handoffs](docs/tasks.md)

Continuo keeps a local workspace for one long-running project. In Codex, one conversation can agree on a scope, another can review the work, and a later session can pick up from recorded decisions, tasks, and evidence.

> “Why did we limit the first edition to two walking routes? Check the files, tell me whether the first route has been verified, and suggest one next step.”

**On Windows x64, download the EXE from the release page. It includes Python.** Codex supplies the model and tools. You do not need a separate model API key. You start new conversations yourself. They share only the project information recorded in the workspace. The setup interface and detailed guides are in Chinese.

## Choose an installation method

### Windows installer

Use Windows 10 or 11 x64 with .NET Framework 4.8. The installer works offline and gives each workspace its own copy of CPython 3.14.11. Setup, upgrades, diagnostics, project commands and optional hooks can run without system Python. Global settings and `PATH` stay unchanged. See [runtime details](docs/runtime.md).

1. Run the installer and select **新建工作区** (create workspace). Enter a project name and choose a new or empty directory on a local drive. Avoid redirected paths and folders inside another assistant workspace. Existing project materials can stay in their original location.
2. **创建完成后在 Codex 中打开项目** (open in Codex after creation) is checked by default. Click **创建工作区**. Once the new workspace passes verification, the installer asks the Codex desktop app to open it. Uncheck the option to open it later.
3. Check that Codex has opened the new project. Try “I’m writing a neighborhood guide. Record our decision to cover two walking routes for the first edition. Set field verification of the first route as the next task.”

If the project does not open, click **在 Codex 中打开** to retry, or copy the path and add the folder containing `PROJECT.md` in Codex. No Codex CLI installation is required.

Summary mode is the default. If you opted into capture and the configured hooks have yet to report an event, the first reply ends with a one-time review prompt. In Codex desktop, open **Settings → Hooks**. In the CLI, run `/hooks` in this workspace. Check that all four project events run this workspace’s `scripts/hooks.py`. Trust only commands you recognize, keep them enabled, and start a new conversation in the same workspace. See [Codex hook review](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks).

For an existing workspace, choose **升级工作区** (upgrade) or **检查工作区** (read-only check). Select the folder containing `.project-assistant.json`. Upgrading a legacy workspace with the EXE adds a private runtime. Open the workspace directly in Codex for regular use.

### ZIP or command line

The ZIP requires an existing Python 3.11+ installation. Extract `Project-Assistant-0.5.2.zip`. Open the `Project-Assistant` folder containing `install.py` in Codex and ask “Help me set up a project assistant.” After you confirm the destination, the assistant can run the installer. To do it yourself, run this command in the extracted folder.

```shell
python -X utf8 -B install.py "../My guide" --name "Walking guide" --goal "Field-check two routes"
```

Open the newly created folder in Codex. Substitute `python3` or `py -3` for `python` if needed. Summary and task features can also be tried on other platforms. We have only tested on Windows.

## Try a handoff

1. Before finishing the first conversation, ask “Record what we verified, what is blocking us, and the files the reviewer should check.”
2. Start another conversation in the same workspace. Ask “Check the files against the task status. What should I do next?” Conversations can claim, hand off, or review tasks. Task versions detect conflicting task updates. Agree separately on who edits each file.

The startup brief prioritizes core rules and relevant active memories. Archived items, cleanup candidates, and original quotes are available on demand. Try “Review expired notes and only list recommendations.” Before deleting anything the assistant must show a preview and obtain explicit approval for the items to remove.

## Privacy

- **Summary mode is the default.** The workspace stores tasks, decisions, preferences, and evidence locally in plain text. Automatic capture of original messages is off.
- **Optional Windows capture** saves selected exchanges. Select the capture checkbox in the EXE or ask the assistant to configure capture later. Hooks use the private runtime. For ZIP installs, pass `--auto-memory` during creation and make sure Codex can run `python` directly. Review `.codex/hooks.json` and the scripts, then approve the project hooks in the client. Windows protects pending input under the current user account. Selected exchanges are stored in plain text once paired. Prefix a prompt with `【不记】` to exclude a turn, or ask to pause automatic capture.
- Material sent to the model follows your client’s data settings. Keep credentials out of prompts. **Share only clean installer files.** Workspaces, backups, and unreviewed logs may contain private material.

## Upgrade and restore

Finish active writes and wait for pending conversations to complete. Keep a private copy of the entire workspace and back up external project files separately. The Windows upgrade screen selects backup by default and proposes a timestamped ZIP next to your workspace. Select **另存为** to use a different location. Use the EXE for future upgrades of workspaces with a bundled runtime.

To keep using system Python with a ZIP-based workspace, run the following command in the new extracted ZIP folder.

```shell
python -X utf8 -B install.py "../My guide" --upgrade --backup-to "../Guide-before-upgrade.zip"
```

The optional `--backup-to` argument requires a new ZIP filename in an existing directory outside the workspace. This plain-text backup covers the assistant’s records, configuration, and managed program files. It excludes the Python runtime. Back up your own files separately. The default upgrade keeps the current memory mode. To restore a trusted backup, extract it to a fresh empty directory. For a bundled workspace, choose **升级工作区** in the EXE to restore the runtime, refresh paths and verify the installation before opening that directory in Codex. Review project hooks again. Any cleanup request requires a fresh preview and confirmation after a restore.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Python missing | Use **检查工作区** in the EXE. ZIP users can check for 3.11 or later with `python --version` or `py -3 --version`, or upgrade using the EXE. |
| Need hook review instructions again | Ask Codex to check this workspace’s hooks and explain how to review them. See [Review hooks](docs/hooks.md). |
| Missing exchanges | Check the workspace in the EXE or follow the installed `README.md` to run `scripts/doctor.py`. Configured hooks, received events, and verified saved exchanges are separate checks. Send a harmless message starting with `【留档】` and look it up after the response finishes. |
| Upgrade blocked | Wait for pending conversations to finish. Back up and review modified managed files before retrying. Keep locks, pending input, and the database intact. |

## Build from source

Run these from the full source tree using Python 3.11+. The first command explicitly downloads and verifies the official Windows x64 package. For an offline build, [prepare the cache](docs/runtime.md) ahead of time and skip the first command.

```shell
python -X utf8 -B tools/fetch_runtime.py
python -X utf8 -B -m unittest discover -s tests
python -X utf8 -B tools/package.py --check
python -X utf8 -B tools/package.py
python -X utf8 -B tools/build_windows.py
python -X utf8 -B tools/source_release.py
```

Building the Windows installer requires Windows. The portable ZIP uses an explicit file list and has a SHA-256 sidecar. See `CONTRIBUTING.md` and `CHANGELOG.md` in the source tree for the review checklist and version history. Confirm licensing and the scope of distribution before any public release.
