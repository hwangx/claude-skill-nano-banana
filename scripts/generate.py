#!/usr/bin/env python3
"""Generate images with Google's Nano Banana family via the google-genai SDK on
Gemini Enterprise Agent Platform (formerly Vertex AI; the SDK flag is still vertexai=True).

Models (aliases → real IDs):
  nano-banana-3   → gemini-nano-banana-3     (default — up to 8K, custom WxH, transparent
                                              PNG, upscale, binary-mask edit, layered SVG)
  nano-banana-2   → gemini-nano-banana-2.1   (previous default, up to 4K)
  nano-banana-pro → gemini-3-pro-image       (text rendering, thinking, professional)
  nano-banana     → gemini-2.5-flash-image   (legacy, fixed 1024; Google retires it 2027-03-15)
  (old *-preview IDs retired 2026-07-17; aliases map to these GA endpoints.
   gemini-3.1-flash-image stays reachable by its raw ID.)

Offline tests (no API call, nothing billed):
  scripts/run.sh -m unittest discover -s tests -v

Auth: ADC via `gcloud auth application-default login`.
Project: GOOGLE_CLOUD_PROJECT env var or quota_project_id in ADC.
"""

from __future__ import annotations

import argparse
import dataclasses
import mimetypes
import os
import pathlib
import re
import sys
import time

from google import genai
from google.genai import types


MODEL_ALIASES = {
    # Default — Nano Banana 3 (GA 2026-12-08)
    "nano-banana-3": "gemini-nano-banana-3",
    "banana-3": "gemini-nano-banana-3",
    "3": "gemini-nano-banana-3",
    # Previous default — Nano Banana 2.1
    "nano-banana-2": "gemini-nano-banana-2.1",
    "nano-banana-2.1": "gemini-nano-banana-2.1",
    "banana-2": "gemini-nano-banana-2.1",
    "banana-2.1": "gemini-nano-banana-2.1",
    "2": "gemini-nano-banana-2.1",
    "2.1": "gemini-nano-banana-2.1",
    "flash": "gemini-nano-banana-2.1",
    # Pro — GA endpoint
    "nano-banana-pro": "gemini-3-pro-image",
    "banana-pro": "gemini-3-pro-image",
    "pro": "gemini-3-pro-image",
    # Legacy
    "nano-banana": "gemini-2.5-flash-image",
    "nano-banana-1": "gemini-2.5-flash-image",
    "banana-1": "gemini-2.5-flash-image",
    "1": "gemini-2.5-flash-image",
    # Backward-compat: old preview IDs transparently map to their GA successors.
    "gemini-3.1-flash-image-preview": "gemini-3.1-flash-image",
    "gemini-3-pro-image-preview": "gemini-3-pro-image",
}

# Capability matrix per resolved model id.
MODEL_CAPS = {
    "gemini-nano-banana-3": {
        "sizes": {"1K", "2K", "4K", "8K"},
        "aspects": {"1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4",
                    "9:16", "16:9", "21:9", "1:4", "4:1", "1:8", "8:1"},
        "thinking": True,
        "thinking_levels": {"minimal", "medium", "high"},
        "thinking_default": "high",  # API default is medium; the skill keeps its high default
        "max_refs": 14,
        # Nano Banana 3 only: custom WIDTHxHEIGHT sizes, --transparent, --upscale,
        # --mask, --svg, streamed 4K/8K, and edits that keep the source aspect ratio.
        "nb3_features": True,
    },
    "gemini-nano-banana-2.1": {
        "sizes": {"1K", "2K", "4K"},
        "aspects": {"1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4",
                    "9:16", "16:9", "21:9", "1:4", "4:1", "1:8", "8:1"},
        "thinking": True,
        "thinking_levels": {"minimal", "medium", "high"},
        "thinking_default": "high",
        "max_refs": 14,
    },
    "gemini-3.1-flash-image": {
        "sizes": {"512", "1K", "2K", "4K"},
        "aspects": {"1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4",
                    "9:16", "16:9", "21:9", "1:4", "4:1", "1:8", "8:1"},
        "thinking": True,
        "thinking_levels": {"minimal", "high"},
        "thinking_default": "minimal",
        "max_refs": 14,
    },
    "gemini-3-pro-image": {
        "sizes": {"1K", "2K", "4K"},
        # 14 per the official model page (checked 2026-12-08); 1:4 verified by a real call.
        "aspects": {"1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4",
                    "9:16", "16:9", "21:9", "1:4", "4:1", "1:8", "8:1"},
        "thinking": True,
        "thinking_levels": {"high"},
        "thinking_default": "high",
        "max_refs": 14,
    },
    "gemini-2.5-flash-image": {
        "sizes": set(),  # fixed 1024
        "aspects": {"1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4",
                    "9:16", "16:9", "21:9"},
        "thinking": False,
        "thinking_levels": set(),
        "thinking_default": None,
        "max_refs": 3,  # legacy: up to 3 reference images
    },
}

# Total --ref payload guard. The old ~20 MB cap is not in this platform's docs;
# the Agent Platform (formerly Vertex AI) model pages document a 500 MiB input
# size limit (256 MB per inline part). A real call with ~72 MB of --ref images
# succeeded on 2026-12-08; above that only the docs vouch, and the API's own
# error is shown if it refuses.
MAX_INLINE_BYTES = 500 * 1024 * 1024  # 500 MiB

# Waits between retries when the API answers 429. gemini-nano-banana-2.1 returned
# bursts of 429s during initial testing, then none on a later spaced run.
RETRY_DELAYS_429 = (10, 30, 60)

# Custom pixel dimensions for --size on Nano Banana 3, e.g. 1920x1080. The API
# enforces the bounds (about 512x512 to 2048x2048 in area, ratio 1:8 to 8:1).
CUSTOM_SIZE_RE = re.compile(r"^[1-9]\d*x[1-9]\d*$")

# Nano Banana 3 outputs at these sizes are read as a stream: Google's docs warn
# that a unary generateContent call can time out (HTTP 503) on 4K/8K payloads.
STREAMED_SIZES = {"4K", "8K"}

# HTTP client timeout. Google asks for at least 300 s on 8K, layered SVG and
# multi-layer responses.
HTTP_TIMEOUT_MS = 600_000


def is_capacity_error(e: Exception) -> bool:
    text = str(e)
    return "429" in text or "RESOURCE_EXHAUSTED" in text


def resolve_model(arg: str) -> str:
    """Map a CLI alias to a real model ID; pass through unknown values."""
    return MODEL_ALIASES.get(arg, arg)


def ext_from_mime(mime: str, fallback: str = "png") -> str:
    if not mime:
        return fallback
    guess = mimetypes.guess_extension(mime)
    if not guess:
        return fallback
    return guess.lstrip(".").lower()


# Image MIME types Gemini accepts as static input (for editing / multi-reference).
# Animated formats (gif) are intentionally excluded — only the first frame would
# be used and behavior is unreliable; convert to a still image first.
INPUT_IMAGE_MIMES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".heic": "image/heic", ".heif": "image/heif",
}


def load_ref_parts(ref_paths: list[str], max_refs: int, model: str) -> list:
    """Load reference/source images as google-genai Parts for editing / multi-image input.

    De-dupes identical paths, enforces the model's reference-image cap, validates
    image type, and guards the total inline payload against the documented input limit.
    """
    # Dedup identical paths (preserve order); a repeated image wastes payload and confuses the model.
    seen: set[str] = set()
    unique: list[str] = []
    for raw in ref_paths:
        key = str(pathlib.Path(raw).expanduser())
        if key in seen:
            print(f"  (skipping duplicate --ref: {raw})", file=sys.stderr)
            continue
        seen.add(key)
        unique.append(raw)

    if len(unique) > max_refs:
        sys.exit(
            f"ERROR: {len(unique)} --ref images, but model {model} supports at most {max_refs}. "
            f"Use fewer, or switch to nano-banana-2 / nano-banana-pro (14)."
        )

    parts = []
    total_bytes = 0
    for raw in unique:
        path = pathlib.Path(raw).expanduser()
        if not path.is_file():
            sys.exit(f"ERROR: --ref image not found: {path}")
        mime = INPUT_IMAGE_MIMES.get(path.suffix.lower())
        if not mime:
            guessed, _ = mimetypes.guess_type(str(path))
            # Only accept guessed types we actually support as still images.
            mime = guessed if guessed in INPUT_IMAGE_MIMES.values() else None
        if not mime:
            sys.exit(
                f"ERROR: --ref {path} is not a supported still image. "
                f"Supported extensions: {', '.join(sorted(INPUT_IMAGE_MIMES))} "
                f"(animated GIF not supported — convert to PNG/JPEG first)."
            )
        try:
            data = path.read_bytes()
        except Exception as e:
            sys.exit(f"ERROR reading --ref {path}: {e}")
        total_bytes += len(data)
        if total_bytes > MAX_INLINE_BYTES:
            sys.exit(
                f"ERROR: total --ref image size exceeds the ~{MAX_INLINE_BYTES // (1024*1024)}MB "
                f"inline request limit. Use fewer or smaller images (downscale large source files)."
            )
        parts.append(types.Part.from_bytes(data=data, mime_type=mime))
    return parts


def load_mask_part(raw: str):
    """Load a binary mask (white = edit, black = keep) tagged as MASK."""
    path = pathlib.Path(raw).expanduser()
    if path.suffix.lower() != ".png":
        sys.exit(f"ERROR: --mask must be a lossless PNG (white = edit, black = keep): {path}")
    if not path.is_file():
        sys.exit(f"ERROR: --mask image not found: {path}")
    return types.Part(
        inline_data=types.Blob(data=path.read_bytes(), mime_type="image/png"),
        image_metadata=types.ImageMetadata(reference_type=types.ImageReferenceType.MASK),
    )


def check_modes(args, caps: dict) -> None:
    """Refuse flag combinations the API would reject, before anything is sent."""
    nb3 = caps.get("nb3_features", False)
    flags = (
        ("--upscale", args.upscale),
        ("--mask", bool(args.mask)),
        ("--svg", args.svg),
        ("--transparent", args.transparent),
    )
    for flag, on in flags:
        if on and not nb3:
            sys.exit(f"ERROR: {flag} needs nano-banana-3; model {args.model} does not support it.")

    modes = [flag for flag, on in flags[:3] if on]
    if len(modes) > 1:
        sys.exit(f"ERROR: use only one of --upscale / --mask / --svg (got {', '.join(modes)}).")

    if args.upscale:
        if args.prompt.strip():
            sys.exit("ERROR: --upscale takes no prompt (the API rejects any text). Pass only --ref images.")
        if not args.ref:
            sys.exit("ERROR: --upscale needs at least one --ref image to enlarge.")
        if args.size and args.size not in {"2K", "4K", "8K"}:
            sys.exit(f"ERROR: --upscale --size must be 2K (default), 4K or 8K, not {args.size}.")
        if args.aspect:
            sys.exit("ERROR: --aspect cannot be used with --upscale (each image keeps its own ratio).")
    elif not args.prompt.strip():
        sys.exit("ERROR: a prompt is required (only --upscale runs without one).")

    if args.mask:
        if not args.ref:
            sys.exit("ERROR: --mask needs the image to edit as the first --ref.")
        if args.size or args.aspect:
            sys.exit("ERROR: --mask output always matches the base image's dimensions; drop --size / --aspect.")

    if args.svg and args.size in STREAMED_SIZES:
        sys.exit("ERROR: --svg supports 1K, 2K (default) or a custom size up to 2K; its raster layers cap at 2K.")

    if args.transparent and args.output_format in {"jpeg", "jpg"}:
        sys.exit("ERROR: --transparent needs PNG (JPEG has no alpha channel); drop --format jpeg.")


# Image harm categories that Agent Platform (formerly Vertex AI) lets you tune for image output.
IMAGE_HARM_CATEGORIES = [
    "HARM_CATEGORY_IMAGE_DANGEROUS_CONTENT",
    "HARM_CATEGORY_IMAGE_HARASSMENT",
    "HARM_CATEGORY_IMAGE_HATE",
    "HARM_CATEGORY_IMAGE_SEXUALLY_EXPLICIT",
]

# --safety mode → (block threshold for the 4 image categories, person_generation).
# These are the loosest values the API exposes; server-side HARD blocks
# (CSAM, real public-figure likeness, etc.) are NOT affected by any of these.
SAFETY_MODES = {
    "default": (None, None),                  # leave Google defaults untouched
    "relaxed": ("BLOCK_ONLY_HIGH", "allow_all"),
    "off":     ("BLOCK_NONE", "allow_all"),
}


def build_safety_settings(mode: str) -> list[types.SafetySetting]:
    threshold, _ = SAFETY_MODES[mode]
    if threshold is None:
        return []
    return [
        types.SafetySetting(
            category=getattr(types.HarmCategory, cat),
            threshold=getattr(types.HarmBlockThreshold, threshold),
        )
        for cat in IMAGE_HARM_CATEGORIES
    ]


def build_image_config(args, caps: dict) -> types.ImageConfig:
    nb3 = caps.get("nb3_features", False)

    image_size = args.size
    custom_size = bool(image_size and CUSTOM_SIZE_RE.match(image_size))
    if custom_size:
        if not nb3:
            sys.exit(
                f"ERROR: --size {image_size!r} (custom WIDTHxHEIGHT) needs nano-banana-3; "
                f"model {args.model} takes {sorted(caps['sizes']) or 'no --size (fixed 1024)'}."
            )
        if args.aspect:
            sys.exit("ERROR: --aspect cannot be combined with a custom WIDTHxHEIGHT --size (the API rejects both).")
    elif image_size:
        if not caps["sizes"]:
            sys.exit(
                f"ERROR: --size not supported by model {args.model} (fixed 1024). "
                f"Drop --size or switch to nano-banana-3 / nano-banana-pro."
            )
        if image_size not in caps["sizes"]:
            sys.exit(
                f"ERROR: --size {image_size!r} not supported by model {args.model}.\n"
                f"  Supported: {sorted(caps['sizes'])}"
            )

    # Aspect ratio. Left unset when the output frame comes from somewhere else:
    # upscale and mask edits keep the input's dimensions, a custom size already
    # fixes the frame, and a Nano Banana 3 edit keeps the source image's ratio.
    aspect = args.aspect
    frame_is_given = args.upscale or args.mask or custom_size or (nb3 and args.ref)
    if aspect is None and not frame_is_given:
        aspect = "1:1"
    if aspect is not None and aspect not in caps["aspects"]:
        sys.exit(
            f"ERROR: --aspect {aspect!r} not supported by model {args.model}.\n"
            f"  Supported: {sorted(caps['aspects'])}"
        )

    mime = {"png": "image/png", "jpeg": "image/jpeg", "jpg": "image/jpeg"}.get(
        args.output_format, "image/png"
    )

    kwargs = {}
    if not args.svg:  # layered SVG returns its own pair: image/svg+xml + a PNG preview
        kwargs["output_mime_type"] = mime
    if aspect is not None:
        kwargs["aspect_ratio"] = aspect
    if image_size:
        kwargs["image_size"] = image_size
    if args.output_format in {"jpeg", "jpg"} and args.compression is not None:
        kwargs["output_compression_quality"] = args.compression
    if args.transparent:
        kwargs["background"] = types.Background.TRANSPARENT
    if args.upscale:
        kwargs["task"] = types.ImageTask.UPSCALE
    elif args.svg:
        kwargs["task"] = types.ImageTask.SVG_LAYERING

    _, person_generation = SAFETY_MODES[args.safety]
    if person_generation:
        kwargs["person_generation"] = person_generation

    return types.ImageConfig(**kwargs)


def build_generate_config(args, caps: dict) -> types.GenerateContentConfig:
    modalities = ["IMAGE"]
    if args.include_thoughts or args.svg:
        modalities = ["TEXT", "IMAGE"]

    cfg_kwargs = dict(
        response_modalities=modalities,
        image_config=build_image_config(args, caps),
    )

    safety_settings = build_safety_settings(args.safety)
    if safety_settings:
        cfg_kwargs["safety_settings"] = safety_settings

    if args.thinking:
        if not caps["thinking"]:
            sys.exit(f"ERROR: --thinking not supported by model {args.model}.")
        allowed_levels = caps.get("thinking_levels") or set()
        if allowed_levels and args.thinking not in allowed_levels:
            sys.exit(
                f"ERROR: --thinking {args.thinking!r} not supported by model {args.model}.\n"
                f"  Supported: {sorted(allowed_levels)}"
            )

    if caps["thinking"]:
        level = args.thinking or caps["thinking_default"]
        if level or args.include_thoughts:
            cfg_kwargs["thinking_config"] = types.ThinkingConfig(
                thinking_level=level or "minimal",
                include_thoughts=args.include_thoughts,
            )

    return types.GenerateContentConfig(**cfg_kwargs)


def extract_images(responses: list) -> list[tuple[bytes, str]]:
    """Return (bytes, mime_type) for every output file, in the order received.

    `responses` is the single response of a unary call, or the chunks of a
    streamed one. Layer decomposition returns several PNGs; layered SVG returns
    image/svg+xml followed by its PNG preview.

    Skips intermediate "thought" images (part.thought=True). With
    --include-thoughts, thinking models can return draft images while they
    reason; those are not the final output and must not be saved as results.
    """
    out: list[tuple[bytes, str]] = []
    skipped = 0
    for response in responses:
        for cand in response.candidates or []:
            content = getattr(cand, "content", None)
            if not content:
                continue
            for part in content.parts or []:
                inline = getattr(part, "inline_data", None)
                if getattr(part, "thought", None):
                    if inline and getattr(inline, "data", None):
                        skipped += 1
                    continue
                if inline and getattr(inline, "data", None):
                    mime = getattr(inline, "mime_type", "image/png") or "image/png"
                    out.append((inline.data, mime))
    if skipped:
        print(f"  (skipped {skipped} intermediate thought image(s))", file=sys.stderr)
    return out


def response_texts(responses: list) -> list[str]:
    """Every text part (thought summaries and any model text), in order."""
    texts: list[str] = []
    for response in responses:
        for cand in response.candidates or []:
            content = getattr(cand, "content", None)
            for part in (content.parts or []) if content else []:
                if getattr(part, "text", None):
                    texts.append(part.text)
    return texts


def save_call_outputs(
    outputs: list[tuple[bytes, str]],
    out_dir: pathlib.Path,
    stem: str,
    call_idx: int,
    n_calls: int,
    svg: bool,
    fallback_ext: str = "png",
) -> list[pathlib.Path]:
    """Write one call's outputs and return their paths.

    Several images are numbered `_1`, `_2`, … across all calls. A layered SVG
    and its PNG preview differ by extension, so they share one name.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[pathlib.Path] = []
    for j, (data, mime) in enumerate(outputs):
        if svg:
            suffix = "" if n_calls == 1 else f"_{call_idx + 1}"
        else:
            total = n_calls * len(outputs)
            suffix = "" if total == 1 else f"_{call_idx * len(outputs) + j + 1}"
        path = out_dir / f"{stem}{suffix}.{ext_from_mime(mime, fallback=fallback_ext)}"
        path.write_bytes(data)
        paths.append(path)
    return paths


def error_hint(args, error_text: str) -> str:
    """Extra line for the two cases where the API only says 'invalid argument'."""
    if "INVALID_ARGUMENT" not in error_text:
        return ""
    if args.upscale and args.size == "8K":
        return (
            "\n  Hint: 8K upscaling needs a source of about 2K or larger (over ~2.1 MP, or a long side "
            "of 4,096 px). Upscale with --size 2K first, then upscale that result to 8K."
        )
    if args.mask:
        return (
            "\n  Hint: check the mask — a PNG with the same pixel dimensions as the first --ref, white = edit / "
            "black = keep, at least one white pixel; the base image must be fully opaque and 2K or smaller."
        )
    return ""


def call_model(client, req: "Request") -> list:
    """Send the request; return its response(s) — the chunks when streamed."""
    kwargs = dict(model=req.model, contents=req.contents, config=req.config)
    if req.stream:
        return list(client.models.generate_content_stream(**kwargs))
    return [client.models.generate_content(**kwargs)]


@dataclasses.dataclass
class Request:
    """Everything one run sends to the API, decided before any network call."""
    args: argparse.Namespace
    caps: dict
    model: str
    contents: list
    config: types.GenerateContentConfig
    stream: bool


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate or edit images via Google Nano Banana (Gemini image models).")
    p.add_argument(
        "prompt",
        nargs="?",
        default="",
        help="Subject→Action→Location→Composition→Style prose. For edits, use change-X / preserve-Y. "
             "Required except with --upscale, which takes none.",
    )
    p.add_argument(
        "--ref",
        action="append",
        default=None,
        metavar="PATH",
        help="Reference/source image to edit or guide generation (repeatable, up to 14). "
             "With one --ref the prompt edits that image (use change-X/preserve-Y). "
             "With several, assign roles in the prompt ('use image 1 for pose, image 2 for style').",
    )
    p.add_argument(
        "--transparent",
        action="store_true",
        help="Nano Banana 3: return a PNG with a transparent background (alpha channel). "
             "Describe an isolated subject; do not mention any backdrop.",
    )
    p.add_argument(
        "--upscale",
        action="store_true",
        help="Nano Banana 3: enlarge the --ref image(s) to --size 2K (default), 4K or 8K without "
             "changing the layout. Takes no prompt and no --aspect; returns one image per --ref.",
    )
    p.add_argument(
        "--mask",
        default=None,
        metavar="PNG",
        help="Nano Banana 3: binary mask PNG (white = edit, black = keep) with the same pixel "
             "dimensions as the first --ref, which is the image to edit (opaque, 2K or smaller). "
             "Output keeps that image's dimensions.",
    )
    p.add_argument(
        "--svg",
        action="store_true",
        help="Nano Banana 3: make a layered SVG with editable text (saved as <name>.svg) plus a "
             "flattened PNG preview (<name>.png). 1K, 2K (default) or custom size; takes minutes.",
    )
    p.add_argument(
        "--model",
        default="nano-banana-3",
        help="Model alias or raw ID. Default: nano-banana-3 (gemini-nano-banana-3).",
    )
    p.add_argument(
        "--aspect",
        default=None,
        help="Aspect ratio. 10 standard: 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9. "
             "Nano Banana 3, 2 and Pro also: 1:4, 4:1, 1:8, 8:1 (legacy: standard 10 only). "
             "Default 1:1 — except a Nano Banana 3 edit (--ref), which keeps the source image's ratio "
             "unless you set one.",
    )
    p.add_argument(
        "--size",
        default=None,
        help="Image size: 1K, 2K, 4K (nb3/nb2/pro), 8K (nb3), or exact pixels as WIDTHxHEIGHT such as "
             "1920x1080 (nb3 only; about 512x512 to 2048x2048 in area; do not combine with --aspect). "
             "Omit for nano-banana legacy (fixed 1024).",
    )
    p.add_argument(
        "--thinking",
        default=None,
        choices=["minimal", "medium", "high"],
        help="Thinking level. Default high (nb3/nb2/pro) / minimal (3.1-flash-image). Not supported on legacy.",
    )
    p.add_argument(
        "--include-thoughts",
        action="store_true",
        help="Include model thinking traces in stderr (forces TEXT modality).",
    )
    p.add_argument(
        "--format",
        dest="output_format",
        default="png",
        choices=["png", "jpeg", "jpg"],
        help="Output format (default: png).",
    )
    p.add_argument(
        "--compression",
        type=int,
        default=None,
        help="JPEG quality 0-100 (only used with --format jpeg).",
    )
    p.add_argument(
        "--safety",
        default="default",
        choices=["default", "relaxed", "off"],
        help="Safety threshold for the 4 tunable IMAGE harm categories. "
             "default=Google defaults; relaxed=BLOCK_ONLY_HIGH + person_generation=allow_all; "
             "off=BLOCK_NONE + allow_all (loosest the API exposes). "
             "Server-side HARD blocks (CSAM, real public-figure likeness, etc.) are NOT affected.",
    )
    p.add_argument("--n", type=int, default=1, help="Number of images (separate API calls, max 4).")
    p.add_argument("--out", default=".", help="Output directory (default: current dir).")
    p.add_argument("--name", default=None, help="Filename stem (default: nano-banana-<timestamp>).")
    p.add_argument(
        "--project",
        default=os.environ.get("GOOGLE_CLOUD_PROJECT"),
        help="GCP project (auto-detected from env / ADC).",
    )
    p.add_argument("--location", default="global", help="Agent Platform (formerly Vertex AI) location (default: global; "
                        "3, 2.1 and Pro are served only from global).")
    return p.parse_args(argv)


def prepare(argv: list[str] | None = None) -> Request:
    """Parse and validate the command line into the request to send.

    Makes no network call, so tests/test_generate.py can check it for free.
    """
    args = parse_args(argv)

    args.model = resolve_model(args.model)
    if args.model not in MODEL_CAPS:
        sys.exit(
            f"ERROR: unknown model {args.model!r}. Aliases: nano-banana-3, nano-banana-2, nano-banana-pro, nano-banana. "
            "Or pass a full Gemini image model ID."
        )
    caps = MODEL_CAPS[args.model]

    if args.n < 1 or args.n > 4:
        sys.exit("ERROR: --n must be between 1 and 4.")

    check_modes(args, caps)

    ref_paths = args.ref or []
    ref_parts = load_ref_parts(ref_paths, caps.get("max_refs", 14), args.model)
    if args.mask:
        # The first --ref is the image to edit. Tag it, then put the mask after
        # the other references so "image 1, image 2…" in the prompt still match --ref order.
        ref_parts[0].image_metadata = types.ImageMetadata(
            reference_type=types.ImageReferenceType.BASE_IMAGE
        )
        ref_parts.append(load_mask_part(args.mask))
    # contents = [images..., prompt]. No images → text-to-image. Upscale takes no text at all.
    contents = ref_parts if args.upscale else ref_parts + [args.prompt]

    cfg = build_generate_config(args, caps)
    stream = bool(caps.get("nb3_features")) and args.size in STREAMED_SIZES
    return Request(args=args, caps=caps, model=args.model, contents=contents, config=cfg, stream=stream)


def describe_mode(args) -> str:
    n_refs = len(args.ref or [])
    if args.upscale:
        return f"upscale×{n_refs}"
    if args.mask:
        return f"mask edit/ref×{n_refs}"
    kind = "layered svg" if args.svg else ("edit" if n_refs else "text→image")
    return f"{kind}/ref×{n_refs}" if n_refs else kind


def main() -> None:
    req = prepare()
    args, caps = req.args, req.caps

    try:
        client = genai.Client(
            vertexai=True,
            project=args.project,
            location=args.location,
            http_options=types.HttpOptions(timeout=HTTP_TIMEOUT_MS),
        )
    except Exception as e:
        sys.exit(f"ERROR initializing Agent Platform (Vertex AI) client: {e}")

    stem = args.name or f"nano-banana-{int(time.time())}"
    out_dir = pathlib.Path(args.out).expanduser()
    image_config = req.config.image_config
    print(
        f"→ {args.model}  {describe_mode(args)}  aspect={image_config.aspect_ratio or 'auto'}  "
        f"size={args.size or 'default'}  n={args.n}  "
        f"thinking={args.thinking or caps['thinking_default'] or 'n/a'}"
        f"{'  transparent' if args.transparent else ''}{'  stream' if req.stream else ''}",
        file=sys.stderr,
    )

    all_paths: list[pathlib.Path] = []
    for i in range(args.n):
        for attempt, delay in enumerate((*RETRY_DELAYS_429, None)):
            try:
                responses = call_model(client, req)
                break
            except Exception as e:
                if delay is None or not is_capacity_error(e):
                    sys.exit(f"ERROR generating image (call {i + 1}/{args.n}): {e}{error_hint(args, str(e))}")
                print(f"  (429 capacity, retry {attempt + 1}/{len(RETRY_DELAYS_429)} in {delay}s)", file=sys.stderr)
                time.sleep(delay)

        candidates = [cand for resp in responses for cand in (resp.candidates or [])]
        if args.include_thoughts:
            for text in response_texts(responses):
                print(f"  [thinking] {text}", file=sys.stderr)

        imgs = extract_images(responses)
        if not imgs:
            reasons = [c.finish_reason for c in candidates if getattr(c, "finish_reason", None)]
            sys.exit(
                f"ERROR: no image returned (call {i + 1}/{args.n}). "
                f"Possible safety filter or prompt issue. "
                f"Candidates: {len(candidates)}. "
                f"Finish reason: {reasons[-1] if reasons else None}"
            )

        all_paths.extend(
            save_call_outputs(imgs, out_dir, stem, i, args.n, args.svg, fallback_ext=args.output_format)
        )

        usages = [resp.usage_metadata for resp in responses if getattr(resp, "usage_metadata", None)]
        usage = usages[-1] if usages else None
        if usage:
            print(
                f"  tokens (call {i + 1}): prompt={getattr(usage, 'prompt_token_count', None) or 0} "
                f"candidates={getattr(usage, 'candidates_token_count', '?')} "
                f"thoughts={getattr(usage, 'thoughts_token_count', None) or 0} "
                f"total={getattr(usage, 'total_token_count', '?')}",
                file=sys.stderr,
            )

    for path in all_paths:
        print(path.resolve())


if __name__ == "__main__":
    main()
