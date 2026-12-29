<p align="center">
  <img src="assets/continuo-banner.svg" alt="Continuo" width="100%">
</p>

<h1 align="center">Continuo turns Codex into your own JARVIS.</h1>

<p align="center">
  Tony Stark walks back into the workshop and catches up with JARVIS.<br>
  Open Codex and you have a personal assistant who knows your project.
</p>

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/releases/latest"><strong>Download for Windows</strong></a> · <a href="#get-started-on-windows">Quick start</a> · <a href="README.md">中文</a>
</p>

**Your project can outlast any single chat.** Start a fresh conversation whenever the old one fills up. Continuo can look up why you changed plans six months ago, where you left off yesterday and what still needs your attention.

## Continuo might surprise you

You dig through old chats, hunt down files and copy updates from one window to another. **Somehow, you’ve become your AI’s assistant.**

<img align="right" src="assets/ops.svg" width="22%" alt="">

### Operations · Start your shift with a briefing

**Before**　One chat had the alerts. Another had the logs. By the time you handed over your shift, you were the only one who knew the whole story.

**Now**　Open Codex and ask Continuo to check overnight alerts against tickets and last week’s investigation. What’s back? What have you already tried? It brings you options. You set the priorities.

<img align="right" src="assets/creator.svg" width="22%" alt="">

### Creators · An editor who knows your audience

**Before**　Every new chat meant explaining your audience and your voice all over again. The first pitch you got back? Last week’s post.

**Now**　Continuo can check your published posts, editorial calendar and reader comments. It can find the follow-up you promised last time and pull up the interview you saved for it.

<img align="right" src="assets/editing.svg" width="22%" alt="">

### Video editors · An edit list you can follow

**Before**　“Bring back the opening from cut two, but keep everything else.” One client note sent you digging through a dozen rounds of feedback.

**Now**　Continuo can turn notes from every round into a single list ordered by timecode. Restore the first eight seconds from cut two, keep the voice-over from cut five and use last night’s approved end credits.

<img align="right" src="assets/finance.svg" width="22%" alt="">

### Finance · Pick up where last month ended

**Before**　Every month you had to teach a new chat how to reconcile the accounts. What happened to last month’s discrepancy? Which receipt was missing? The answers were scattered across spreadsheets and chats.

**Now**　Continuo checks open items against this month’s transactions using the rules you’ve confirmed. It points you to the spreadsheet rows that show which payments cleared and where receipts are still missing.

<img align="right" src="assets/shipping.svg" width="22%" alt="">

### Solo developers · Know when you’re ready to ship

**Before**　Coding, bug fixes and testing each had their own chat. Two weeks later, the code was merged and the tests had run. What held up the release?

**Now**　Continuo can trace the blocker to a concurrency case that slipped through testing. Ask it to cover that case, rerun the suite and pull the changes and results from the project’s task records into one release checklist.

---

<p align="center">
  <strong>However many chats it takes, Continuo is still your one point of contact.</strong>
</p>

<p align="center">
  You used to wonder how much more you could fit into a chat.<br>
  Now you can ask how much more you want to take on.
</p>

## Managing a large project over time

### Set up a project workspace

Create a separate [local workspace](docs/guide.md) for each project and open it in Codex. Describe what you want delivered, where to find the materials and what the assistant can handle on its own. It records project goals and acceptance criteria in `PROJECT.md` and your working preferences for this project in `PROFILE.md`. Your source code and other files can stay where they are.

### Long-term project memory

Continuo keeps local summaries of key decisions, their rationale and sources. When plans change, ask the assistant to mark which decision the new one replaces. Months later, you can still [look up the reasoning by topic](docs/memory.md).

**Project memory lives outside the chat.** Each new chat starts with a short brief covering your goals, preferences and open tasks. Codex retrieves more detail as needed, so the project history can keep growing beyond a single context window.

### Cross-chat collaboration

Have the assistant divide the project into milestones and define the scope, deliverables and acceptance criteria for each task. For parallel work, open chats in the same workspace and have each claim a task. Each chat records progress, file locations and test results on the [shared task list](docs/tasks.md).

You can keep one chat for project updates and have Codex pull together progress from the shared task list. A chat taking over an assignment can follow the task record to the actual files, check the work and pick up what remains.

### Delegate execution and review the results

Delegate an entire milestone to Codex and specify which actions need your approval. During an active session, Codex can work through multiple tasks within the permissions you grant. Have it check each deliverable against your criteria, link the files or test results, and record any checks that remain open. You can also see progress in `NOW.md`.

<details>
<summary>How do chats share progress and protect handoffs?</summary>

Each workspace follows one project. Chats share the project materials, notes and tasks saved there. You start chats and divide the work in Codex. Continuo doesn’t launch background sessions or automatically sync entire conversations.

Task claims, updates and transfers use version checks to keep stale updates from overwriting a newer review. These checks protect task records. You still need to coordinate edits to the same source files.

</details>

## Get started on Windows

You'll need Windows 10 or 11 x64, .NET Framework 4.8 and Codex. The installer includes Python. You don't need a separate model API key. The installer and detailed guides are in Chinese.

1. [Download the latest release](https://github.com/wulin-wulin/Continuo/releases/latest) and run `Continuo-Setup-0.5.2.exe`. Choose **新建工作区** (new workspace).
2. Pick a new or empty local folder. Your project files can stay where they are. By default, the installer asks Codex to open the new folder after setup.
3. Give Codex the project brief in your new workspace. The default summary mode supports long-term memory and cross-chat collaboration. Reopen the same folder whenever you return to the project.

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
