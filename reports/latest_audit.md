# MojaWire Daily Optimization Audit — 2026-12-29 03:29 UTC

**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else is fully agent-controlled daily.

## Agent 1 — Channel Retention Analyst
- Status: `ok`
- Shorts: waiting for >=50 views per video (or Analytics scope) before shifting pacing rules.
- Long-Form: waiting for >=50 views per video (or Analytics scope) before shifting chapter rhythm.

## Agent 2 — Daily Competitor Hunter (Shorts `<60s`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `claude explained #shorts` | `13` candidates ranked | viewFloor: `100,000+` | anchor: `claude`
- Winner: **[Turn Your Claude Projects Into Desktop Apps | @vaibhavsisinty - Raj Shamani #shorts #ai](https://www.youtube.com/watch?v=vb0ZBtT8EbA)** — Raj Shamani Shorts (`47s`)
- Stats: `195,995` views | `2,904` likes | `25` comments | engagement score `236,056.8`
- Download: `False` (fallback reason: `ERROR: [youtube] vb0ZBtT8EbA: Failed to extract any player response; please report this issue on https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template. Confirm you are on the latest version using yt-dlp -U`)
- Cuts: `26.0` cuts/min (`avgShotLengthSec=2.1s`, method=`fallback`)
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "Split visual showing browser interface morphing directly into a standalone native desktop window with dynamic UI reframing.", "diagramChoreography": "Step 1: Open Claude Artifact. Step 2: Extract code or use builder wrapper. Step 3: Run as local desktop app.", "cutMotionRhythm": "punchy", "typographyAndColors": "Clean modern sans-serif typography with high contrast yellow and white headers on a professional muted grayscale and warm background.", "hookStyle": "Transform Claude artifacts instantly into working desktop apps on Mac and Windows without writing code.", "transitionStyleNote": "Fast fluid whip transitions matching speaker emphasis with subtle scale snaps.", "keyTakeaway": "Claude artifacts can be converted directly into standalone, native desktop applications in minutes."}`
- Full Editing Spec pushed to `config/optimization_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.55,
  "hostPosition": "center_bottom",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#0e0e10",
  "accentPrimary": "#facc15",
  "accentSecondary": "#ffffff",
  "glowIntensity": 0.8,
  "vignetteOpacity": 0.6,
  "maxMicroFrameHoldSec": 2.1,
  "visualChangeSec": 2.1,
  "cutRhythm": "punchy",
  "zoomIntensity": "medium",
  "panDirection": "alternating",
  "cameraShakeOnImpact": false,
  "cardEntranceStyle": "spring_punch",
  "transitionStyle": "whip_slide",
  "svgStrokeDraw": true,
  "particleBurstOnTransition": false,
  "fontStyle": "inter_bold",
  "captionAnimation": "pop_bounce",
  "highlightColor": "#facc15",
  "badgeStyle": "pill",
  "textWordCountMax": 4,
  "keywordPopScale": 1.15,
  "bgmMood": "optimistic_tech",
  "bgmVolumeDb": -22.0,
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
  - `youtube_api_v3_oauth` query=`claude explained #shorts`: raw=`50`, accepted=`13`, rejected=`{"negative_filter": 8, "missing_tech_anchor": 1, "duration": 20, "low_views": 8}`
    - Sample drops: `AI IS MERGING GAMES #shorts (duration:63s) | The Planes That Never Came Back 🤔 (missing_tech_anchor) | Claude 99% of The Time 🥶 Who Made Me a Princess #anime  (negative_filter:anime) | He can't live without her 😭💔 || Diana x claude edit ||  (negative_filter:anime) | 🔥Claude மூலம் பணக்காரர் ஆவது எப்படி? 😱 #shorts #claude (duration:89s)`

## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `openai vs claude explained` | `21` candidates ranked | anchor: `ai`
- Winner: **[Anthropic's Engineers Stopped Building AI Agents (Here's What They Build Instead)](https://www.youtube.com/watch?v=IMSYKloMFrE)** — Jay E | RoboNuggets (`994s`)
- Stats: `1,743,055` views | `18,390` likes | `496` comments | engagement score `2,060,760.8`
- Sections downloaded: hook 0–60s=`False` (12.0 cuts/min, method=`fallback`), ending 45s=`False` (9.0 cuts/min, method=`fallback`)
- Download Fallback Reasons: hook=`ERROR: [youtube] IMSYKloMFrE: Failed to extract any player response; please report this issue on https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template. Confirm you are on the latest version using yt-dlp -U` | ending=`ERROR: [youtube] IMSYKloMFrE: Failed to extract any player response; please report this issue on https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template. Confirm you are on the latest version using yt-dlp -U`
- Thumbnail blueprint pushed: `{"dominantBg": "#f3efe6", "accentPrimary": "#ff5722", "accentSecondary": "#111111", "highContrast": true, "contrastStd": 80.1, "textWordCountMax": 4, "emotion": "curiosity_urgency", "focalPoint": "host_plus_hero_stat", "layout": "split_left_text_right_host", "badgeText": "WEEKLY AI BRIEF"}`
- Title formula pushed: `{theme_hook} — Everything That Changed ({year})`
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "iconographic orange star badge juxtaposed with bold typography highlighting the death of agents", "diagramChoreography": "progressive text hierarchy scaling from subtitle tags down to strong primary impact text", "cutMotionRhythm": "punchy framing adjustments reacting directly to focal gestures", "typographyAndColors": "high-contrast Editorial Serif/Sans pairings with signature safety-orange highlights", "transitionStyleNote": "editorial editorial cuts with snappy typographic overlays", "keyTakeaway": "Autonomous agent architectures are shifting toward structured harness frameworks and modular primitives rather than monolithic loops."}`
- Full Editing Spec pushed to `config/longform_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.55,
  "hostPosition": "left",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#f3efe6",
  "accentPrimary": "#ff5722",
  "accentSecondary": "#111111",
  "glowIntensity": 0.8,
  "vignetteOpacity": 0.35,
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
  "fontStyle": "editorial_tight",
  "captionAnimation": "selection_snap",
  "highlightColor": "#ff5722",
  "badgeStyle": "sharp_tag",
  "textWordCountMax": 4,
  "keywordPopScale": 1.12,
  "bgmMood": "minimal_focus",
  "bgmVolumeDb": -22.5,
  "sfxDensity": "low",
  "sfxPack": "editorial_soft",
  "duckingDepthDb": -10.0,
  "hookIntensity": "high",
  "introHookSec": 24.5,
  "chapterBeatSec": 75.0,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`openai vs claude explained`: raw=`25`, accepted=`21`, rejected=`{"negative_filter": 0, "missing_tech_anchor": 0, "duration": 4, "low_views": 0}`
    - Sample drops: `OpenAI just crashed Anthropic's trillion-dollar party.. (duration:341s) | OpenAI is so back... GPT 5.6 Sol first look (duration:299s) | Anthropic's mathematician is hiding his work from OpenA (duration:304s) | How to Use OPENAI GPT-6 Astra for FREE | Full Setup Gui (duration:339s)`

## Quality Comparison (Style, Framing, Captions & Pacing — No Length/Views)
- Mode: `bootcamp` | Quota: `LIVE REFRESH (search.list used; cache updated for 24.0h)`
- Overall Video Critic: `gemini_dense_keyframes_fallback` (our_mp4=`True`, drive_mp4=`True`, viral_mp4=`False`, our_kfs=`10`, ref_kfs=`10`, source=`drive_refs(Screenrecording_20261221_163019.mp4)+competitor_youtube_frames`) | fallback=`drive:gemini_video_eval_failed:ServerError:503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': '`

### Dual Benchmark Scores (Clearly Separated)
| Benchmark | Source / Topic | Mode | Score | Sub-Scores | Fallback |
|---|---|---|---:|---|---|
| **1. Drive Reference** (<=20s) | `drive_refs(Screenrecording_20261221_163019.mp4)` | `gemini_dense_keyframes_fallback` | **47.0/100** | style `45` | framing `50` | 3D depth `35` | captions `60` | polish `45` | `gemini_video_eval_failed:ServerError:503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': '` |
| **2. Live Viral / Competitor** (<=20s) | [Turn Your Claude Projects Into Desktop Apps | @vaibhavsisinty - Raj Shamani #shorts #ai](https://www.youtube.com/watch?v=vb0ZBtT8EbA) (`claude explained #shorts`) | `gemini_dense_keyframes_fallback` | **74.1/100** | 2s hook `85` | pacing `65` | audio energy `n/a` | retention `70` | `gemini_video_eval_failed:ServerError:503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': '` |

### Combined Quality Matrix
- Target: overall `>= 85.0` / min dim `>= 75.0` | Passed: `False`
| Dimension | MojaWire | Competitor Ref | Delta |
|---|---:|---:|---:|
| `hookClarity` | 86.6 | 87.2 | -0.6 |
| `visualPacing` | 45.0 | 83.6 | -38.6 |
| `captionReadability` | 78.1 | 87.6 | -9.5 |
| `audioMix` | 100.0 | 88.0 | +12.0 |
| `scriptTightness` | 94.0 | 87.0 | +7.0 |
| `overallScore` | 78.0 | 86.6 | -8.6 |
