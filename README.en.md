<p align="center">
  <img src="assets/continuo-banner.svg" alt="Continuo" width="440">
</p>

<h2 align="center">Long-term project memory &amp; cross-chat collaboration</h2>

<p align="center">
  Codex can look up why you made a decision months ago.<br>
  Let one chat implement a change and another review it.
</p>

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/releases/latest"><strong>Download for Windows</strong></a> · <a href="README.md">中文</a> · <a href="docs/guide.md">Guide (中文)</a>
</p>

**Continuo is a local project assistant for Codex.** Each project has its own workspace. Chats in the same workspace share notes and a task list, so you can switch conversations without writing a recap.

[Trace a decision](#long-term-project-memory) · [Hand off a code review](#cross-chat-collaboration)

## Long-term project memory

Each new chat starts with a [project brief](docs/guide.md) covering goals, working preferences and open tasks. Even after several revisions, you can [search the records by topic](docs/memory.md) to see which options you considered and why the plan changed.

<a name="event-planning"></a>**Fictional example · Weekend screening**　The theater seats 120, but the registration form you set up weeks ago caps signups at 100. Should you raise the limit?

![Fictional example. A venue seats 120, with 12 seats for guests and 8 for staff. A new chat confirms the 100 public seats and flags the waitlist test for the 101st signup.](assets/handoff.en.svg)

<details>
<summary>View the demo workspace records (terminal replay in Chinese)</summary>

The example uses the default summary mode. The workspace holds one decision about seat allocation (`D1`) and one pending test (`T1`). The new chat can look up both records without the original transcript.

![Actual queries in the fictional screening workspace show the seating decision, the pending waitlist test and a count of one summary and zero messages.](assets/desk-replay.svg)

</details>

## Cross-chat collaboration

Open separate Codex chats to write code, update the docs and run tests in parallel. The [shared task list](docs/tasks.md) tracks who owns each task, the next step and the evidence for review. A chat taking over can go straight to the relevant files and check what’s done and what still needs testing.

<a name="software-maintenance"></a>**Fictional example · Order service**　A retry after a timeout can create a duplicate order. The developer has a fix and a passing test. What does a fresh review uncover?

![A fictional order service adds a unique constraint in orders.py. The reviewing chat confirms the sequential retry test passed and identifies concurrent requests as a remaining test case.](assets/review.en.svg)

<details>
<summary>How did the reviewer spot the missing test?</summary>

Task `T1` points to `orders.py` and `tests/test_orders.py`. The existing `test_serial_retry` waits for the first order to finish before trying again. The reviewer reran it. Both calls returned order ID `1`, and the database held one row.

What if the requests arrive at the same time? The handoff leaves that case open. The next test should use two connections to submit the same `shop_id` and `request_id` concurrently, then check for matching order IDs and a single database row.

Once `order-dev` hands the task to `reviewer`, a stale update can't overwrite the new review record. Version checks protect the task record. You still need to coordinate edits to the source files.

</details>

## Get started on Windows

You'll need Windows 10 or 11 x64, .NET Framework 4.8 and Codex. The installer includes Python. You don't need a separate model API key. The installer and detailed guides are in Chinese.

1. [Download the latest release](https://github.com/wulin-wulin/Continuo/releases/latest) and run `Continuo-Setup-0.5.2.exe`. Choose **新建工作区** (new workspace).
2. Pick a new or empty local folder. Your project files can stay where they are. By default, the installer asks Codex to open the new folder after setup.
3. Tell Codex what you're working on and where the files are. Once you've settled on a plan, ask it to record the decision and its rationale, then create a task for anything that still needs checking.

Open a new chat in the same workspace and try this without pasting the earlier conversation.

> Why did we choose that approach? Take over the outstanding check. Start by listing the files to inspect and what counts as a pass.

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
