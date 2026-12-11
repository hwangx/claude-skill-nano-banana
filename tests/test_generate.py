"""Offline tests for scripts/generate.py.

They check the request the script would send (model, contents, config) and how
it names saved files. No API call is made and nothing is billed.

Run from the skill folder:

    scripts/run.sh -m unittest discover -s tests -v
"""

import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))

import generate  # noqa: E402
from google.genai import types  # noqa: E402

NB3 = "gemini-nano-banana-3"
NB21 = "gemini-nano-banana-2.1"
PRO = "gemini-3-pro-image"
LEGACY = "gemini-2.5-flash-image"


def exit_message(test: unittest.TestCase, argv: list[str]) -> str:
    """Run prepare() expecting it to refuse the arguments; return its message."""
    with test.assertRaises(SystemExit) as cm:
        generate.prepare(argv)
    return str(cm.exception.code)


class DefaultModel(unittest.TestCase):
    def test_no_model_flag_targets_nano_banana_3(self):
        req = generate.prepare(["a red teapot"])
        self.assertEqual(req.model, NB3)

    def test_default_request_is_square_png_with_high_thinking(self):
        req = generate.prepare(["a red teapot"])
        ic = req.config.image_config
        self.assertEqual(ic.aspect_ratio, "1:1")
        self.assertEqual(ic.output_mime_type, "image/png")
        self.assertEqual(req.config.thinking_config.thinking_level, types.ThinkingLevel.HIGH)
        self.assertEqual(req.contents, ["a red teapot"])

    def test_aliases_reach_the_intended_generation(self):
        cases = {
            "nano-banana-3": NB3,
            "3": NB3,
            "nano-banana-2": NB21,
            "2.1": NB21,
            "nano-banana-pro": PRO,
            "nano-banana": LEGACY,
        }
        for alias, want in cases.items():
            with self.subTest(alias=alias):
                self.assertEqual(generate.prepare(["x", "--model", alias]).model, want)


class Sizes(unittest.TestCase):
    def test_8k_is_accepted_on_nano_banana_3(self):
        req = generate.prepare(["x", "--size", "8K"])
        self.assertEqual(req.config.image_config.image_size, "8K")

    def test_8k_is_refused_on_older_models(self):
        for model in ("nano-banana-2", "nano-banana-pro"):
            with self.subTest(model=model):
                self.assertIn("8K", exit_message(self, ["x", "--model", model, "--size", "8K"]))


    def test_custom_pixel_size_is_sent_without_an_aspect_ratio(self):
        # The API answers 400 when a custom WIDTHxHEIGHT and an aspect ratio are both set.
        ic = generate.prepare(["x", "--size", "1920x1080"]).config.image_config
        self.assertEqual(ic.image_size, "1920x1080")
        self.assertIsNone(ic.aspect_ratio)

    def test_custom_pixel_size_with_explicit_aspect_is_refused(self):
        self.assertIn("--aspect", exit_message(self, ["x", "--size", "1920x1080", "--aspect", "16:9"]))

    def test_custom_pixel_size_is_refused_on_older_models(self):
        self.assertIn("1920x1080", exit_message(self, ["x", "--model", "nano-banana-2", "--size", "1920x1080"]))


class FilesMixin:
    """Tiny stand-in files; prepare() only reads their bytes and extension."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(cls._tmp.name)
        cls.base = str(root / "base.png")
        cls.second = str(root / "second.jpg")
        cls.mask = str(root / "mask.png")
        cls.jpeg_mask = str(root / "mask.jpg")
        pathlib.Path(cls.base).write_bytes(b"base-bytes")
        pathlib.Path(cls.second).write_bytes(b"second-bytes")
        pathlib.Path(cls.mask).write_bytes(b"mask-bytes")
        pathlib.Path(cls.jpeg_mask).write_bytes(b"jpeg-mask-bytes")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()


class EditAspect(FilesMixin, unittest.TestCase):
    def test_edit_on_nano_banana_3_leaves_aspect_unset_to_keep_the_source_ratio(self):
        ic = generate.prepare(["make the sky navy", "--ref", self.base]).config.image_config
        self.assertIsNone(ic.aspect_ratio)

    def test_edit_with_explicit_aspect_sends_it(self):
        ic = generate.prepare(["x", "--ref", self.base, "--aspect", "16:9"]).config.image_config
        self.assertEqual(ic.aspect_ratio, "16:9")

    def test_edit_on_older_models_still_defaults_to_square(self):
        req = generate.prepare(["x", "--ref", self.base, "--model", "nano-banana-pro"])
        self.assertEqual(req.config.image_config.aspect_ratio, "1:1")


class Transparent(unittest.TestCase):
    def test_transparent_requests_an_alpha_png(self):
        ic = generate.prepare(["an isolated bonsai pot", "--transparent"]).config.image_config
        self.assertEqual(ic.background, types.Background.TRANSPARENT)
        self.assertEqual(ic.output_mime_type, "image/png")

    def test_without_the_flag_background_is_left_to_the_model(self):
        self.assertIsNone(generate.prepare(["x"]).config.image_config.background)

    def test_transparent_jpeg_is_refused(self):
        self.assertIn("--transparent", exit_message(self, ["x", "--transparent", "--format", "jpeg"]))

    def test_transparent_is_refused_on_older_models(self):
        self.assertIn("--transparent", exit_message(self, ["x", "--transparent", "--model", "nano-banana-pro"]))


class Upscale(FilesMixin, unittest.TestCase):
    def test_upscale_sends_only_the_images_and_the_upscale_task(self):
        req = generate.prepare(["--upscale", "--ref", self.base, "--ref", self.second, "--size", "4K"])
        ic = req.config.image_config
        self.assertEqual(ic.task, types.ImageTask.UPSCALE)
        self.assertEqual(ic.image_size, "4K")
        self.assertIsNone(ic.aspect_ratio)
        # The API rejects any text part in an upscale turn.
        self.assertEqual([p.inline_data.data for p in req.contents], [b"base-bytes", b"second-bytes"])

    def test_upscale_with_a_prompt_is_refused(self):
        self.assertIn("prompt", exit_message(self, ["sharpen it", "--upscale", "--ref", self.base]))

    def test_upscale_without_an_image_is_refused(self):
        self.assertIn("--ref", exit_message(self, ["--upscale"]))

    def test_upscale_to_1k_or_custom_size_is_refused(self):
        for size in ("1K", "1920x1080"):
            with self.subTest(size=size):
                self.assertIn(size, exit_message(self, ["--upscale", "--ref", self.base, "--size", size]))

    def test_upscale_with_aspect_is_refused(self):
        self.assertIn("--aspect", exit_message(self, ["--upscale", "--ref", self.base, "--aspect", "1:1"]))

    def test_upscale_is_refused_on_older_models(self):
        self.assertIn("--upscale", exit_message(self, ["--upscale", "--ref", self.base, "--model", "nano-banana-2"]))

    def test_a_normal_run_without_a_prompt_is_refused(self):
        self.assertIn("prompt", exit_message(self, ["--ref", self.base]))


class Mask(FilesMixin, unittest.TestCase):
    def test_mask_edit_tags_the_first_ref_as_base_and_the_mask_as_mask(self):
        req = generate.prepare(["replace it with a brass lamp", "--ref", self.base, "--ref", self.second,
                                "--mask", self.mask])
        base, second, mask, prompt = req.contents
        self.assertEqual(base.inline_data.data, b"base-bytes")
        self.assertEqual(base.image_metadata.reference_type, types.ImageReferenceType.BASE_IMAGE)
        self.assertEqual(second.inline_data.data, b"second-bytes")
        self.assertIsNone(second.image_metadata)
        self.assertEqual(mask.inline_data.data, b"mask-bytes")
        self.assertEqual(mask.inline_data.mime_type, "image/png")
        self.assertEqual(mask.image_metadata.reference_type, types.ImageReferenceType.MASK)
        self.assertEqual(prompt, "replace it with a brass lamp")

    def test_mask_edit_sends_no_size_or_aspect(self):
        # Output is pinned to the base image's own dimensions.
        ic = generate.prepare(["x", "--ref", self.base, "--mask", self.mask]).config.image_config
        self.assertIsNone(ic.aspect_ratio)
        self.assertIsNone(ic.image_size)

    def test_mask_with_size_or_aspect_is_refused(self):
        for extra in (["--size", "4K"], ["--size", "2K"], ["--aspect", "16:9"]):
            with self.subTest(extra=extra):
                self.assertIn("--mask", exit_message(self, ["x", "--ref", self.base, "--mask", self.mask, *extra]))

    def test_mask_without_a_base_image_is_refused(self):
        self.assertIn("--ref", exit_message(self, ["x", "--mask", self.mask]))

    def test_non_png_mask_is_refused(self):
        self.assertIn("PNG", exit_message(self, ["x", "--ref", self.base, "--mask", self.jpeg_mask]))

    def test_mask_is_refused_on_older_models(self):
        self.assertIn("--mask", exit_message(
            self, ["x", "--ref", self.base, "--mask", self.mask, "--model", "nano-banana-pro"]))


class Svg(FilesMixin, unittest.TestCase):
    def test_svg_requests_the_layering_task(self):
        req = generate.prepare(["a layered event poster", "--svg", "--aspect", "3:4"])
        self.assertEqual(req.config.image_config.task, types.ImageTask.SVG_LAYERING)
        self.assertEqual(req.config.image_config.aspect_ratio, "3:4")

    def test_svg_above_2k_is_refused(self):
        # Embedded raster layers cap at 2K; 4K/8K would only enlarge the preview.
        for size in ("4K", "8K"):
            with self.subTest(size=size):
                self.assertIn("--svg", exit_message(self, ["x", "--svg", "--size", size]))

    def test_special_modes_cannot_be_combined(self):
        combos = (
            ["--svg", "--mask", self.mask, "--ref", self.base],
            ["--upscale", "--mask", self.mask, "--ref", self.base],
            ["--upscale", "--svg", "--ref", self.base],
        )
        for combo in combos:
            with self.subTest(combo=combo):
                self.assertIn("one of", exit_message(self, combo))

    def test_svg_is_refused_on_older_models(self):
        self.assertIn("--svg", exit_message(self, ["x", "--svg", "--model", "nano-banana-2"]))


class Streaming(FilesMixin, unittest.TestCase):
    def test_large_outputs_on_nano_banana_3_are_streamed(self):
        # Unary calls can time out with HTTP 503 on 4K/8K payloads.
        for argv in (["x", "--size", "4K"], ["x", "--size", "8K"],
                     ["--upscale", "--ref", self.base, "--size", "8K"]):
            with self.subTest(argv=argv):
                self.assertTrue(generate.prepare(argv).stream)

    def test_small_outputs_and_svg_stay_unary(self):
        for argv in (["x"], ["x", "--size", "2K"], ["x", "--svg"]):
            with self.subTest(argv=argv):
                self.assertFalse(generate.prepare(argv).stream)

    def test_older_models_stay_unary_at_4k(self):
        self.assertFalse(generate.prepare(["x", "--model", "nano-banana-pro", "--size", "4K"]).stream)


class ErrorHints(FilesMixin, unittest.TestCase):
    # The API answers both of these with a bare "Request contains an invalid argument."
    BARE_400 = "400 INVALID_ARGUMENT. {'error': {'message': 'Request contains an invalid argument.'}}"

    def test_rejected_8k_upscale_points_to_the_two_step_route(self):
        args = generate.prepare(["--upscale", "--ref", self.base, "--size", "8K"]).args
        hint = generate.error_hint(args, self.BARE_400)
        self.assertIn("--size 2K", hint)

    def test_rejected_mask_edit_lists_what_to_check(self):
        args = generate.prepare(["x", "--ref", self.base, "--mask", self.mask]).args
        hint = generate.error_hint(args, self.BARE_400)
        self.assertIn("same pixel dimensions", hint)

    def test_ordinary_runs_get_no_hint(self):
        args = generate.prepare(["x"]).args
        self.assertEqual(generate.error_hint(args, self.BARE_400), "")

    def test_other_failures_of_an_8k_upscale_get_no_hint(self):
        args = generate.prepare(["--upscale", "--ref", self.base, "--size", "8K"]).args
        self.assertEqual(generate.error_hint(args, "429 RESOURCE_EXHAUSTED"), "")


def response(*parts: types.Part) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)))]
    )


def image_part(data: bytes, mime: str = "image/png", thought: bool = False) -> types.Part:
    return types.Part(inline_data=types.Blob(data=data, mime_type=mime), thought=thought or None)


class ExtractImages(unittest.TestCase):
    def test_images_are_collected_across_stream_chunks_in_order(self):
        chunks = [response(image_part(b"layer0")), response(), response(image_part(b"layer1"))]
        self.assertEqual(generate.extract_images(chunks), [(b"layer0", "image/png"), (b"layer1", "image/png")])

    def test_draft_images_from_thinking_are_not_results(self):
        chunks = [response(image_part(b"draft", thought=True), types.Part(text="plan", thought=True)),
                  response(image_part(b"final"))]
        self.assertEqual(generate.extract_images(chunks), [(b"final", "image/png")])

    def test_svg_part_keeps_its_mime_type(self):
        chunks = [response(image_part(b"<svg/>", "image/svg+xml"), image_part(b"preview"))]
        self.assertEqual(generate.extract_images(chunks),
                         [(b"<svg/>", "image/svg+xml"), (b"preview", "image/png")])


class ThoughtTexts(unittest.TestCase):
    def test_text_parts_are_returned_in_order(self):
        chunks = [response(types.Part(text="plan the layout", thought=True), image_part(b"final")),
                  response(types.Part(text="done"))]
        self.assertEqual(generate.response_texts(chunks), ["plan the layout", "done"])

    def test_a_chunk_without_content_is_skipped(self):
        # Streamed responses end with a usage-only chunk whose candidate has no content.
        empty = types.GenerateContentResponse(candidates=[types.Candidate()])
        self.assertEqual(generate.response_texts([empty, response(types.Part(text="ok"))]), ["ok"])


class SavedNames(unittest.TestCase):
    def saved(self, outputs, call_idx=0, n_calls=1, svg=False):
        with tempfile.TemporaryDirectory() as tmp:
            paths = generate.save_call_outputs(outputs, pathlib.Path(tmp), "poster", call_idx, n_calls, svg)
            return [(p.name, p.read_bytes()) for p in paths]

    def test_single_image_uses_the_bare_name(self):
        self.assertEqual(self.saved([(b"a", "image/png")]), [("poster.png", b"a")])

    def test_several_images_from_one_call_are_numbered_in_order(self):
        # Layer decomposition returns the background plate first, then each layer.
        self.assertEqual(self.saved([(b"bg", "image/png"), (b"l1", "image/png")]),
                         [("poster_1.png", b"bg"), ("poster_2.png", b"l1")])

    def test_repeated_calls_do_not_overwrite_each_other(self):
        first = self.saved([(b"a", "image/jpeg")], call_idx=0, n_calls=2)
        second = self.saved([(b"b", "image/jpeg")], call_idx=1, n_calls=2)
        self.assertEqual([first[0][0], second[0][0]], ["poster_1.jpg", "poster_2.jpg"])

    def test_svg_and_its_preview_share_the_name(self):
        self.assertEqual(self.saved([(b"<svg/>", "image/svg+xml"), (b"p", "image/png")], svg=True),
                         [("poster.svg", b"<svg/>"), ("poster.png", b"p")])


if __name__ == "__main__":
    unittest.main()
