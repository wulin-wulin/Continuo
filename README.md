<p align="center">
  <img src="assets/continuo-banner.svg" alt="Continuo" width="500">
</p>

<p align="center"><strong>在 Codex 里开新对话，不用从头讲一遍项目。</strong></p>

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/releases/latest"><strong>下载 Windows 版</strong></a>　·　<a href="README.en.md">English</a>　·　<a href="docs/guide.md">使用手册</a>
</p>

**Continuo 是一款在 Codex 中使用的本地项目助理。** 每个项目都有独立的工作区，里面的对话共享项目笔记和任务表。

项目搁置了几周，重新打开时可以直接问「上次做到哪儿了？」新对话会先读一份简报，再按需查找之前记录的决定、理由和待办事项。

**虚构项目演示**　[活动报名名额是怎么算的？](#日常安排)　·　[重试测试通过了，修复可以合并吗？](#开发维护)

## 主要功能

| 功能 | 使用场景 |
| --- | --- |
| [项目简报](docs/guide.md) | 回到项目时，快速了解当前目标、哪些任务还在进行、下一步由谁负责。 |
| [决策追溯](docs/memory.md) | 方案改了几轮，仍能按主题查到当时选了什么、为什么改、依据在哪里。 |
| [任务交接](docs/tasks.md) | 一条对话负责实现，另一条复查。双方能查到改动的文件、测试结果和待验收项。 |
| [记忆管理](docs/memory.md) | 让长期约束留在简报里，旧资料归档后仍可检索。永久删除前先预览并确认。 |

## 日常安排

**周末放映会**要开放报名了。场地能坐 120 人，报名表却只放了 100 个名额。需要改吗？

![虚构项目演示。放映厅有 120 个座位，预留 12 个嘉宾席和 8 个工作席。新对话核对出观众名额为 100 人，并提醒测试第 101 位报名者能否进入候补名单。](assets/handoff.zh.svg)

<details>
<summary>查看这个示例的工作区记录（终端回放）</summary>

示例采用默认的摘要模式。工作区保存了一条关于名额的决定 `D1` 和一项待测任务 `T1`。新对话可以直接查这两条记录，无需读取上一条对话的原文。

![虚构放映会工作区的实际查询输出。D1 记录座位分配，T1 记录满员后的候补测试，核对结果为一条摘要、零则消息。](assets/desk-replay.svg)

</details>

## 开发维护

**订单服务**有时会重复下单。客户提交订单后遇到超时，再试一次，系统就可能生成两笔订单。修复完成后，另开一条对话，让 Codex 按任务中记录的文件和测试结果独立复查。

![虚构订单服务的复查。开发会话在 orders.py 加入联合唯一约束，串行重试通过。复查会话发现仍需要测试同一请求并发到达的情况。](assets/review.zh.svg)

<details>
<summary>复查会话如何判断还缺一条测试？</summary>

从任务记录 `T1` 找到 `orders.py` 和 `tests/test_orders.py`，就可以对照代码和测试判断。现有的 `test_serial_retry` 等第一次下单完成后才重试。复查时重跑了这条测试，两次都返回订单号 `1`，数据库里只有一条记录。

如果两次请求同时到达，结果也一样吗？交接记录把这个场景留作待验收项。下一步是让两个连接同时提交相同的 `shop_id` 和 `request_id`，核对两次返回的订单号相同，且只写入一笔订单。

任务从 `order-dev` 转交给 `reviewer` 后，旧版本的更新无法覆盖新的复查记录。版本检查只保护任务表，源文件的编辑仍需协调。

</details>

## 在 Windows 上开始

需要 Windows 10/11 x64、.NET Framework 4.8 和 Codex。安装器自带 Python，无需另外申请模型 API 密钥。

1. 从[最新发布页](https://github.com/wulin-wulin/Continuo/releases/latest)下载并运行 `Continuo-Setup-0.5.2.exe`，选择「新建工作区」。
2. 选一个新的或空的本地目录。原来的项目文件可以留在原处。创建成功后，安装器默认会请求 Codex 打开这个目录。
3. 告诉 Codex 你在做什么、资料放在哪儿。讨论完一个方案后，让它记下决定、理由和待验证的事项。

在同一工作区另开一条对话试试，不用粘贴之前的聊天记录。

> 上次为什么选这个方案？还有哪一步没验证？把依据也列出来。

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
