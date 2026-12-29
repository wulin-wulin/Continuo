![Continuo](assets/continuo-banner.svg)

# 你的 Codex 长期项目助理

[**下载 Windows 版**](https://github.com/wulin-wulin/Continuo/releases/latest)　·　[English](README.en.md)　·　[工作区手册](docs/guide.md)

项目搁了两周。你打开一条新对话，像问漫威里的**贾维斯**那样，直接问 Codex 一句 **「上次那件事，后来怎么样了？」**

**Continuo 是一个基于 Codex 对话的个人助理。** 它长期跟进同一个项目，把做过的决定、当时的理由和没做完的事记在本地，供下一条对话接手。

> **对话示例 · 背单词 App 发布前**
>
> **你**　背单词 App 连登录都没做，周五还能发吗？
>
> **Continuo**　登录排在第二版。上次你定的是「坐地铁没网也能背词」，所以首版先把离线体验做好。
>
> 我核对了 `测试记录.md`，断网背词已经测过了。**还有一项没验收。** 关掉 App，在没网的情况下重新打开，刚才的学习进度还在吗？今天先测这一项，再决定周五发不发。

## Continuo 的优势

### 相比单个长会话

- **换会话，省掉重讲背景的时间。** 新会话先读一份[项目简报](docs/memory.md)，接着当前目标和待办往下做。旧方案和讨论细节留到需要时再查。
- **找回当初的理由，少走一次回头路。** 问一句「当时为什么推迟登录？」就能按需查到已记录的决定和来源。方案改过，也能追溯哪次决定取代了旧方案。

### 相比只在同一个 Codex 项目里开多条对话

- **不同会话可以分工接力。** 一个会话改代码，另一个会话验收。[任务交接](docs/tasks.md)时能看到谁在跟进、该查哪些文件、还差哪一步。两边同时更新同一条任务，过期的更新会被拦下。
- **分清「做过了」和「验证过了」。** 「代码写完了」和「断网重启后进度还在」是两件事。Continuo 把验收依据和待验证项记在任务里，你不用翻遍聊天记录来确认。

每个工作区专注一个项目。你负责开启会话、安排分工，Continuo 让它们共享项目记忆和任务记录。任务版本检查只保护任务记录，文件编辑仍需协调。

## 用两条对话试一次

1. [下载最新版安装器](https://github.com/wulin-wulin/Continuo/releases/latest)，选择「新建工作区」，指定新目录或空目录。默认勾选「创建完成后在 Codex 中打开项目」。
2. **在第一条对话里定下范围。** 你可以直接复制下面这段话。

   > 我在做一个背单词 App。第一版要让人坐地铁时没网也能背词，登录和同步留到第二版。记下这个决定和理由，把「断网重启后检查学习进度」列为待验收。

3. **在同一工作区另开一条对话。** 不用粘贴刚才的聊天记录。

   > 为什么这版还没做登录？我今天最该先验证什么？

看新会话能否说出首版的取舍，并把还没测过的事列为待验收。这个体验用默认摘要模式就够了，无需配置 Hooks。

## 安装与维护

Windows 10/11 x64 · .NET Framework 4.8 · 已安装 Codex。安装器内置 Python，无需另配模型 API。当前版本 **0.5.2**。

<details>
<summary><strong>Windows 安装、自动打开与可选的对话留档</strong></summary>

适用于 Windows 10/11 x64 和 .NET Framework 4.8。安装器可离线工作，为每个项目单独放置一份 CPython 3.14.11。新建、升级、检查以及后续的工作区命令都无需系统 Python，不更改全局配置或 `PATH`。详见[内置环境说明](docs/runtime.md)。

1. 启动安装器，选「新建工作区」。填入项目名称，在本机磁盘上选择新目录或空目录。请避开重定向路径和已有的助理工作区。原始项目文件可以留在原处。
2. 默认勾选「创建完成后在 Codex 中打开项目」。点击「创建工作区」，校验通过后，安装器会尝试用 Codex 桌面端打开新目录。想稍后打开可取消勾选。
3. 确认 Codex 打开的是新项目，在对话里说出目标和第一步。

如果项目没有打开，点击完成页的「在 Codex 中打开」重试，或复制路径，在 Codex 中手动添加含 `PROJECT.md` 的目录。

默认使用摘要模式。**仅当你勾选「配置关键对话留档」时**，才需要在 Codex 桌面端打开「设置 → Hooks（钩子）」。核对本项目的命令，只信任你认可的内容，然后在同一工作区新开对话。配置正常但尚未收到事件时，首次答复末尾会附一次[审阅提示](docs/hooks.md)。

已有项目可选「升级工作区」或「检查工作区」，指向包含 `.project-assistant.json` 的目录。检查只读取状态。用 EXE 升级旧工作区时会一并加入本地 Python。此后直接在 Codex 打开该工作区即可。

</details>

<details>
<summary><strong>ZIP 与命令行</strong></summary>

`Project-Assistant-0.5.2.zip` 适用于已有 Python 3.11+ 的用户，不含 Python。解压后在 Codex 打开包含 `install.py` 的 `Project-Assistant` 文件夹，说“带我建一个项目助理”。确认位置后，助理可以运行安装命令。也可以在该文件夹的终端直接执行下面的命令。

```shell
python -X utf8 -B install.py "../我的项目助理" --name "背单词 App" --goal "支持离线背词"
```

随后在 Codex 打开新建的工作区。若本机使用 `python3` 或 `py -3`，可替换命令开头的 `python`。其他平台可尝试 ZIP 的摘要与任务功能，尚未做跨平台实机验收。

</details>

<details>
<summary><strong>记忆管理与隐私</strong></summary>

启动简报优先读取核心规则与当前任务相关的记忆。归档、待清理项和原话按需查询。你可以说“检查一下过期的资料，只列建议”。永久删除前，助理应先预览清单并取得你对具体条目的明确同意。

- **默认用摘要。** 任务、决定、偏好、资料来源与记忆保存在工作区。整理后的记录为本地明文，默认不自动捕获问答原文。
- **可选 Windows 自动留档。** 仅在你同意时配置。可在安装器中勾选关键对话留档，也可稍后请助理配置。EXE 版 Hooks 使用工作区内置的 Python。ZIP 用户可在新建命令中加入 `--auto-memory`，此时 Codex 所在环境需能直接运行 `python`。先审阅 `.codex/hooks.json` 和脚本，再在客户端启用。配对前输入由 Windows 当前用户的数据保护服务临时保护，入选的问答以明文保存。可说“这轮不要记录”或“暂停自动记忆”。
- 进入模型上下文的资料受客户端数据设置约束。避免输入凭据。**只分享干净的安装器或发行 ZIP**，不要分享工作区、备份或未经检查的日志。

</details>

<details>
<summary><strong>升级、备份与恢复</strong></summary>

结束正在写入的会话，等待对话配对完成。建议先把整个工作区复制到私人位置，另行备份外部项目文件。Windows 安装器的升级界面默认勾选「升级前备份助理数据」，在工作区旁生成带时间的 ZIP 文件，点「另存为」可改位置。内置版以后仍用 EXE 升级。

仅在继续使用 ZIP 和系统 Python 时，才需在新包目录运行以下命令。

```shell
python -X utf8 -B install.py "../我的项目助理" --upgrade --backup-to "../升级前备份.zip"
```

`--backup-to` 可省略。指定时请在工作区外已有的目录下选择全新的 ZIP 文件名。这个明文备份只覆盖助理管理的资料，未包含内置 Python，项目成果需另行保护。恢复内置版时将可信备份解压到新空目录，再用 EXE 的「升级工作区」补齐运行环境并核验。升级保留目标、偏好、任务、记忆与自动留档选择。迁移路径后重新审阅 Hooks。详见[工作区手册](docs/guide.md)。

</details>

<details>
<summary><strong>常见问题</strong></summary>

| 现象 | 先做什么 |
| --- | --- |
| 找不到 Python | 内置版请用 EXE 的「检查工作区」。ZIP 用户先检查 `python --version` 或 `py -3 --version` 是否达到 3.11，也可直接用 EXE 升级到内置版。 |
| 想重新查看 Hooks 操作步骤 | 打开[审阅说明](docs/hooks.md)，或在 Codex 说“检查本项目的 Hooks，告诉我怎么审阅”。 |
| 配置 Hooks 后找不到原话 | 用安装器检查，或按工作区里的 `README.md` 运行 `scripts/doctor.py`。已配置、收到事件、已核实入库是三个不同状态。按[审阅说明](docs/hooks.md)核对一次实际问答。 |
| 升级被阻止 | 先等待当前对话完成。若受管文件有本地修改，先备份并核对差异，勿删除锁、暂存或数据库强行重试。 |

</details>

<details>
<summary><strong>从源码构建</strong></summary>

开发者需有 Python 3.11+。在完整源码根目录运行以下命令。Windows x64 构建前，首条命令显式下载并核验 Python 嵌入包。离线构建可[提前准备缓存](docs/runtime.md)，然后跳过首条命令。

```shell
python -X utf8 -B tools/fetch_runtime.py
python -X utf8 -B -m unittest discover -s tests
python -X utf8 -B tools/package.py --check
python -X utf8 -B tools/package.py
python -X utf8 -B tools/build_windows.py
python -X utf8 -B tools/source_release.py
```

构建 Windows 安装器需在 Windows 上运行。ZIP 按固定清单生成，附有 SHA-256 校验文件。源码中的 `CONTRIBUTING.md` 说明测试和发布前检查，`CHANGELOG.md` 记录版本变化。公开分发前需确认许可和公开范围。

</details>
