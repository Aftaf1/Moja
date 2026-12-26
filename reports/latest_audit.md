# MojaWire Daily Optimization Audit — 2026-12-26 11:57 UTC

**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else adapts daily.

## Agent 1 — Channel Retention Analyst
- Status: `ok`
- Shorts: waiting for >=50 views per video (or Analytics scope) before shifting pacing rules.
- Long-Form: waiting for >=50 views per video (or Analytics scope) before shifting chapter rhythm.

## Agent 2 — Daily Competitor Hunter (Shorts `<60s`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `openai claude tool #shorts` | `3` candidates ranked | viewFloor: `100,000+` | anchor: `claude`
- Winner: **[Claude Code vs Antigravity vs Codex: AI Video Editing Test 🤯 #Shorts](https://www.youtube.com/watch?v=8h1mzJsJB6Q)** — Venoms Tech AI (`35s`)
- Stats: `253,483` views | `4,319` likes | `231` comments | engagement score `310,674.6`
- Download: `False` (fallback reason: `ERROR: [youtube] 8h1mzJsJB6Q: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp for how to manually pass cookie`)
- Cuts: `26.0` cuts/min (`avgShotLengthSec=2.1s`, method=`fallback`)
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Rules pushed to `config/optimization_rules.json`: `{"maxMicroFrameHoldSec": 2.1, "cardEntranceStyle": "slide_whip", "transitionStyle": "whip_slide", "zoomIntensity": "medium", "captionAnimation": "pop_bounce", "sfxDensity": "high", "hookIntensity": "ultra", "endingStyle": "comment_bait_split"}`
- Craft Notes: `{"visualMetaphors": "Vertical stacked interface mirroring multi-track video timelines inside popular editing software suites.", "diagramChoreography": "Dynamic synchronized side-by-side comparison stacking Claude Code, Google Antigravity, and ChatGPT Codex vertically.", "cutMotionRhythm": "Fast-paced punchy cuts aligned with spoken Hinglish prompts and system status updates.", "typographyAndColors": "High-contrast neon green pill badges with bold black sans-serif typography against clean white cards.", "hookStyle": "Interactive poll card overlay asking viewers to vote between three AI editing tools instantly on screen.", "transitionStyleNote": "Fluid vertical slide wipes that emphasize spatial hierarchy between the three stacked competitors.", "keyTakeaway": "Multi-tool AI benchmarking shorts drive massive engagement through direct side-by-side comparisons and interactive commenting prompts."}`
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`how ai works #shorts`: raw=`50`, accepted=`0`, rejected=`{"negative_filter": 2, "missing_tech_anchor": 1, "duration": 23, "low_views": 24}`
    - Sample drops: `43,000 AI Agents vs 5,300 Humans | Sameer Ahmed Siddiqu (duration:141s) | WORK WORK WORK #SHORTS #shorts #edit #cats #ai #funny # (negative_filter:funny) | How a Data Center Works ☁️ The Cloud Is Just a Building (duration:148s) | Madagaskar entlarvt ungeprüfte KI Arbeiten (missing_tech_anchor) | Elon Musk: Work Will Be Optional 🤖 #ai #shorts (duration:66s)`
  - `youtube_api_v3_oauth` query=`openai claude tool #shorts`: raw=`50`, accepted=`3`, rejected=`{"negative_filter": 2, "missing_tech_anchor": 0, "duration": 21, "low_views": 24}`
    - Sample drops: `A 17-Year-Old Just Open-Sourced a FREE AI Clipping Tool (negative_filter:gta) | Claude Code vs Codex: Who Wins Now? (low_views:69921<100000) | ഈ 3 കിടിലൻ ഫ്രീ AI ടൂൾ മതി 🔥 #shorts #claude #openai #e (duration:83s) | Claude Code ücretsiz nasıl kullanılır? (FreeLLMAPI, Omn (low_views:55765<100000) | Get Free API Keys for ANY AI: Unlimited OpenAI, Claude, (duration:11s)`

## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `new ai tools workflow` | `24` candidates ranked | anchor: `ai`
- Winner: **[Starting a Solo AI Business Using The New X Subscription](https://www.youtube.com/watch?v=F3MEjYzc1OY)** — Paul J Lipsky (`999s`)
- Stats: `15,117,016` views | `1,411` likes | `97` comments | engagement score `16,940,045.9`
- Sections downloaded: hook 0–60s=`False` (12.0 cuts/min, method=`fallback`), ending 45s=`False` (9.0 cuts/min, method=`fallback`)
- Download Fallback Reasons: hook=`ERROR: [youtube] F3MEjYzc1OY: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp for how to manually pass cookie` | ending=`ERROR: [youtube] F3MEjYzc1OY: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp for how to manually pass cookie`
- Thumbnail blueprint pushed: `{"dominantBg": "#121523", "accentPrimary": "#153056", "accentSecondary": "#e7eaed", "highContrast": true, "contrastStd": 67.3, "textWordCountMax": 3, "emotion": "excited", "focalPoint": "The X app icon surrounded by a glowing energy ring", "layout": "Human host on the left pointing toward centered app icons on the right", "badgeText": "NEW"}`
- Title formula pushed: `Action-Oriented Hook + Curiosity Gap + Platform/Tool Name ('Starting a Solo AI Business Using The New X Subscription')`
- Style/rhythm rules pushed to `config/longform_rules.json`: `{"introHookSec": 18, "visualChangeSec": 4.5, "endingStyle": "next_video_bridge_plus_question", "cardEntranceStyle": "slide_whip", "transitionStyle": "whip_slide", "zoomIntensity": "medium", "captionAnimation": "pop_bounce", "sfxDensity": "high", "hookIntensity": "ultra"}`
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "Orbiting application icons around a central product logo, pointing finger towards core features to direct attention, energy swirls symbolizing workflow integration", "cutMotionRhythm": "Fast-paced punchy cuts with dynamic camera zoom-ins on key text overlays, smooth swirling particle effects during transition points", "typographyAndColors": "High-contrast sans-serif italicized block text with outer glows (white/black palette), paired with teal and deep blue ambient lighting to anchor the modern tech aesthetic", "transitionCraft": "Clean jump cuts matched with audio sweeps and swirling graphical overlays to seamlessly flow between chapter checkpoints", "takeaway": "Combine a familiar enthusiastic creator persona with clean graphic metaphors and clear step-by-step timestamps to maximize retention on complex AI productivity software tutorials."}`
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`new ai tools workflow`: raw=`25`, accepted=`24`, rejected=`{"negative_filter": 0, "missing_tech_anchor": 1, "duration": 0, "low_views": 0}`
    - Sample drops: `Welcome to Paper (missing_tech_anchor)`
