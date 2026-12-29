<p align="right"><a href="demo.en.md">English</a></p>

<p align="center">
  <img src="../assets/continuo-banner.svg" alt="Continuo" width="100%">
</p>

<h1 align="center">Continuo 让 Codex 成&NoBreak;为你的“贾维斯”。</h1>

<p align="center">
  托尼回到工作台，和贾维斯讨论项&NoBreak;目&NoBreak;进&NoBreak;展。<br>
  打开 Codex，你也有了自己的项&NoBreak;目&NoBreak;管&NoBreak;家。
</p>

<p align="center">
  <a href="../README.md"><picture><source media="(min-width: 480px)" srcset="../assets/nav-overview.svg"><img src="../assets/nav-overview-sm.svg" alt="项目介绍"></picture></a><a href="quick-start.md"><picture><source media="(min-width: 480px)" srcset="../assets/nav-start.svg"><img src="../assets/nav-start-sm.svg" alt="快速开始"></picture></a><picture><source media="(min-width: 480px)" srcset="../assets/nav-demo-current.svg"><img src="../assets/nav-demo-current-sm.svg" alt="项目演示（当前页）"></picture>
</p>

---

## 新开一条对话，只说「继续」

**多走两分钟，能少晒多久？**

我们要做一张城市树荫地图。选好出发时间和目的地，它就能告诉你，哪条路能让你少晒一会儿太阳。

要画出这张图，得先把路网、建筑和行道树的位置对齐，再算出每个时段的阴影落在哪一段人行道上。最后，还有 120 组起点和终点等着逐一验证。

### 第一周 · 你定了一条规矩

> 路可以绕一点，但最多比最快的路线多走两分钟。

Continuo 记下了这条要求。接下来的几周，你开了好几条对话，和 Codex 一起整理数据、写选路程序、核对结果。

### 第三周 · 另一条对话发现了问题

前 119 组都核对完了。最后一组是从市图书馆到地铁站。奇怪的是，滨河路两旁明明种满了树，按程序算出来的结果，下午四点走这条路却几乎全程都得晒太阳。

原来，底图上漏了一整排行道树。Codex 补齐了数据，留下了这条记录。

> 滨河路的树影数据已更新。只剩图书馆到地铁站这一组，等重新计算下午四点的路线。

### 第四周 · 你回到工作台

在同一个工作区打开一条全新的 Codex 对话。你没有翻找上次的聊天，也没有重新解释选路规则。

> **你**　继续

> **Continuo**　还剩图书馆到地铁站这一组。滨河路漏掉的树已经补上了，我用新数据重算下午四点的路线，还是按你定的两分钟上限来选。

#### 下午四点　市图书馆 → 地铁站

| 路线 | 步行 | 日晒 | 多走 |
| --- | ---: | ---: | ---: |
| 中央大街 | 12 分钟 | 9 分钟 | 0 分钟 |
| **滨河路** | **14 分钟** | **4 分钟** | **2 分钟** |
| 林荫道 | 17 分钟 | 2 分钟 | 5 分钟 |

> **Continuo**　走滨河路。比走中央大街多两分钟，少晒五分钟。林荫道的树荫更多，但要多走五分钟，超出了你的上限。

新对话接住了第三周补好的数据，也记得你第一周说过的那句话。

<sub>本例使用合成数据和示例对话。跨对话接手依据同一工作区里已保存的决定、进度和成果。</sub>

---

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/blob/main/CHANGELOG.md">版本记录</a>　·　<a href="https://github.com/wulin-wulin/Continuo/blob/main/CONTRIBUTING.md">开发文档</a>　·　<a href="https://github.com/wulin-wulin/Continuo/issues">反馈问题</a>
</p>
