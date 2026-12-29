<p align="right"><a href="quick-start.en.md">English</a></p>

<p align="center">
  <img src="../assets/continuo-banner.svg" alt="Continuo" width="100%">
</p>

<h1 align="center">Continuo 让 Codex 成&NoBreak;为你的“贾维斯”。</h1>

<p align="center">
  托尼回到工作台，和贾维斯讨论项&NoBreak;目&NoBreak;进&NoBreak;展。<br>
  打开 Codex，你也有了自己的项&NoBreak;目&NoBreak;管&NoBreak;家。
</p>

<p align="center">
  <a href="../README.md"><picture><source media="(min-width: 480px)" srcset="../assets/nav-overview.svg"><img src="../assets/nav-overview-sm.svg" alt="项目介绍"></picture></a><picture><source media="(min-width: 480px)" srcset="../assets/nav-start-current.svg"><img src="../assets/nav-start-current-sm.svg" alt="快速开始（当前页）"></picture><a href="demo.md"><picture><source media="(min-width: 480px)" srcset="../assets/nav-demo.svg"><img src="../assets/nav-demo-sm.svg" alt="项目演示"></picture></a>
</p>

---

## 在 Windows 上开始

需要 Windows 10/11 x64、.NET Framework 4.8 和 Codex。安装器自带 Python，无需另外申请模型 API 密钥。

1. [下载 Windows 版](https://github.com/wulin-wulin/Continuo/releases/latest)，运行 `Continuo-Setup-0.5.3.exe`，选择「新建工作区」。
2. 选一个新的或空的本地目录。原来的项目文件可以留在原处。创建成功后，安装器默认会请求 Codex 打开这个目录。
3. 在新工作区把项目交给 Codex。默认的摘要模式就支持长期项目记忆和跨会话协作，以后继续这个项目时打开同一个目录即可。

> [!IMPORTANT]
> **勾选了「配置关键对话留档」？请先在 Codex 审阅 Hooks。** 使用默认摘要模式可跳过。
>
> 打开 **设置 → Hooks（钩子）**，[核对本工作区的四条命令](hooks.md)。只启用你信任的命令，然后在同一工作区**新开对话**。

如果 Codex 没有打开，点完成页的「在 Codex 中打开」重试，或手动添加包含 `PROJECT.md` 的目录。

**常用目录**　点「设置默认目录」选择父目录，输入项目名后会自动补上文件夹名。例如选「项目」，再填「步行指南」，工作区就在「项目」下的「步行指南」里。固定后，「选择目录」只改本次位置。没有固定或点了「跟随上次」时，默认沿用上次成功创建工作区的父目录。

### 试一次跨对话交接

在刚建好的工作区里，先交代一件事。

> 我要做一份步行指南。推荐的路线最多比最快的路线多走两分钟。请记下这条要求，下一步再帮我列出要收集的数据。

等 Codex 确认已经记下，在**同一个工作区**新开一条对话，输入 **继续**。看看它列出的数据清单里，有没有考虑你刚刚定下的两分钟上限。

**数据与隐私**　默认保存摘要，不自动留存问答原文。项目笔记和任务以明文保存在本机，请妥善保管工作区和备份。发送给模型的内容受 Codex 客户端的数据设置约束。

<details>
<summary>可选功能 · 保存选中的问答原文</summary>

Windows 用户可以在创建时勾选「配置关键对话留档」，也可以以后再请助理配置。配对前的输入由 Windows 当前用户的数据保护服务临时保护，选中的问答以明文保存在工作区。

[查看审阅步骤和留档验证方法](hooks.md)。输入开头加 `【不记】` 可排除本轮，也可以暂停自动留档。

[记忆管理](memory.md)介绍了如何更正、归档和清理记录。永久删除前，助理会列出具体条目，等你明确确认。

</details>

<details>
<summary>升级、检查和恢复备份</summary>

先结束正在写入的会话，等待问答配对完成。用 EXE 选择「升级工作区」或「检查工作区」，指向包含 `.project-assistant.json` 的目录。升级保留项目资料和原有的留档选择。内置版继续用 EXE 升级。

建议保留默认勾选的备份。备份 ZIP 是明文，包含助理管理的资料和程序文件。自己的作品和外部资料请另行备份。恢复时，把可信备份解压到**新的空目录**，再用 EXE 执行「升级工作区」补齐 Python 并核验。移动目录后需要重新审阅可选的 Hooks。

[备份与恢复说明](guide.md) · [运行环境](runtime.md) · [版本记录](https://github.com/wulin-wulin/Continuo/blob/main/CHANGELOG.md)

</details>

<details>
<summary>从源码或便携包安装</summary>

需要 Python 3.11+。下载[源码](https://github.com/wulin-wulin/Continuo/archive/refs/heads/main.zip)或使用已有的便携包。解压后，在包含 `install.py` 的目录运行以下命令，把示例路径换成自己的新目录。

```shell
python -X utf8 -B install.py "../我的项目" --name "我的项目"
```

然后在 Codex 中打开新目录。按本机环境可用 `python3` 或 `py -3`。Windows 便携版如需原文留档，先阅读[审阅说明](hooks.md)，确保 Codex 能直接运行 `python`，再在创建时加 `--auto-memory`。其他平台的摘要和任务功能尚未经过实机验收。

继续使用外部 Python 的工作区可在新版源码目录中升级。备份路径应位于工作区之外，指向尚不存在的 ZIP 文件。

```shell
python -X utf8 -B install.py "../我的项目" --upgrade --backup-to "../升级前备份.zip"
```

</details>

---

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/blob/main/CHANGELOG.md">版本记录</a>　·　<a href="https://github.com/wulin-wulin/Continuo/blob/main/CONTRIBUTING.md">开发文档</a>　·　<a href="https://github.com/wulin-wulin/Continuo/issues">反馈问题</a>
</p>
