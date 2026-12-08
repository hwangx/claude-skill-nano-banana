---
name: nano-banana
description: >
  Generate images with Google's Nano Banana family (Nano Banana 2.1
  = the `nano-banana-2` default, Gemini 3 Pro Image = "Nano Banana Pro",
  Gemini 2.5 Flash Image = "Nano Banana") via the google-genai SDK on Google
  Cloud (Gemini Enterprise Agent Platform, formerly Vertex AI).
  Use when the user asks to "make/draw/generate an image", "그림 그려줘",
  "이미지 만들어줘", "그림 만들어줘", "일러스트 그려줘", "아이콘 만들어줘",
  "배너 만들어줘", "포스터 만들어줘", "로고 만들어줘", "OG image", "썸네일",
  "나노 바나나", "nano banana", "구글로 이미지", "제미나이로 그림",
  or any request that produces a visual file saved to disk. Also EDITS existing
  images and combines reference images — "이 이미지 배경만 바꿔줘", "이 사진을
  다른 스타일로", "이 캐릭터로 다른 장면" — via the `--ref` flag (up to 14 images).
  The image is saved as PNG (default) or JPEG to the user's working directory or
  a specified path. Do NOT use for Figma flows, OpenAI image flows, or pure image
  analysis (describing/critiquing an image without producing a new file).
---

# nano-banana (Google Gemini image models)

Direct calls to Gemini Enterprise Agent Platform (formerly Vertex AI; Google
renamed it and moved the docs, the API and SDK flag `vertexai=True` are
unchanged) via `google-genai` SDK (the only third-party dep).
Auth via Application Default Credentials. For current model facts, read the
official doc links at the top of `references/api-reference.md` — the old
`cloud.google.com/vertex-ai/...` pages are no longer updated.

## Prerequisites

- Any Python 3.10+ on the machine. Do **not** install `google-genai` by hand:
  `scripts/run.sh` builds a skill-private environment (`.venv`, from
  `requirements.txt`) on first use and rebuilds it if it is missing or broken
  (about a minute; progress goes to stderr only).
- **Always run the script through `scripts/run.sh`**, never bare `python3`.
  The system default Python changes version on OS/Homebrew upgrades and
  packages are installed per version, so bare `python3` eventually fails with
  `ModuleNotFoundError: No module named 'google'`.
- ADC authenticated: `gcloud auth application-default login`
- `GOOGLE_CLOUD_PROJECT` env var set, or `quota_project_id` in ADC

If auth fails, the script exits with the GCP error verbatim. Direct the user
to run `gcloud auth application-default login` and retry.

## Models — pick one per call

| Alias (`--model`) | Real ID | When |
|---|---|---|
| **`nano-banana-2`** (default) | `gemini-nano-banana-2.1` | Default, Nano Banana 2.1. Fast, cheap. 14 aspect ratios (incl. 1:4, 4:1, 1:8, 8:1). 1K/2K/4K. Thinking high (skill default; API supports minimal/medium/high). The previous `gemini-3.1-flash-image` stays reachable by raw ID (also has 512). |
| **`nano-banana-pro`** | `gemini-3-pro-image` | Professional asset creation. **Best text rendering**, advanced reasoning (thinking high by default), best character consistency. 14 aspect ratios (1:4 verified 2026-12-08). 1K/2K/4K. |
| `nano-banana` (legacy) | `gemini-2.5-flash-image` | Old gen. Fixed 1024. Use only if the user explicitly asks. **Google retires it on 2027-03-15** — say so when using it, and suggest `nano-banana-2` instead. (Google's named replacement, `gemini-3.1-flash-lite-image`, is deliberately not wired into this skill.) |

**Model lifecycle** (Google's [model versions page](https://docs.cloud.google.com/gemini/platform/models/model-versions), checked 2026-12-08):

- `gemini-3-pro-image` and `gemini-3.1-flash-image` — guaranteed until **at least 2027-05-28**. No retirement date and no replacement announced yet.
- `gemini-nano-banana-2.1` (the default) is a **short-availability model**: Google keeps it until a successor ships, then announces a fixed retirement date with at least 45 days' notice. None announced yet. If it ever returns `NOT_FOUND`, fall back to `--model gemini-3.1-flash-image` for the call (same 14 aspects, also has 512) and tell the user. **Do not edit `scripts/generate.py` on your own** — most users install this skill with `git clone`, and a local edit blocks their next update (`git pull`). Instead tell them to update the skill ("nano-banana 스킬 최신으로 업데이트해줘"); the alias is repointed in the repository. Change the alias yourself only when the user asks you to fix or maintain the skill itself.
- `gemini-2.5-flash-image` (legacy) — retires **2027-03-15**.
- Google posts a fixed date and a replacement at least 45 days before retiring any of these; check the page above when a model starts failing.

### Routing heuristic — Claude decides per request

Default to **`nano-banana-2`**. Escalate to **`nano-banana-pro`** when any of these signals appears:

| Signal | Why → Pro |
|---|---|
| Image contains literal text (logo, OG card, poster, book cover, infographic with labels) | Pro's high-fidelity text rendering |
| Keywords: "로고", "브랜드", "전문", "최종 결과", "고품질", "정밀", "포트폴리오", "포스터 디자인", "타이포그래피" | Asset-grade output |
| Multi-image character consistency series (same person/character across N shots) | Pro is stronger at this |
| Complex composition with many constraints (8+ instructions in one prompt) | Pro's thinking handles complexity better |
| User explicitly says "프로", "Pro", "고품질로", "정밀하게" | Direct instruction |
| 4K requested AND output quality matters more than throughput | Pro returns better 4K detail |

Stay on **`nano-banana-2`** when:
- General illustrations, icons, banners with no in-image text
- User says "빠르게", "대충", "draft", "초안"
- Batch jobs where cost / throughput matters
- Non-standard aspect ratios (1:4, 4:1, 1:8, 8:1) are no reason to switch models — both Nano Banana 2 and Pro support them (only legacy does not)

### Session-first-confirm pattern (mimics `gemini-consult`)

- **First call of a session**: announce the routing decision in one line before invoking the script. Example:
  > → Nano Banana 2.1 사용 (기본 라우팅). 로고·텍스트·고품질이 필요하면 "Pro로" 말씀해 주세요.

  Or:
  > → Nano Banana Pro 사용 (이미지 안에 텍스트가 들어가는 작업이라 자동 격상).

- **Subsequent calls in the same session**: skip the announcement, just say which model in one short line (e.g. `→ Nano Banana Pro (텍스트 렌더링)`).
- **User explicit override** ("프로로 바꿔", "이번 건 2로", "그냥 빠른 거로"): switch immediately and keep that choice for the rest of the session unless the user changes their mind.

## Workflow

### 1. Compose the prompt — Google-native 5-slot structure

**Do not pass the user's raw request to the API.** Rewrite as a flowing-prose
paragraph using Google's Nano Banana structure — this is the biggest
determinant of output quality.

| Slot | Content |
|---|---|
| **1. Subject** | the main figure or object, specific |
| **2. Action** | what is happening / the pose |
| **3. Location/context** | where the scene takes place, time, mood |
| **4. Composition** | framing, angle, depth of field |
| **5. Style** | aesthetic, medium, color grade, lighting, film stock |

**Start the prompt with a strong verb** (`Generate`, `Create`, `Photograph`,
`Illustrate`, `Render`). The most important elements (subject + style) follow
right after, which front-loads them naturally.

**Positive framing, NOT negative constraints.** Do NOT append "no watermark,
no extra text, no border" lists — on Gemini those tokens enter the attention
window and often *summon* the thing you forbade. To get a clean image,
describe the clean state ("a clean empty studio backdrop"), not the absence.

Skip empty adjectives ("stunning, 8K, masterpiece"). Name concrete materials
("navy tweed" > "suit"). For literal text in the image: wrap in double quotes
and name the font ("bold white sans-serif", "Century Gothic") — do NOT use
`EXACT TEXT verbatim` markers or letter-by-letter spelling (both are obsolete
and the latter actively breaks Gemini's tokenizer).

If multiple slots are missing from what the user said, ask **one** clarifying
question targeting the most important gap and proceed with reasonable
inferences for the rest.

Full prompting playbook (text rendering, camera/film-stock control, edit
patterns, anti-patterns, multilingual, before/after): see
[`references/prompting-guide.md`](references/prompting-guide.md).

### 2. Apply a `DESIGN.md` if present

If `DESIGN.md` exists in the current working directory (optional — skip
silently if absent), **or** the user references one
("DESIGN.md 보고", "이 사이트 톤", "editorial-photo.md 스타일"), read it first
and merge its palette / typography / illustration-style into **slot 3
(Details)** of every prompt in the current session. Same DESIGN.md = stylistic
consistency across multiple images.

The descriptive lines ("hand-folded paper feel", "soft natural light from
upper left", "single subject, plenty of whitespace") carry more weight than
hex codes — preserve them verbatim.

Don't invent a `DESIGN.md` or nag the user to create one.

### 3. Pick aspect and size

Aspect from user intent:

| Intent | `--aspect` |
|---|---|
| Square, icon, generic | `1:1` |
| Portrait, 세로, poster, mobile screen | `3:4`, `4:5`, or `9:16` |
| Landscape, banner, hero, 와이드 | `4:3`, `3:2`, or `16:9` |
| OG / social card | `16:9` (then optionally resize to 1200×630) |
| Ultra-wide banner | `21:9` |
| Vertical mobile banner / sidebar strip (Nano Banana 2 and Pro; not legacy) | `1:4`, `4:1`, `1:8`, `8:1` |

Size:
- Default omit `--size` on legacy (`nano-banana`) — fixed 1024
- `nano-banana-2`: default to `1K`; bump to `2K` for hero/print, `4K` for posters
- `nano-banana-pro`: default to `2K` (Pro is for asset quality — don't waste it on 1K); `4K` for print

### 4. Decide the output path

Default — save under cwd with a meaningful filename:

- `./assets/icons/dashboard.png`
- `./public/og-image.png`
- `./hero-banner.png`
- `./gardener-autumn.png`

Pass a kebab-case `--name` derived from the subject when the subject is
clear. Otherwise let it default to the timestamp.

### 5. Run the script

```bash
~/.claude/skills/nano-banana/scripts/run.sh ~/.claude/skills/nano-banana/scripts/generate.py \
  "<Subject → Action → Location → Composition → Style prose>" \
  --model nano-banana-2 \
  --aspect 1:1 \
  --size 1K \
  --out . \
  --name <kebab-case-name>
```

**Expected on success**: stdout = N absolute path(s) (one per image),
stderr = 1 model/usage line + N token lines. Empty stdout means generation
failed — see Errors.

Bash tool timeout: **≥ 240,000 ms** (Pro with thinking=high can take 1–2 min).

**Editing an existing image** — pass it with `--ref` and write a change-X /
preserve-Y prompt (prefer Nano Banana Pro for fidelity):

```bash
~/.claude/skills/nano-banana/scripts/run.sh ~/.claude/skills/nano-banana/scripts/generate.py \
  "Change only the background to deep navy. Preserve everything else identically: \
the logo, all text, layout, lighting." \
  --ref ./current-banner.png \
  --model nano-banana-pro --aspect 16:9 --size 2K \
  --out . --name banner-navy
```

Combine several references (assign roles in the prompt):
`--ref pose.png --ref style.png` + *"use image 1 for the pose, image 2 for the art style."*

If a benign prompt gets refused by the safety filter (empty result), retry
with `--safety relaxed` (loosens the 4 tunable IMAGE harm categories +
`person_generation=allow_all`), or `--safety off` for the loosest the API
exposes. Server-side hard blocks (real public-figure likeness, CSAM, etc.)
are unaffected by these flags — rephrasing the prompt is the only path there.

The script prints absolute path(s) on stdout, one per saved file, and tokens
on stderr.

### 6. Report back

Tell the user:
1. The saved absolute path
2. Model + aspect + size used
3. Token usage (from stderr `tokens:` line)

If verification matters (text rendered correctly, layout right), open the PNG
with the Read tool before reporting. Do not embed inline — just the path.

**Completion checklist — verify all four before reporting** (each check is
mechanical; skipping them is the main way a silently-failed generation gets
reported as success):

1. At least one image file exists at the reported path and is >0 KB — run
   `ls -la <path>` (a 0-byte file means the write failed even if the script
   exited 0).
2. stdout printed exactly one absolute path per generated image
   (`--n 3` → 3 paths) — fewer paths means some calls returned no image.
3. If `--ref` was used, every reference image was PNG/JPEG/WebP — other
   formats (e.g. animated GIF, HEIC) are rejected and the edit silently
   degrades or fails.
4. The reported path(s) match what the user asked for (output dir, file
   name) — a wrong `--out`/`--name` saves to the wrong place even on an
   otherwise successful run.

## Script CLI parameters

| Flag | Default | Notes |
|------|---------|-------|
| `prompt` (positional) | — | Subject→Action→Location→Composition→Style prose. For edits: change-X / preserve-Y. |
| `--ref` | None | Source/reference image to edit or combine (repeatable; nb2/pro up to 14, legacy 3). 1 ref = edit it; many = assign roles in prompt. Best on Nano Banana Pro. Total input ≤ 500 MiB (documented limit; ~72 MB tested); animated GIF not accepted. |
| `--model` | `nano-banana-2` | Alias or raw model ID. See routing table above. |
| `--aspect` | `1:1` | See aspect table. 14 ratios on nb2/pro, 10 on legacy. |
| `--size` | None | `512`/`1K`/`2K`/`4K` (model-dependent). Omit for legacy. |
| `--thinking` | `high` (nb2/pro) | `minimal` / `medium` / `high`. Skill defaults to `high` on 2.1/Pro. Not supported on legacy. |
| `--include-thoughts` | off | Print model's reasoning on stderr. Useful for debugging Pro outputs. Draft images the model makes while thinking are skipped (stderr notes how many); only the final image is saved. |
| `--safety` | `default` | `default` / `relaxed` (BLOCK_ONLY_HIGH + allow_all) / `off` (BLOCK_NONE + allow_all). Tunes the 4 IMAGE harm categories only; hard blocks unaffected. |
| `--format` | `png` | `png` / `jpeg`. |
| `--compression` | — | JPEG quality 0–100. Only with `--format jpeg`. |
| `--n` | `1` | Number of separate API calls (1–4). Each is billed separately. |
| `--out` | `.` | Output directory. Created if missing. |
| `--name` | `nano-banana-<timestamp>` | Stem. With `--n > 1`, files get `_1`, `_2`, … |
| `--project` | env `GOOGLE_CLOUD_PROJECT` | GCP project; auto-detected from ADC. |
| `--location` | `global` | Agent Platform (formerly Vertex AI) location. |

## Errors

The script exits non-zero on failure with the raw error text. Common cases:

- `PERMISSION_DENIED` / `UNAUTHENTICATED` → `gcloud auth application-default login`
- `NOT_FOUND` / `Model not found` → keep `--location global`: Nano Banana 2.1 and Pro are served **only** from `global` (`gemini-3.1-flash-image` also from the `us` / `eu` multi-regions), so switching to a region such as `us-central1` makes it worse. If `global` still fails, the model may have been retired — see "Model lifecycle" above.
- `aspect not supported` → script catches before the API; check capability table
- `429 RESOURCE_EXHAUSTED` → capacity or quota is temporarily exhausted; seen in bursts on `gemini-nano-banana-2.1`. The script waits and retries 3 times (10s, 30s, 60s). If it still fails, try later or use `--model nano-banana-pro`, and tell the user which model produced the image.
- `IMAGE_RECITATION` in the no-image error → the model declined that output, seen on a very generic prompt. Make the prompt more specific; safety flags don't change it.
- `No image returned` → safety filter or weak prompt. First try `--safety relaxed` / `off`; if still blocked it's a hard block — rephrase (drop named real people, ambiguous anatomy, violence). Do NOT auto-retry the same text.
- Timeout → bump Bash timeout; Pro thinking=high can be slow

**Retry caution**: every call is billed, and even a failed-looking run may
have already produced a file. Before retrying, check whether the output file
already exists (`ls <out dir>`); re-running overwrites same-name files but
double-bills.

## Limitations

- **Editing & multi-reference**: supported via `--ref <image>` (repeatable; nb2/pro up to 14, legacy `nano-banana` 3). One ref → edit that image (use change-X/preserve-Y, `prompting-guide.md` §4). Several refs → assign roles in the prompt ("image 1 for pose, image 2 for style"). Best on Nano Banana Pro. The script dedupes repeated paths, rejects animated GIF, and caps total inline input at 500 MiB (the documented limit; ~72 MB was tested on 2026-12-08).
- **Non-deterministic**: same prompt yields different results each call. No seed support exposed.
- **Safety**: `--safety` tunes the 4 IMAGE harm categories + `person_generation`. Server-side hard blocks (real public-figure likeness, CSAM, sexual content) and the SynthID/C2PA watermark cannot be removed by any flag.

## References

- [`references/prompting-guide.md`](references/prompting-guide.md) — Google-native 5-slot (Subject/Action/Location/Composition/Style), strong-verb start, text rendering, camera/film-stock control, edit patterns, anti-patterns, multilingual, before/after
- [`references/api-reference.md`](references/api-reference.md) — official doc links (Agent Platform), endpoints, ImageConfig fields, model capabilities matrix, pricing, error codes
