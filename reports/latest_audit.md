# MojaWire Daily Optimization Audit — 2026-12-28 19:47 UTC

**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else is fully agent-controlled daily.

## Agent 1 — Channel Retention Analyst
- Status: `ok`
- Shorts: waiting for >=50 views per video (or Analytics scope) before shifting pacing rules.
- Long-Form: waiting for >=50 views per video (or Analytics scope) before shifting chapter rhythm.

## Agent 2 — Daily Competitor Hunter (Shorts `<60s`, Tech/AI Only)
- Discovery: `cache_hit_no_search_list` | query: `ai workflow #shorts` | `6` candidates ranked | viewFloor: `0+` | anchor: `ai`
- Winner: **[7 Simple steps to create AI Videos #shorts](https://www.youtube.com/watch?v=8GcrUTkX9iI)** — Sriram Benur (`56s`)
- Stats: `943,809` views | `11,440` likes | `82` comments | engagement score `1,122,048.5`
- Download: `False` (fallback reason: `ERROR: [youtube] 8GcrUTkX9iI: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d`)
- Cuts: `26.0` cuts/min (`avgShotLengthSec=2.1s`, method=`fallback`)
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "Creator sitting at desk pointing forward, high-contrast framing, clean modern home office setup with window blinds and indoor plants", "diagramChoreography": "Step-by-step numbered pop-ups illustrating quick AI video creation workflow", "cutMotionRhythm": "punchy", "typographyAndColors": "High contrast black container box with white text and vibrant red key numbers", "hookStyle": "Learn to Create AI Videos in 55 Seconds", "transitionStyleNote": "Fast fluid whip cut matching high energy tutorial pace", "keyTakeaway": "Master quick AI video creation workflows with a 7-step blueprint for rapid content scaling."}`
- Full Editing Spec pushed to `config/optimization_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.52,
  "hostPosition": "center_bottom",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#111111",
  "accentPrimary": "#ff0000",
  "accentSecondary": "#ffffff",
  "glowIntensity": 0.8,
  "vignetteOpacity": 0.4,
  "maxMicroFrameHoldSec": 2.1,
  "visualChangeSec": 2.1,
  "cutRhythm": "punchy",
  "zoomIntensity": "medium",
  "panDirection": "center",
  "cameraShakeOnImpact": false,
  "cardEntranceStyle": "spring_punch",
  "transitionStyle": "whip_slide",
  "svgStrokeDraw": true,
  "particleBurstOnTransition": false,
  "fontStyle": "inter_bold",
  "captionAnimation": "pop_bounce",
  "highlightColor": "#ff0000",
  "badgeStyle": "pill",
  "textWordCountMax": 4,
  "keywordPopScale": 1.15,
  "bgmMood": "optimistic_tech",
  "bgmVolumeDb": -20.0,
  "sfxDensity": "medium",
  "sfxPack": "crisp_minimal",
  "duckingDepthDb": -12.0,
  "hookIntensity": "high",
  "introHookSec": 2.5,
  "chapterBeatSec": 4.5,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:

## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`, Tech/AI Only)
- Discovery: `cache_hit_no_search_list` | query: `best ai tools tutorial` | `8` candidates ranked | anchor: `gemini`
- Winner: **[How to Use Gemini for business](https://www.youtube.com/watch?v=yP1itqkFJEY)** — Kevin Stratvert (`532s`)
- Stats: `3,288,340` views | `600` likes | `53` comments | engagement score `3,686,894.4`
- Sections downloaded: hook 0–60s=`False` (12.0 cuts/min, method=`cache`), ending 45s=`False` (9.0 cuts/min, method=`cache`)
- Thumbnail blueprint pushed: `{}`
- Title formula pushed: `{theme_hook}: {count} AI Shifts Explained ({year})`
- Gemini `gemini-3.5-flash-lite`: used=`False` (mode=`cached_bootcamp_reuse`)
- Craft Notes: `{"visualMetaphors": "Gemini star-burst branding morphing into business automation modules", "diagramChoreography": "floating cards showing competitor research, sales data analysis, and workflow scheduling", "cutMotionRhythm": "steady pacing with intentional punchy zoom-ins on UI actions", "typographyAndColors": "clean sans-serif bold type with deep blue, crisp white, and vibrant multi-color brand accents", "transitionStyleNote": "clean modern cuts with subtle whip pans between software interfaces", "keyTakeaway": "Mastering Gemini for business workflows unlocks faster research, automated scheduling, and professional deliverables like financial forecasts and slides."}`
- Full Editing Spec pushed to `config/longform_rules.json`:
```json
{}
```
- Discovery Attempts & Rejection Reasons:

## Quality Comparison (Style, Framing, Captions & Pacing — No Length/Views)
- Mode: `bootcamp` | Quota: `CACHE HIT (age=16.9h < 24.0h, 0 search.list calls)`
- Overall Video Critic: `gemini_full_video_side_by_side` (our_mp4=`True`, drive_mp4=`True`, viral_mp4=`False`, our_kfs=`10`, ref_kfs=`10`, source=`drive_refs(Screenrecording_20261221_163019.mp4)+competitor_youtube_frames`) | fallback=`viral:gemini_video_eval_failed:ServerError:503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': '`

### Dual Benchmark Scores (Clearly Separated)
| Benchmark | Source / Topic | Mode | Score | Sub-Scores | Fallback |
|---|---|---|---:|---|---|
| **1. Drive Reference** (<=20s) | `drive_refs(Screenrecording_20261221_163019.mp4)` | `gemini_full_video_side_by_side` | **62.2/100** | style `65` | framing `75` | 3D depth `40` | captions `70` | polish `60` | `none` |
| **2. Live Viral / Competitor** (<=20s) | [7 Simple steps to create AI Videos #shorts](https://www.youtube.com/watch?v=8GcrUTkX9iI) (`ai workflow #shorts`) | `gemini_dense_keyframes_fallback` | **52.5/100** | 2s hook `65` | pacing `40` | audio energy `n/a` | retention `50` | `gemini_video_eval_failed:ServerError:503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': '` |

### Combined Quality Matrix
- Target: overall `>= 85.0` / min dim `>= 75.0` | Passed: `False`
| Dimension | MojaWire | Competitor Ref | Delta |
|---|---:|---:|---:|
| `hookClarity` | 74.2 | 84.4 | -10.2 |
| `visualPacing` | 50.0 | 81.6 | -31.6 |
| `captionReadability` | 65.0 | 86.4 | -21.4 |
| `audioMix` | 98.0 | 87.2 | +10.8 |
| `scriptTightness` | 94.0 | 85.8 | +8.2 |
| `overallScore` | 74.8 | 84.8 | -10.0 |
