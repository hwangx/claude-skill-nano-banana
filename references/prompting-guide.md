# Nano Banana Prompting Guide

Read this before composing prompts — especially for complex images, images containing text, or batches that need stylistic consistency. This guide is tuned to **Google's Nano Banana models** (Gemini image models). It deliberately drops OpenAI/gpt-image-2 lore that is unnecessary on Gemini.

Sources for §1–§9, all read in the original on 2026-12-11: Google's [image generation best practices](https://docs.cloud.google.com/gemini/platform/models/capabilities/gemini-image-generation-best-practices) ("Prompt design fundamentals"), the [limitations](https://docs.cloud.google.com/gemini/platform/models/capabilities/gemini-image-generation-limitations) page, Google Cloud's ["The ultimate Nano Banana 3 prompting guide"](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-nano-banana) (2026-12-09) and its [March 2026 predecessor](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-nano-banana-2026) for Nano Banana 2 and Pro. Lines marked *(rule of thumb)* have no Google source. "Tested" means a small generation comparison on 2026-12-11 — a few images, an observation rather than a statistic.

> Image editing & multi-reference input are available via the `--ref <image>` flag (repeatable, up to 14). The change-X / preserve-Y patterns in §4 are what you write in the prompt when editing.

## Table of contents

1. Five-part prompt structure (Google-native)
2. Opening the prompt
3. Text rendering
4. Editing (change-X / preserve-Y pattern)
5. Size & aspect
6. Anti-patterns
7. Multilingual (non-Latin scripts)
8. Camera, lens & film-stock control
9. Before/After examples
10. Nano Banana 3 tasks: transparent images, layers, layered SVG, masks

---

## 1. Five-part prompt structure (Google-native)

Google's official Nano Banana structure. Write it as **flowing prose**, not a keyword list — the model reads it as a semantic structure and reasons about relationships before generating.

| Slot | What goes here | Example |
|---|---|---|
| **1. Subject** | The main figure or object, specific | "A stoic robot barista with glowing blue optics" |
| **2. Action** | What is happening / the pose | "carefully brewing a single cup of pour-over coffee" |
| **3. Location/context** | Where the scene takes place | "in a cozy, futuristic café on Mars at golden hour" |
| **4. Composition** | How the shot is framed | "medium close-up, slightly low angle, shallow depth of field" |
| **5. Style** | Overall aesthetic, medium, color, film stock | "cinematic 3D-animation look, warm teal-and-amber grade, soft volumetric light" |

> Google's verbatim example: *"[Subject] A striking fashion model wearing a tailored brown dress… [Action] Posing with a confident, statuesque stance… [Location] A seamless, deep cherry red studio backdrop… [Composition] Medium-full shot, center-framed… [Style] Fashion magazine editorial, shot on medium-format analog film, pronounced grain, high saturation, cinematic lighting."*

**Two things that sit outside the five slots:**
- **Purpose goes into the prose.** Say what the image is for — *"a minimalist skincare wordmark logo for frosted glass packaging"* beats *"a logo"* (Google: purpose lets the model align composition and style). Output size and aspect are still set by the CLI flags (`--aspect`, `--size`), not by prose.
- **No "Constraints" list.** Describe the scene positively (see §6): a *"clean, empty studio backdrop"*, not *"no clutter"*. Short negatives are for clean exclusions and removals only.

**Complex scenes: build back to front.** Background first, midground next, foreground subjects last — *"First, a serene, misty forest at dawn. Then, in the foreground, a moss-covered ancient stone altar. Finally, a single glowing sword on top of the altar."*

## 2. Opening the prompt

There is no required first word. Google's March 2026 guide (Nano Banana 2 and Pro) said to start with a strong verb; its Nano Banana 3 guide and the current docs no longer say so, and their examples open either way:

- with a verb — `Illustrate…`, `Photograph…`, `Create…`; for edits `Change…`, `Replace…`, `Extract…`
- with the subject — `A matte ceramic espresso cup with a thin gold rim, steam rising from fresh crema…`

What the current docs do ask for:

- **Photographic images: put camera and lighting cues first** — "85mm studio portrait", "top-down flat lay", "soft window sidelight", "low-angle perspective".
- **Say what the image is for** (§1).
- **With `--svg` or `--include-thoughts`** the script also requests text output, so open with an explicit request for an image ("Create a layered event poster…"); otherwise the model may answer in text only. Ordinary calls request an image only, so this does not arise.

Not tested for this skill: a difference between openings, if there is one, is too small to see in a handful of images.

## 3. Text rendering

Nano Banana models render sharp, legible text, Korean included (Google lists ko-KR among the best-supported languages). They do not need the workarounds older image models required.

**Rules**:
- **Wrap literal strings in double quotes**: `the headline reads "URBAN EXPLORER"`
- **Name the font explicitly** — by class or actual name: `bold white sans-serif`, `Century Gothic`, `elegant brush-script font`, `heavy blocky Impact font`
- **State placement & size**: `centered`, `top-left at 8% padding`, `~80px equivalent`
- **For dense or tiny text → `--size 2K` on Nano Banana 3** with the default `--thinking high` (Google's own guidance for dense typography). If a string still comes out wrong after one retry, try Nano Banana Pro.
- **Font from a specimen**: instead of a name you can pass an image of the typeface with `--ref` and ask to match it — *"re-set only the headline in image 1 to match the heavy slab-serif specimen in image 2, keeping height, colour and lighting identical."* For proprietary fonts the model falls back to the closest visual match.
- **Stop text you did not ask for.** Nano Banana 3 adds plausible extras — a second sign, a clock on a phone screen, filler copy on small panels (Google: leaving small text unspecified "invites filler copy"). Quote every string that should appear, then add: *"Text appears only in the places named above; every other surface, sign and screen area is plain and blank."* Tested on two scenes, two runs each: extras in 0 of 4 images with that sentence, 2 of 4 with Google's shorter *"No other text."*, 3 of 4 with neither. Still read the result. For an image that should carry **no text at all**, that sentence has nothing to point at; write *"The image contains no text or lettering; signs, screens and packaging are plain shapes."* instead (not tested).
- **Text-first hack** (Google-recommended): for tricky copy, first have the model draft the text in conversation, then ask it to render an image containing that exact text.

**Not needed:**
- **Letter-by-letter spelling** (`N-o-t-a-b-l-e`), `EXACT TEXT verbatim` markers and `no duplicate text` boilerplate — workarounds for older image models. Google's guidance does not mention them; quotes plus a font description are enough. (Whether they actively harm the result is neither sourced nor tested.)

**Example — product label text**:
```
Render three lines of text on the label: the word "GLOW" in a flowing elegant
brush-script font (top), "10% OFF" in a heavy blocky Impact font (middle), and
"Your First Order" in a thin minimalist Century Gothic font (bottom).
```

## 4. Editing (change-X / preserve-Y pattern)

> Available via `--ref <image>`. Pass the source image with `--ref` and write the change-X / preserve-Y prompt below. On Nano Banana 3 leave `--aspect` off so the result keeps the source image's ratio (set it only when the edit is a new composition). A source larger than about 1 megapixel comes back reduced unless a size is set — `SKILL.md` Workflow 5 says how to keep it (exact pixels such as `--size 1920x1080` work together with `--ref`).

**Rules**:
1. **Name each change precisely, one target per change**: "change only the background color to deep navy". Several such changes can share one prompt (rule 4).
2. **List the preserve set explicitly**: "preserve: face, pose, lighting direction, framing, all text content, geometry"
3. **Repeat the preserve list every iteration** to fight drift.
4. **How many changes per pass:**
   - **Nano Banana 3** — several changes in one prompt work when each is named and a keep-clause follows. Tested: a four-change edit (jacket colour, coffee cup → glass of juice, added wristwatch, wall colour) applied all four and kept the face, pose and framing in 2 of 2 runs.
   - **Chains of edits** — Google: one change per turn, each ending with the keep-clause; branch variants from the sharpest master in 1–2 hops rather than long chains, and upscale last. Here every `--ref` call starts from the file you pass, so go back to the original rather than editing an edit of an edit.
   - **Nano Banana Pro: 3–4 changes; Nano Banana 2 / legacy: 1–2** *(rule of thumb)*.
5. **Point at one unambiguous element** — by position ("the pendant lamp on the left"), by reference number ("image 2"), or by a mark drawn on the picture. Nano Banana 3 reads circles, boxes and arrows: draw them in any image editor, pass the marked image with `--ref`, and say what each mark means and that the marks must go — *"Replace the object circled in red with a sculpted brass floor lamp, remove the red circle completely, and blend soft warm floor shadows naturally."* (Google's documented workflow; not tested for this skill.)
6. **End with "Change nothing else."**

**Several references**: give each image a role by number, and say what *not* to take from it — *"use image 1 for the character only, not its background or lighting; image 2 for the colour palette."*

**Keeping a character across scenes**: pass the character image with `--ref`, write *"the same woman from image 1, with the same face, hairstyle and art style, now …"*, and close with a keep-clause naming the features (face, hair colour and length, glasses, a mole, the art style). Tested with one illustrated and one photoreal character, two new scenes each: Nano Banana 3 and Pro both kept the character in 4 of 4; Pro followed a requested camera angle more closely in one scene.

**Bad**: `Make this better and more professional looking`

**Good**:
```
Change only the sky from overcast to clear blue with soft cumulus clouds.
Preserve everything else identically: the woman's face, pose, beige sweater,
the painting on the wall, marble floor, lighting on her skin (still soft
afternoon side-light from camera-left), camera angle, framing. Match cloud
lighting to existing skin lighting direction.
```

## 5. Size & aspect

Set via CLI flags, not prose. Full detail in [`api-reference.md`](api-reference.md).

| Parameter | Values | Note |
|---|---|---|
| `--aspect` | 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9 (+ 1:4, 4:1, 1:8, 8:1 on NB3, NB2 and Pro) | Pick from the requested Composition/Location |
| `--size` | `1K`, `2K`, `4K`; `8K` and exact pixels `WIDTHxHEIGHT` on NB3 only; `512` only on raw `gemini-3.1-flash-image`; legacy fixed 1024 | Resolution, not a "quality" enum |
| `--format` | png (default), jpeg | Line art/icons → png; photos → jpeg |
| Background | opaque by default | `--transparent` on NB3 returns a PNG with an alpha channel (§10); other models return opaque images only |

There is **no `quality: low/medium/high` parameter** on Nano Banana (that was a gpt-image-2 concept). Detail/effort is governed by `image_size` and, on NB3/NB2/Pro, by thinking level.

Recommended final sizes by use case (on NB3 ask for the exact pixels; on other models set aspect+size and resize locally):
- **App icon**: `--size 512x512` on NB3 (add `--transparent` for a cut-out icon) — or `1K` square → resize to 512×512
- **OG / social card**: `--size 1200x630` on NB3 — or `1K`–`2K` at `16:9` → resize to 1200×630
- **Blog header**: `2K` at `16:9`
- **Mobile portrait illustration**: `1K`–`2K` at `3:4` or `9:16`

## 6. Anti-patterns

| Anti-pattern | Why it fails | Use instead |
|---|---|---|
| **Negating scene content** (`no cars`, `no people`, `no clutter`) | A described scene works better than a described absence (Google: "describe what you want, not what you don't") | **Positive framing**: `an empty, deserted cobblestone street at dawn`, `clean empty backdrop` |
| **Long "no X, no Y, no Z" lists** | Not how Google prompts this model; a good scene description already implies them | At most a short clean exclusion (`no logos, no watermarks`, `No other text.`) or a removal in an edit (`remove the mug`). For stray text, the "text appears only…" sentence in §3 did better in a small test |
| **Empty adjectives** (`stunning, masterpiece, cinematic, 8K, ultra-realistic`) | The model can't map them to pixels → generic "AI slop" | Concrete details: `overcast daylight, brushed aluminum, visible surface wear` |
| **Keyword soup** (`a cat, cute, soft, fluffy, big eyes, pink ribbon`) | Word relationships are lost | Natural sentence describing the scene |
| **Vague materials** (`a suit jacket`, `armor`) | Under-specified texture | Specific material: `navy blue tweed`, `ornate elven plate etched with silver leaf` |
| **Long chains of edits on edits** | Quality softens with every hop | Branch from the original in 1–2 hops; several named changes in one pass are fine on NB3 (§4); upscale last |

## 7. Multilingual (non-Latin scripts)

Nano Banana renders CJK/Arabic/Devanagari far better than older models, but small or complex non-Latin text can still wobble.

**Tips**:
- **Write-and-translate pattern** (Google-recommended): write the prompt in any language and specify the target language for the in-image text — e.g. *"…then render the label text in Korean and Arabic."* For product terms and brand copy, quote the translated strings yourself rather than leaving the translation to the model.
- Wrap the literal text in **double quotes** and name a typeface for that script: *"in a humanist sans-serif designed for Hangul."*
- **Small glyphs break first.** In the 2026-12-11 runs a small background sign reading "정류장" came out garbled in 1 of 6 images at 1K while every larger string was correct. Make important text large in the frame, or use `--size 2K`.
- For mission-critical copy, generate at **`--size 2K`**, read every string in the result, and use the text-first hack (§3). If Nano Banana 3 keeps breaking a string, try **Nano Banana Pro**.

## 8. Camera, lens & film-stock control

Nano Banana has strong latent associations with **real camera hardware and film stocks** — naming them is one of the highest-leverage Style controls (more effective than abstract adjectives).

| Want this vibe | Name this |
|---|---|
| Immersive, wide, slightly distorted action | `shot on a GoPro` |
| Authentic, warm, filmic color | `shot on a Fujifilm camera` |
| Raw, nostalgic, harsh-flash snapshot | `shot on a cheap disposable camera` |
| Shallow focus, subject isolation | `low-angle shot, shallow depth of field (f/1.8)` |
| Vast scale | `wide-angle lens` |
| Intricate close detail | `macro lens` |
| Nostalgic grain | `as if on 1980s color film, slightly grainy` |
| Modern moody | `cinematic color grading, muted teal tones` |

Also direct the **lighting** like a cinematographer: `three-point softbox setup`, `chiaroscuro high-contrast`, `golden-hour backlighting with long shadows`.

**For realism, add imperfect texture and a short avoid list** (Google's Nano Banana 3 guide): *"Shot on a medium-format 6x7 film camera, 105mm lens, warm 400-speed color negative film, natural window light. Visible skin pores, natural fabric weave, and creases. Avoid: airbrushed skin, HDR, CGI sheen, stock-photo posing."* This is one of the places a short negative belongs (§6).

## 9. Before/After examples

All examples use the Google-native structure (Subject → Action → Location → Composition → Style), say what the image is for, and describe the scene **positively** (no "no X, no Y" lists).

### Example 1 — Generic icon

**Bad**:
```
make an icon of a seedling, cute, simple
```

**Good**:
```
Illustrate a minimalist line-art icon of a single seedling with two leaves
growing from a flat horizon. Clean monochrome vector style, a single 2px
black stroke on a pure white background, centered with generous padding.
App-icon aesthetic for an indie note-taking app.
```
(Set `--size 512x512` on Nano Banana 3 for a 512 px icon — or `--aspect 1:1 --size 1K` on other models, then resize. Note: no "no shadows/no watermark/no border" list — the positive style description already implies a clean flat icon.)

### Example 2 — OG image with text

**Bad**:
```
make me an OG image for my SaaS, modern and clean
```

**Good**:
```
Create an Open Graph card for a note-taking app called "Notable". On the
left half, the headline "Notable" in a bold sans-serif, dark navy (#0A1F3D)
on white, top-left at 8% padding, ~80px equivalent; beneath it the subhead
"fast notes for fast minds" at ~32px in medium gray. On the right half, a
soft radial gradient from pale blue (#E8F2FF) to white, with a faint
line-art seedling silhouette near the center-right.
```
(Set `--size 1200x630` on Nano Banana 3, or `--aspect 16:9` on other models. Quotes + font + placement carry the text. If a stray extra line shows up, append the "Text appears only in the places named above…" sentence from §3.)

### Example 3 — Photo composition (edit with `--ref`)

**Bad**:
```
add a person to this photo
```

**Good**:
```
Add a man in his 40s wearing a charcoal coat to the scene, standing on the
sidewalk camera-left, 3m from the camera, gazing at the building entrance.
Preserve everything else identically: the building facade, all signage and
text, the parked cars, overcast lighting from camera-right, wet pavement
reflections, framing, and camera angle. Match his lighting (soft overcast,
slight rim from camera-right) and shadow direction (camera-left, short
mid-afternoon shadow) to the existing scene.
```

## 10. Nano Banana 3 tasks: transparent images, layers, layered SVG, masks

These need `--model nano-banana-3` (the default). Flags are in `SKILL.md`; this
section is about the words in the prompt. Source: Google's
[image generation best practices](https://docs.cloud.google.com/gemini/platform/models/capabilities/gemini-image-generation-best-practices)
and the capability guides linked from `api-reference.md`, checked 2026-12-11.

### Transparent background (`--transparent`)

- Describe the subject alone: `isolated subject`, `studio product cutout`.
- **Never name a backdrop** — not `white background`, `solid background` or
  `checkerboard`, not even as "no white background". Naming it makes the model
  paint it behind the subject.
- Translucent materials (glass, smoke, water) get soft, uneven edges; say so
  when the user expects a clean cut.

```
Illustrate an isometric glazed ceramic bonsai pot with a small pine tree,
studio lighting, isolated subject, clean flat vector illustration style.
```

To cut a subject out of an existing image, add `--ref photo.jpg` and write:
`Extract only the emerald velvet armchair onto a transparent background,
preserving its exact scale, angle, and position.`

### Layer decomposition (prompt only — no flag, and no `--transparent`)

Ask for the layers in back-to-front order and **name each foreground subject**;
named subjects give a predictable layer count and tighter alignment. Keep the
default `--thinking high`. `--transparent` here would make the background plate
transparent too.

```
Decompose this scene into separate raster layers in back-to-front order:
first return one opaque inpainted background plate with the foreground
subjects removed, then return each foreground subject as its own separate
image with a transparent background, preserving canvas alignment. Keep each
subject's cast shadow on its own layer. Separate into background, folded
linen napkin, and red teapot.
```

Files come back as `<name>_1.png` (background, opaque) then one RGBA PNG per
subject, all the same pixel size so they stack without moving.

### Layered SVG with editable text (`--svg`)

- Ask for the three kinds of layer by name: **an inpainted background, movable
  foreground object layers, and live editable text**. Without that the model
  may flatten everything into one plate.
- **Quote every string verbatim** — headline, subheadline, labels, date badge.
- **Name Google Fonts** for typefaces so the text renders consistently across
  viewers (the SVG loads them by URL).
- For photographic scenes where lighting and blending matter more than
  editable text, use layer decomposition instead.

```
Create a layered event poster with an inpainted background, movable
foreground object layers, and live editable text using Google Fonts.
Headline: "WINTER JOB FAIR 2026". Subheadline: "Find your next part-time
job". Include a geometric snowy city illustration and a date badge reading
"DECEMBER 20".
```

Use only the strings the user gave; do not invent a subheadline or a date to
fill the layout.

To convert an existing poster or banner, add `--ref poster.png` and open with
"Convert this graphic into an editable layered SVG with an inpainted
background, movable foreground object layers, and live editable text", then
quote each string with its role. The source must be PNG, JPEG or WebP (convert
a HEIC first), and `--aspect` is left off. For Hangul name a Google Font that
has it, such as Noto Sans KR. Treat the result as a rebuild of the layout, not
a pixel-exact trace: a proprietary typeface is replaced by the closest match.

### Binary mask edit (`--mask`)

- Write what goes **into** the white area: `Replace the masked area with a
  small white ceramic cup of green tea on a round wooden coaster, matching the
  flat vector illustration style and lighting.`
- Make the mask a little larger than the object so it covers the cast shadow
  and any reflection — shadows outside the mask are not redrawn.
- With extra `--ref` images, the first one is the image being edited; refer to
  the others as "image 2", "image 3".

### Upscale (`--upscale`)

No prompt at all — the API rejects any text. To change the picture and enlarge
it, edit first, then upscale the result.

### Exact colours

Nano Banana 3 follows HEX codes written in the prompt: `a cobalt-blue (#1B4F9C)
ceramic vase`, `a solid blue (#3182F6) rounded button`. Use a code only when
the user or a `DESIGN.md` supplied it, or asked for an exact brand shade; for a
plain colour word ("a blue button") keep the word rather than inventing a code.
