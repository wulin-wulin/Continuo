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

## 一个人，半年，一款独立游戏

![雾港来信。海湾尽头的灯塔照亮码头。项目里已有 24 张地图、680 份美术素材和 126 条试玩反馈。](../assets/mistport.zh.svg)

明天，《雾港来信》就要在游戏展上首次公开试玩。你一个人忙了半年，离打包只差最后一项检查。

偏偏这时，和 Codex 的对话满了。你在同一个工作区新开了一条对话，只输入两个字。

> **你**　继续
>
> **Continuo**　先别打包。**英文提示让玩家去钟楼拿钥匙，可展会版已经进不去钟楼了。**
>
> 上个月，为了把试玩压到 10 分钟，我们把灯塔钥匙挪进了开场的信封。中文提示已经改了，英文还写着 “Find the key in the clock tower.”
>
> 下一步先改这句英文，再用全新存档分别走一遍中英文流程，确认两边都能点亮灯塔。

你没提钟楼，也没翻出上个月的聊天记录。它怎么知道该查哪里？

### 这件事，得从半年前说起

**第一个月，先理清手头的资料。**

> **你**　剧本、原画、代码都在这里。我一个人做，半年后要参展。先做什么？
>
> **Continuo**　我对过剧本和地图了。先让玩家在码头收信，去钟楼取钥匙，最后点亮灯塔。沿途要用的场景和道具我已经列好了，缺的两张原画单独标了出来。其他支线可以晚点再做。

**第三个月，三轮试玩收到了 126 条反馈。**

> **你**　问卷、群聊记录和我的笔记都放进来了。下个版本先改哪儿？
>
> **Continuo**　先改钟楼。我把反馈按关卡整理了一遍。有人说「拿不到钥匙」，有人说「钟面太暗」。你的试玩笔记里提到，这两组玩家都没注意到指针后面的把手。

**第五个月，主办方把试玩时间砍了一半。**

> **你**　每个人只有 10 分钟。我想保留最后点亮灯塔那一幕。
>
> **Continuo**　上轮试玩里，大家花在钟楼找钥匙的时间最长。把钥匙装进开场的信封，玩家下船就能直奔灯塔。完整版还可以保留钟楼。
>
> **你**　就这么改。记得把两种语言的提示都查一遍。

一个月后，你只说了「继续」。Continuo 从任务表里找到了那句「两种语言的提示都查一遍」。

从整理第一批原画，到展会前核对最后一行提示，**你换了几十次对话，却一直像在和同一位助理共事。**

<details>
<summary>展开看看 Continuo 怎么发现这句英文</summary>

![展会版任务的核对过程。决定 D1 将钥匙移到信封，dialogue/zh.csv 已更新，dialogue/en.csv 仍指向钟楼。任务 T1 留待修正和复测。](../assets/mistport-review.zh.svg)

关卡调整和文案复查在不同的对话中完成。复查时，Codex 按任务 `T1` 核对两份文件里的 `pier_hint`，把发现的问题和复测要求写回任务表。

上面的对话用于演示。下面是独立工作区的实际查询节选。默认摘要模式保留了决定 `D1` 和交接记录，没有保存聊天原文。英文修正和双语试玩仍待完成。

![工作区实际查询节选。D1 记录展会试玩的调整，T1 从关卡转交复查，复查发现英文提示过时，修正与双语复测仍待完成。](../assets/mistport-log.svg)

</details>

> **说明**　《雾港来信》是为展示 Continuo 跨对话协作而设计的演示项目，非实际开发项目。

---

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/blob/main/CHANGELOG.md">版本记录</a>　·　<a href="https://github.com/wulin-wulin/Continuo/blob/main/CONTRIBUTING.md">开发文档</a>　·　<a href="https://github.com/wulin-wulin/Continuo/issues">反馈问题</a>
</p>
