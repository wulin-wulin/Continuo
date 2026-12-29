<p align="center">
  <img src="assets/continuo-banner.svg" alt="Continuo" width="500">
</p>

<p align="center"><strong>Start a fresh Codex chat and pick up where you left off.</strong></p>

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/releases/latest"><strong>Download for Windows</strong></a> · <a href="README.md">简体中文</a> · <a href="docs/guide.md">User guide (Chinese)</a>
</p>

I wanted a little JARVIS for a project I was working on in Codex. Whenever I had a great idea, I wanted to be able to ask, “Haven't we talked about this before? Why did we drop it?”

I built it for that one project, then packaged it up as **Continuo** so I could use it on others. Each project gets its own local workspace where Codex chats share notes and a task list.

## Using Continuo to maintain Continuo

We [removed the tutorial in 0.5.1](https://github.com/wulin-wulin/Continuo/commit/9cfd24f9d3645af725776369c883baa638e04e29). I used that change to try a small experiment. Could a fresh Codex chat tell me why?

![Two chats in a demo workspace. The first records the decision to remove the tutorial. The next finds that it got in the way of the first request and that someone still needs to check whether upgrades preserve progress.](assets/handoff.en.svg)

I used a fresh workspace for this demo. The second chat had access to one decision and one open task. It never saw the first conversation. The exchange above is abridged and translated.

<details>
<summary>See what the second chat found (terminal replay, in Chinese)</summary>

The brief in the demo workspace pointed the second chat to decision `D1` and task `T1`. The replay shows the actual output from looking up the decision, reading the task history and checking the record count.

![The terminal shows the reason for removing the tutorial, the outstanding check on the old progress file, and one saved summary with zero messages.](assets/desk-replay.svg)

The demo stops at the handoff. You can see the check itself in the [upgrade and restore test](https://github.com/wulin-wulin/Continuo/blob/main/tests/test_upgrade_safety.py). It saves progress in an older workspace layout, compares the file after upgrading, then reads the progress back from a restored backup.

</details>

Each new chat starts with a short brief. Ask about a decision and Codex can look up [the reasoning and source](docs/memory.md), even if you later changed your mind.

You can also have one chat write code and open another to review it. The first chat can list the files it changed, tests it ran and questions it left open in a [shared task](docs/tasks.md). After the handoff, a stale update can't overwrite that task. You still need to coordinate edits to the files themselves.

## Get started on Windows

You'll need Windows 10 or 11 x64, .NET Framework 4.8 and Codex. The installer includes Python. You don't need a separate model API key. The installer and detailed guides are in Chinese.

1. [Download the latest release](https://github.com/wulin-wulin/Continuo/releases/latest) and run `Continuo-Setup-0.5.2.exe`. Choose **新建工作区** (new workspace).
2. Pick a new or empty local folder. Your project files can stay where they are. By default, the installer asks Codex to open the new folder after setup.
3. Tell Codex what you're working on and where the files are. Next time, open a new chat in the same workspace.

If Codex doesn't open, click **在 Codex 中打开** to try again or add the folder containing `PROJECT.md` manually.

**The demo uses the default summary mode.** Project notes and tasks are stored locally in plain text. Keep your workspace and backups private. Content you send to the model is subject to your Codex data settings.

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
