# Continuo · 项目源码与安装包

直接处理用户提出的任务。此目录用于开发和安装，不在这里创建项目记忆。已安装的工作区以自己的 AGENTS.md 为准。

- 用户需要创建项目时，先核对目录。Windows x64 可直接用带 Python 的 EXE。用 ZIP 时需 Python 3.11+，在解压目录执行下例，替换为用户选择的独立空目录。不要在已有助理工作区中嵌套安装。
- 只在用户了解选中的问答会在本机明文保存、并明确选择 Windows 关键对话留档后，加上 `--auto-memory`。使用 ZIP 时还需确保 Codex 能直接运行 `python`。不要代替用户批准或绕过客户端的信任检查。
- 创建后告诉用户用 Codex 打开包含 PROJECT.md 的新目录。直接从用户的目标开始工作。核对 Hooks 状态请参考 [Hooks 审阅说明](docs/hooks.md)。安装及升级详见 [快速开始](docs/quick-start.md)。

```shell
python -X utf8 -B install.py "../我的项目助理"
```
