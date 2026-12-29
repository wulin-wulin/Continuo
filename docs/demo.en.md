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

## One developer, six months, one indie game

![Letters from Mistport. A lighthouse overlooks the harbor. The project includes 24 maps, 680 art assets and 126 playtest notes.](../assets/mistport.en.svg)

After six months of solo development, *Letters from Mistport* makes its public debut at a game expo tomorrow. Tonight, with one last check before you package the build, your Codex chat fills up.

You open a new chat in the same workspace and type one word.

> **You**　Continue.
>
> **Continuo**　Hold off on packaging it. **The English hint sends players to a clock tower they can’t enter in the expo build.**
>
> Last month we moved the lighthouse key to the opening letter to fit a ten-minute demo slot. The Chinese hint points to the envelope. In English, it still says “Find the key in the clock tower.”
>
> Next up, fix that line and start a fresh save in each language to check that both paths lead to lighting the beacon.

You never mentioned the clock tower or pasted an old conversation. How did Continuo know where to look?

### How did we get here?

**Month one. A folder full of loose ends.**

> **You**　Here’s the script, the artwork and the code. I’ve got six months to get this ready for the expo, and it’s just me. Where do I start?
>
> **Continuo**　I checked the script against the maps. Let’s get one route working. Pick up the letter at the pier, find the key in the clock tower, then light the beacon. I’ve listed the scenes and props along that route and flagged two missing illustrations. The side quests can wait.

**Month three. Three rounds of playtesting, 126 pieces of feedback.**

> **You**　I’ve put the surveys, chat logs and my notes in the folder. What should I tackle first?
>
> **Continuo**　The clock tower. I grouped the feedback by level. Some people said they couldn’t get the key. Others said the clock face was too dark. Your notes show both groups missed the handle behind the clock hands.

**Month five. The organizers cut each demo slot in half.**

> **You**　We’ve got ten minutes now. I want to keep the moment when you light the beacon.
>
> **Continuo**　In the last playtest, finding the key took longer than anything else. Put it in the opening letter and players can head straight to the lighthouse. We can keep the tower in the full game.
>
> **You**　Let’s do that. Check the hints in both languages.

A month later, you just said “Continue.” Continuo found your request to check both languages on the project’s task list.

From sorting through early sketches to checking one last line of dialogue, **you’ve switched chats dozens of times. It still feels like working with the same assistant.**

<details>
<summary>How did Continuo spot the outdated hint?</summary>

![Decision D1 moves the key to an envelope. The Chinese hint in dialogue/zh.csv is current. The English hint in dialogue/en.csv still points to the clock tower. Task T1 stays open for a fix and a fresh playtest.](../assets/mistport-review.en.svg)

One chat handled level design and another reviewed the text. Following task `T1`, Codex checked `pier_hint` in both files and recorded the mismatch and the need to retest.

The dialogue above illustrates the handoff. The excerpts below come from actual queries in an isolated workspace. The default summary mode retained decision `D1` and the task history without a chat transcript. The English fix and both playtests are still pending.

![Actual workspace queries in Chinese. D1 records the expo decision. T1 moves from level design to review. The English hint and both playtests remain open.](../assets/mistport-log.svg)

</details>

> **Note**　*Letters from Mistport* is a fictional project created solely to demonstrate how Continuo carries work across chats.

---

<p align="center">
  <a href="https://github.com/wulin-wulin/Continuo/blob/main/CHANGELOG.md">Release notes</a> &nbsp;·&nbsp; <a href="https://github.com/wulin-wulin/Continuo/blob/main/CONTRIBUTING.md">Development</a> &nbsp;·&nbsp; <a href="https://github.com/wulin-wulin/Continuo/issues">Feedback</a>
</p>
