<p align="right"><a href="quick-start.md">中文</a></p>

<p align="center">
  <img src="../assets/continuo-banner.svg" alt="Continuo" width="100%">
</p>

<h1 align="center">Continuo turns Codex into your own JARVIS.</h1>

<p align="center">
  Tony Stark walks back into the workshop and catches up with JARVIS.<br>
  Open Codex and you have a personal assistant who knows your project.
</p>

<p align="center">
  <a href="../README.en.md"><picture><source media="(min-width: 480px)" srcset="../assets/nav-overview.en.svg"><img src="../assets/nav-overview-sm.en.svg" alt="Overview"></picture></a><picture><source media="(min-width: 480px)" srcset="../assets/nav-start-current.en.svg"><img src="../assets/nav-start-current-sm.en.svg" alt="Quick start (current page)"></picture><a href="demo.en.md"><picture><source media="(min-width: 480px)" srcset="../assets/nav-demo.en.svg"><img src="../assets/nav-demo-sm.en.svg" alt="Demo"></picture></a>
</p>

---

## Get started on Windows

You'll need Windows 10 or 11 x64, .NET Framework 4.8 and Codex. The installer includes Python. You don't need a separate model API key. The installer and detailed guides are in Chinese.

1. [Download the latest release](https://github.com/wulin-wulin/Continuo/releases/latest) and run `Continuo-Setup-0.5.3.exe`. Choose **新建工作区** (new workspace).
2. Pick a new or empty local folder. Your project files can stay where they are. By default, the installer asks Codex to open the new folder after setup.
3. Give Codex the project brief in your new workspace. The default summary mode supports long-term memory and cross-chat collaboration. Reopen the same folder whenever you return to the project.

> [!IMPORTANT]
> **Selected 配置关键对话留档 to capture conversations? Review the hooks in Codex first.** Skip this step in the default summary mode.
>
> Open **Settings → Hooks** and [review the four commands for this workspace](hooks.md). Enable only commands you trust, then **start a new chat** in the same workspace.

If Codex doesn't open, click **在 Codex 中打开** to try again or add the folder containing `PROJECT.md` manually.

**Default folder**　Choose **设置默认目录** to pin a parent folder. The installer appends your project name to that folder. **选择目录** overrides the location for one workspace. Without a pinned folder, or after you click **跟随上次**, the installer uses the parent of the last workspace you successfully created.

### Try a handoff

In your new workspace, give Codex a small project and a rule to remember.

> I’m making a walking guide. Detours can add at most two minutes to the fastest route. Save that rule and note that our next task is to list the data we’ll need.

Once Codex confirms it saved the decision, start a new chat in the **same workspace** and type **Continue**. Look for the data checklist and the two-minute limit.

**Data and privacy**　Continuo saves summaries by default. Capturing original messages is optional. Project notes and tasks are stored locally in plain text. Keep your workspace and backups private. Content you send to the model is subject to your Codex data settings.

<details>
<summary>Optional capture of selected conversations</summary>

On Windows, check **配置关键对话留档** during setup or ask the assistant to configure capture later. Windows protects pending input under your user account. Selected exchanges are stored in plain text once paired.

[Review the setup steps and verify capture](hooks.md). Prefix a prompt with `【不记】` to exclude a turn or ask to pause automatic capture.

The [memory guide](memory.md) covers corrections, archiving and cleanup. Permanent deletion requires a preview and your explicit approval of the items in that batch.

</details>

<details>
<summary>Upgrade, check or restore a workspace</summary>

Finish active writes and wait for any pending exchanges to pair. Select **升级工作区** (upgrade) or **检查工作区** (read-only check) in the EXE and point it at the folder containing `.project-assistant.json`. Upgrading preserves your records and capture preference. Continue using the EXE for workspaces with bundled Python.

Leave the backup option checked. The plain-text ZIP covers assistant records and managed program files. Back up your work and external materials separately. To restore, extract a trusted backup into a **new, empty directory**, then upgrade it with the EXE to restore Python and verify the workspace. Review optional hooks again after moving it.

[Backup and restore](guide.md) · [Runtime](runtime.md) · [Changelog](https://github.com/wulin-wulin/Continuo/blob/main/CHANGELOG.md)

</details>

<details>
<summary>Install from source or a portable ZIP</summary>

You'll need Python 3.11+. Extract the [source](https://github.com/wulin-wulin/Continuo/archive/refs/heads/main.zip) or a portable ZIP. From the folder containing `install.py`, run the following command with a new destination path.

```shell
python -X utf8 -B install.py "../My project" --name "My project"
```

Open the new folder in Codex. Use `python3` or `py -3` if needed. For optional Windows capture, read the [hook review guide](hooks.md), make sure Codex can run `python` directly and add `--auto-memory` during creation. Summary mode and tasks have only been tested on Windows.

To upgrade a workspace that still uses external Python, run this from the new source directory. Choose a new backup filename outside the workspace.

```shell
python -X utf8 -B install.py "../My project" --upgrade --backup-to "../before-upgrade.zip"
```

</details>

---

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/blob/main/CHANGELOG.md">Release notes</a> &nbsp;·&nbsp; <a href="https://github.com/wulin-wulin/Continuo/blob/main/CONTRIBUTING.md">Development</a> &nbsp;·&nbsp; <a href="https://github.com/wulin-wulin/Continuo/issues">Feedback</a>
</p>
