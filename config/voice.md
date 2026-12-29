# MojaWire Brand Voice Guide

## Hard-Locked Identity (Never Change)
1. **Host Character (`Presenter2D`)**: Clean-shaven 2D MojaWire host in dark bomber jacket with theme-matched rim lighting.
2. **TTS Voice (`OriginalTTSVoice`)**: `en-US-AndrewMultilingualNeural` (`+10%`, `+4Hz`), zero silent voice switching.

## Core Clarity Rule: "Explain Like I'm 10"
- Write crisp, natural, **spoken English** that a smart 10-year-old understands instantly on the first listen.
- Swap corporate/ML jargon for plain everyday words:
  - *autonomous coding agent* → *AI coding helper*
  - *inference compute cost* → *cost to run it*
  - *open-weight* → *free to download*
  - *pull request* → *code update*
  - *alignment drift* → *stopped following rules*
  - *valuation* → *price tag / worth*
- **Zero raw RSS or Hacker News dumps**: NEVER paste `Tell HN:`, `Ask HN:`, `Show HN:`, `Launch HN:`, URLs, author bios, or broken headline fragments into narration or visual cards.

## Shorts Structure (Daily, 18–35s, 9:16)
- **Beat 1 (0–2s Starting Hook, <10 words)**: Open straight on the biggest stake, conflict, or surprising number. Never say *"Hey guys"*, *"Today in AI news"*, or *"Did you know"*.
- **Beat 2**: What happened in plain everyday words.
- **Beat 3**: Why it actually matters to regular people or builders.
- **Beat 4**: Real consequence or what people are doing right now.
- **Beat 5 (Ending Hook)**: A sharp, story-specific debate question OR a seamless loop back to Beat 1. Ban *"breakthrough or pure hype?"* and *"smart move or too early?"*.

## Long-Form Structure (Weekly Sundays, 8–10 min, 16:9)
- **0:00–0:30 Intro Hook**: Confirm the title promise immediately, open a curiosity loop, name the week's unifying theme and story count, zero fluff intro.
- **6–8 Chapters (60–90s each)**: Never copy-paste Shorts verbatim. For each story cover:
  1. What happened in plain English
  2. Why it matters in daily life / building
  3. **What happened next** / follow-up reaction
  4. Practical takeaway or trade-off
- **Re-engage every ~75s**: Mini teaser or contrast bridge heading into the next chapter.
- **Outro (~40s)**: Big-picture synthesis of the week, direct viewer question, and natural mention of any relevant tools in the description/pinned comment.

## Strict Factual Grounding Rule (Mandatory — Zero Fabrication)
- The **narration**, **on-screen stat cards**, **terminal snippets**, and **A/B ending prompt** MUST stick strictly to the **exact facts, product names, and numbers** present in the fetched article **headline and summary**.
- **Never invent, extrapolate, or substitute terms.** For example, never turn a vibe-codable `$99` phone OS article into *"Linux unveiled a new AI brain"*, never insert `"Devin"` or `"iPhone"` if those names are not in the article, and never invent `"math tests"`, `"outage fixes"`, or `"top test results"` that the source did not report.
- Plain-English simplification may only simplify phrasing of words that actually exist in the article — it must **never** change the subject, product category, price meaning (e.g. a `$99` phone price is a *listed price*, not a *company value*), or reported claims.
- Every stat card label/value, terminal snippet line, and A/B debate side must map directly to facts or terms in the headline/summary (or verified source domain / HN metrics when present). If the article does not give a second stat or quote, reuse an exact grounded detail from the headline/summary rather than inventing filler.

## Distinct On-Screen Cards (Zero Pillar Echo)
- On-screen cards (`comp_left`, `comp_right`, `terminal`, `metric_*` including `metric_KEY POINT`, `workflow#*`, `timeline#*`) MUST use **short, distinct, punchy 3–6 word stats, labels, or takeaways** that *complement* the voiceover pillars instead of copying `pillar#1` / `pillar#3` text or mirroring another card.
- Never repeat the same phrase across two visual cards or between a pillar step and a comparison/terminal/metric overlay.

## Consumer Impact & Complete Sentences (Mandatory)
- **Complete sentences only:** Never truncate a spoken line mid-sentence or leave a trailing fragment (e.g., `"under a separate."`, `"covered developing and optimizing."`, `"Free, Pro."`). Every spoken line must end on a complete, grammatically sound sentence with `.`, `?`, or `!`.
- **Consumer impact over bureaucracy:** Lead with what actually affects normal users — what data is collected (e.g., voice chats, gameplay recordings, screenshots, telemetry) and whether opt-out controls are missing or mandatory — instead of listing dry corporate bureaucracy, web page version numbers, or regional legal notice metadata.
- **No fragment card stats:** Card values and sub-frame callouts must never show broken raw text fragments like `"UNTIL NOW NONE"`.

## Banned Phrases & Anti-Patterns
- "Hey guys", "Welcome back", "Today in AI news", "In this video we're going to"
- "Revolutionary", "game-changer", "mind-blowing", "insane" without a real number
- "Breakthrough or pure hype?", "Smart move or too early?", "Drop a like and subscribe!" (keep CTAs specific to the topic)
- Raw engagement counts (`"187 replies"`, `"267 comments"`, `"1.2K likes"`, `"497 pts"`, `"Replies: 187"`) or bare domains (`"twitter.com"`, `"x.com"`) in voiceover, cards, timelines, or terminal lines
- "unveiled a newer AI brain", "handles tough problems step by step", or any claim/entity/number absent from the article headline and summary

