# Nano Banana API reference (Gemini Enterprise Agent Platform, formerly Vertex AI)

This skill calls Google's image-generation models on Google Cloud via the
`google-genai` Python SDK. Same client / same auth as `gemini-consult`.

> **Docs moved.** Google folded Vertex AI into
> **Gemini Enterprise Agent Platform** and stopped updating the old Vertex AI docs
> (`cloud.google.com/vertex-ai/...` now shows "Vertex AI documentation is no
> longer being updated"). Only the name and the docs moved: the SDK flag is
> still `vertexai=True`, the API host is still `aiplatform.googleapis.com`, and
> all model IDs below answered `models.get` on 2026-12-11. By 2026-12-11 the
> model pages had moved once more, to `docs.cloud.google.com/gemini/platform/…`
> (the doc set is titled "Gemini platform"; the old
> `/gemini-enterprise-agent-platform/models/…` links redirect there). Google's
> newest samples write `genai.Client(enterprise=True, …)`; `vertexai=True` is
> still accepted by `google-genai` 3.9 without a warning. Read current facts
> from the docs:
>
> - Model pages (IDs, aspect ratios, resolutions, token counts, regions):
>   [Nano Banana 3](https://docs.cloud.google.com/gemini/platform/models/gemini/nano-banana-3) ·
>   [Nano Banana 2.1](https://docs.cloud.google.com/gemini/platform/models/gemini/nano-banana-2-1) ·
>   [3.1 Flash Image](https://docs.cloud.google.com/gemini/platform/models/gemini/3-1-flash-image) ·
>   [3 Pro Image](https://docs.cloud.google.com/gemini/platform/models/gemini/3-pro-image) ·
>   [2.5 Flash Image](https://docs.cloud.google.com/gemini/platform/models/gemini/2-5-flash-image)
> - Nano Banana 3: [developer guide](https://docs.cloud.google.com/gemini/platform/models/guides/gemini-nano-banana-3) (migration notes) ·
>   [limitations](https://docs.cloud.google.com/gemini/platform/models/capabilities/gemini-image-generation-limitations) ·
>   [best practices](https://docs.cloud.google.com/gemini/platform/models/capabilities/gemini-image-generation-best-practices) ·
>   [transparent images and layers](https://docs.cloud.google.com/gemini/platform/models/capabilities/transparent-images) ·
>   [upscale](https://docs.cloud.google.com/gemini/platform/models/capabilities/upscale-images) ·
>   [binary masks](https://docs.cloud.google.com/gemini/platform/models/capabilities/mask-edit-images) ·
>   [layered SVG](https://docs.cloud.google.com/gemini/platform/models/capabilities/svg-layering)
> - [Model versions and lifecycle](https://docs.cloud.google.com/gemini/platform/models/model-versions) — retirement dates and replacement models
> - [Thinking levels per model](https://docs.cloud.google.com/gemini/platform/models/capabilities/thinking)
> - [Release notes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes) — new models and deprecations
>
> Every doc page also has a plain-text twin at the same URL plus `.md.txt`,
> which is the easiest form to read or `grep` when checking a fact.

## Endpoint

Implicit via SDK — no manual HTTP. Under the hood the SDK calls
`generativelanguage.googleapis.com` (Studio) or
`<location>-aiplatform.googleapis.com` (Agent Platform, formerly Vertex AI).
This skill pins the Agent Platform side (`vertexai=True` — the SDK kept the old
flag name) so quota goes to the user's GCP project.

```python
from google import genai
client = genai.Client(vertexai=True, location="global")  # project auto-detected
```

## Models (verified on an Agent Platform project; set your own `GOOGLE_CLOUD_PROJECT`)

| Alias | Real model ID | Generation |
|---|---|---|
| `nano-banana-3` (default) | `gemini-nano-banana-3` | Nano Banana 3 (GA 2026-12-08) |
| `nano-banana-2` | `gemini-nano-banana-2.1` | Nano Banana 2.1 (default until 2026-12-11) |
| raw ID only | `gemini-3.1-flash-image` | Gemini 3.1 Flash |
| `nano-banana-pro` | `gemini-3-pro-image` | Gemini 3 Pro |
| `nano-banana` (legacy) | `gemini-2.5-flash-image` | Gemini 2.5 Flash |

Lifecycle ([model versions page](https://docs.cloud.google.com/gemini/platform/models/model-versions), checked 2026-12-11):

| Model ID | Available until | Replacement |
|---|---|---|
| `gemini-nano-banana-3` | Short-availability: until a successor ships and a retirement date is posted (≥ 45 days' notice). None posted. | none announced — fall back to `gemini-nano-banana-2.1` |
| `gemini-nano-banana-2.1` | Short-availability, same rule. None posted, even though Nano Banana 3 has shipped. | none announced — fall back to `gemini-3.1-flash-image` |
| `gemini-3.1-flash-image` | at least 2027-05-28 | none announced |
| `gemini-3-pro-image` | at least 2027-05-28 | none announced |
| `gemini-2.5-flash-image` | **2027-03-15** (retirement scheduled) | Google names `gemini-3.1-flash-lite-image` (not wired here; use `nano-banana-2`) |

Verify availability (metadata lookup, not billed; a missing ID raises `404 NOT_FOUND`):
```python
for m in ["gemini-nano-banana-3", "gemini-nano-banana-2.1", "gemini-3.1-flash-image",
          "gemini-3-pro-image", "gemini-2.5-flash-image"]:
    client.models.get(model=m)
    print("ok", m)
```
(Don't use `client.models.list()` for this: on 2026-12-08 it returned 36
publisher models that **omitted** `gemini-nano-banana-2.1` and
`gemini-2.5-flash-image` (both live) and **included** the retired
`gemini-3.1-flash-image-preview`.)

## Capability matrix

| | Nano Banana | Nano Banana 2 (`gemini-3.1-flash-image`) | Nano Banana 2.1 (`gemini-nano-banana-2.1`) | **Nano Banana 3 (`gemini-nano-banana-3`, default)** | Nano Banana Pro |
|---|---|---|---|---|---|
| Resolution | 1024 fixed | 512 / 1K / 2K / **4K** | 1K / 2K / **4K** | 1K / 2K / 4K / **8K** + custom `WIDTHxHEIGHT` | 1K / 2K / **4K** |
| Aspects | 10 standard | **14** (extras: 1:4, 4:1, 1:8, 8:1) | **14** (extras + 2K/4K tiling fix) | **14** | **14** (1:4 verified 2026-12-08) |
| Text rendering | Good | Advanced | Improved | see the 2026-12-11 comparison below | Excellent |
| Multi-image input | up to 3 | up to 14 (10 obj + 4 char) | up to 14 (10 obj + 4 char) | up to 14 | up to 14 (6 obj + 5 char + 3 style) |
| Character consistency | OK | Strong | Strong+ | not compared yet | Best |
| Thinking / reasoning | — | minimal (default), high | **high (skill default)**, minimal, medium (API default) | **high (skill default)**, minimal, medium (API default) | **high (default)** |
| Transparent PNG, upscale, binary mask, layers, layered SVG | ❌ | ❌ | ❌ | ✅ | ❌ |
| Context window / max output tokens | — | — | 131,072 / 32,768 | 131,072 / 65,536 | 65,536 / 32,768 |
| Google Search grounding | ❌ | Web | Web + Image search | Web + Image search | Web |
| Tokens / image | 1,290 | 747 (512) / 1,120 (1K) / 1,680 (2K) / 2,520 (4K) | 1,120 (1K) / 1,680 (2K) / 3,780 (4K) | 1,120 (1K) / 1,680 (2K) / 3,780 (4K) / 11,340 (8K) | 1,120 (1K, 2K) / 2,000 (4K) |
| Tokens / input image | — | 1,120 | 1,120 | 1,120 | 560 |
| Positioning | Legacy | Previous gen (512px) | Previous default | **Default** | On request / second attempt |

(Grounding, resolution and token rows: model pages, 2026-12-08 and 2026-12-11.
The object / character / style split of the 14 input images is from Google's
[Gemini API image-generation guide](https://ai.google.dev/gemini-api/docs/image-generation);
the Cloud model pages only state the total of 14. This skill does not use
grounding.)

**Text rendering, Nano Banana 3 vs Pro (2026-12-11, one run per cell).** Four
Korean-text prompts — a phone app card inside a webtoon illustration (1K), a
phone-screen POV photo (1K), a dense recruitment poster (2K), a three-card
infographic (2K). Nano Banana 3 (`--thinking high`) rendered every requested
string correctly in 4 of 4; Pro did in 3 of 4 (the infographic gained
duplicated, partly garbled heading lines). Nano Banana 3 added un-requested
but correctly spelled extras in 3 of 4 (a second sign, an extra sub-line, a
phone mock-up). Four single runs are an observation, not a benchmark — it is
why this skill no longer switches to Pro just because an image has text.

Measured on Nano Banana 3 the same day (one run each, `--thinking high`):

| Call | Wall time | Output tokens | Thinking tokens |
|---|---|---|---|
| 1K text→image | 15–32 s (`medium`: 11–12 s) | 1,120 | 1,700–5,000 (`medium`: ~1,000–1,100, `minimal`: ~730) |
| 2K text→image | 21–36 s | 1,680 | 2,800–4,300 |
| 4K 16:9 (5440×3060, 15.6 MB PNG), streamed | 62 s | 3,780 | 3,383 |
| 8K 1:1 (8192×8192, 96.7 MB PNG), streamed | 56 s | 11,340 | 2,459 |
| Upscale 1K → 2K / 1K → 4K | 13 s / 16 s | 1,680 / 3,780 | 0 |
| Binary-mask edit, 1024×1024 base | 15 s | 1,120 | 1,712 |
| Layer decomposition, 1K → 3 layers | 41 s | 3,360 (3 × 1,120) | 4,462 |
| Layered SVG, 1K 3:4 (3 live text elements, 4 raster layers, 6.8 MB) | 149 s | 9,262 | 13,424 |

## Request shape

```python
from google.genai import types

cfg = types.GenerateContentConfig(
    response_modalities=["IMAGE"],         # add "TEXT" for thinking output
    image_config=types.ImageConfig(
        aspect_ratio="16:9",                # left out in some Nano Banana 3 modes — see below
        image_size="2K",                    # optional; not on legacy
        output_mime_type="image/png",       # or image/jpeg
        output_compression_quality=95,      # JPEG only
        person_generation="allow_adult",    # optional safety knob
    ),
    thinking_config=types.ThinkingConfig(   # optional; not on legacy
        thinking_level="high",              # or "medium" / "minimal" (Pro: high only)
        include_thoughts=True,              # exposes reasoning as TEXT parts AND draft
                                            # images, all marked part.thought=True
    ),
)

resp = client.models.generate_content(
    model="gemini-nano-banana-3",
    contents=["<Subject → Action → Location → Composition → Style prose>"],
    config=cfg,
)
```

### Nano Banana 3 additions (need `google-genai` ≥ 3.8)

```python
# Exact pixels: put WIDTHxHEIGHT in image_size and leave aspect_ratio out (both → HTTP 400).
types.ImageConfig(image_size="1920x1080", output_mime_type="image/png")

# Transparent background → 4-channel RGBA PNG. JPEG + TRANSPARENT → HTTP 400.
types.ImageConfig(aspect_ratio="1:1", background=types.Background.TRANSPARENT,
                  output_mime_type="image/png")

# Upscale: image parts only (any text part → HTTP 400), no aspect_ratio.
types.ImageConfig(task=types.ImageTask.UPSCALE, image_size="4K", output_mime_type="image/png")

# Layered SVG: response parts arrive as [image/svg+xml, image/png preview].
types.ImageConfig(task=types.ImageTask.SVG_LAYERING, aspect_ratio="3:4", image_size="1K")

# Binary-mask edit: tag the image to edit and the mask; send no size or aspect.
base = types.Part(inline_data=types.Blob(data=base_png, mime_type="image/png"),
                  image_metadata=types.ImageMetadata(
                      reference_type=types.ImageReferenceType.BASE_IMAGE))
mask = types.Part(inline_data=types.Blob(data=mask_png, mime_type="image/png"),
                  image_metadata=types.ImageMetadata(
                      reference_type=types.ImageReferenceType.MASK))
contents = [base, mask, "Replace the masked area with a brass floor lamp."]

# 4K / 8K: read as a stream with a long HTTP timeout (Google: ≥ 300 s);
# a unary call can end in HTTP 503.
client = genai.Client(vertexai=True, location="global",
                      http_options=types.HttpOptions(timeout=600_000))
chunks = list(client.models.generate_content_stream(model="gemini-nano-banana-3",
                                                    contents=contents, config=cfg))
```

Layer decomposition has no field: it is triggered by the prompt, with
`background` left unset and PNG output (see `prompting-guide.md` §10).

When the output MIME type is left unset, Nano Banana 3 returns **JPEG** for
opaque images (verified 2026-12-11) — the older models returned PNG. The script
always sends `output_mime_type`, which Nano Banana 3 honours (same day: PNG
requested → PNG returned), so `--format png` stays the effective default.
Google's Nano Banana 3 samples use the newer
`image_output_options=ImageConfigImageOutputOptions(mime_type=…)`; both work.

### Extracting the image bytes

```python
for cand in resp.candidates or []:
    for part in (cand.content.parts if cand.content else []):
        if part.thought:
            continue  # draft image / reasoning text from thinking, not the result
        if part.inline_data and part.inline_data.data:
            with open("out.png", "wb") as f:
                f.write(part.inline_data.data)
        elif part.text:
            print(part.text)
```

With `include_thoughts=True`, a Nano Banana 2.1 call (thinking high) returned
4 parts on 2026-12-08: thought text, **a thought image**, thought text, then
the final image. Without the `part.thought` check, the draft is saved as a
second result.

The SDK's `Part` may also expose `part.as_image()` returning a PIL image —
this skill prefers raw bytes to avoid a Pillow dependency.

## `ImageConfig` fields (verified via SDK introspection)

| Field | Type | Notes |
|---|---|---|
| `aspect_ratio` | `str` | See aspect lists. Leave unset with a custom `image_size`, with `UPSCALE`, and for a Nano Banana 3 edit that should keep the source ratio. When unset on Nano Banana 3 text-to-image, the model picks a ratio from the prompt (16:9 if the prompt gives no hint). |
| `image_size` | `str` | `"512"` / `"1K"` / `"2K"` / `"4K"` / `"8K"` or `"WIDTHxHEIGHT"`. Model-dependent. |
| `background` | `Background` | Nano Banana 3. `AUTO` (default) / `TRANSPARENT` / `OPAQUE`. |
| `task` | `ImageTask` | Nano Banana 3. `UPSCALE` or `SVG_LAYERING`. Unset for ordinary generation and edits. |
| `output_mime_type` | `str` | `"image/png"` (default) or `"image/jpeg"`. |
| `output_compression_quality` | `int` | 0–100, JPEG only. |
| `person_generation` | `str` | `"allow_all"` / `"allow_adult"` / `"dont_allow"`. |
| `prominent_people` | `ProminentPeople` | Safety setting for famous-person likeness. |
| `image_output_options` | `ImageConfigImageOutputOptions` | Reserved for future options. |

## Aspect ratios

Standard 10 (all models): `1:1`, `2:3`, `3:2`, `3:4`, `4:3`, `4:5`,
`5:4`, `9:16`, `16:9`, `21:9`

Nano Banana 3, 2 / 2.1 and Pro (not legacy) — extra 4 ultra-wide / ultra-tall:
`1:4`, `4:1`, `1:8`, `8:1`. Use these for sidebar strips, mobile fullscreen
banners, header ribbons. (Pro at `1:4` + `1K` returned 512×2064 on 2026-12-08.)

Nano Banana 3 preset output pixels (Google's table; confirmed by real calls on
2026-12-11 for 1:1 at 1K and 8K, 16:9 at 2K and 4K, 3:4 at 1K and 2K, and 3:2
and 4:5 at 1K):

| Aspect | 1K | 2K | 4K | 8K |
|---|---|---|---|---|
| `1:1` | 1024×1024 | 2048×2048 | 4096×4096 | 8192×8192 |
| `3:2` / `2:3` | 1248×832 | 2496×1664 | 4992×3328 | 9984×6656 |
| `4:3` / `3:4` | 1152×864 | 2336×1752 | 4672×3504 | 9344×7008 |
| `5:4` / `4:5` | 1120×895 | 2272×1817 | 4544×3634 | 9088×7268 |
| `16:9` / `9:16` | 1344×756 | 2720×1530 | 5440×3060 | 10880×6120 |
| `21:9` | 1493×640 | 3061×1312 | 6122×2624 | 12244×5248 |
| `4:1` / `1:4` | 2048×512 | 4096×1024 | 8192×2048 | 16384×4096 |
| `8:1` / `1:8` | 2816×352 | 5632×704 | 11264×1408 | 22528×2816 |

Custom `WIDTHxHEIGHT` (Nano Banana 3): total area about 512×512 to 2048×2048,
ratio 1:8 to 8:1; billed at the 1K tier up to about 1 MP and the 2K tier above
it. Confirmed by real calls: 512×512, 1200×630 and 1920×1080 return exactly
those pixels; 300×300 and 4096×4096 are refused with
`Unsupported image_size … outside the supported size range`.

## Pricing (gemini-3 series, Agent Platform)

- Billed in tokens. Per-image **token counts** vary by resolution:
  - Nano Banana (2.5 Flash): 1,290 tokens (all resolutions)
  - Nano Banana 2 (3.1 Flash): 747 (512) / 1,120 (1K) / 1,680 (2K) / 2,520 (4K) (+ 1,120 per input image)
  - Nano Banana 2.1 (`gemini-nano-banana-2.1`): 1,120 (1K) / 1,680 (2K) / 3,780 (4K) output tokens (+ 1,120 tokens per input image)
  - Nano Banana 3 (`gemini-nano-banana-3`): 1,120 (1K) / 1,680 (2K) / 3,780 (4K) / 11,340 (8K) output tokens (+ 1,120 per input image). Custom sizes bill at the 1K tier up to about 1 MP, the 2K tier above. Each decomposed layer and each raster layer inside a layered SVG is billed as its own image; the SVG's PNG preview is free. An upscale bills the output tier plus 1,120 per input image and no thinking tokens.
  - Nano Banana Pro (3 Pro): 1,120 (1K, 2K) / 2,000 (4K) (+ 560 per input image)
- Token rate: see the [pricing page](https://cloud.google.com/model-garden/pricing) for the current per-token rate on each model (the official model pages' "Pricing" button points here; the old Vertex AI pricing URL redirects to it).
- Per-image output cost, from the footnotes of the pricing page (Standard,
  global, checked 2026-12-11): Nano Banana 3 **$0.034 (1K) / $0.05 (2K) /
  $0.113 (4K) / $0.34 (8K)**; Nano Banana 2.1 $0.034 (1K) / $0.05 (2K) /
  $0.113 (4K); Pro **$0.134 (1K, 2K) / $0.24 (4K)**; 3.1 Flash $0.045 (512)
  / $0.067 (1K) / $0.101 (2K) / $0.15 (4K).
- **Thinking is billed on top** as text output — $7.50 per 1M tokens on Nano
  Banana 3 and 2.1 (input $1.50 per 1M). At the skill's `--thinking high`
  default Nano Banana 3 used 1,700–5,000 thinking tokens per 1K image on
  2026-12-11, i.e. about $0.013–0.04 extra, so a 1K image came to roughly
  $0.05–0.07 all-in; `medium` used ~1,000–1,100 (≈ $0.008). Pro's thinking was
  ~320–410 tokens per image. A Pro 1K image costs about 2–3× a Nano Banana 3
  1K image at `high`.

For the authoritative rate, run:
```bash
gcloud billing accounts list
# then check the billing-account-specific pricing in Console
```

## Rate limits

Agent Platform quota is per-project, per-model, per-region. Defaults are
generous for Tier-1 projects (dozens of QPM). On `429` / `RESOURCE_EXHAUSTED`,
the script automatically retries 3 times (after 10s, 30s, 60s) before surfacing
the GCP error verbatim.

## Limits & known issues

| Issue | Workaround |
|---|---|
| Editing / multi-reference | Available via `--ref <image>` (nb3/nb2/pro ≤14, legacy 3). Still images only (png/jpg/webp/heic) — animated GIF rejected; identical paths de-duped; total inline payload ≤ 500 MiB (documented input limit, 256 MB per image; ~72 MB tested on 2026-12-08; the old ~20 MB cap is not in this platform's docs). Script builds `contents=[Part.from_bytes(img)…, prompt]`. |
| Nano Banana 3 — sampling parameters | `temperature`, `topP`, `topK`, `seed`, `logprobs`, `responseMimeType`, `responseSchema` → HTTP 400. The script sends none of them. |
| Nano Banana 3 — 4K / 8K payloads | An 8K PNG can reach 80–155 MB (96.7 MB measured). The script streams 4K/8K and sets a 10-minute HTTP timeout. Whether a unary call would have failed was not tested — streaming is Google's stated requirement, not a measured fix. |
| Nano Banana 3 — upscale (`--upscale`) | Targets `2K` (default) / `4K` / `8K` only. 1–14 input images, one output each. Rejects any text prompt, `aspectRatio`, mask metadata. `8K` needs a source over ~2.1 MP or with a long side ≥ 4,096 px — otherwise a bare `400 Request contains an invalid argument` (reproduced 2026-12-11 with a 1024×1024 source); go 2K first, then 8K. |
| Nano Banana 3 — binary mask (`--mask`) | Base and mask must have identical pixel dimensions; base fully opaque; both between ~512×512 and 2K; mask a lossless PNG with at least one white pixel. Output is pinned to the base's dimensions (`4K`/`8K` → 400). Edits stay inside the mask with a soft blended edge: on a 1024×1024 test the mean pixel change was 23.3 inside the mask box and 0.17 outside (0–255 scale). Not combinable with `UPSCALE` / `SVG_LAYERING`. |
| Nano Banana 3 — transparency (`--transparent`) | PNG only. Do not set it for layer decomposition (it makes the background plate transparent too). Google reports higher `IMAGE_SAFETY` / `IMAGE_RECITATION` block rates for transparent output and soft edges on translucent materials. |
| Nano Banana 3 — layered SVG (`--svg`) | Single-turn, unary, takes minutes. `1K`, `2K` (API default) or custom up to 2K; raster layers cap at 2K. Response order is `[image/svg+xml, image/png]`; if the SVG part is missing only the PNG preview comes back. Not combinable with masks, upscale or grounding. The SVG embeds its raster layers as base64 (6.8 MB for a 1K poster) and loads Google Fonts by URL. |
| Nano Banana 3 — multi-turn | Thought signatures from Nano Banana 3 are not compatible with older image models. This skill is single-turn, so it does not apply here. |
| Non-deterministic — same prompt yields different results | Expected. Agent Platform image models do not currently accept a seed for these models |
| Safety filters block a benign prompt | First raise permissiveness with `--safety relaxed` / `off` (sets the 4 IMAGE harm categories looser + `person_generation=allow_all`). If still blocked it's a server-side hard block (real public-figure likeness, etc.) — avoid named living individuals; for likeness work use Pro with character-consistency reference images |
| Models can change behavior between SDK / model versions | This skill pins behavior to verified output paths; if `image_config` API changes, surface the SDK exception verbatim |
| Multi-line CJK text in image may decompose glyphs | Per `prompting-guide.md` §7 — use larger text + double quotes + font name; for critical copy use Nano Banana Pro |
| 4K / 8K latency | About a minute in one run each on Nano Banana 3; set the Bash timeout to 600 s for 4K, 8K, layered SVG and layer decomposition |

## Error codes (Agent Platform gRPC → SDK exceptions)

| Status | Cause | Action |
|---|---|---|
| `UNAUTHENTICATED` | ADC missing/expired | `gcloud auth application-default login` |
| `PERMISSION_DENIED` | Agent Platform API (formerly Vertex AI API, service `aiplatform.googleapis.com`) not enabled, or project missing IAM role `roles/aiplatform.user` | Enable API + grant role |
| `FAILED_PRECONDITION` | Billing not enabled on project | Attach billing account |
| `INVALID_ARGUMENT` | aspect / size not supported, prompt too long, bad enum; on Nano Banana 3 also a custom size out of range, an 8K upscale from a small source, or a mask that does not match its base | Read message; script catches most before the call and adds a hint for the two bare-message cases (8K upscale, mask) |
| `NOT_FOUND` | Wrong location, or the model was retired | Keep `location="global"` — Nano Banana 3, 2.1 and Pro are served only from `global` (`gemini-3.1-flash-image` also from the `us` / `eu` multi-regions); a single region like `us-central1` makes it worse. If `global` fails too, check the lifecycle table above |
| `RESOURCE_EXHAUSTED` | Quota / rate limit | Wait, retry, request quota increase |
| Empty `candidates[0].content.parts` | Safety filter triggered | First retry with `--safety relaxed` / `off`. If still empty → hard block: rephrase (drop named real people, ambiguous anatomy, violence). Do NOT auto-retry the same text under the same safety setting |
| `INTERNAL` / `UNAVAILABLE` | GCP server issue | Retry with backoff (max 3) |

## Post-processing recipes (optional)

Agent Platform returns images at the requested `image_size` reasonably accurately,
unlike older generations. If you still need a precise output size after
download:

```bash
# macOS — sips arg order is HEIGHT WIDTH
sips -z 900 1600 ./hero.png      # → 1600 wide × 900 tall
sips -z 630 1200 ./og-card.png   # → 1200 wide × 630 tall

# Linux — ImageMagick uses WIDTHxHEIGHT
convert in.png -resize 1600x900! out.png
```

`!` in ImageMagick forces exact dimensions, ignoring aspect.
