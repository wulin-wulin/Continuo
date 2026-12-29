# 一个项目，多个会话

在同一台电脑上打开同一个已初始化的工作区。不同会话读取同一份任务表。分工前先看当前状态，每个会话只认领自己要做的任务。负责人用能区分会话的短名，如 `writer-01`、`校对乙` 或会话 UUID。

直接告诉助理“请接着校对序言，先看看有没有人在处理”即可。下面是用命令检查工作流的方法。在工作区根目录运行，示例编号 `T1` 仅用于空白演示。每次写入都会递增版本，实际操作使用刚查到的版本号。

## 从创建到验收

建一项任务后，当前版本是 v1。两个会话同时认领，只有先取得写入权的会话能成功。另一个会话应重新读任务进度，不要直接换个版本号重试。

```shell
python -X utf8 -B scripts/desk.py task T1 --state next --title "撰写序言" --step "完成初稿" --evidence "目录.md 中的序言大纲"
python -X utf8 -B scripts/desk.py tasks
python -X utf8 -B scripts/desk.py claim T1 --owner writer-01 --version 1
```

作者在 v2 记录进展，随后把 v3 交给校对。交接后，作者会话再用 v3 写入就会发生冲突。校对只能在核实成果后标记完成。

```shell
python -X utf8 -B scripts/desk.py task T1 --version 2 --owner writer-01 --state running --step "补上引文出处" --evidence "序言.md 已有两段初稿"
python -X utf8 -B scripts/desk.py handoff T1 --version 3 --owner writer-01 --to 校对乙 --step "逐条核对引文" --evidence "序言.md 初稿完成，参见书目.md"
python -X utf8 -B scripts/desk.py timeline T1
python -X utf8 -B scripts/desk.py task T1 --version 4 --owner 校对乙 --state done --step "已验收" --evidence "已按书目.md 核对序言.md 的三处引文"
python -X utf8 -B scripts/desk.py tasks --all
```

## 中断后接手

以下是从上述 v2 分出的两种情况，各自独立。先运行 `timeline T1`，核对原会话、文件、日志和仍在运行的进程。若无法判断原工作是否已经停止，先等候或与负责人协调，避免重复执行。

**原负责人主动退出**时，可省略 `--to`，把任务退回 `next`，由下一个会话认领。

```shell
python -X utf8 -B scripts/desk.py handoff T1 --version 2 --owner writer-01 --step "核对第一段" --evidence "已保存序言.md，作者停止编辑"
```

**确认原会话已经中断**后，接手者可以加 `--recover`。用 `--owner` 指定表上原负责人，`--to` 指定接手者，并把核实依据写进历史。

```shell
python -X utf8 -B scripts/desk.py handoff T1 --version 2 --owner writer-01 --to writer-02 --recover --step "从第二段继续" --evidence "原会话已结束，已确认文件无其他写入，序言.md 保留第一段"
```

## 状态和约定

| 状态 | 如何处理 |
| --- | --- |
| `next` | 可以认领。要开始执行时运行 `claim`。 |
| `running` | 仅记录中的负责人可更新。可继续工作、交接、等待确认、记录阻塞或完成。 |
| `waiting` | 有待确认的事项。确认后用 `task` 更新到 `next` 再认领。 |
| `blocked` | 存在阻塞。在下一步中写明解除条件，解除后更新到 `next`。 |
| `done` | 已验收。默认列表隐藏，用 `tasks --all` 或 `timeline T1` 查看。需要重开时，更新到 `next` 并说明依据。 |

- 任务编号可用英文字母、数字、下划线和短横线，首字符为字母或数字，最长 59 个字符，忽略大小写。标题限 65 字，下一步与依据分别限 280 字。更新任务可省略标题。
- 负责人在 `running` 期间有效，限 64 个字符，可用汉字、字母、数字、点、下划线和短横线，不含空格，不能以点或短横线开头。离开 `running` 后，历史仍保留原负责人。
- 每个版本的任务信息会留在本机 SQLite 中，`NOW.md` 仅展示部分未完成任务。依据请写文件位置、检查结果或可追溯的编号，避免填入敏感信息。不要手改生成文件。
- 负责人名称用于协作，无法验证操作者身份。版本检查能阻止过期的任务更新，无法锁定实际项目文件或停止后台进程。并行工作请分开文件范围，交接前确认状态。
