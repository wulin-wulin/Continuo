<p align="center">
  <img src="assets/continuo-banner.svg" alt="Continuo" width="100%">
</p>

<h1 align="center">Continuo 让 Codex 成&NoBreak;为你的“贾维斯”。</h1>

<p align="center">
  托尼回到工作台，和贾维斯讨论项目进展。<br>
  打开 Codex，你也有了自己的项目管家。
</p>

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/releases/latest"><strong>下载 Windows 版</strong></a>　·　<a href="#在-windows-上开始">快速开始</a>　·　<a href="README.en.md">English</a>
</p>

**让项目摆脱单次对话的长度限制。** 对话满了，开一条新的就能接着做。半年前为什么改方案，昨天做到了哪一步，还有什么事等你拍板，Continuo 都能从项目记录里帮你找回来。

## Continuo 会给你带来惊喜

翻旧对话、找文件、在几个窗口之间来回传话。**本来想找个助理，结果自己成了 AI 的助理。**

<img align="right" src="assets/ops.svg" width="22%" alt="">

### 运维工程师 · 开工先听汇报

**以前**　查告警开一条对话，分析日志又开一条。到了交班的时候，每个窗口都知道一部分，只有你得记住全部。

**现在**　早上打开 Codex，让 Continuo 对照昨晚的告警、工单和上周的排查记录。哪个老问题又出现了？哪些办法已经试过？它带着方案来，你拍板。

<img align="right" src="assets/creator.svg" width="22%" alt="">

### 自媒体人 · 懂你的私人编辑

**以前**　每开一条新对话，都得重新介绍自己的账号。好不容易把风格说清楚，AI 推荐的第一个选题你上周刚发过。

**现在**　让 Continuo 对照往期文章、选题表和读者留言。它能找出你上期答应“下次细讲”的话题，连专门为这篇稿子留的那段采访也一起翻出来。

<img align="right" src="assets/editing.svg" width="22%" alt="">

### 剪辑师 · 十轮反馈，一张清单

**以前**　客户一句“片头换回第二版，其他修改都保留”，你就得翻遍十几轮反馈，弄清楚他到底要保留哪几处。

**现在**　Continuo 可以把每轮确认过的意见按时间码整理好。开头八秒换回第二版，配音保留第五版，片尾用昨晚确认的字幕。打开时间线，照着清单就能剪。

<img align="right" src="assets/finance.svg" width="22%" alt="">

### 财务人员 · 对账不用从头来

**以前**　每到月底，都得重新教 AI 怎么对账。上个月那笔差额查到哪儿了？还缺哪张凭证？答案散在好几份表格和对话里。

**现在**　让 Continuo 沿用你确认过的规则，拿上月的未结清单核对本月流水。哪些款项已经到账，哪些还缺凭证，它会标出对应的表格行号，方便你复核。

<img align="right" src="assets/shipping.svg" width="22%" alt="">

### 独立开发者 · 发版前心里有底

**以前**　写代码、修 Bug、跑测试各有一条对话。两周后回来，代码合并了，测试也跑过了，你却想不起当时为什么没发版。

**现在**　Continuo 能从交接记录里找到当时漏测的并发场景。让它接着补测试、跑回归，再把各条对话里的改动和验证结果汇成一份发布清单。

---

<p align="center">
  <strong>无论项目跨越多少次对话，你始终只需要面对一个 Continuo。</strong>
</p>

<p align="center">
  过去，你得盘算一条对话还装得下多少内容。<br>
  现在，你可以想想自己究竟想做多大的事。
</p>

## 如何长期跟进大型项目

### 建立项目档案

为每个项目建一个独立的[本地工作区](docs/guide.md)，在 Codex 里打开它。告诉助理要交付什么、资料放在哪里、哪些事可以自行处理。它把目标和验收标准整理到 `PROJECT.md`，把你在这个项目里的工作习惯写进 `PROFILE.md`。源代码和资料可以留在原处。

### 长期项目记忆

重要决定、修改理由和资料出处以摘要形式保存在本机。方案变更时，让助理注明新决定取代了哪条旧决定。几个月后，你仍能[按主题追溯](docs/memory.md)当时的取舍。

**项目记忆保存在对话之外。** 每次新开对话，Codex 先读一份简短的项目简报，了解目标、偏好和未完成的任务，再按需查找相关记录。这样，即使单次对话的上下文窗口有限，项目历史也可以持续积累。

### 跨会话协作

让助理按阶段拆分任务，写清每项工作的范围、交付文件和通过标准。需要并行时，在同一个工作区开几条对话，分别认领任务。每条对话把进度、文件位置和检查结果写回[共享任务表](docs/tasks.md)。

你可以固定一条对话跟进全局，让助理从任务表汇总各项工作的进展。换对话时，接手的助理会根据交接记录找到文件、核对成果，接着处理未完成的部分。

### 委托执行与验收

你可以把一个阶段的工作整体委托给 Codex，提前约定哪些操作需要确认。在对话运行期间，它可以在授权范围内连续推进多项任务。到验收时，让它对照交付标准逐项核实，附上文件路径或测试结果，把仍待验证的事项留给下一轮。随时打开 `NOW.md` 就能查看任务进度。

<details>
<summary>工作区如何共享进度和保护交接记录？</summary>

每个工作区只跟进一个项目。对话共享写入工作区的项目资料、记忆和任务。你在 Codex 里启动对话、安排分工。Continuo 不会在后台自行启动会话，也不会自动同步全部聊天。

任务认领、更新和转交都要核对版本，避免旧会话覆盖新的复查结果。版本检查只保护任务记录，编辑同一份源文件仍需协调。

</details>

## 在 Windows 上开始

需要 Windows 10/11 x64、.NET Framework 4.8 和 Codex。安装器自带 Python，无需另外申请模型 API 密钥。

1. 从[最新发布页](https://github.com/wulin-wulin/Continuo/releases/latest)下载并运行 `Continuo-Setup-0.5.2.exe`，选择「新建工作区」。
2. 选一个新的或空的本地目录。原来的项目文件可以留在原处。创建成功后，安装器默认会请求 Codex 打开这个目录。
3. 在新工作区把项目交给 Codex。默认的摘要模式就支持长期项目记忆和跨会话协作，以后继续这个项目时打开同一个目录即可。

如果 Codex 没有打开，点完成页的「在 Codex 中打开」重试，或手动添加包含 `PROJECT.md` 的目录。

**数据与隐私**　默认保存摘要，不自动留存问答原文。项目笔记和任务以明文保存在本机，请妥善保管工作区和备份。发送给模型的内容受 Codex 客户端的数据设置约束。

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
