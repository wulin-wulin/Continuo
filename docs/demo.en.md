<p align="right"><a href="demo.md">中文</a></p>

<p align="center">
  <img src="../assets/continuo-banner.svg" alt="Continuo" width="100%">
</p>

<h1 align="center">Continuo turns Codex into your own JARVIS.</h1>

<p align="center">
  Tony Stark walks back into the workshop and catches up with JARVIS.<br>
  Open Codex and you have a personal assistant who knows your project.
</p>

<p align="center">
  <a href="../README.en.md"><picture><source media="(min-width: 480px)" srcset="../assets/nav-overview.en.svg"><img src="../assets/nav-overview-sm.en.svg" alt="Overview"></picture></a><a href="quick-start.en.md"><picture><source media="(min-width: 480px)" srcset="../assets/nav-start.en.svg"><img src="../assets/nav-start-sm.en.svg" alt="Quick start"></picture></a><picture><source media="(min-width: 480px)" srcset="../assets/nav-demo-current.en.svg"><img src="../assets/nav-demo-current-sm.en.svg" alt="Demo (current page)"></picture>
</p>

---

## A new chat. One word. “Continue.”

**How much sun could you avoid by walking two extra minutes?**

We're building a shade map for a city. Pick a time and a destination and the map will suggest a route that keeps you out of the sun.

First we need to line up the streets, buildings and trees. Then we need to work out which stretches of sidewalk fall in the shade at each hour. Finally, there are 120 trips to check.

### Week one · You set the ground rule

> A detour is fine, but it can’t add more than two minutes to the fastest route.

Continuo records that decision. Over the next few weeks, you and Codex use several chats to clean up the data, build the route planner and check its results.

### Week three · Another chat spots a problem

You've checked 119 trips. On the last one, from the library to the metro, the planner claims that River Road is almost entirely in the sun at 4 p.m. But the street is lined with trees.

A whole row of trees was missing from the map. Codex corrects the data and leaves a handoff note.

> Updated the shade data for River Road. Only the library-to-metro trip remains. Recalculate it for 4 p.m.

### Week four · Back at your desk

You open a fresh Codex chat in the same workspace. You don't dig up the earlier conversation or repeat the rule about detours.

> **You**　Continue.

> **Continuo**　The last trip is from the library to the metro. The missing trees on River Road are back on the map. I’ll rerun the 4 p.m. comparison and keep the detour within your two-minute limit.

#### 4 p.m.　City Library → Metro Station

| Route | Walk | In sun | Extra |
| --- | ---: | ---: | ---: |
| Central Avenue | 12 min | 9 min | 0 min |
| **River Road** | **14 min** | **4 min** | **2 min** |
| Linden Lane | 17 min | 2 min | 5 min |

> **Continuo**　Take River Road. Two extra minutes on foot save you five in the sun. Linden Lane has more shade, but it adds five minutes to the trip.

The new chat picked up the data correction from week three and honored the decision you made in week one.

<sub>This example uses synthetic data and sample dialogue. Chats pick up decisions, progress and results saved in the same workspace.</sub>

---

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/blob/main/CHANGELOG.md">Release notes</a> &nbsp;·&nbsp; <a href="https://github.com/wulin-wulin/Continuo/blob/main/CONTRIBUTING.md">Development</a> &nbsp;·&nbsp; <a href="https://github.com/wulin-wulin/Continuo/issues">Feedback</a>
</p>
