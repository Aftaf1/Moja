# MojaWire Daily Optimization Audit — 2026-12-29 04:01 UTC

**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else is fully agent-controlled daily.

## Agent 1 — Channel Retention Analyst
- Status: `ok`
- Shorts: waiting for >=50 views per video (or Analytics scope) before shifting pacing rules.
- Long-Form: waiting for >=50 views per video (or Analytics scope) before shifting chapter rhythm.

## Agent 2 — Daily Competitor Hunter (Shorts `<60s`, Tech/AI Only)
- Discovery: `cache_hit_no_search_list` | query: `claude explained #shorts` | `8` candidates ranked | viewFloor: `0+` | anchor: `apple`
- Winner: **[Hey Muttal😡 Apple Siri makku? Gemini vs ChatGPT vs Claude vs Grok🔥 Best AI Assistant?](https://www.youtube.com/watch?v=iLNpO6kNVRQ)** — Tech Satire (`36s`)
- Stats: `1,417,711` views | `46,818` likes | `285` comments | engagement score `1,853,209.1`
- Download: `False` (fallback reason: `ERROR: [youtube] iLNpO6kNVRQ: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d`)
- Cuts: `26.0` cuts/min (`avgShotLengthSec=2.1s`, method=`fallback`)
- Gemini `gemini-3.5-flash-lite`: used=`False` (mode=`error_empty`) | error: `503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}}`
- Craft Notes: `{"visualMetaphors": "Split visual showing browser interface morphing directly into a standalone native desktop window with dynamic UI reframing.", "diagramChoreography": "Step 1: Open Claude Artifact. Step 2: Extract code or use builder wrapper. Step 3: Run as local desktop app.", "cutMotionRhythm": "punchy", "typographyAndColors": "Clean modern sans-serif typography with high contrast yellow and white headers on a professional muted grayscale and warm background.", "hookStyle": "Transform Claude artifacts instantly into working desktop apps on Mac and Windows without writing code.", "transitionStyleNote": "Fast fluid whip transitions matching speaker emphasis with subtle scale snaps.", "keyTakeaway": "Claude artifacts can be converted directly into standalone, native desktop applications in minutes."}`
- Full Editing Spec pushed to `config/optimization_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.56,
  "hostPosition": "center_bottom",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#192428",
  "accentPrimary": "#314845",
  "accentSecondary": "#33433b",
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
  "highlightColor": "#314845",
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

## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`, Tech/AI Only)
- Discovery: `cache_hit_no_search_list` | query: `openai vs claude explained` | `8` candidates ranked | anchor: `ai`
- Winner: **[Anthropic's Engineers Stopped Building AI Agents (Here's What They Build Instead)](https://www.youtube.com/watch?v=IMSYKloMFrE)** — Jay E | RoboNuggets (`994s`)
- Stats: `1,743,055` views | `18,390` likes | `496` comments | engagement score `2,060,760.8`
- Sections downloaded: hook 0–60s=`False` (12.0 cuts/min, method=`fallback`), ending 45s=`False` (9.0 cuts/min, method=`fallback`)
- Download Fallback Reasons: hook=`ERROR: [youtube] IMSYKloMFrE: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d` | ending=`ERROR: [youtube] IMSYKloMFrE: Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication. See https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-d`
- Thumbnail blueprint pushed: `{"dominantBg": "#f7f4ec", "accentPrimary": "#ff5c28", "accentSecondary": "#111111", "highContrast": true, "contrastStd": 80.1, "textWordCountMax": 3, "emotion": "skeptical", "focalPoint": "The man touching his glasses and looking intently at the viewer, alongside the bright orange 'Dead' badge.", "layout": "split_right_text_left_host", "badgeText": "DEAD (?)"}`
- Title formula pushed: `{theme_hook} - {count} Critical Shifts ({year})`
- Gemini `gemini-3.5-flash-lite`: used=`True` (mode=`thumbnail_plus_metadata_fallback`)
- Craft Notes: `{"visualMetaphors": "Dynamic juxtaposition of fading agent-based paradigms with newly emerging deterministic workflows.", "diagramChoreography": "Step-by-step vector node morphing to demonstrate architectural pivot from autonomous agents to structured pipelines.", "cutMotionRhythm": "Accelerating cut velocity anchored on punchy noun-verb transitions to maintain peak audience engagement.", "typographyAndColors": "High-contrast editorial serif mixed with clean modern sans-serif fonts highlighted by safety orange and clean paper whites.", "transitionStyleNote": "Whip pan cuts mixed with rapid scale-throughs on key architectural diagram nodes.", "keyTakeaway": "AI agents are hitting reliability walls; top labs are abandoning runaway autonomy in favor of rigid, controllable workflows and harness architectures."}`
- Full Editing Spec pushed to `config/longform_rules.json`:
```json
{
  "layoutTemplate": "stacked_comparison",
  "splitRatio": 0.55,
  "hostPosition": "left",
  "backgroundPreset": "ambient_glow_mesh",
  "dominantBg": "#f7f4ec",
  "accentPrimary": "#ff5c28",
  "accentSecondary": "#111111",
  "glowIntensity": 0.8,
  "vignetteOpacity": 0.35,
  "maxMicroFrameHoldSec": 4.5,
  "visualChangeSec": 4.5,
  "cutRhythm": "punchy",
  "zoomIntensity": "medium",
  "panDirection": "alternating",
  "cameraShakeOnImpact": true,
  "cardEntranceStyle": "spring_punch",
  "transitionStyle": "whip_slide",
  "svgStrokeDraw": true,
  "particleBurstOnTransition": false,
  "fontStyle": "editorial_tight",
  "captionAnimation": "pop_bounce",
  "highlightColor": "#ff5c28",
  "badgeStyle": "sharp_tag",
  "textWordCountMax": 4,
  "keywordPopScale": 1.15,
  "bgmMood": "minimal_focus",
  "bgmVolumeDb": -22.5,
  "sfxDensity": "medium",
  "sfxPack": "crisp_minimal",
  "duckingDepthDb": -12.0,
  "hookIntensity": "ultra",
  "introHookSec": 24.5,
  "chapterBeatSec": 75.0,
  "endingStyle": "comment_bait_split"
}
```
- Discovery Attempts & Rejection Reasons:

## Quality Comparison (Style, Framing, Captions & Pacing — No Length/Views)
- Mode: `daily` | Quota: `CACHE HIT (age=0.5h < 24.0h, 0 search.list calls)`
- Overall Video Critic: `storyboard_only` (our_mp4=`False`, drive_mp4=`False`, viral_mp4=`False`, our_kfs=`0`, ref_kfs=`2`, source=`competitor_youtube_frames`) | fallback=`drive:no_drive_reference_mp4 | viral:no_viral_competitor_mp4`

### Dual Benchmark Scores (Clearly Separated)
| Benchmark | Source / Topic | Mode | Score | Sub-Scores | Fallback |
|---|---|---|---:|---|---|
| **1. Drive Reference** (<=20s) | `none` | `unavailable` | `n/a` | style `n/a` | framing `n/a` | 3D depth `n/a` | captions `n/a` | polish `n/a` | `no_drive_reference_mp4` |
| **2. Live Viral / Competitor** (<=20s) | [Hey Muttal😡 Apple Siri makku? Gemini vs ChatGPT vs Claude vs Grok🔥 Best AI Assistant?](https://www.youtube.com/watch?v=iLNpO6kNVRQ) (`claude explained #shorts`) | `storyboard_only` | `n/a` | 2s hook `n/a` | pacing `n/a` | audio energy `n/a` | retention `n/a` | `no_viral_competitor_mp4` |

### Combined Quality Matrix
- Target: overall `>= 85.0` / min dim `>= 75.0` | Passed: `False`
| Dimension | MojaWire | Competitor Ref | Delta |
|---|---:|---:|---:|
| `hookClarity` | 75.0 | 95.0 | -20.0 |
| `visualPacing` | 86.0 | 92.0 | -6.0 |
| `captionReadability` | 94.0 | 90.0 | +4.0 |
| `audioMix` | 90.0 | 88.0 | +2.0 |
| `scriptTightness` | 77.0 | 90.0 | -13.0 |
| `overallScore` | 83.5 | 91.4 | -7.9 |
