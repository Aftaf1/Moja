# MojaWire Daily Optimization Audit — 2026-12-26 11:33 UTC

**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else adapts daily.

## Agent 1 — Channel Retention Analyst
- Status: `ok`
- Shorts: waiting for >=50 views per video (or Analytics scope) before shifting pacing rules.
- Long-Form: waiting for >=50 views per video (or Analytics scope) before shifting chapter rhythm.

## Agent 2 — Daily Competitor Hunter (Shorts `<60s`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `how ai works #shorts` | `11` candidates ranked | anchor: `ai`
- Winner: **[🧬 How Recombinant DNA Technology Works | AI Animated Biology 🔬✨](https://www.youtube.com/watch?v=FdsxqG7YM6M)** — Liliac-ai-creation (`41s`)
- Stats: `29,226` views | `415` likes | `3` comments | engagement score `35,090.7`
- Download: `False` (fallback reason: `ERROR: [youtube] FdsxqG7YM6M: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d`)
- Cuts: `26.0` cuts/min (`avgShotLengthSec=2.1s`, method=`fallback`)
- Gemini `gemini-2.5-flash`: used=`False` (mode=`error_empty`) | error: `404 NOT_FOUND. {'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements. We recommend yo`
- Rules pushed to `config/optimization_rules.json`: `{"maxMicroFrameHoldSec": 2.1, "cardEntranceStyle": "spring_punch", "transitionStyle": "whip_slide", "zoomIntensity": "medium", "captionAnimation": "selection_snap", "sfxDensity": "medium", "hookIntensity": "high", "endingStyle": "comment_bait_split"}`
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`how ai works #shorts`: raw=`30`, accepted=`11`, rejected=`{"negative_filter": 6, "missing_tech_anchor": 1, "duration": 12, "low_views": 0}`
    - Sample drops: `43,000 AI Agents vs 5,300 Humans | Sameer Ahmed Siddiqu (duration:141s) | WORK WORK WORK #SHORTS #shorts #edit #cats #ai #funny # (negative_filter:funny) | How a Data Center Works ☁️ The Cloud Is Just a Building (duration:148s) | Madagaskar entlarvt ungeprüfte KI Arbeiten (missing_tech_anchor) | Elon Musk: Work Will Be Optional 🤖 #ai #shorts (duration:66s)`

## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `new ai tools workflow` | `22` candidates ranked | anchor: `ai`
- Winner: **[Starting a Solo AI Business Using The New X Subscription](https://www.youtube.com/watch?v=F3MEjYzc1OY)** — Paul J Lipsky (`999s`)
- Stats: `15,115,258` views | `1,410` likes | `97` comments | engagement score `16,938,071.4`
- Sections downloaded: hook 0–60s=`False` (12.0 cuts/min, method=`fallback`), ending 45s=`False` (9.0 cuts/min, method=`fallback`)
- Download Fallback Reasons: hook=`ERROR: [youtube] F3MEjYzc1OY: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d` | ending=`ERROR: [youtube] F3MEjYzc1OY: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d`
- Thumbnail blueprint pushed: `{"dominantBg": "#121523", "accentPrimary": "#153056", "accentSecondary": "#e7eaed", "highContrast": true, "contrastStd": 67.3, "textWordCountMax": 4, "emotion": "curiosity_urgency", "focalPoint": "host_plus_hero_stat", "layout": "split_left_text_right_host", "badgeText": "WEEKLY AI BRIEF"}`
- Title formula pushed: `{theme_hook} — Everything That Changed ({year})`
- Style/rhythm rules pushed to `config/longform_rules.json`: `{"introHookSec": 28, "visualChangeSec": 4.5, "endingStyle": "next_video_bridge_plus_question", "cardEntranceStyle": "spring_punch", "transitionStyle": "whip_slide", "zoomIntensity": "medium", "captionAnimation": "selection_snap", "sfxDensity": "medium", "hookIntensity": "high"}`
- Gemini `gemini-2.5-flash`: used=`False` (mode=`error_empty`) | error: `404 NOT_FOUND. {'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements. We recommend yo`
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`new ai tools workflow`: raw=`25`, accepted=`22`, rejected=`{"negative_filter": 2, "missing_tech_anchor": 1, "duration": 0, "low_views": 0}`
    - Sample drops: `How to Make Viral Animated Shorts Using Claude (Full Wo (negative_filter:song) | Welcome to Paper (missing_tech_anchor) | Ship like the best engineers: Matt Pocock's AI workflow (negative_filter:music)`
