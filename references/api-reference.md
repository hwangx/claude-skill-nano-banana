# Nano Banana API reference (Gemini Enterprise Agent Platform, formerly Vertex AI)

This skill calls Google's image-generation models on Google Cloud via the
`google-genai` Python SDK. Same client / same auth as `gemini-consult`.

> **Docs moved.** Google folded Vertex AI into
> **Gemini Enterprise Agent Platform** and stopped updating the old Vertex AI docs
> (`cloud.google.com/vertex-ai/...` now shows "Vertex AI documentation is no
> longer being updated"). Only the name and the docs moved: the SDK flag is
> still `vertexai=True`, the API host is still `aiplatform.googleapis.com`, and
> the script needs no change (all model IDs below answered `models.get` on
> 2026-12-08). Read current facts from the new docs:
>
> - Model pages (IDs, aspect ratios, resolutions, token counts, regions):
>   [Nano Banana 2.1](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/nano-banana-2-1) ·
>   [3.1 Flash Image](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-1-flash-image) ·
>   [3 Pro Image](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-pro-image) ·
>   [2.5 Flash Image](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/2-5-flash-image)
> - [Model versions and lifecycle](https://docs.cloud.google.com/gemini/platform/models/model-versions) — retirement dates and replacement models
> - [Thinking levels per model](https://docs.cloud.google.com/gemini/platform/models/capabilities/thinking)
> - [Release notes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/release-notes) — new models and deprecations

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
| `nano-banana-2` (default) | `gemini-nano-banana-2.1` | Nano Banana 2.1 |
| raw ID only (previous default) | `gemini-3.1-flash-image` | Gemini 3.1 Flash |
| `nano-banana-pro` | `gemini-3-pro-image` | Gemini 3 Pro |
| `nano-banana` (legacy) | `gemini-2.5-flash-image` | Gemini 2.5 Flash |

Lifecycle ([model versions page](https://docs.cloud.google.com/gemini/platform/models/model-versions), checked 2026-12-08):

| Model ID | Available until | Replacement |
|---|---|---|
| `gemini-nano-banana-2.1` | Short-availability: until a successor ships and a retirement date is posted (≥ 45 days' notice). None posted yet. | none announced — fall back to `gemini-3.1-flash-image` |
| `gemini-3.1-flash-image` | at least 2027-05-28 | none announced |
| `gemini-3-pro-image` | at least 2027-05-28 | none announced |
| `gemini-2.5-flash-image` | **2027-03-15** (retirement scheduled) | Google names `gemini-3.1-flash-lite-image` (not wired here; use `nano-banana-2`) |

Verify availability (metadata lookup, not billed; a missing ID raises `404 NOT_FOUND`):
```python
for m in ["gemini-nano-banana-2.1", "gemini-3.1-flash-image",
          "gemini-3-pro-image", "gemini-2.5-flash-image"]:
    client.models.get(model=m)
    print("ok", m)
```
(Don't use `client.models.list()` for this: on 2026-12-08 it returned 36
publisher models that **omitted** `gemini-nano-banana-2.1` and
`gemini-2.5-flash-image` (both live) and **included** the retired
`gemini-3.1-flash-image-preview`.)

## Capability matrix

| | Nano Banana | Nano Banana 2 (`gemini-3.1-flash-image`) | **Nano Banana 2.1 (`gemini-nano-banana-2.1`, default)** | Nano Banana Pro |
|---|---|---|---|---|
| Resolution | 1024 fixed | 512 / 1K / 2K / **4K** | 1K / 2K / **4K** | 1K / 2K / **4K** |
| Aspects | 10 standard | **14** (extras: 1:4, 4:1, 1:8, 8:1) | **14** (extras + 2K/4K tiling fix) | **14** (1:4 verified 2026-12-08) |
| Text rendering | Good | Advanced | **Improved** | **Excellent** |
| Multi-image input | up to 3 | up to 14 (10 obj + 4 char) | up to 14 (10 obj + 4 char) | up to 14 (6 obj + 5 char + 3 style) |
| Character consistency | OK | Strong | **Strong+** | **Best** |
| Thinking / reasoning | — | minimal (default), high | **high (skill default)**, minimal, medium (API default) | **high (default)** |
| Google Search grounding | ❌ | Web | Web + Image search | Web |

(Grounding and resolution rows: Agent Platform model pages, 2026-12-08. The
object / character / style split of the 14 input images is from Google's
[Gemini API image-generation guide](https://ai.google.dev/gemini-api/docs/image-generation);
the Agent Platform pages only state the total of 14. This skill does not use
grounding.)
| Tokens / image (Agent Platform) | 1,290 | 747 (512) / 1,120 (1K) / 1,680 (2K) / 2,520 (4K) | 1,120 (1K) / 1,680 (2K) / 3,780 (4K) | 1,120 (1K, 2K) / 2,000 (4K) |
| Tokens / input image | — | 1,120 | 1,120 | 560 |
| Positioning | Legacy | Previous gen (512px) | **Speed + scale (default)** | Professional |

## Request shape

```python
from google.genai import types

cfg = types.GenerateContentConfig(
    response_modalities=["IMAGE"],         # add "TEXT" for thinking output
    image_config=types.ImageConfig(
        aspect_ratio="16:9",                # required
        image_size="2K",                    # optional, nb2/pro only
        output_mime_type="image/png",       # or image/jpeg
        output_compression_quality=95,      # JPEG only
        person_generation="allow_adult",    # optional safety knob
    ),
    thinking_config=types.ThinkingConfig(   # optional, nb2/pro only
        thinking_level="high",              # or "minimal"
        include_thoughts=True,              # exposes reasoning as TEXT parts AND draft
                                            # images, all marked part.thought=True
    ),
)

resp = client.models.generate_content(
    model="gemini-nano-banana-2.1",
    contents=["<Subject → Action → Location → Composition → Style prose>"],
    config=cfg,
)
```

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
| `aspect_ratio` | `str` | Required for image output. See aspect lists. |
| `image_size` | `str` | `"512"` / `"1K"` / `"2K"` / `"4K"`. Model-dependent. |
| `output_mime_type` | `str` | `"image/png"` (default) or `"image/jpeg"`. |
| `output_compression_quality` | `int` | 0–100, JPEG only. |
| `person_generation` | `str` | `"allow_all"` / `"allow_adult"` / `"dont_allow"`. |
| `prominent_people` | `ProminentPeople` | Safety setting for famous-person likeness. |
| `image_output_options` | `ImageConfigImageOutputOptions` | Reserved for future options. |

## Aspect ratios

Standard 10 (all models): `1:1`, `2:3`, `3:2`, `3:4`, `4:3`, `4:5`,
`5:4`, `9:16`, `16:9`, `21:9`

Nano Banana 2 / 2.1 and Pro (not legacy) — extra 4 ultra-wide / ultra-tall:
`1:4`, `4:1`, `1:8`, `8:1`. Use these for sidebar strips, mobile fullscreen
banners, header ribbons. (Pro at `1:4` + `1K` returned 512×2064 on 2026-12-08.)

## Pricing (gemini-3 series, Agent Platform)

- Billed in tokens. Per-image **token counts** vary by resolution:
  - Nano Banana (2.5 Flash): 1,290 tokens (all resolutions)
  - Nano Banana 2 (3.1 Flash): 747 (512) / 1,120 (1K) / 1,680 (2K) / 2,520 (4K) (+ 1,120 per input image)
  - Nano Banana 2.1 (`gemini-nano-banana-2.1`): 1,120 (1K) / 1,680 (2K) / 3,780 (4K) output tokens (+ 1,120 tokens per input image)
  - Nano Banana Pro (3 Pro): 1,120 (1K, 2K) / 2,000 (4K) (+ 560 per input image)
- Token rate: see the [pricing page](https://cloud.google.com/model-garden/pricing) for the current per-token rate on each model (the official model pages' "Pricing" button points here; the old Vertex AI pricing URL redirects to it).
- Per-image output cost, from the footnotes of the pricing page (Standard,
  global, checked 2026-12-08): Nano Banana 2.1 **$0.034 (1K) / $0.05 (2K) /
  $0.113 (4K)**; Pro **$0.134 (1K, 2K) / $0.24 (4K)**; 3.1 Flash $0.045 (512)
  / $0.067 (1K) / $0.101 (2K) / $0.15 (4K). Input tokens (prompt, refs) and
  thinking text (Pro 1K measured ~150 tokens) add a little on top. A Pro 1K
  image costs about four Nano Banana 2.1 1K images.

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
| Editing / multi-reference | Available via `--ref <image>` (nb2/pro ≤14, legacy 3). Still images only (png/jpg/webp/heic) — animated GIF rejected; identical paths de-duped; total inline payload ≤ 500 MiB (documented input limit, 256 MB per image; ~72 MB tested on 2026-12-08; the old ~20 MB cap is not in this platform's docs). Script builds `contents=[Part.from_bytes(img)…, prompt]`. Best on Nano Banana Pro. |
| Non-deterministic — same prompt yields different results | Expected. Agent Platform image models do not currently accept a seed for these models |
| Safety filters block a benign prompt | First raise permissiveness with `--safety relaxed` / `off` (sets the 4 IMAGE harm categories looser + `person_generation=allow_all`). If still blocked it's a server-side hard block (real public-figure likeness, etc.) — avoid named living individuals; for likeness work use Pro with character-consistency reference images |
| Models can change behavior between SDK / model versions | This skill pins behavior to verified output paths; if `image_config` API changes, surface the SDK exception verbatim |
| Multi-line CJK text in image may decompose glyphs | Per `prompting-guide.md` §7 — use larger text + double quotes + font name; for critical copy use Nano Banana Pro |
| 4K + thinking=high latency | Can exceed 60s; bump Bash timeout to 240s+ |

## Error codes (Agent Platform gRPC → SDK exceptions)

| Status | Cause | Action |
|---|---|---|
| `UNAUTHENTICATED` | ADC missing/expired | `gcloud auth application-default login` |
| `PERMISSION_DENIED` | Agent Platform API (formerly Vertex AI API, service `aiplatform.googleapis.com`) not enabled, or project missing IAM role `roles/aiplatform.user` | Enable API + grant role |
| `FAILED_PRECONDITION` | Billing not enabled on project | Attach billing account |
| `INVALID_ARGUMENT` | aspect / size not supported, prompt too long, bad enum | Read message; script catches most before the call |
| `NOT_FOUND` | Wrong location, or the model was retired | Keep `location="global"` — Nano Banana 2.1 and Pro are served only from `global` (`gemini-3.1-flash-image` also from the `us` / `eu` multi-regions); a single region like `us-central1` makes it worse. If `global` fails too, check the lifecycle table above |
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
