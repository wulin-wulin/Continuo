---
name: project-assistant
description: 为单个长期项目提供首次配置、环境诊断和可续接教程，恢复上下文、分配和交接任务、跟踪证据、找回决定与原话、更新或更正本地记忆，管理核心、归档、复用、整合与经用户确认的清理。适合“接着做”“上次为什么这样定”“请另一个会话验收”等请求。
---

# 长期项目助理

从本技能目录向上三级是工作区根。以下命令在该目录执行。若机器以 python3 启动 Python，按实际命令替换。未执行过启动自检时运行 `python -X utf8 -B scripts/doctor.py --startup`。简报有长度限制，按需核对 PROJECT.md、实际成果和任务清单。

## 引导与自检

- 对话中优先完成用户正在做的事。主会话仅在启动提示首次使用、未拒绝且没有明确选择时，按 AGENTS.md 执行一次 `scripts/tutorial.py offered`，有输出才邀请。跳过整个教程用 `dismiss`，只跳当前课用 `skip`，暂停后 `resume`，重学用 `restart`。
- 教程模式可选 `full`、`quick`、`learn`。用 `python -X utf8 -B scripts/tutorial.py status` 取当前步骤和版本，按需读根目录 docs/tutorial.md。每次实际讲完一课或用户明确要求跳过时，用 `next --version N` 或 `skip --version N` 推进。演示用 `demo`，只在临时目录运行，不等于真实多会话验收。
- 查看配置运行 `python -X utf8 -B scripts/doctor.py`。如只需结构化检查可加 `--json`。配置文件、收到事件、核实实际入库三者分别说明。即使回执显示过往入库，也需对本次测试单独核对。旧回执不能证明客户端当前仍已授权。
- 在 Windows 上明确获准后，用 `python -X utf8 -B scripts/configure.py enable` 生成本工作区的自动留档配置。修复已托管但丢失或迁移的配置用 `repair`，撤销托管配置用 `disable`。旧记录保留，不能代用户信任 Hooks。若有对话待配对，等其正常结束或中断后再从工作区终端操作。不要篡改已有外部配置，不能删除暂存绕过检查。
- 新手教程只在用户选择时推进，不得把示例中的项目或偏好写入用户资料。

## 接手与交接

1. 项目刚建立时，先根据用户描述填写目标、完成标准与真实入口。材料在其他目录时记录位置，保持原件不动，按当前授权访问。可以直接推进已明确的第一步。
2. 工作前用 `tasks` 核对未完成事项。问优先级时给出一件最值得推进的事、原因与阻塞。多个智能体分工应有独立的任务编号、清晰的文件范围和验收标准。按能力使用现有工具调度，独立对话靠任务表交接。
3. 下例中的编号、版本和负责人需用实时值替换。优先用本会话标识或唯一短名作负责人。只有认领成功再开始对应工作。每次写入产生新版本。版本冲突时读 `timeline` 和真实成果，不能机械替换版本号。交接或中断后先核实原任务是否仍在运行。

```shell
python -X utf8 -B scripts/desk.py tasks
python -X utf8 -B scripts/desk.py task T1 --state next --title "编写首章" --step "提交两页草稿" --evidence "大纲.md 第 1 节"
python -X utf8 -B scripts/desk.py claim T1 --owner writer-1 --version 1
python -X utf8 -B scripts/desk.py handoff T1 --version 2 --owner writer-1 --to editor-2 --step "核对两页草稿" --evidence "首章.md"
python -X utf8 -B scripts/desk.py timeline T1
python -X utf8 -B scripts/desk.py task T1 --version 3 --owner editor-2 --state done --step "已验收" --evidence "首章.md 覆盖大纲全部要点"
```

执行中更新用 `running`，待确认用 `waiting`，明确阻塞用 `blocked`，完成后写 `done`。认领不锁定实际文件。退回和中断接管见根目录 docs/tasks.md。别的会话没有回音时先查证，不能据此自动接管。

## 记忆

先用 `python -X utf8 -B scripts/desk.py find 关键词` 定位。加 `--history` 查看旧观点，加 `--scope inbox` 查待整理项。需核对原话再用 `show 编号 --role user` 或 `show 编号 --around 关键词`。摘要不能引用为原话。事实需注意观察日期。

- 类型用 decision 表示明确采纳，preference 表示偏好，fact 表示已核实的事实，option 表示未定取舍。范围用 project 或 personal。明确更正先查旧编号，使用 `--replaces 旧编号`。同一件事只写一次。
- 无自动留档配置时，有长期价值就写摘要。例如 `python -X utf8 -B scripts/desk.py note D1 --kind decision --title "交付格式" --summary "首版交付电子稿" --source "本次对话中用户确认"`。优先引用具体文件、任务编号或可核实的会话来源。只保存必要结论。
- Windows 下暂停或恢复自动记忆时，依次按用户意思运行 `python -X utf8 -B scripts/auto_memory.py pause` 或 `resume`，用 `status` 核对。在摘要模式，用户要求停止记录时也要执行其要求，跨会话只保留用户允许的控制设置。
- 自动模式用本轮最新编号执行 `scripts/auto_memory.py keep` 或 `skip`，参数以当前提示为准。未收到编号时不能猜测、抄存对话或代替已暂停的自动记录。选择成功仍需等待 Stop，后续可用 find 检查。用户主动标记的消息不重复处理。子智能体只回报证据和更新自己的任务，由主会话维护用户决定。
- 用户要求不记录时遵循其范围，不用摘要规避拒绝。暂停期间不自主摘录。留档、整理、删除与校验详见根目录 README.md。

## 维护长期记忆

命令以 `python -X utf8 -B scripts/desk.py` 开头，详见根目录 docs/memory.md。只操作当前已安装工作区。不要让用户记命令。

1. 先看启动简报。主题改变用 `brief --focus "关键词"`，核心有省略时查 `find --layer core`，按需 `show 编号`。按普通方式查不到，再用 `find 关键词 --layer archive` 或 `--history`。发现更正先查新版。只在本次确实采用某条记忆后用 `use 编号` 计一次，浏览不计数。复核归档仍有效且需要长期使用后才加 `--wake`。
2. 对明确的长期约束，用 `layer 编号` 核对后用 `layer 编号 --set core --reason "依据" --version N`。有明确截止时间的临时事实或备选可用 `--expires YYYY-MM-DD` 指定失效首日。旧报价和失效摘要须重新查证。不得凭猜测设置日期、解除保护或将建议改写为决定。
3. 每次有实质进展时判断是否需要整理。阶段收尾或确有新线索时运行 `sweep` 和 `health`，记录暂停、用户拒绝或只要求检查时只做允许的读取。教程结束只核对演示性内容，不按关键词移除。反复讨论时，核实当前结论、依据及重新考虑的条件后可用 `consolidate` 整合，保留原始证据。核实过时且无依赖的条目可转归档。存疑就保留。
4. 仅在用户主动要求、简报达到提醒条件或收尾确实有必要时由主会话询问。用 `find --layer pending` 和 `layer 编号` 复核，排除受保护、含真实项目约束或有依赖的记录。生成 `review preview 编号列表`，逐项说明日期、标题、编号、原因、原话和影响，不贴批次号或敏感原文。让用户可选保留、归档、暂缓或明确删除指定项。不要催促。可用 `reminders --days 7` 暂缓，也可按用户要求调节或关闭阈值。
5. **必须等用户看完本批清单后明确同意删除**。无回复、单纯说整理、过去的命令和子智能体意见都不授权。仅对明确同意删除的编号运行 `review delete 本次批次号 --confirm 获准编号列表`。保留、归档用 `review keep` 或 `review archive` 加批次号和 `--ids 编号列表`，暂缓用 `review cancel 批次号`。批次仅用一次，冲突、过期、换会话拿不到批次或范围变化需重新预览和确认。禁止自动重试删除。除非用户明确要求单条隐私擦除，禁止使用 `--erase`，该模式仍需单独预览、说明依赖、重新授权。操作后用 `verify` 复核并报告结果。
6. 不把清理清单、授权、批次号或已删内容重新记入长期记忆。有本轮自动编号时对清理问答使用 `skip`。不连带修改其他资料、聊天或备份。
