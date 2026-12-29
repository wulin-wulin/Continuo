<p align="center"><img src="assets/continuo.svg" width="314" alt="Continuo"></p>

# Continuo · 让下一次对话接得上

**0.5.1**　·　[下载最新版](https://github.com/wulin-wulin/Continuo/releases/latest)　·　[English](README.en.md)　·　[审阅 Hooks](docs/hooks.md)　·　[工作区手册](docs/guide.md)　·　[内置环境](docs/runtime.md)　·　[记忆整理](docs/memory.md)　·　[任务交接](docs/tasks.md)

Continuo 为一个长期项目建立一份本地工作区。你可以在 Codex 的一条对话里确定目标，在另一条对话里检查成果。下一次接手时，助理从已记录的决定、任务和证据里找出值得先做的事。

> “我们为什么暂时只做两条路线？第一条做完了吗？请核实依据，再告诉我今天从哪里开始。”

**Windows x64 用户下载发行页中的 EXE 即可。** 安装器内置 Python，无需单独安装。模型与执行工具由 Codex 提供，无需单独配置模型 API。你可以自行开启新会话，Continuo 只共享工作区里记录的内容。

## 选择一种方式开始

### Windows 图形安装器

适用于 Windows 10/11 x64 和 .NET Framework 4.8。安装器可离线工作，为每个项目单独放置一份 CPython 3.14.11。新建、升级、检查以及后续的工作区命令都无需系统 Python，不更改全局配置或 `PATH`。详见[内置环境说明](docs/runtime.md)。

1. 启动安装器，选「新建工作区」。填入项目名称，在本机磁盘上选择新目录或空目录。请避开重定向路径和已有的助理工作区。原始项目文件可以留在原处。
2. 保留默认的摘要模式，或勾选「配置关键对话留档」。创建完成后，在 Codex 打开含 `PROJECT.md` 的工作区。
3. 发出第一条消息。例如“我要编一本社区步行手册，首版只做两条路线。请记录这个决定，把第一条路线的实地核验列为下一步。”

**仅当你选择留档时**，才需要在 Codex 桌面端打开「设置 → Hooks（钩子）」。核对本项目的命令，只信任你认可的内容，然后在同一工作区新开对话。配置正常但尚未收到事件时，首次答复末尾会附一次[审阅提示](docs/hooks.md)。

已有项目可选「升级工作区」或「检查工作区」，指向包含 `.project-assistant.json` 的目录。检查只读取状态。用 EXE 升级旧工作区时会一并加入本地 Python。此后直接在 Codex 打开该工作区即可。

### ZIP 与命令行

`Project-Assistant-0.5.1.zip` 适用于已有 Python 3.11+ 的用户，不含 Python。解压后在 Codex 打开包含 `install.py` 的 `Project-Assistant` 文件夹，说“带我建一个项目助理”。确认位置后，助理可以运行安装命令。也可以在该文件夹的终端直接执行下面的命令。

```shell
python -X utf8 -B install.py "../我的项目助理" --name "步行手册" --goal "交付两条实地核验过的路线"
```

随后在 Codex 打开新建的工作区。若本机使用 `python3` 或 `py -3`，可替换命令开头的 `python`。其他平台可尝试 ZIP 的摘要与任务功能，尚未做跨平台实机验收。

## 用两次对话体验交接

1. **第一条对话收工时**说“把已核实的进度、尚未解决的问题和下一步写入任务表。列出验收时要看的文件。”
2. **另开对话，打开同一工作区**，询问“上次到哪一步了？请检查实际文件，把已经完成的工作和下一步分开说明。”多个会话可认领、交回和验收任务。版本检查可发现任务更新冲突，协作者仍需约定各自负责的文件。

启动简报优先读取核心规则与当前任务相关的记忆。归档、待清理项和原话按需查询。你可以说“检查一下过期的资料，只列建议”。永久删除前，助理应先预览清单并取得你对具体条目的明确同意。

## 你的数据存在哪里

- **默认用摘要。** 任务、决定、偏好、资料来源与记忆保存在工作区。整理后的记录为本地明文，默认不自动捕获问答原文。
- **可选 Windows 自动留档。** 仅在你同意时配置。可在安装器中勾选关键对话留档，也可稍后请助理配置。EXE 版 Hooks 使用工作区内置的 Python。ZIP 用户可在新建命令中加入 `--auto-memory`，此时 Codex 所在环境需能直接运行 `python`。先审阅 `.codex/hooks.json` 和脚本，再在客户端启用。配对前输入由 Windows 当前用户的数据保护服务临时保护，入选的问答以明文保存。可说“这轮不要记录”或“暂停自动记忆”。
- 进入模型上下文的资料受客户端数据设置约束。避免输入凭据。**只分享干净的安装器或发行 ZIP**，不要分享工作区、备份或未经检查的日志。

## 升级前先备份

结束正在写入的会话，等待对话配对完成。建议先把整个工作区复制到私人位置，另行备份外部项目文件。Windows 安装器的升级界面默认勾选「升级前备份助理数据」，在工作区旁生成带时间的 ZIP 文件，点「另存为」可改位置。内置版以后仍用 EXE 升级。

仅在继续使用 ZIP 和系统 Python 时，才需在新包目录运行以下命令。

```shell
python -X utf8 -B install.py "../我的项目助理" --upgrade --backup-to "../升级前备份.zip"
```

`--backup-to` 可省略。指定时请在工作区外已有的目录下选择全新的 ZIP 文件名。这个明文备份只覆盖助理管理的资料，未包含内置 Python，项目成果需另行保护。恢复内置版时将可信备份解压到新空目录，再用 EXE 的「升级工作区」补齐运行环境并核验。升级保留目标、偏好、任务、记忆与自动留档选择。迁移路径后重新审阅 Hooks。详见[工作区手册](docs/guide.md)。

## 遇到问题

| 现象 | 先做什么 |
| --- | --- |
| 找不到 Python | 内置版请用 EXE 的「检查工作区」。ZIP 用户先检查 `python --version` 或 `py -3 --version` 是否达到 3.11，也可直接用 EXE 升级到内置版。 |
| 想重新查看 Hooks 操作步骤 | 打开[审阅说明](docs/hooks.md)，或在 Codex 说“检查本项目的 Hooks，告诉我怎么审阅”。 |
| 配置 Hooks 后找不到原话 | 用安装器检查，或按工作区里的 `README.md` 运行 `scripts/doctor.py`。已配置、收到事件、已核实入库是三个不同状态。按[审阅说明](docs/hooks.md)核对一次实际问答。 |
| 升级被阻止 | 先等待当前对话完成。若受管文件有本地修改，先备份并核对差异，勿删除锁、暂存或数据库强行重试。 |

## 从源码构建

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
