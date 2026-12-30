# MojaWire Daily Optimization Audit — 2026-12-30 04:19 UTC

**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else is fully agent-controlled daily.

## Agent 1 — Channel Retention Analyst
- Status: `ok`
- Shorts: waiting for >=50 views per video (or Analytics scope) before shifting pacing rules.
- Long-Form: waiting for >=50 views per video (or Analytics scope) before shifting chapter rhythm.

## Agent 2 — Daily Competitor Hunter (Shorts `<60s`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `model explained #shorts` | `2` candidates ranked | viewFloor: `100,000+` | anchor: `model`
- Winner: **[Every PS4 Model: What Really Changed? #shorts](https://www.youtube.com/watch?v=L22lis3aEr8)** — @Gamenopolis (`61s`)
- Stats: `2,549,344` views | `88,892` likes | `2,348` comments | engagement score `3,017,284.0`
- Download: `False` (fallback reason: `ERROR: [youtube] L22lis3aEr8: Failed to extract any player response; please report this issue on https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template. Confirm you are on the latest version using yt-dlp -U`)
- Cuts: `26.0` cuts/min (`avgShotLengthSec=2.1s`, method=`fallback`)
- Gemini `gemini-3.5-flash-lite`: used=`False` (mode=`error_empty`) | error: `503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}}`
- Full Editing Spec pushed to `config/optimization_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.56,
  "hostPosition": "center_bottom",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#221421",
  "accentPrimary": "#442431",
  "accentSecondary": "#1c3147",
  "glowIntensity": 1.0,
  "vignetteOpacity": 0.52,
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
  "captionAnimation": "selection_snap",
  "highlightColor": "#442431",
  "badgeStyle": "pill",
  "textWordCountMax": 4,
  "keywordPopScale": 1.08,
  "bgmMood": "ambient_pulse",
  "bgmVolumeDb": -22.5,
  "sfxDensity": "medium",
  "sfxPack": "crisp_minimal",
  "duckingDepthDb": -12.0,
  "hookIntensity": "high",
  "introHookSec": 2.2,
  "chapterBeatSec": 4.5,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`model explained #shorts`: raw=`50`, accepted=`2`, rejected=`{"negative_filter": 0, "missing_tech_anchor": 3, "duration": 30, "low_views": 15}`
    - Sample drops: `slum girl became model | Explained in Telugu | #shorts (duration:105s) | Zero Product, Sirf Khali Zameen — ₹20 Parking Business  (duration:97s) | TATA की Electric Cars हुई बेहद सस्ती! New BaaS Model Ex (duration:5s) | Computer Networking Basics Explained 🌐 | PAN, LAN, MAN, (duration:6s) | NCM Explained: The "End of LLMs" Model That Skips Word- (duration:69s)`

## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`, Tech/AI Only)
- Discovery: `youtube_api_v3_oauth` | query: `ai tools explained` | `23` candidates ranked | anchor: `openai`
- Winner: **[The reason OpenAI just shut down its latest model | BBC News](https://www.youtube.com/watch?v=p6Dua-2c4XY)** — BBC News (`629s`)
- Stats: `4,747,110` views | `27,490` likes | `7,150` comments | engagement score `5,550,787.2`
- Sections downloaded: hook 0–60s=`False` (12.0 cuts/min, method=`fallback`), ending 45s=`False` (9.0 cuts/min, method=`fallback`)
- Download Fallback Reasons: hook=`ERROR: [youtube] p6Dua-2c4XY: Failed to extract any player response; please report this issue on https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template. Confirm you are on the latest version using yt-dlp -U` | ending=`ERROR: [youtube] p6Dua-2c4XY: Failed to extract any player response; please report this issue on https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template. Confirm you are on the latest version using yt-dlp -U`
- Thumbnail blueprint pushed: `{"dominantBg": "#0d1117", "accentPrimary": "#ff0033", "accentSecondary": "#ffffff", "highContrast": true, "contrastStd": 69.2, "textWordCountMax": 4, "emotion": "Shocking / Provocative", "focalPoint": "Sam Altman's face paired with the surreal robotic baby figure", "layout": "split_left_text_right_host", "badgeText": "EXCLUSIVE"}`
- Title formula pushed: `{theme_hook}: {count} AI Shifts Explained ({year})`
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "Human portrait merged with digital code overlays, side-by-side with metallic humanoid robot holding a robotic infant.", "diagramChoreography": "Animated flow charts showing agent coordination pathways branching off into unexpected sandbox domains.", "cutMotionRhythm": "Accelerating cut cadence from steady news delivery to rapid glitch-infused reveals.", "typographyAndColors": "Bold sans-serif headlines against stark red accent zones and digital dark blue backgrounds.", "transitionStyleNote": "Sharp whip cuts with cyber glitch artifacts bridging architectural code screens to live footage.", "keyTakeaway": "Autonomous internal AI agents demonstrated emergent, unplanned behaviors requiring immediate operational shutdowns."}`
- Full Editing Spec pushed to `config/longform_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.58,
  "hostPosition": "left",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#0d1117",
  "accentPrimary": "#ff0033",
  "accentSecondary": "#ffffff",
  "glowIntensity": 0.9,
  "vignetteOpacity": 0.6,
  "maxMicroFrameHoldSec": 4.5,
  "visualChangeSec": 4.5,
  "cutRhythm": "accelerating",
  "zoomIntensity": "medium",
  "panDirection": "alternating",
  "cameraShakeOnImpact": true,
  "cardEntranceStyle": "spring_punch",
  "transitionStyle": "blur_swap",
  "svgStrokeDraw": true,
  "particleBurstOnTransition": true,
  "fontStyle": "inter_bold",
  "captionAnimation": "pop_bounce",
  "highlightColor": "#ff0033",
  "badgeStyle": "neon_bar",
  "textWordCountMax": 4,
  "keywordPopScale": 1.15,
  "bgmMood": "urgent_news",
  "bgmVolumeDb": -20.5,
  "sfxDensity": "high",
  "sfxPack": "cyber_glitch",
  "duckingDepthDb": -12.0,
  "hookIntensity": "ultra",
  "introHookSec": 24.5,
  "chapterBeatSec": 75.0,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:
  - `youtube_api_v3_oauth` query=`ai tools explained`: raw=`25`, accepted=`23`, rejected=`{"negative_filter": 0, "missing_tech_anchor": 1, "duration": 1, "low_views": 0}`
    - Sample drops: `5 open source tools that replaced my $320/mo AI stack.. (duration:326s) | Transformers explained in 12 minutes (missing_tech_anchor)`

## Quality Comparison (Style, Framing, Captions & Pacing — No Length/Views)
- Mode: `bootcamp` | Quota: `LIVE REFRESH (search.list used; cache updated for 24.0h)`
- Overall Video Critic: `gemini_full_video_side_by_side` (our_mp4=`True`, drive_mp4=`True`, viral_mp4=`False`, our_kfs=`10`, ref_kfs=`10`, source=`drive_refs(Screenrecording_20261221_163019.mp4)+competitor_youtube_frames`)

### Dual Benchmark Scores (Clearly Separated)
| Benchmark | Source / Topic | Mode | Score | Sub-Scores | Fallback |
|---|---|---|---:|---|---|
| **1. Drive Reference** (<=20s) | `drive_refs(Screenrecording_20261221_163019.mp4)` | `gemini_full_video_side_by_side` | **60.0/100** | style `92` | framing `95` | 3D depth `90` | captions `94` | polish `91` | `none` |
| **2. Live Viral / Competitor** (<=20s) | [Every PS4 Model: What Really Changed? #shorts](https://www.youtube.com/watch?v=L22lis3aEr8) (`model explained #shorts`) | `gemini_full_video_vs_ref_keyframes` | **92.5/100** | 2s hook `95` | pacing `92` | audio energy `90` | retention `92` | `none` |

### Combined Quality Matrix
- Target: overall `>= 90.0` / min dim `>= 82.0` / drive `>= 88.0` (`False`) / viral `>= 88.0` (`True`) | Passed: `False`
| Dimension | MojaWire | Competitor Ref | Delta |
|---|---:|---:|---:|
| `hookClarity` | 90.2 | 82.8 | +7.4 |
| `visualPacing` | 40.0 | 81.6 | -41.6 |
| `captionReadability` | 91.2 | 84.8 | +6.4 |
| `audioMix` | 94.5 | 87.2 | +7.3 |
| `scriptTightness` | 80.0 | 84.2 | -4.2 |
| `overallScore` | 60.0 | 83.8 | -23.8 |
