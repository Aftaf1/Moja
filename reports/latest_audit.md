# MojaWire Daily Optimization Audit — 2026-12-28 02:50 UTC

**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else is fully agent-controlled daily.

## Agent 1 — Channel Retention Analyst
- Status: `ok`
- Shorts: waiting for >=50 views per video (or Analytics scope) before shifting pacing rules.
- Long-Form: waiting for >=50 views per video (or Analytics scope) before shifting chapter rhythm.

## Agent 2 — Daily Competitor Hunter (Shorts `<60s`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `ai workflow #shorts` | `6` candidates ranked | viewFloor: `100,000+` | anchor: `ai`
- Winner: **[7 Simple steps to create AI Videos #shorts](https://www.youtube.com/watch?v=8GcrUTkX9iI)** — Sriram Benur (`56s`)
- Stats: `943,809` views | `11,440` likes | `82` comments | engagement score `1,122,048.5`
- Download: `False` (fallback reason: `ERROR: [youtube] 8GcrUTkX9iI: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d`)
- Cuts: `26.0` cuts/min (`avgShotLengthSec=2.1s`, method=`fallback`)
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "Blueprint conversion workflow transitioning from text prompt to polished cinematic video render", "diagramChoreography": "Step-by-step 7-phase node expansion highlighting prompt engineering and asset generation pipeline", "cutMotionRhythm": "Punchy educational pacing with periodic zoom accents and rapid cutovers on key technical milestones", "typographyAndColors": "High contrast black and white sans headers with fiery red accent text highlighting duration metrics", "hookStyle": "Urgent value proposition title card banner calling out the exact timeframe to master AI creation", "transitionStyleNote": "Fast fluid whips accompanied by subtle glitch swiping when shifting between production steps", "keyTakeaway": "Mastering the 7-step blueprint enables rapid AI video generation with ready-to-use prompts."}`
- Full Editing Spec pushed to `config/optimization_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.52,
  "hostPosition": "center_bottom",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#0d1117",
  "accentPrimary": "#ef4444",
  "accentSecondary": "#3b82f6",
  "glowIntensity": 0.8,
  "vignetteOpacity": 0.45,
  "maxMicroFrameHoldSec": 2.1,
  "visualChangeSec": 2.1,
  "cutRhythm": "punchy",
  "zoomIntensity": "medium",
  "panDirection": "alternating",
  "cameraShakeOnImpact": true,
  "cardEntranceStyle": "spring_punch",
  "transitionStyle": "whip_slide",
  "svgStrokeDraw": true,
  "particleBurstOnTransition": true,
  "fontStyle": "inter_bold",
  "captionAnimation": "pop_bounce",
  "highlightColor": "#ef4444",
  "badgeStyle": "pill",
  "textWordCountMax": 4,
  "keywordPopScale": 1.15,
  "bgmMood": "optimistic_tech",
  "bgmVolumeDb": -22.0,
  "sfxDensity": "medium",
  "sfxPack": "crisp_minimal",
  "duckingDepthDb": -12.0,
  "hookIntensity": "ultra",
  "introHookSec": 2.5,
  "chapterBeatSec": 5.0,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`software explained #shorts`: raw=`50`, accepted=`0`, rejected=`{"negative_filter": 1, "missing_tech_anchor": 1, "duration": 24, "low_views": 24}`
    - Sample drops: `Bro Just Explained the Future of Computing 🤯 #nvidia #s (duration:67s) | Reverse Engineering Games #ai #meme #comedy #gaming #mo (negative_filter:meme) | What Even Is GrapheneOS..? #Shorts (missing_tech_anchor) | Phone Overheating After Software Update? 🔥 Battery Drai (duration:119s) | System Software vs Application Software | Difference Ex (duration:3s)`
  - `youtube_api_v3_oauth` query=`ai workflow #shorts`: raw=`50`, accepted=`6`, rejected=`{"negative_filter": 1, "missing_tech_anchor": 1, "duration": 29, "low_views": 13}`
    - Sample drops: `Raat ko Gaon me Sher Aa Gaya 😱 | AI Animation in Google (duration:11s) | 43,000 AI Agents vs 5,300 Humans | Sameer Ahmed Siddiqu (duration:141s) | MCP Is Dying. Here's What's Replacing It 🤯 #shorts #ai (duration:108s) | MCP Is Dying. Here's What's Replacing It 🤯 #shorts #ai  (duration:102s) | How to start a faceless YouTube channel with AI in 4 st (duration:85s)`

## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `best ai tools tutorial` | `24` candidates ranked | anchor: `gemini`
- Winner: **[How to Use Gemini for business](https://www.youtube.com/watch?v=yP1itqkFJEY)** — Kevin Stratvert (`532s`)
- Stats: `3,288,340` views | `600` likes | `53` comments | engagement score `3,686,894.4`
- Sections downloaded: hook 0–60s=`False` (12.0 cuts/min, method=`fallback`), ending 45s=`False` (9.0 cuts/min, method=`fallback`)
- Download Fallback Reasons: hook=`ERROR: [youtube] yP1itqkFJEY: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d` | ending=`ERROR: [youtube] yP1itqkFJEY: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d`
- Thumbnail blueprint pushed: `{"dominantBg": "#0a0a16", "accentPrimary": "#4285f4", "accentSecondary": "#ea4335", "highContrast": true, "contrastStd": 84.3, "textWordCountMax": 3, "emotion": "approachable authority", "focalPoint": "friendly expert face paired with high-contrast AI logo", "layout": "split_left_text_right_host", "badgeText": "NEW"}`
- Title formula pushed: `{theme_hook}: {count} AI Shifts Explained ({year})`
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "Gemini star-burst branding morphing into business automation modules", "diagramChoreography": "floating cards showing competitor research, sales data analysis, and workflow scheduling", "cutMotionRhythm": "steady pacing with intentional punchy zoom-ins on UI actions", "typographyAndColors": "clean sans-serif bold type with deep blue, crisp white, and vibrant multi-color brand accents", "transitionStyleNote": "clean modern cuts with subtle whip pans between software interfaces", "keyTakeaway": "Mastering Gemini for business workflows unlocks faster research, automated scheduling, and professional deliverables like financial forecasts and slides."}`
- Full Editing Spec pushed to `config/longform_rules.json`:
```json
{
  "layoutTemplate": "bento_stat_grid",
  "splitRatio": 0.55,
  "hostPosition": "right",
  "backgroundPreset": "gradient_aurora",
  "dominantBg": "#0a0a16",
  "accentPrimary": "#4285f4",
  "accentSecondary": "#ea4335",
  "glowIntensity": 0.8,
  "vignetteOpacity": 0.4,
  "maxMicroFrameHoldSec": 4.5,
  "visualChangeSec": 4.5,
  "cutRhythm": "steady",
  "zoomIntensity": "subtle",
  "panDirection": "center",
  "cameraShakeOnImpact": false,
  "cardEntranceStyle": "spring_punch",
  "transitionStyle": "blur_swap",
  "svgStrokeDraw": true,
  "particleBurstOnTransition": false,
  "fontStyle": "inter_bold",
  "captionAnimation": "selection_snap",
  "highlightColor": "#fbbc05",
  "badgeStyle": "pill",
  "textWordCountMax": 4,
  "keywordPopScale": 1.1,
  "bgmMood": "optimistic_tech",
  "bgmVolumeDb": -20.0,
  "sfxDensity": "low",
  "sfxPack": "crisp_minimal",
  "duckingDepthDb": -12.0,
  "hookIntensity": "normal",
  "introHookSec": 25.0,
  "chapterBeatSec": 75.0,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`best ai tools tutorial`: raw=`25`, accepted=`24`, rejected=`{"negative_filter": 1, "missing_tech_anchor": 0, "duration": 0, "low_views": 0}`
    - Sample drops: `Viral Baby AI Video Kaise Banaye | Baby Kids Funny AI V (negative_filter:funny)`

## Quality Comparison (Video Quality Only — No Views/Analytics)
- Mode: `daily` | Quota: `LIVE REFRESH (search.list used; cache updated for 24.0h)`
- Target: overall `>= 85.0` / min dim `>= 75.0` | Passed: `False`
| Dimension | MojaWire | Competitor Ref | Delta |
|---|---:|---:|---:|
| `hookClarity` | 70.0 | 95.0 | -25.0 |
| `visualPacing` | 85.0 | 92.0 | -7.0 |
| `captionReadability` | 95.0 | 90.0 | +5.0 |
| `audioMix` | 87.0 | 88.0 | -1.0 |
| `scriptTightness` | 77.0 | 94.0 | -17.0 |
| `overallScore` | 81.8 | 92.2 | -10.4 |
