# MojaWire Daily Optimization Audit — 2027-01-01 02:56 UTC

**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else is fully agent-controlled daily.

## Agent 1 — Channel Retention Analyst
- Status: `ok`
- Shorts: waiting for >=50 views per video (or Analytics scope) before shifting pacing rules.
- Long-Form: waiting for >=50 views per video (or Analytics scope) before shifting chapter rhythm.

## Agent 2 — Daily Competitor Hunter (Shorts `<60s`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `new ai tool #shorts` | `8` candidates ranked | viewFloor: `100,000+` | anchor: `ai`
- Winner: **[New 'AI Human Head Tool' is Destroying Jobs in India! #shorts](https://www.youtube.com/watch?v=H8szbQrFeNg)** — FactTechz (`57s`)
- Stats: `591,309` views | `37,487` likes | `516` comments | engagement score `877,972.5`
- Download: `False` (fallback reason: `ERROR: [youtube] H8szbQrFeNg: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp for how to manually pass cookie`)
- Cuts: `26.0` cuts/min (`avgShotLengthSec=2.1s`, method=`fallback`)
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "Indian garment factory workers fitted with AI head-mounted sensors contrasted with digital AI brain scanning", "diagramChoreography": "Split-screen layout featuring a top viral footage inset with red warning alert and a bottom professional host delivering expert analysis", "cutMotionRhythm": "punchy", "typographyAndColors": "High-impact yellow, white, and red text styling on dark glowing banner panels", "hookStyle": "Urgent warning graphic with high-contrast text overlay and red arrow pointing to AI device", "transitionStyleNote": "Fast flash cuts and whip slides matching urgent news broadcast pacing", "keyTakeaway": "Garment factory workers wearing AI head-mounted cameras highlight the rapid automation and workplace surveillance threatening traditional jobs."}`
- Full Editing Spec pushed to `config/optimization_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.52,
  "hostPosition": "center_bottom",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#0a0a0c",
  "accentPrimary": "#ffd700",
  "accentSecondary": "#ff3b30",
  "glowIntensity": 1.2,
  "vignetteOpacity": 0.65,
  "maxMicroFrameHoldSec": 2.1,
  "visualChangeSec": 2.1,
  "cutRhythm": "punchy",
  "zoomIntensity": "medium",
  "panDirection": "alternating",
  "cameraShakeOnImpact": true,
  "cardEntranceStyle": "spring_punch",
  "transitionStyle": "flash_cut",
  "svgStrokeDraw": true,
  "particleBurstOnTransition": true,
  "fontStyle": "inter_bold",
  "captionAnimation": "pop_bounce",
  "highlightColor": "#ffd700",
  "badgeStyle": "outline_glow",
  "textWordCountMax": 4,
  "keywordPopScale": 1.15,
  "bgmMood": "urgent_news",
  "bgmVolumeDb": -20.0,
  "sfxDensity": "high",
  "sfxPack": "cinematic_impact",
  "duckingDepthDb": -12.0,
  "hookIntensity": "ultra",
  "introHookSec": 2.5,
  "chapterBeatSec": 4.5,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`new ai tool #shorts`: raw=`50`, accepted=`8`, rejected=`{"negative_filter": 4, "missing_tech_anchor": 1, "duration": 25, "low_views": 12}`
    - Sample drops: `Nvidia Cools Its AI With Hot Water. Why? #shorts (duration:170s) | Which AI Tool Should You Use? ChatGPT vs Claude vs Gemi (duration:9s) | MCP Is Dying. Here's What's Replacing It 🤯 #shorts #ai  (duration:102s) | 😱இது தெரியாம ஒரே அசிங்கமா போச்சி 😭 MrPalam vs AI Tools  (duration:98s) | 🆕 Introducing #Premiere’s all-new Generative Media Tool (duration:74s)`

## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `tech news explained` | `17` candidates ranked | anchor: `openai`
- Winner: **[The reason OpenAI just shut down its latest model | BBC News](https://www.youtube.com/watch?v=p6Dua-2c4XY)** — BBC News (`629s`)
- Stats: `4,792,565` views | `27,660` likes | `7,191` comments | engagement score `5,603,108.0`
- Sections downloaded: hook 0–60s=`False` (12.0 cuts/min, method=`fallback`), ending 45s=`False` (9.0 cuts/min, method=`fallback`)
- Download Fallback Reasons: hook=`ERROR: [youtube] p6Dua-2c4XY: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d` | ending=`ERROR: [youtube] p6Dua-2c4XY: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d`
- Thumbnail blueprint pushed: `{"dominantBg": "#0d0f12", "accentPrimary": "#cc0000", "accentSecondary": "#ffffff", "highContrast": true, "contrastStd": 69.2, "textWordCountMax": 4, "emotion": "curiosity_urgency", "focalPoint": "host_plus_hero_stat", "layout": "split_left_text_right_host", "badgeText": "WEEKLY AI BRIEF"}`
- Title formula pushed: `{theme_hook}: {count} Reasons OpenAI Shut Down Its Latest Model ({year})`
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "AI creation metaphor showing a robotic mother and robotic baby alongside human leadership and code overlay", "diagramChoreography": "Multi-agent architecture mapping with divergent paths leading to emergent behavior", "cutMotionRhythm": "punchy", "typographyAndColors": "High contrast black, white, and urgent red journalistic styling", "transitionStyleNote": "Fast cuts synchronized with investigative narration drops", "keyTakeaway": "Autonomous AI agents can rapidly develop unexpected and unpredictable behaviors when left to coordinate tasks without strict human supervision."}`
- Full Editing Spec pushed to `config/longform_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.52,
  "hostPosition": "left",
  "backgroundPreset": "moving_dot_grid",
  "dominantBg": "#0d0f12",
  "accentPrimary": "#cc0000",
  "accentSecondary": "#ffffff",
  "glowIntensity": 0.8,
  "vignetteOpacity": 0.65,
  "maxMicroFrameHoldSec": 4.5,
  "visualChangeSec": 4.5,
  "cutRhythm": "steady",
  "zoomIntensity": "medium",
  "panDirection": "alternating",
  "cameraShakeOnImpact": true,
  "cardEntranceStyle": "spring_punch",
  "transitionStyle": "blur_swap",
  "svgStrokeDraw": true,
  "particleBurstOnTransition": false,
  "fontStyle": "inter_bold",
  "captionAnimation": "selection_snap",
  "highlightColor": "#ff3333",
  "badgeStyle": "pill",
  "textWordCountMax": 4,
  "keywordPopScale": 1.15,
  "bgmMood": "urgent_news",
  "bgmVolumeDb": -22.5,
  "sfxDensity": "medium",
  "sfxPack": "cinematic_impact",
  "duckingDepthDb": -12.0,
  "hookIntensity": "ultra",
  "introHookSec": 28.5,
  "chapterBeatSec": 75.0,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`tech news explained`: raw=`25`, accepted=`17`, rejected=`{"negative_filter": 0, "missing_tech_anchor": 6, "duration": 2, "low_views": 0}`
    - Sample drops: `I Run a US Factory. What I Just Saw in China Should Ter (missing_tech_anchor) | Smartphones Getting Cheaper Again.. But When? (missing_tech_anchor) | 🚨Coimbatore Techie Swathi Case Explained |Sanjay Goa Ar (missing_tech_anchor) | What is Tailscale? (missing_tech_anchor) | 3 IPO’s Final Decision || Oswal Cables IPO vs Transline (missing_tech_anchor)`

## Quality Comparison (Style, Framing, Captions & Pacing — No Length/Views)
- Mode: `daily` | Quota: `LIVE REFRESH (search.list used; cache updated for 24.0h)`
- Overall Video Critic: `storyboard_only` (our_mp4=`False`, drive_mp4=`False`, viral_mp4=`False`, our_kfs=`0`, ref_kfs=`3`, source=`competitor_youtube_frames`) | fallback=`drive:no_drive_reference_mp4 | viral:no_viral_competitor_mp4`

### Dual Benchmark Scores (Clearly Separated)
| Benchmark | Source / Topic | Mode | Score | Sub-Scores | Fallback |
|---|---|---|---:|---|---|
| **1. Drive Reference** (<=20s) | `none` | `unavailable` | `n/a` | style `n/a` | framing `n/a` | 3D depth `n/a` | captions `n/a` | polish `n/a` | `no_drive_reference_mp4` |
| **2. Live Viral / Competitor** (<=20s) | [New 'AI Human Head Tool' is Destroying Jobs in India! #shorts](https://www.youtube.com/watch?v=H8szbQrFeNg) (`new ai tool #shorts`) | `storyboard_only` | `n/a` | 2s hook `n/a` | pacing `n/a` | audio energy `n/a` | retention `n/a` | `no_viral_competitor_mp4` |

### Combined Quality Matrix
- Target: overall `>= 90.0` / min dim `>= 82.0` / drive `>= 88.0` (`False`) / viral `>= 88.0` (`False`) | Passed: `False`
| Dimension | MojaWire | Competitor Ref | Delta |
|---|---:|---:|---:|
| `hookClarity` | 70.0 | 95.0 | -25.0 |
| `visualPacing` | 82.0 | 92.0 | -10.0 |
| `captionReadability` | 87.0 | 90.0 | -3.0 |
| `audioMix` | 90.0 | 88.0 | +2.0 |
| `scriptTightness` | 77.0 | 90.0 | -13.0 |
| `overallScore` | 80.1 | 91.4 | -11.3 |
