![Continuo](assets/continuo-banner.svg)

# A personal assistant for long-running Codex projects

[**Download for Windows**](https://github.com/wulin-wulin/Continuo/releases/latest) · [简体中文](README.md) · [Workspace guide](docs/guide.md)

Imagine having a little of Marvel’s **JARVIS** in Codex. You come back after two weeks, start a fresh chat, and ask, **“How’s that project coming along?”**

Continuo follows one project across Codex conversations. It keeps a local record of what you decided, why you chose it, and what still needs checking.

> **Example · A new conversation two weeks later**
>
> **You**　Our flashcard app still has no sign-in. Can we ship on Friday?
>
> **Continuo**　We put sign-in in the second release. You wanted people to be able to study on the subway without a connection, so offline study comes first.
>
> I checked `test-notes.md`. Studying offline passed. **One check is still open.** If someone closes the app and reopens it offline, is their progress still there? I’d run that test today before committing to Friday.

## Where Continuo makes a difference

### Compared with keeping everything in one long chat

- **Skip the recap.** Each new conversation starts with a [project brief](docs/memory.md) covering your goal, confirmed decisions, and next steps. Older proposals and discussion details stay out of the way until you ask for them.
- **Avoid reopening settled questions.** Ask why sign-in was postponed. Continuo can look up the recorded decision and its source, including which decision replaced an earlier plan.

### Compared with opening several chats in the same Codex project

- **Hand work off without piecing together separate threads.** One conversation can implement a change and another can review it. The [handoff](docs/tasks.md) records who has the task, which files to check, and what’s left. A stale update can’t overwrite a newer task record.
- **See what’s actually been verified.** Writing the code to save progress is one milestone. Reopening the app offline and finding yesterday’s progress is another. The next conversation can see the evidence and the checks still due.

Each workspace follows one project. You start and direct the conversations in Codex. Continuo gives them shared project notes and task records. Task versions protect those records. You still decide who edits each file.

## Try it in two conversations

1. [Download the installer](https://github.com/wulin-wulin/Continuo/releases/latest). Select **新建工作区** (new workspace) and choose a new or empty folder. Opening the project in Codex after creation is on by default.
2. **Set the scope in the first conversation.** Try this prompt.

   > I’m building a flashcard app. People should be able to study on the subway without a connection. Defer sign-in and sync to the second release. Record that decision and why. Add a pending check for whether progress survives an offline restart.

3. **Start a new chat in the same workspace.** No need to paste in the first chat.

   > Why haven’t we built sign-in yet? What should I test first today?

Look for the reason behind the release decision and a test still marked as pending. Default summary mode is enough to try this. Hooks are optional.

## Installation and maintenance

Windows 10/11 x64 · .NET Framework 4.8 · Codex. Python is included. Codex supplies the model and tools. No separate model API key is needed. The installer and detailed guides are in Chinese. Current release **0.5.2**.

<details>
<summary><strong>Windows setup, opening the project, and optional conversation capture</strong></summary>

Use Windows 10 or 11 x64 with .NET Framework 4.8. The installer works offline and gives each workspace its own copy of CPython 3.14.11. Setup, upgrades, diagnostics, project commands and optional hooks can run without system Python. Global settings and `PATH` stay unchanged. See [runtime details](docs/runtime.md).

1. Run the installer and select **新建工作区** (create workspace). Enter a project name and choose a new or empty directory on a local drive. Avoid redirected paths and folders inside another assistant workspace. Existing project materials can stay in their original location.
2. **创建完成后在 Codex 中打开项目** (open in Codex after creation) is checked by default. Click **创建工作区**. Once the new workspace passes verification, the installer asks the Codex desktop app to open it. Uncheck the option to open it later.
3. Check that Codex has opened the new project.

If the project does not open, click **在 Codex 中打开** to retry, or copy the path and add the folder containing `PROJECT.md` in Codex. No Codex CLI installation is required.

Summary mode is the default. If you opted into capture and the configured hooks have yet to report an event, the first reply ends with a one-time review prompt. In Codex desktop, open **Settings → Hooks**. In the CLI, run `/hooks` in this workspace. Check that all four project events run this workspace’s `scripts/hooks.py`. Trust only commands you recognize, keep them enabled, and start a new conversation in the same workspace. See [project hook instructions](docs/hooks.md) and [Codex hook review](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks).

For an existing workspace, choose **升级工作区** (upgrade) or **检查工作区** (read-only check). Select the folder containing `.project-assistant.json`. Upgrading a legacy workspace with the EXE adds a private runtime. Open the workspace directly in Codex for regular use.

</details>

<details>
<summary><strong>ZIP or command line</strong></summary>

The ZIP requires an existing Python 3.11+ installation. Extract `Project-Assistant-0.5.2.zip`. Open the `Project-Assistant` folder containing `install.py` in Codex and ask “Help me set up a project assistant.” After you confirm the destination, the assistant can run the installer. To do it yourself, run this command in the extracted folder.

```shell
python -X utf8 -B install.py "../My guide" --name "Flashcards" --goal "Study offline"
```

Open the newly created folder in Codex. Substitute `python3` or `py -3` for `python` if needed. Summary and task features can also be tried on other platforms. We have only tested on Windows.

</details>

<details>
<summary><strong>Project memory and privacy</strong></summary>

The startup brief draws on core rules and relevant active notes. Archived items and original quotes can be retrieved on demand. Ask “Review expired notes and only list recommendations.” Deletion requires a preview and your explicit approval of the selected items.

- **Summary mode is the default.** The workspace stores tasks, decisions, preferences, and evidence locally in plain text. Automatic capture of original messages is off.
- **Optional Windows capture** saves selected exchanges. Select the capture checkbox in the EXE or ask the assistant to configure capture later. Hooks use the private runtime. For ZIP installs, pass `--auto-memory` during creation and make sure Codex can run `python` directly. Review `.codex/hooks.json` and the scripts, then approve the project hooks in the client. Windows protects pending input under the current user account. Selected exchanges are stored in plain text once paired. Prefix a prompt with `【不记】` to exclude a turn, or ask to pause automatic capture.
- Material sent to the model follows your client’s data settings. Keep credentials out of prompts. **Share only clean installer files.** Workspaces, backups, and unreviewed logs may contain private material.

</details>

<details>
<summary><strong>Upgrade and restore</strong></summary>

Finish active writes and wait for pending conversations to complete. Keep a private copy of the entire workspace and back up external project files separately. The Windows upgrade screen selects backup by default and proposes a timestamped ZIP next to your workspace. Select **另存为** to use a different location. Use the EXE for future upgrades of workspaces with a bundled runtime.

To keep using system Python with a ZIP-based workspace, run the following command in the new extracted ZIP folder.

```shell
python -X utf8 -B install.py "../My guide" --upgrade --backup-to "../Guide-before-upgrade.zip"
```

The optional `--backup-to` argument requires a new ZIP filename in an existing directory outside the workspace. This plain-text backup covers the assistant’s records, configuration, and managed program files. It excludes the Python runtime. Back up your own files separately. The default upgrade keeps the current memory mode. To restore a trusted backup, extract it to a fresh empty directory. For a bundled workspace, choose **升级工作区** in the EXE to restore the runtime, refresh paths and verify the installation before opening that directory in Codex. Review project hooks again. Any cleanup request requires a fresh preview and confirmation after a restore.

</details>

<details>
<summary><strong>Troubleshooting</strong></summary>

| Symptom | What to check |
| --- | --- |
| Python missing | Use **检查工作区** in the EXE. ZIP users can check for 3.11 or later with `python --version` or `py -3 --version`, or upgrade using the EXE. |
| Need hook review instructions again | Ask Codex to check this workspace’s hooks and explain how to review them. See [Review hooks](docs/hooks.md). |
| Missing exchanges | Check the workspace in the EXE or follow the installed `README.md` to run `scripts/doctor.py`. Configured hooks, received events, and verified saved exchanges are separate checks. Send a harmless message starting with `【留档】` and look it up after the response finishes. |
| Upgrade blocked | Wait for pending conversations to finish. Back up and review modified managed files before retrying. Keep locks, pending input, and the database intact. |

</details>

<details>
<summary><strong>Build from source</strong></summary>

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

</details>
