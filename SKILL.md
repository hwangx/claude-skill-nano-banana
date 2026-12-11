---
name: nano-banana
description: >
  Generate, edit and upscale images with Google's Nano Banana family (Nano
  Banana 3 = the default; Nano Banana 2.1, Gemini 3 Pro Image = "Nano Banana
  Pro", Gemini 2.5 Flash Image on request) via the google-genai SDK on Google
  Cloud (Gemini Enterprise Agent Platform, formerly Vertex AI).
  Use when the user asks to "make/draw/generate an image", "그림 그려줘",
  "이미지 만들어줘", "그림 만들어줘", "일러스트 그려줘", "아이콘 만들어줘",
  "배너 만들어줘", "포스터 만들어줘", "로고 만들어줘", "OG image", "썸네일",
  "나노 바나나", "nano banana", "구글로 이미지", "제미나이로 그림",
  or any request that produces a visual file saved to disk. Also EDITS existing
  images and combines reference images (`--ref`, up to 14) — "이 이미지 배경만
  바꿔줘", "이 캐릭터로 다른 장면" — and, on Nano Banana 3, makes
  transparent-background PNGs ("배경 투명하게", "누끼"), upscales to 2K/4K/8K
  ("고해상도로 키워줘", "업스케일"), edits only a masked area, splits a scene
  into layers ("레이어 분리") and makes layered SVGs with editable text
  ("글자 수정되는 SVG"). Saved as PNG (default), JPEG or SVG to the working
  directory or a given path. Do NOT use for Figma flows, OpenAI image flows, or
  pure image analysis (describing/critiquing an image without producing a file).
---

# nano-banana (Google Gemini image models)

Direct calls to Gemini Enterprise Agent Platform (formerly Vertex AI; Google
renamed it and moved the docs, the API and SDK flag `vertexai=True` are
unchanged) via `google-genai` SDK (the only third-party dep).
Auth via Application Default Credentials. For current model facts, read the
official doc links at the top of `references/api-reference.md` — the old
`cloud.google.com/vertex-ai/...` pages are no longer updated.

## Prerequisites

- Any Python 3.11+ on the machine (the SDK version Nano Banana 3 needs,
  `google-genai` 3.8+, dropped 3.10). Do **not** install `google-genai` by hand:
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
| **`nano-banana-3`** (default) | `gemini-nano-banana-3` | Default for everything, including images with text. 1K/2K/4K/**8K** or exact pixels (`--size 1920x1080`). 14 aspect ratios. Thinking high (skill default; API default is medium). The only model with `--transparent`, `--upscale`, `--mask`, `--svg` and layer decomposition. |
| `nano-banana-2` | `gemini-nano-banana-2.1` | Previous default, same price as 3 up to 4K. Use when the user asks for it, or as the fallback when 3 is unavailable. 1K/2K/4K. `gemini-3.1-flash-image` stays reachable by raw ID (also has 512). |
| `nano-banana-pro` | `gemini-3-pro-image` | Gemini 3 Pro Image. Use when the user asks for it ("프로로"), or as a second attempt when Nano Banana 3's result has a defect (see routing). About 2–3× the cost of 3. 1K/2K/4K. |
| `nano-banana` (legacy) | `gemini-2.5-flash-image` | Old gen. Fixed 1024. Use only if the user explicitly asks. **Google retires it on 2027-03-15** — say so when using it, and suggest `nano-banana-3` instead. (Google's named replacement, `gemini-3.1-flash-lite-image`, is deliberately not wired into this skill.) |

**Model lifecycle** (Google's [model versions page](https://docs.cloud.google.com/gemini/platform/models/model-versions), checked 2026-12-11):

- `gemini-nano-banana-3` (the default, GA 2026-12-08) and `gemini-nano-banana-2.1` are **short-availability models**: Google keeps each until a successor ships, then announces a fixed retirement date with at least 45 days' notice. No date is announced for either. If `gemini-nano-banana-3` ever returns `NOT_FOUND`, fall back to `--model nano-banana-2` for the call (no `--transparent` / `--upscale` / `--mask` / `--svg` / 8K there) and tell the user. **Do not edit `scripts/generate.py` on your own** — most users install this skill with `git clone`, and a local edit blocks their next update (`git pull`). Instead tell them to update the skill ("nano-banana 스킬 최신으로 업데이트해줘"); the alias is repointed in the repository. Change the alias yourself only when the user asks you to fix or maintain the skill itself.
- `gemini-3-pro-image` and `gemini-3.1-flash-image` — guaranteed until **at least 2027-05-28**. No retirement date and no replacement announced yet.
- `gemini-2.5-flash-image` (legacy) — retires **2027-03-15**.
- Google posts a fixed date and a replacement at least 45 days before retiring any of these; check the page above when a model starts failing.

### Routing — Claude decides per request

Use **`nano-banana-3`** for every request, and tune it with flags instead of switching models:

| Signal | Do this on Nano Banana 3 |
|---|---|
| Image contains literal text (logo, OG card, poster, infographic with labels) | Stay on 3. Add `--size 2K` when the text is small or dense. |
| "빠르게", "대충", "draft", "초안", or a batch where cost matters | `--thinking medium`, `1K`. Use `minimal` only when the user says quality does not matter at all (a placeholder, a layout stand-in). |
| Complex composition with many constraints, layer decomposition | Keep the default `--thinking high` |
| Exact pixel frame wanted (OG card 1200×630, banner 1920×1080) | `--size WIDTHxHEIGHT`, no `--aspect`. An exact frame wins over the `2K` hint above — the two cannot be combined. |

Use **`nano-banana-pro`** only when:

- the user says "프로", "Pro로" (direct instruction) — use it without asking, and mention once in the announcement that it costs about 2–3× more, or
- Nano Banana 3 returned wrong or garbled text, or a character drifted between shots, and one retry on 3 did not fix it. Say that Pro costs about 2–3× more before switching.

Why text no longer goes to Pro: in a 4-prompt Korean-text comparison on 2026-12-11 (one run each — app screen in an illustration, a phone-screen photo, a dense poster, an infographic), Nano Banana 3 rendered every requested string correctly in 4 of 4; Pro did in 3 of 4 (its infographic gained duplicated, partly garbled heading lines). Nano Banana 3 sometimes adds small un-requested extras (a second sign, an extra sub-line), so check the output for text you did not ask for.

Why a recurring character does not go to Pro either: on the same day one illustrated and one photoreal character were each put into two new scenes with the same prompt and `--ref` on both models (one run each). Both kept the character in 4 of 4, down to the glasses and a small mole; the single difference was that Pro followed a requested camera angle more closely in one scene. A 1K image cost about $0.055 on Nano Banana 3 and $0.14 on Pro.

### Session-first-confirm pattern (mimics `gemini-consult`)

- **First call of a session**: announce the model in one line, then run the script in the same turn — this is a notice, not a question to wait on. Example:
  > → Nano Banana 3 사용 (기본). 글자가 어긋나거나 더 정밀한 결과가 필요하면 "Pro로" 말씀해 주세요.

  For a task only Nano Banana 3 can do (`--transparent`, `--upscale`, `--mask`, `--svg`, layers, 8K), leave the Pro offer out:
  > → Nano Banana 3 사용 (기본). 투명 배경은 이 모델에서만 됩니다.

  When the user named a model:
  > → Nano Banana Pro 사용 (요청하신 대로). Nano Banana 3보다 비용이 약 2–3배 듭니다.

- **Subsequent calls in the same session**: skip the announcement, just say which model in one short line (e.g. `→ Nano Banana 3 (2K, 글자 많음)`).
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

**How the prompt opens is free.** A verb (`Illustrate…`, `Photograph…`) or
the subject itself (`A matte ceramic espresso cup…`) both work — Google's
Nano Banana 3 examples use either. For photographic images, lead with the
camera and lighting cue ("85mm studio portrait", "top-down flat lay", "soft
window sidelight"). Say in a few words what the image is for ("an app icon
for a note-taking app", "a wordmark for frosted glass packaging") — purpose
steers composition and style.

**Describe the scene positively.** For an empty street write "an empty,
deserted cobblestone street at dawn", not "no cars"; for a clean image
describe the clean state ("a clean empty studio backdrop"). Short negatives
are for two things only: clean exclusions ("no logos, no watermarks",
"No other text.") and removals in an edit ("remove the mug"). Do not append
long "no X, no Y, no Z" lists.

**Stop un-requested text.** Nano Banana 3 tends to add plausible extras (a
second sign, a clock on a phone screen). Quote every string that should
appear, then say where text is allowed: "Text appears only in the places
named above; every other surface, sign and screen area is plain and blank."
On 2026-12-11 (2 scenes × 2 runs) that sentence gave extras in 0 of 4
images, "No other text." in 2 of 4, neither in 3 of 4. When the image should
carry no text at all, that sentence has nothing to point at — write instead
"The image contains no text or lettering; signs, screens and packaging are
plain shapes." (this wording is not tested).

Skip empty adjectives ("stunning, 8K, masterpiece"). Name concrete materials
("navy tweed" > "suit"). Write a colour as a HEX code only when the user or a
`DESIGN.md` gave one, or asked for an exact brand shade; when they said just
"파란 버튼", keep the colour word — an invented HEX fixes a shade nobody
chose. For
literal text in the image: wrap in double quotes and name the font ("bold
white sans-serif", "Century Gothic"). `EXACT TEXT verbatim` markers and
letter-by-letter spelling are not needed — quotes and a font are enough.

Short requests leave most slots empty. Fill them with reasonable choices and
generate in the same turn, then tell the user in one line what you assumed
(subject details, style, ratio) so they can redirect. Stop and ask **one**
question first only when a wrong guess would waste the call: the answer
changes the whole picture (which product or person, two very different
styles), or the call is expensive (4K / 8K, `--svg`, layers).

Full prompting playbook (text rendering, camera/film-stock control, edit
patterns incl. marks drawn on the image, back-to-front scene building,
anti-patterns, multilingual, before/after): see
[`references/prompting-guide.md`](references/prompting-guide.md).

### 2. Apply a `DESIGN.md` if present

If `DESIGN.md` exists in the current working directory (optional — skip
silently if absent), **or** the user references one
("DESIGN.md 보고", "이 사이트 톤", "editorial-photo.md 스타일"), read it first
and merge its palette / typography / illustration-style into **slot 5
(Style)** of every prompt in the current session. Same DESIGN.md = stylistic
consistency across multiple images.

Carry over both kinds of line verbatim: the descriptive ones ("hand-folded
paper feel", "soft natural light from upper left", "single subject, plenty of
whitespace") and the HEX codes and font names. Nano Banana 3 follows HEX
codes written in the prompt, and Google's guidance is to replace vague colour
words ("brand red") with them — write `cobalt blue (#1626C7)`, not just
`cobalt blue`. Leave the typography line out when the image has no text;
a font name in the prompt invites lettering.

Don't invent a `DESIGN.md` or nag the user to create one.

### 3. Pick aspect and size

Aspect from user intent:

| Intent | `--aspect` |
|---|---|
| Square, icon, generic | `1:1` |
| App icon at a fixed pixel size ("512 크기") | `--size 512x512` (exact pixels, no `--aspect`). This is not the bare `512` tier, which exists only on raw `gemini-3.1-flash-image`. |
| Portrait, 세로, poster, mobile screen | `3:4`, `4:5`, or `9:16` |
| Landscape, banner, hero, 와이드 | `4:3`, `3:2`, or `16:9` |
| OG / social card | `--size 1200x630` (exact pixels, no `--aspect`) — or `16:9` |
| Ultra-wide banner | `21:9` |
| Vertical mobile banner / sidebar strip (not legacy) | `1:4`, `4:1`, `1:8`, `8:1` |
| Editing an existing image (`--ref`) on Nano Banana 3 | leave `--aspect` off — the result keeps the source image's ratio. Set it only for a new composition. |

Size:
- `nano-banana-3`: default to `1K`; `2K` for small or dense text and hero images; `4K` for print.
  `8K` only when the user asks for it — about $0.34 and a ~100 MB PNG per image.
  Exact pixels: `--size WIDTHxHEIGHT` (about 512×512 to 2048×2048 in total area, ratio 1:8 to 8:1), never together with `--aspect`.
- `nano-banana-2`: `1K` / `2K` / `4K`, same guidance as 3
- `nano-banana-pro`: default to `2K`; `4K` for print
- Omit `--size` on legacy (`nano-banana`) — fixed 1024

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
  '<Subject → Action → Location → Composition → Style prose>' \
  --model nano-banana-3 \
  --aspect 1:1 \
  --size 1K \
  --out . \
  --name <kebab-case-name>
```

**Wrap the prompt in single quotes.** Prompts contain double-quoted strings
(`the headline reads "지금알바"`), and inside shell double quotes a backtick or
`$` would also be interpreted by the shell. Write the prompt without
apostrophes ("the face of the woman", not "the woman's face"). For a prompt
that needs both, write it to a file with the Write tool and pass
`"$(cat prompt.txt)"`.

**Expected on success**: stdout = the absolute path of every saved file,
stderr = 1 model/usage line + one token line per call. Empty stdout means
generation failed — see Errors.

Bash tool timeout: **≥ 240,000 ms** for ordinary calls. Use **600,000 ms** for
`--size 4K` / `8K`, `--svg` and layer decomposition (measured 2026-12-11:
4K 62 s, 8K 56 s, layered SVG 149 s, 3 layers 41 s — one run each).

**Editing an existing image** — open the source with the Read tool first, so
the preserve list names what is really in it. Then pass it with `--ref` and
write a change-X / preserve-Y prompt. Check the source's pixel size
(`sips -g pixelWidth -g pixelHeight src.png`):

- **Up to about 1 megapixel (≈1024×1024)** — leave `--aspect` and `--size`
  off. The result keeps the source's ratio and resolution.
- **Larger** — with the flags off the result comes back reduced to that 1K
  class. To keep the size, pass the source's exact pixels
  (`--size 1920x1080`, no `--aspect`) when it fits within about 2048×2048 in
  area: on 2026-12-11 a 1920×1080 banner edited this way came back at exactly
  1920×1080, billed at the 2K tier. Beyond that use `--size 2K` / `4K`, which
  keep the ratio but not the exact pixels.
- Whenever the result will be smaller than the source (a phone photo is far
  larger than 1K), tell the user and offer `--upscale` on the result.

```bash
~/.claude/skills/nano-banana/scripts/run.sh ~/.claude/skills/nano-banana/scripts/generate.py \
  "Change only the background to deep navy. Preserve everything else identically: \
the logo, all text, layout, lighting." \
  --ref ./current-banner.png \
  --out . --name banner-navy
```

Combine several references (assign roles in the prompt):
`--ref pose.png --ref style.png` + *"use image 1 for the pose, image 2 for the art style."*

#### Nano Banana 3 tasks

The whole command is
`~/.claude/skills/nano-banana/scripts/run.sh ~/.claude/skills/nano-banana/scripts/generate.py <arguments from the row> --out . --name <name>`.
Pass exactly the arguments the row shows: `--model` is already the default,
and `--aspect` / `--size` are simply left off wherever the row does not list
them (the script then sends none — it does not fall back to `1:1`).
Prompt wording for these is in [`references/prompting-guide.md`](references/prompting-guide.md) §10.

| The user wants | Arguments | Files you get |
|---|---|---|
| Transparent background ("배경 투명하게", 로고·아이콘 누끼) | `"<isolated subject…>" --transparent` plus the usual `--aspect` / `--size` (an exact `--size 512x512` works too) | `<name>.png`, RGBA |
| Cut the subject out of an existing image | `"Extract only the <subject> onto a transparent background, preserving its exact scale, angle and position." --ref photo.jpg --transparent` | `<name>.png`, RGBA |
| Enlarge without changing the picture ("키워줘", "업스케일") | `--upscale --ref small.png --size 4K` — **no prompt**, no `--aspect`; `--size` is `2K` (also the default when omitted), `4K` or `8K` | one `--ref` → `<name>.png`; several → `<name>_1.png`, `_2…` in `--ref` order |
| Change only a fixed area, leaving the rest as it is | `"Replace the masked area with …" --ref base.png --mask mask.png` — no `--size` / `--aspect` | `<name>.png`, same pixel size as `base.png` |
| Split a scene into layers ("레이어 분리") | `"Decompose this scene into separate raster layers… Separate into background, <subject A>, <subject B>." --ref scene.png --size 1K` — **without** `--transparent` | `<name>_1.png` = background (opaque), `_2…` = one RGBA PNG per subject |
| Poster / banner with text the designer can still edit | `"<layered-poster prompt, §10>" --svg --aspect 3:4 --size 1K` | `<name>.svg` (live text + embedded layers) and `<name>.png` (flat preview) |
| Turn an existing poster / banner into an SVG with editable text | `"Convert this graphic into an editable layered SVG with an inpainted background, movable foreground object layers, and live editable text using Google Fonts. <every string quoted, with its role>" --ref poster.png --svg --size 1K` — no `--aspect`, as in Google's example. **The source must be PNG, JPEG or WebP**: convert a HEIC before the call (`sips -s format png in.heic --out in.png`), because with any other format the API drops the SVG and returns only the PNG preview, and the call is still billed. | `<name>.svg` and `<name>.png` |

Rules that are easy to get wrong:

- **Default to a plain prompt edit** ("change only X, preserve Y") for "이 부분만 바꿔줘".
  Use `--mask` only when the user supplies a mask file or gives the area in
  pixels. A circle or arrow the user drew on the picture is not a mask — pass
  the marked picture with `--ref` as a plain prompt edit and ask for the mark
  to be removed (`prompting-guide.md` §4 rule 5). A mask keeps
  the change inside the white area and strongly preserves the rest — on a test the
  mean change outside the mask was 0.17 on a 0–255 scale — but it is **not** a
  bit-exact guarantee, and the edge is softly blended. If the user says "not one
  pixel may change elsewhere", tell them that before running.
- **Making a mask**: `~/.claude/skills/nano-banana/scripts/run.sh ~/.claude/skills/nano-banana/scripts/make_mask.py --size <base WxH> --rect X,Y,W,H --out mask.png`.
  `--size` must equal the base image's pixel size (read it with
  `sips -g pixelWidth -g pixelHeight base.png`). `--rect` is X,Y,WIDTH,HEIGHT in
  pixels, measured from the **top-left** corner with Y growing downward; repeat it
  for several areas. `--out` here is the mask **file** to write (its folder is
  created if missing) — unlike `generate.py`, where `--out` is a directory. The
  base must be opaque and 2K or smaller. When you choose the box yourself, make it
  a little larger than the object so its shadow is inside; when the user fixed the
  box, keep theirs.
- **8K upscale needs a source over about 2.1 megapixels** (or a long side of 4,096 px).
  From a 1K image run `--upscale --size 2K` first, then `--upscale --size 8K` on the
  file that call printed (two billed calls).
- **Layers and SVG bill per layer**: every returned layer costs one image at its size, so
  pass `--size 1K` unless the user asks for more, and say so (`--svg` alone would default
  to 2K). A 1K layered-SVG poster with 4 raster layers used 9,262 output + 13,424 thinking
  tokens, roughly $0.25–0.30 at list prices (one run, 2026-12-11).
- **Layer files may not come back in the order you named the subjects** (seen once: named
  napkin then teapot, received teapot then napkin). After `<name>_1.png` (background),
  open each file to see which subject it holds before you label them for the user.
- **Transparent prompts never mention a backdrop** — no "white background", "checkerboard" or
  "solid background", not even negated; the model paints what is named.

If a benign prompt gets refused by the safety filter (empty result), retry
with `--safety relaxed` (loosens the 4 tunable IMAGE harm categories +
`person_generation=allow_all`), or `--safety off` for the loosest the API
exposes. Server-side hard blocks (real public-figure likeness, CSAM, etc.)
are unaffected by these flags — rephrasing the prompt is the only path there.

The script prints absolute path(s) on stdout, one per saved file, and tokens
on stderr.

### 6. Report back

Tell the user:
1. The saved absolute path(s) — every file, for layers / SVG / several upscales
2. Model + aspect + size used
3. Token usage (from stderr `tokens:` line; `thoughts=` is billed as text output)

If verification matters (text rendered correctly, layout right), open the PNG
with the Read tool before reporting. Do not embed inline — just the path.

**Completion checklist — verify all five before reporting** (each check is
mechanical; skipping them is the main way a silently-failed generation gets
reported as success):

1. At least one image file exists at the reported path and is >0 KB — run
   `ls -la <path>` (a 0-byte file means the write failed even if the script
   exited 0).
2. stdout printed the expected number of paths — one per call (`--n 3` → 3),
   one per `--ref` for `--upscale`, two for `--svg` (`.svg` + `.png`), one per
   layer for layer decomposition. Fewer paths means something was not returned;
   an `--svg` run with only a `.png` means the SVG part was dropped — say so.
3. If `--ref` was used, every reference image was PNG, JPEG, WebP, HEIC or
   HEIF (a HEIC source edited normally on Nano Banana 3 on 2026-12-11). The
   script refuses anything else, animated GIF included, before the API is
   called. (`--svg` conversion takes PNG, JPEG and WebP only — that is a
   before-the-call step, in the Nano Banana 3 tasks table.)
4. The reported path(s) match what the user asked for (output dir, file
   name) — a wrong `--out`/`--name` saves to the wrong place even on an
   otherwise successful run.
5. For `--transparent` and foreground layers, the file really has an alpha
   channel — `sips -g hasAlpha <file>` prints `yes` (macOS) or `file <file>`
   says `RGBA`. An image viewer that ignores alpha shows a murky backdrop
   even when the file is correct, so trust this check, not the preview.

## Script CLI parameters

| Flag | Default | Notes |
|------|---------|-------|
| `prompt` (positional) | — | Subject→Action→Location→Composition→Style prose. For edits: change-X / preserve-Y. Required, except with `--upscale`, which takes none. |
| `--ref` | None | Source/reference image to edit or combine (repeatable; nb3/nb2/pro up to 14, legacy 3). 1 ref = edit it; many = assign roles in prompt. Total input ≤ 500 MiB (documented limit; ~72 MB tested); animated GIF not accepted. |
| `--model` | `nano-banana-3` | Alias or raw model ID. See the models table above. |
| `--aspect` | `1:1` | See aspect table. 14 ratios on nb3/nb2/pro, 10 on legacy. When the flag is left off, `1:1` is sent only for plain text-to-image; with an exact-pixel `--size`, `--upscale`, `--mask` or a Nano Banana 3 edit (`--ref`) nothing is sent and the frame comes from the size or the source image. |
| `--size` | None | `1K`/`2K`/`4K` (nb3, nb2, pro), `8K` (nb3), exact pixels `WIDTHxHEIGHT` (nb3, not with `--aspect`), `512` (raw `gemini-3.1-flash-image`). Omit for legacy. When left off, the API decides: 1K for generation and edits (an edit keeps the source's resolution up to 1K), 2K for `--upscale` and `--svg`. |
| `--transparent` | off | nb3. PNG with a transparent background. Not with `--format jpeg`. |
| `--upscale` | off | nb3. Enlarge the `--ref` image(s) to `--size` `2K` (default) / `4K` / `8K`. No prompt, no `--aspect`. |
| `--mask` | None | nb3. Binary mask PNG (white = edit, black = keep), same pixel size as the first `--ref` (the image to edit; opaque, ≤ 2K). No `--size` / `--aspect`. Make one with `scripts/make_mask.py`. |
| `--svg` | off | nb3. Layered SVG with editable text + a PNG preview. `1K`, `2K` (default) or custom size. Only one of `--upscale` / `--mask` / `--svg` per call. |
| `--thinking` | `high` (nb3/nb2/pro) | `minimal` / `medium` / `high`. Skill defaults to `high`. Not supported on legacy; ignored by `--upscale`. |
| `--include-thoughts` | off | Print model's reasoning on stderr. Useful for debugging an unexpected output. Draft images the model makes while thinking are skipped (stderr notes how many); only the final image is saved. |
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
- `NOT_FOUND` / `Model not found` → keep `--location global`: Nano Banana 3, 2.1 and Pro are served **only** from `global` (`gemini-3.1-flash-image` also from the `us` / `eu` multi-regions), so switching to a region such as `us-central1` makes it worse. If `global` still fails, the model may have been retired — see "Model lifecycle" above.
- `aspect not supported`, `needs nano-banana-3`, `use only one of --upscale / --mask / --svg` → the script refuses these before the API is called; nothing was billed. Fix the flags.
- `400 INVALID_ARGUMENT … Unsupported image_size` → a custom `WIDTHxHEIGHT` outside about 512×512 to 2048×2048 in area, or outside 1:8 to 8:1.
- `400 INVALID_ARGUMENT … Request contains an invalid argument` with `--upscale --size 8K` → the source is smaller than 2K-class; upscale to `2K` first. With `--mask` → mask and base differ in pixel size, the base has transparent pixels or is over 2K, or the mask has no white pixel. The script prints the matching hint.
- `429 RESOURCE_EXHAUSTED` → capacity or quota is temporarily exhausted; seen in bursts on `gemini-nano-banana-2.1`. The script waits and retries 3 times (10s, 30s, 60s). If it still fails, try later or use `--model nano-banana-2` / `nano-banana-pro`, and tell the user which model produced the image.
- `IMAGE_RECITATION` / `IMAGE_SAFETY` in the no-image error → the model declined that output, seen on a very generic prompt; Google notes both happen more often with `--transparent`. Make the prompt more specific; safety flags don't change `IMAGE_RECITATION`.
- `No image returned` → safety filter or weak prompt. First try `--safety relaxed` / `off`; if still blocked it's a hard block — rephrase (drop named real people, ambiguous anatomy, violence). Do NOT auto-retry the same text.
- Timeout → bump the Bash timeout (600,000 ms for 4K / 8K / `--svg` / layers). The script's own HTTP timeout is 10 minutes, and it reads Nano Banana 3 4K/8K output as a stream, as Google's docs ask.

**Retry caution**: every call is billed, and even a failed-looking run may
have already produced a file. Before retrying, check whether the output file
already exists (`ls <out dir>`); re-running overwrites same-name files but
double-bills.

## Limitations

- **Editing & multi-reference**: supported via `--ref <image>` (repeatable; nb3/nb2/pro up to 14, legacy `nano-banana` 3). One ref → edit that image (use change-X/preserve-Y, `prompting-guide.md` §4). Several refs → assign roles in the prompt ("image 1 for pose, image 2 for style"). The script dedupes repeated paths, rejects animated GIF, and caps total inline input at 500 MiB (the documented limit; ~72 MB was tested on 2026-12-08).
- **Non-deterministic**: same prompt yields different results each call. No seed support (Nano Banana 3 rejects `seed`, `temperature`, `topP`, `topK` with HTTP 400).
- **Not wired in**: Nano Banana 3's Interactions API (server-side multi-turn sessions), writing output straight to Cloud Storage, Google Search grounding, and video/PDF input. Every call here is a single, stateless request that returns the image bytes.
- **Mask edits and layered SVG stop at 2K**; for a larger result, run `--upscale` on the output afterwards.
- **Safety**: `--safety` tunes the 4 IMAGE harm categories + `person_generation`. Server-side hard blocks (real public-figure likeness, CSAM, sexual content) and the SynthID/C2PA watermark cannot be removed by any flag.

## References

- [`references/prompting-guide.md`](references/prompting-guide.md) — Google-native 5-slot (Subject/Action/Location/Composition/Style), how to open a prompt, positive framing and its exceptions, text rendering, camera/film-stock control, edit patterns, anti-patterns, multilingual, before/after, and prompt wording for transparent images, layers and layered SVG (§10)
- [`references/api-reference.md`](references/api-reference.md) — official doc links, endpoints, ImageConfig fields, model capabilities matrix, Nano Banana 3 limits, pricing, error codes
- `tests/` — offline checks of the request the script builds (no API call, nothing billed). When you change `scripts/generate.py` or `scripts/make_mask.py`, run `scripts/run.sh -m unittest discover -s tests` from the skill folder first and after.
