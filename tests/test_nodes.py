import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "batch_anime_timm_nodes", REPOSITORY_ROOT / "nodes.py"
)
nodes = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(nodes)


class FakeTagger:
    def __init__(self, ready=True):
        value = object() if ready else None
        self.model = value
        self.preprocessor = value
        self.tags_df = value


class BatchAnimeTimmTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.input_dir = self.root / "input"
        self.output_dir = self.root / "output"
        self.input_dir.mkdir()
        self.output_dir.mkdir()
        nodes._anime_timm_instance = None
        nodes._anime_timm_func = None

    def tearDown(self):
        self.temporary_directory.cleanup()

    def create_image(self, name="sample.png", color=(120, 80, 200)):
        path = self.input_dir / name
        Image.new("RGB", (16, 12), color).save(path)
        return path

    def run_node(self, func, tagger=None, **overrides):
        arguments = {
            "folder_path": str(self.input_dir),
            "output_dir": str(self.output_dir),
            "threshold": 0.35,
            "model_repo": nodes.DEFAULT_MODEL,
            "include_general": True,
            "include_character": False,
            "include_artist": False,
            "include_rating": True,
            "replace_underscore": False,
            "use_custom_threshold": False,
            "file_extensions": nodes.DEFAULT_EXTENSIONS,
            "skip_existing": False,
        }
        arguments.update(overrides)
        tagger = tagger or FakeTagger()
        with mock.patch.object(nodes, "_get_tagger", return_value=(tagger, func)):
            return nodes.BatchAnimeTimmTagger().batch_tag(**arguments)

    def test_extension_normalization_accepts_common_forms(self):
        self.assertEqual(
            nodes._normalize_extensions("png, *.JPG, .webp, png"),
            (".png", ".jpg", ".webp"),
        )

    def test_success_writes_utf8_caption_and_skip_preserves_it(self):
        self.create_image()

        def first_result(**_kwargs):
            return {"result": (["tag_one, tag_two"],)}

        summary = self.run_node(first_result)[0]
        caption_path = self.output_dir / "sample.txt"
        self.assertEqual(caption_path.read_text(encoding="utf-8"), "tag_one, tag_two")
        self.assertIn("Success: 1", summary)
        self.assertIn("Failed:  0", summary)

        def replacement_result(**_kwargs):
            return {"result": (["replacement"],)}

        summary = self.run_node(replacement_result, skip_existing=True)[0]
        self.assertEqual(caption_path.read_text(encoding="utf-8"), "tag_one, tag_two")
        self.assertIn("Skipped: 1", summary)

    def test_upstream_model_failure_never_creates_empty_caption(self):
        self.create_image()

        def upstream_failure(**_kwargs):
            return {"result": ([""],)}

        with self.assertRaises(nodes.AnimeTimmDependencyError):
            self.run_node(upstream_failure, tagger=FakeTagger(ready=False))
        self.assertFalse((self.output_dir / "sample.txt").exists())

    def test_ready_model_may_legitimately_produce_empty_caption(self):
        self.create_image()

        def no_matching_tags(**_kwargs):
            return {"result": ([""],)}

        summary = self.run_node(no_matching_tags)[0]
        caption_path = self.output_dir / "sample.txt"
        self.assertTrue(caption_path.exists())
        self.assertEqual(caption_path.read_text(encoding="utf-8"), "")
        self.assertIn("Success: 1", summary)

    def test_missing_upstream_node_raises_visible_error(self):
        self.create_image()
        arguments = {
            "folder_path": str(self.input_dir),
            "output_dir": str(self.output_dir),
            "threshold": 0.35,
            "model_repo": nodes.DEFAULT_MODEL,
            "include_general": True,
            "include_character": False,
            "include_artist": False,
            "include_rating": True,
            "replace_underscore": False,
            "use_custom_threshold": False,
        }
        with (
            mock.patch.object(nodes, "_get_tagger", return_value=(None, None)),
            self.assertRaisesRegex(nodes.AnimeTimmDependencyError, "Install"),
        ):
            nodes.BatchAnimeTimmTagger().batch_tag(**arguments)

    def test_same_stem_collision_is_rejected_before_inference(self):
        self.create_image("same.jpg")
        self.create_image("same.png")
        inference = mock.Mock(return_value={"result": (["tag"],)})

        with self.assertRaises(nodes.OutputNameCollisionError):
            self.run_node(inference)
        inference.assert_not_called()
        self.assertEqual(list(self.output_dir.iterdir()), [])

    def test_corrupt_image_marks_run_failed_without_caption(self):
        (self.input_dir / "broken.png").write_bytes(b"not an image")

        def valid_result(**_kwargs):
            return {"result": (["tag"],)}

        with self.assertRaisesRegex(RuntimeError, "Failed:  1"):
            self.run_node(valid_result)
        self.assertFalse((self.output_dir / "broken.txt").exists())

    def test_at_least_one_category_is_required(self):
        self.create_image()
        inference = mock.Mock(return_value={"result": (["tag"],)})

        with self.assertRaisesRegex(ValueError, "at least one tag category"):
            self.run_node(
                inference,
                include_general=False,
                include_character=False,
                include_artist=False,
                include_rating=False,
            )
        inference.assert_not_called()


if __name__ == "__main__":
    unittest.main()
