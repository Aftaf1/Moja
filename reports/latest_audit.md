# MojaWire Daily Optimization Audit — 2027-01-02 03:45 UTC

**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else is fully agent-controlled daily.

## Agent 1 — Channel Retention Analyst
- Status: `ok`
- Shorts: waiting for >=50 views per video (or Analytics scope) before shifting pacing rules.
- Long-Form: waiting for >=50 views per video (or Analytics scope) before shifting chapter rhythm.

## Agent 2 — Daily Competitor Hunter (Shorts `<60s`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `claude explained #shorts` | `16` candidates ranked | viewFloor: `100,000+` | anchor: `apple`
- Winner: **[Hey Muttal😡 Apple Siri makku? Gemini vs ChatGPT vs Claude vs Grok🔥 Best AI Assistant?](https://www.youtube.com/watch?v=iLNpO6kNVRQ)** — Tech Satire (`36s`)
- Stats: `1,425,325` views | `46,890` likes | `285` comments | engagement score `1,862,140.0`
- Download: `False` (fallback reason: `ERROR: [youtube] iLNpO6kNVRQ: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d`)
- Cuts: `26.0` cuts/min (`avgShotLengthSec=2.1s`, method=`fallback`)
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "AI battle royale featuring top assistant icons floating above a frustrated human presenter", "diagramChoreography": "rapid horizontal icon lineup sliding into a split-screen app comparison layout", "cutMotionRhythm": "punchy", "typographyAndColors": "space_grotesk", "hookStyle": "aggressive_satirical_question", "transitionStyleNote": "fast whip pans synced with error buzzer sounds", "keyTakeaway": "Siri struggles compared to dedicated LLMs like ChatGPT, Claude, Gemini, and Grok."}`
- Full Editing Spec pushed to `config/optimization_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.55,
  "hostPosition": "center_bottom",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#0d1117",
  "accentPrimary": "#00f0ff",
  "accentSecondary": "#ff3366",
  "glowIntensity": 1.2,
  "vignetteOpacity": 0.5,
  "maxMicroFrameHoldSec": 2.1,
  "visualChangeSec": 2.1,
  "cutRhythm": "rapid",
  "zoomIntensity": "medium",
  "panDirection": "alternating",
  "cameraShakeOnImpact": true,
  "cardEntranceStyle": "spring_punch",
  "transitionStyle": "blur_swap",
  "svgStrokeDraw": true,
  "particleBurstOnTransition": true,
  "fontStyle": "space_grotesk",
  "captionAnimation": "pop_bounce",
  "highlightColor": "#ff3366",
  "badgeStyle": "pill",
  "textWordCountMax": 4,
  "keywordPopScale": 1.15,
  "bgmMood": "cyber_drive",
  "bgmVolumeDb": -20.0,
  "sfxDensity": "high",
  "sfxPack": "cyber_glitch",
  "duckingDepthDb": -12.0,
  "hookIntensity": "ultra",
  "introHookSec": 2.2,
  "chapterBeatSec": 4.5,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`claude explained #shorts`: raw=`50`, accepted=`16`, rejected=`{"negative_filter": 10, "missing_tech_anchor": 0, "duration": 20, "low_views": 4}`
    - Sample drops: `AI IS MERGING GAMES #shorts (duration:63s) | Claude 99% of The Time 🥶 Who Made Me a Princess #anime  (negative_filter:anime) | He can't live without her 😭💔 || Diana x claude edit ||  (negative_filter:anime) | Terence Tao Reads Claude’s Five-Page Math Proof (duration:65s) | 🔥Claude மூலம் பணக்காரர் ஆவது எப்படி? 😱 #shorts #claude (duration:89s)`

## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `best ai tools tutorial` | `24` candidates ranked | anchor: `ai`
- Winner: **[Complete AI Masterclass for Students🔥  | Earn Money Using AI | Prashant Kirad](https://www.youtube.com/watch?v=u_G9_w7EAHY)** — ExpHub - Prashant Kirad (`938s`)
- Stats: `2,763,873` views | `63,210` likes | `2,578` comments | engagement score `3,478,387.4`
- Sections downloaded: hook 0–60s=`False` (12.0 cuts/min, method=`fallback`), ending 45s=`False` (9.0 cuts/min, method=`fallback`)
- Download Fallback Reasons: hook=`ERROR: [youtube] u_G9_w7EAHY: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d` | ending=`ERROR: [youtube] u_G9_w7EAHY: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d`
- Thumbnail blueprint pushed: `{"dominantBg": "#0a0a0c", "accentPrimary": "#ffde00", "accentSecondary": "#00ff66", "highContrast": true, "contrastStd": 83.8, "textWordCountMax": 3, "emotion": "serious, authoritative, focused", "focalPoint": "person's face and pointing finger toward the laptop AI logos", "layout": "split_right_text_left_host", "badgeText": "FREE"}`
- Title formula pushed: `AI Masterclass for Students {theme_hook}: {count} Skills Revealed ({year})`
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "Floating AI application icons coupled with high-value income transaction badges pointing directly to workspace environment", "diagramChoreography": "Dynamic sequence zooming from laptop UI icons to high-converting student income counters", "cutMotionRhythm": "Punchy educational instructional rhythm alternating between full-screen presenter and clean screen-share UI zooms", "typographyAndColors": "High-contrast electric yellow banner paired with crisp white bold headings against a dark minimalist studio background", "transitionStyleNote": "Fast fluid whip pans and scale-through zooms optimized for high-retention educational content pacing", "keyTakeaway": "Mastering essential artificial intelligence tools as a student unlocks significant income potential and radically accelerates learning efficiency."}`
- Full Editing Spec pushed to `config/longform_rules.json`:
```json
{
  "layoutTemplate": "orbiting_icons_hero",
  "splitRatio": 0.58,
  "hostPosition": "right",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#0a0a0c",
  "accentPrimary": "#ffde00",
  "accentSecondary": "#00ff66",
  "glowIntensity": 1.2,
  "vignetteOpacity": 0.65,
  "maxMicroFrameHoldSec": 4.5,
  "visualChangeSec": 4.5,
  "cutRhythm": "punchy",
  "zoomIntensity": "medium",
  "panDirection": "alternating",
  "cameraShakeOnImpact": false,
  "cardEntranceStyle": "spring_punch",
  "transitionStyle": "whip_slide",
  "svgStrokeDraw": true,
  "particleBurstOnTransition": true,
  "fontStyle": "inter_bold",
  "captionAnimation": "pop_bounce",
  "highlightColor": "#ffde00",
  "badgeStyle": "pill",
  "textWordCountMax": 4,
  "keywordPopScale": 1.15,
  "bgmMood": "optimistic_tech",
  "bgmVolumeDb": -22.5,
  "sfxDensity": "medium",
  "sfxPack": "crisp_minimal",
  "duckingDepthDb": -12.0,
  "hookIntensity": "ultra",
  "introHookSec": 24.0,
  "chapterBeatSec": 75.0,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`best ai tools tutorial`: raw=`25`, accepted=`24`, rejected=`{"negative_filter": 1, "missing_tech_anchor": 0, "duration": 0, "low_views": 0}`
    - Sample drops: `Viral Baby AI Video Kaise Banaye | Baby Kids Funny AI V (negative_filter:funny)`

## Quality Comparison (Style, Framing, Captions & Pacing — No Length/Views)
- Mode: `bootcamp` | Quota: `LIVE REFRESH (search.list used; cache updated for 24.0h)`
- Overall Video Critic: `gemini_full_video_side_by_side` (our_mp4=`True`, drive_mp4=`True`, viral_mp4=`False`, our_kfs=`10`, ref_kfs=`10`, source=`drive_refs(Screenrecording_20261221_163019.mp4)+competitor_youtube_frames`)

### Dual Benchmark Scores (Clearly Separated)
| Benchmark | Source / Topic | Mode | Score | Sub-Scores | Fallback |
|---|---|---|---:|---|---|
| **1. Drive Reference** (<=20s) | `drive_refs(Screenrecording_20261221_163019.mp4)` | `gemini_full_video_side_by_side` | **92.8/100** | style `92` | framing `95` | 3D depth `90` | captions `94` | polish `93` | `none` |
| **2. Live Viral / Competitor** (<=20s) | [Hey Muttal😡 Apple Siri makku? Gemini vs ChatGPT vs Claude vs Grok🔥 Best AI Assistant?](https://www.youtube.com/watch?v=iLNpO6kNVRQ) (`claude explained #shorts`) | `gemini_full_video_vs_ref_keyframes` | **90.4/100** | 2s hook `92` | pacing `90` | audio energy `88` | retention `91` | `none` |

### Combined Quality Matrix
- Target: overall `>= 90.0` / min dim `>= 82.0` / drive `>= 88.0` (`True`) / viral `>= 88.0` (`True`) | Passed: `True`
| Dimension | MojaWire | Competitor Ref | Delta |
|---|---:|---:|---:|
| `hookClarity` | 88.0 | 87.2 | +0.8 |
| `visualPacing` | 88.3 | 83.6 | +4.7 |
| `captionReadability` | 90.3 | 87.6 | +2.7 |
| `audioMix` | 93.4 | 88.0 | +5.4 |
| `scriptTightness` | 94.0 | 87.0 | +7.0 |
| `overallScore` | 90.5 | 86.6 | +3.9 |
