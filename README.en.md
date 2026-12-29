<p align="center">
  <img src="assets/continuo-banner.svg" alt="Continuo" width="500">
</p>

<p align="center"><strong>A Codex assistant for long-running projects</strong></p>

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/releases/latest"><strong>Download for Windows</strong></a> · <a href="README.md">简体中文</a> · <a href="docs/guide.md">User guide (Chinese)</a>
</p>

**Continuo lets Codex chats share project notes and track work across conversations.**

Project files show the latest plan. The reasons behind it and the checks still due are often scattered across the conversations that led to it.

Continuo keeps those records in a separate local workspace for each project. A new Codex chat can pick up where you left off or take over a task from another chat.

## Features

| Feature | How it works in Codex |
| --- | --- |
| [Project brief](docs/guide.md) | Each chat starts with project goals, open tasks and relevant decisions. No need to assemble a recap by hand. |
| [Decision history](docs/memory.md) | Look up a decision by topic, see its rationale and source, and trace earlier versions when plans change. |
| [Task handoffs](docs/tasks.md) | Record the owner, next step and evidence for review. A stale update can't overwrite a task after handoff. |
| [Memory controls](docs/memory.md) | Keep standing requirements in view and archive past work. Preview records and confirm the ones to delete. |

## Example · Weekend screening

In this fictional project, a team plans seating for a film screening in one chat. Before registration opens, a new chat checks the number of public seats and identifies what still needs testing.

![Fictional example. A venue seats 120, with 12 seats for guests and 8 for staff. A new chat confirms the 100 public seats and flags the waitlist test for the 101st signup.](assets/handoff.en.svg)

<details>
<summary>View the demo workspace records (terminal replay in Chinese)</summary>

The example uses the default summary mode. The workspace holds one decision about seat allocation (`D1`) and one pending test (`T1`). The new chat can look up both records without the original transcript.

![Actual queries in the fictional screening workspace show the seating decision, the pending waitlist test and a count of one summary and zero messages.](assets/desk-replay.svg)

</details>

## Get started on Windows

You'll need Windows 10 or 11 x64, .NET Framework 4.8 and Codex. The installer includes Python. You don't need a separate model API key. The installer and detailed guides are in Chinese.

1. [Download the latest release](https://github.com/wulin-wulin/Continuo/releases/latest) and run `Continuo-Setup-0.5.2.exe`. Choose **新建工作区** (new workspace).
2. Pick a new or empty local folder. Your project files can stay where they are. By default, the installer asks Codex to open the new folder after setup.
3. Tell Codex what you're working on and where the files are. Next time, open a new chat in the same workspace.

If Codex doesn't open, click **在 Codex 中打开** to try again or add the folder containing `PROJECT.md` manually.

**Data and privacy**　Continuo saves summaries by default. Capturing original messages is optional. Project notes and tasks are stored locally in plain text. Keep your workspace and backups private. Content you send to the model is subject to your Codex data settings.

<details>
<summary>Optional capture of selected conversations</summary>

On Windows, check **配置关键对话留档** during setup or ask the assistant to configure capture later. Windows protects pending input under your user account. Selected exchanges are stored in plain text once paired.

In Codex, go to **Settings → Hooks** and [review the four project commands](docs/hooks.md). Enable only commands you trust, then start a new chat in that workspace. Prefix a prompt with `【不记】` to exclude a turn or ask to pause automatic capture.

The [memory guide](docs/memory.md) covers corrections, archiving and cleanup. Permanent deletion requires a preview and your explicit approval of the items in that batch.

</details>

<details>
<summary>Upgrade, check or restore a workspace</summary>

Finish active writes and wait for any pending exchanges to pair. Select **升级工作区** (upgrade) or **检查工作区** (read-only check) in the EXE and point it at the folder containing `.project-assistant.json`. Upgrading preserves your records and capture preference. Continue using the EXE for workspaces with bundled Python.

Leave the backup option checked. The plain-text ZIP covers assistant records and managed program files. Back up your work and external materials separately. To restore, extract a trusted backup into a **new, empty directory**, then upgrade it with the EXE to restore Python and verify the workspace. Review optional hooks again after moving it.

[Backup and restore](docs/guide.md) · [Runtime](docs/runtime.md) · [Changelog](https://github.com/wulin-wulin/Continuo/blob/main/CHANGELOG.md)

</details>

<details>
<summary>Install from source or a portable ZIP</summary>

You'll need Python 3.11+. Extract the [source](https://github.com/wulin-wulin/Continuo/archive/refs/heads/main.zip) or a portable ZIP. From the folder containing `install.py`, run the following command with a new destination path.

```shell
python -X utf8 -B install.py "../My project" --name "My project"
```

Open the new folder in Codex. Use `python3` or `py -3` if needed. For optional Windows capture, read the [hook review guide](docs/hooks.md), make sure Codex can run `python` directly and add `--auto-memory` during creation. Summary mode and tasks have only been tested on Windows.

To upgrade a workspace that still uses external Python, run this from the new source directory. Choose a new backup filename outside the workspace.

```shell
python -X utf8 -B install.py "../My project" --upgrade --backup-to "../before-upgrade.zip"
```

</details>

[Development and builds](https://github.com/wulin-wulin/Continuo/blob/main/CONTRIBUTING.md) · [Report an issue](https://github.com/wulin-wulin/Continuo/issues)
