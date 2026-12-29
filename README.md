<p align="center">
  <img src="assets/continuo-banner.svg" alt="Continuo" width="500">
</p>

<p align="center"><strong>在 Codex 里换个对话，接着做同一个项目。</strong></p>

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/releases/latest"><strong>下载 Windows 版</strong></a>　·　<a href="README.en.md">English</a>　·　<a href="docs/guide.md">使用手册</a>
</p>

最早做 Continuo，是想给手头的项目配个「贾维斯」。哪天我又冒出一个好主意，开条新对话就能问它一句：「这个咱们是不是聊过？当时为什么没做？」

后来我想在别的项目里也用上这个助理，就把它从原来的项目里拆了出来。每个项目都有自己的本地工作区，里面放着 Codex 各条对话共用的笔记和任务表。

## 用 Continuo 维护 Continuo

我拿这个仓库里的一次改动做了个实验。我们在 [0.5.1 里删掉了新手教程](https://github.com/wulin-wulin/Continuo/commit/9cfd24f9d3645af725776369c883baa638e04e29)。换条对话，Codex 还能说出当时的理由吗？

![两次对话的演示。第一次记下取消教程的原因和升级待办。新对话查到教程打断了用户的思路，还要核对升级能否保留旧进度。](assets/handoff.zh.svg)

演示用的是一个新工作区，只存了一条决定和一项待办。第二条对话没有看到第一条的聊天记录。图中文字经过精简。

<details>
<summary>看第二次对话查到了什么（终端回放）</summary>

新对话先从简报里找到决定 `D1` 和任务 `T1`，再查摘要和任务历史。下面是这两次查询和数据核对的实际输出。

![终端回放。D1 说明移除教程的原因，T1 要求核对旧进度文件，最后的检查显示一条摘要、零则原文。](assets/desk-replay.svg)

示例停在交接那一刻。至于旧进度，[升级与恢复测试](https://github.com/wulin-wulin/Continuo/blob/main/tests/test_upgrade_safety.py)会在模拟的旧工作区写入一条进度，升级后比对文件，再从备份恢复，读回原来的进度。

</details>

每次开新对话，Codex 先读一份简报。想知道某个决定后来改过几次，可以再查[当时的记录和依据](docs/memory.md)。

你也可以让一条对话写代码，另开一条负责复查。[任务表](docs/tasks.md)里可以写清改了哪些文件、跑过哪些测试、还差哪一步。交接后，旧版本无法覆盖新的任务记录。多人同时改文件时仍要分好工。

## 在 Windows 上开始

需要 Windows 10/11 x64、.NET Framework 4.8 和 Codex。安装器自带 Python，无需另外申请模型 API 密钥。

1. 从[最新发布页](https://github.com/wulin-wulin/Continuo/releases/latest)下载并运行 `Continuo-Setup-0.5.2.exe`，选择「新建工作区」。
2. 选一个新的或空的本地目录。原来的项目文件可以留在原处。创建成功后，安装器默认会请求 Codex 打开这个目录。
3. 在 Codex 里告诉助理你在做什么、资料放在哪儿。下次想接着做，在同一工作区开新对话就行。

如果 Codex 没有打开，点完成页的「在 Codex 中打开」重试，或手动添加包含 `PROJECT.md` 的目录。

**默认只记摘要，演示用的就是这个设置。** 项目笔记和任务以明文保存在本机。请把工作区和备份留给自己。发给模型的内容受 Codex 客户端的数据设置约束。

<details>
<summary>可选功能 · 保存选中的问答原文</summary>

Windows 用户可以在创建时勾选「配置关键对话留档」，也可以以后再请助理配置。配对前的输入由 Windows 当前用户的数据保护服务临时保护，选中的问答以明文保存在工作区。

在 Codex 的「设置 → Hooks」中[审阅四条项目命令](docs/hooks.md)，只启用自己信任的命令，再在同一目录新开对话。输入开头加 `【不记】` 可排除本轮，也可以暂停自动留档。

[记忆管理](docs/memory.md)介绍了如何更正、归档和清理记录。永久删除前，助理会列出具体条目，等你明确确认。

</details>

<details>
<summary>升级、检查和恢复备份</summary>

先结束正在写入的会话，等待问答配对完成。用 EXE 选择「升级工作区」或「检查工作区」，指向包含 `.project-assistant.json` 的目录。升级保留项目资料和原有的留档选择。内置版继续用 EXE 升级。

建议保留默认勾选的备份。备份 ZIP 是明文，包含助理管理的资料和程序文件。自己的作品和外部资料请另行备份。恢复时，把可信备份解压到**新的空目录**，再用 EXE 执行「升级工作区」补齐 Python 并核验。移动目录后需要重新审阅可选的 Hooks。

[备份与恢复说明](docs/guide.md) · [运行环境](docs/runtime.md) · [版本记录](https://github.com/wulin-wulin/Continuo/blob/main/CHANGELOG.md)

</details>

<details>
<summary>从源码或便携包安装</summary>

需要 Python 3.11+。下载[源码](https://github.com/wulin-wulin/Continuo/archive/refs/heads/main.zip)或使用已有的便携包。解压后，在包含 `install.py` 的目录运行以下命令，把示例路径换成自己的新目录。

```shell
python -X utf8 -B install.py "../我的项目" --name "我的项目"
```

然后在 Codex 中打开新目录。按本机环境可用 `python3` 或 `py -3`。Windows 便携版如需原文留档，先阅读[审阅说明](docs/hooks.md)，确保 Codex 能直接运行 `python`，再在创建时加 `--auto-memory`。其他平台的摘要和任务功能尚未经过实机验收。

继续使用外部 Python 的工作区可在新版源码目录中升级。备份路径应位于工作区之外，指向尚不存在的 ZIP 文件。

```shell
python -X utf8 -B install.py "../我的项目" --upgrade --backup-to "../升级前备份.zip"
```

</details>

[开发与构建](https://github.com/wulin-wulin/Continuo/blob/main/CONTRIBUTING.md) · [反馈问题](https://github.com/wulin-wulin/Continuo/issues)
