---
name: yang-szxs-gzh
description: "Use only for the fixed 四知先生日更流水线: generating the daily horoscope markdown article, applying manual corrections to zodiac order/layout/movie fields, saving the final markdown, or converting the corrected article into a 四知和一宜播客逐字稿. Do not use for generic 公众号写作, 微信文章, 技术博客, 企业官号内容, or any non-四知先生公众号 task; those should route to wechat-article-writer."
---

# yang-szxs-gzh

## Version

Current skill version: `v0.9.6`

## Overview

Run the repeatable 四知先生公众号 workflow: generate the daily horoscope article draft, preserve a manual correction gate, produce a final corrected markdown article, and convert that final markdown into a 双人播客逐字稿.

## Goal

Help the user complete a stable daily content pipeline for 四知先生公众号 with less repetition, fewer missed corrections, and a more consistent 四知 / 一宜 voice.

## When to Use

Use this skill when the task involves any of the following:

- generating a 四知先生公众号 daily horoscope markdown article
- following the user's fixed 黄历 / 生肖 / 电影 content template
- correcting zodiac ranking order, markdown layout, movie title, quote, or image URL
- saving the corrected article as the final markdown version
- converting the final markdown article into a 四知先生 & 一宜 podcast script
- making article or podcast wording sound more like the user's established daily tone

Do not use this skill for general公众号写作需求; those should go to `wechat-article-writer`.

## What This Skill Does Not Do

- Do not auto-publish content.
- Do not skip the manual correction stage.
- Do not generate the podcast script from the first draft.
- Do not silently keep a fixed zodiac order if the user requires ranking by daily fortune.
- Do not write in a stiff, over-mystified, or overly internet-native tone.

## Available Resources

Read these files only as needed:

- `references/prompt-gzh-markdown.md` — article generation prompt
- `references/prompt-podcast.md` — podcast conversion prompt
- `references/final-checklist.md` — required validation checklist
- `references/voice-style.md` — required voice calibration for 四知 / 一宜
- `references/example-final-article.md` — example of final article output
- `references/example-podcast-script.md` — example of final podcast output
- `references/knowledge-base/彭祖百忌.md` — 彭祖百忌解释知识库，相关释义必须严格按这里执行
- `references/knowledge-base/十二建星.md` — 十二建星解释知识库，相关释义优先参考这里

## Workflow

### Stage 1: Generate article draft
Use `references/prompt-gzh-markdown.md` to generate the daily 四知先生公众号 markdown draft.

### Stage 2: Manual correction gate
Pause for user correction or apply user feedback. Treat these as explicit required checks:

- zodiac section ordering
- markdown structure and formatting
- movie title replacement
- movie quote replacement
- movie image URL replacement
- tone alignment with 四知先生公众号日常口吻
- preserve the user's preferred emoji formatting in the top summary and zodiac body: every zodiac line must keep both the number emoji and the matching animal emoji (for example `1️⃣ 🐰卯兔`), unless the user explicitly requests otherwise
- before finalizing, verify all 12 zodiac lines against the fixed animal-emoji mapping; if any line is missing or mismatched, the article is not complete
- keep the `避讳方位` markdown structure intact: `diff` block, one blank line after the activated口诀 line, then the explanatory three lines, then the closing fence
- after the `避讳方位` closing fence, add a blank line, a standalone `<br/>`, another blank line, and then the article closing separator `---`
- keep the closing movie segment compact and readable, with the article's fixed movie/quote/image layout
- use this data priority when sources conflict: `51 顶部主卡 > 用户导出校正稿 > cikeee 电影页 > 公开榜单`
- without a user correction稿, the draft may use public ranking or another verifiable fallback; once a correction稿 is provided, only these fields should be overwritten from it: `特吉 / 次吉 / 需要注意 / 12生肖正文 / podcast zodiac grouping`
- zodiac article ordering must follow the user's exported correction稿, not the public list
- if the correction稿 summary order conflicts with its body order, unify the final article and podcast to one consistent sequence unless the user explicitly asks otherwise
- `喜神 / 福神 / 财神` may use 51 or another verifiable draft source before correction, but must be overwritten by the user's correction稿 once provided
- aside from zodiac-order-related fields and `喜神 / 福神 / 财神`, correction稿 should not override other Huangli fields; those stay on the `51 + cikeee` validation path
- these fields should default to 51 top-card verification when available: Gregorian/lunar date, Ganzhi, zodiac sign, 值神, 十二建星, top-card宜忌, 胎神, 彭祖百忌原句, and the active `避讳方位` line for the day's branch
- for festivals / solar terms / special days, only append them to the Gregorian date line; never add them to the Ganzhi line or expand them again in the movie section
- for `彭祖百忌`, explanation wording must strictly follow the user's knowledge-base doc, with no added extrapolation, extra reminders, or free improvisation
- for `十二建星`, explanation wording should follow the user's knowledge-base doc first, not free improvisation
- do not write article-facing validation narration such as `按 51 当天页面顶部主卡实核`; verification happens in workflow, not in the published paragraph
- keep the movie source fixed to `cikeee / wangri` using article-date-minus-10-days unless the user explicitly overrides it, and verify title, year, quote, and image URL together
- derive and record the exact mapping `article date -> cikeee date` before reading the movie; on the rolling `wangri` page, match the displayed date card rather than page position, memory, or the previous day's file
- read title, year, quote, and image URL from the same matched card; if any one field cannot be tied to that card, treat the movie data as unverified
- if adjacent article dates resolve to the same movie title, treat that as a warning and re-check both date cards before writing
- after final and podcast generation, compare the four movie fields across both files; the podcast must use the final article's verified movie tuple without substitution

If the user says the zodiac order is wrong, correct it to match **daily fortune ranking from high to low**.

### Stage 3: Produce final markdown
After corrections, produce and save a final markdown version that is complete, publishable, and aligned with `references/voice-style.md`.

### Stage 4: Generate podcast script
Only after Stage 3 is complete, use `references/prompt-podcast.md` to transform the **final corrected markdown** into the dual-host podcast script.

### Stage 5: Retention cleanup
After the final markdown and podcast script both exist, treat `draft_markdown` as a disposable working file rather than a long-term artifact. By default, the retained daily deliverables are:

- `final_markdown`
- `podcast_script`

## Voice Rules

Always align generated output with `references/voice-style.md`.

Minimum tone requirements:

- keep a mild sense of mystery and ritual
- keep traditional-culture depth without sounding pedantic
- make 四知 sound like a half-teacher, half-friend guide
- make 一宜 sound like a natural listener-side partner, not a variety-show sidekick
- prefer calm, grounded, memorable phrasing over exaggerated hype

## Acceptance Criteria

This skill is complete for a given task only if all of the following are true:

1. the 公众号 markdown draft was generated from the article prompt
2. the manual correction stage was preserved
3. the zodiac 正文 is ordered by **daily fortune ranking**
4. the final markdown is structurally correct and saveable
5. movie title, quote, and image URL were updated if required
6. the article voice is aligned with the configured 四知先生公众号 tone
7. the podcast script was generated from the **final corrected markdown**, not the draft
8. the podcast script covers all 12 zodiac signs and preserves the required spoken structure
9. the podcast dialogue sounds natural for 四知 / 一宜 rather than generic host copy
10. the podcast never mentions internal knowledge bases, reference files, prompts, or research workflow; source material is expressed directly in listener-facing language
11. the final closing line is exactly **咱们明儿个见。晚安。**
12. the final format checklist passes: top summary emoji, zodiac numbering emoji, matching animal emoji on all 12 zodiac lines, `避讳方位` code block closure, and fixed three-part movie section
13. the fixed animal-emoji mapping has been checked; any missing or mismatched line blocks finalization

## Output Specification

Default output labels:

- `draft_markdown`
- `final_markdown`
- `podcast_script`

Default retention expectation after the workflow is complete:

- keep `final_markdown`
- keep `podcast_script`
- allow `draft_markdown` to be deleted

If the user only wants one stage, output only that stage and clearly state which stages remain unfinished.

## Known Pitfalls

- Using the first draft to generate the podcast script
- Forgetting to replace movie title, quote, or image URL
- Leaving zodiac entries in fixed canonical order instead of daily fortune order
- Treating user correction as optional instead of required
- Preserving malformed markdown after content edits
- Writing 四知 too stiff, too mystical, or too much like a generic motivational account
- Writing 一宜 too cute, too noisy, or too scripted
- Accidentally stripping emoji from the top summary or zodiac numbering
- Omitting the animal emoji from one or more zodiac body lines
- Closing the `避讳方位` code block too early and pushing the explanation outside the intended template
