import os
import sys
import tempfile
from typing import ClassVar

import numpy as np
import torch
from PIL import Image, ImageOps

# Fallback list used when ComfyUI-animetimm is not loaded yet. At runtime we
# prefer the upstream node's own choices so the two extensions stay in sync.
MODEL_LIST = [
    "animetimm/caformer_b36.dbv4-full",
    "animetimm/caformer_m36.dbv4-full",
    "animetimm/caformer_s18.dbv4-full",
    "animetimm/caformer_s36.dbv4-full",
    "animetimm/convnextv2_huge.dbv4-full",
    "animetimm/convnext_base.dbv4-full",
    "animetimm/eva02_large_patch14_448.dbv4-full",
    "animetimm/mobilenetv3_large_100.dbv4-full",
    "animetimm/mobilenetv3_large_150d.dbv4-full",
    "animetimm/mobilenetv4_conv_aa_large.dbv4-full",
    "animetimm/mobilenetv4_conv_small.dbv4-full",
    "animetimm/mobilenetv4_conv_small_050.dbv4-full",
    "animetimm/resnet101.dbv4-full",
    "animetimm/resnet152.dbv4-full",
    "animetimm/resnet18.dbv4-full",
    "animetimm/resnet34.dbv4-full",
    "animetimm/resnet50.dbv4-full",
    "animetimm/swinv2_base_window8_256.dbv4-full",
    "animetimm/swinv2_base_window8_256.dbv4a-full",
    "animetimm/vit_base_patch16_224.dbv4-full",
]

DEFAULT_MODEL = "animetimm/convnextv2_huge.dbv4-full"
DEFAULT_EXTENSIONS = ".png,.jpg,.jpeg,.webp,.bmp,.gif"

_anime_timm_instance = None
_anime_timm_func = None


class AnimeTimmDependencyError(RuntimeError):
    """Raised when the required upstream node is missing or unusable."""


class OutputNameCollisionError(ValueError):
    """Raised when multiple source images would target the same text file."""


def _find_tagger_class():
    """Find AnimeTimmNode after ComfyUI has loaded all custom-node modules."""
    for name, module in list(sys.modules.items()):
        if module is None:
            continue
        cls = getattr(module, "AnimeTimmNode", None)
        if cls is not None and isinstance(cls, type):
            return name, cls
    return None, None


def _get_model_list():
    """Read model choices from AnimeTimmNode, falling back to known choices."""
    _module_name, cls = _find_tagger_class()
    if cls is None:
        return list(MODEL_LIST)

    try:
        model_spec = cls.INPUT_TYPES()["required"]["model_repo"]
        choices = model_spec[0]
        if isinstance(choices, (list, tuple)) and choices:
            return list(choices)
    except (AttributeError, KeyError, TypeError, IndexError):
        pass

    return list(MODEL_LIST)


def _get_tagger():
    """Create and cache one AnimeTimmNode instance for the entire folder run."""
    global _anime_timm_instance, _anime_timm_func
    if _anime_timm_instance is not None:
        return _anime_timm_instance, _anime_timm_func

    module_name, cls = _find_tagger_class()
    if cls is None:
        return None, None

    func_name = getattr(cls, "FUNCTION", None)
    if not isinstance(func_name, str):
        raise AnimeTimmDependencyError(
            "Installed ComfyUI-animetimm is incompatible: AnimeTimmNode.FUNCTION is missing."
        )

    instance = cls()
    func = getattr(instance, func_name, None)
    if not callable(func):
        raise AnimeTimmDependencyError(
            f"Installed ComfyUI-animetimm is incompatible: method {func_name!r} was not found."
        )

    _anime_timm_instance = instance
    _anime_timm_func = func
    print(f"[BatchAnimeTimm] Found AnimeTimmNode in module: {module_name}")
    return instance, func


def _load_image_as_tensor(path):
    """Load a still image as a ComfyUI IMAGE tensor, honoring EXIF rotation."""
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        array = np.asarray(image, dtype=np.float32) / 255.0
    return torch.from_numpy(array).unsqueeze(0)


def _extract_tags(result):
    """Extract the single-image tags string from AnimeTimmNode's result."""
    if isinstance(result, dict):
        if "result" not in result:
            raise TypeError(
                "AnimeTimmNode returned a dictionary without a 'result' value."
            )
        result = result["result"]

    if not isinstance(result, (tuple, list)) or not result:
        raise TypeError("AnimeTimmNode returned an unsupported result value.")

    tags = result[0]
    if isinstance(tags, list):
        if len(tags) > 1:
            raise TypeError(
                "AnimeTimmNode returned more than one result for a single image."
            )
        tags = tags[0] if tags else ""

    if tags is None:
        return ""
    if not isinstance(tags, str):
        raise TypeError(
            f"AnimeTimmNode returned tags with type {type(tags).__name__}, expected str."
        )
    return tags


def _validate_tagger_ready(tagger):
    """Detect failures that upstream currently reports as an empty result."""
    required_state = ("model", "preprocessor", "tags_df")
    missing = [name for name in required_state if getattr(tagger, name, None) is None]
    if missing:
        fields = ", ".join(missing)
        raise AnimeTimmDependencyError(
            "AnimeTimm failed to load or initialize its model "
            f"({fields} unavailable). Check the ComfyUI console and Hugging Face access."
        )


def _normalize_extensions(file_extensions):
    """Normalize `.png`, `png`, and `*.png` forms into lowercase suffixes."""
    extensions = []
    for value in file_extensions.split(","):
        value = value.strip().lower()
        if not value:
            continue
        value = value.removeprefix("*")
        if not value.startswith("."):
            value = f".{value}"
        if value != "." and value not in extensions:
            extensions.append(value)

    if not extensions:
        raise ValueError("file_extensions must contain at least one extension.")
    return tuple(extensions)


def _scan_images(folder_path, extensions):
    """Return matching files in deterministic, case-insensitive name order."""
    image_files = []
    with os.scandir(folder_path) as entries:
        for entry in entries:
            if (
                entry.is_file()
                and os.path.splitext(entry.name)[1].lower() in extensions
            ):
                image_files.append(entry.path)
    return sorted(image_files, key=lambda path: os.path.basename(path).casefold())


def _build_output_plan(image_files, output_dir):
    """Map images to output files and reject silent basename collisions."""
    plan = []
    destinations = {}
    for image_path in image_files:
        basename = os.path.splitext(os.path.basename(image_path))[0]
        text_path = os.path.join(output_dir, f"{basename}.txt")
        destination_key = os.path.normcase(os.path.abspath(text_path))
        destinations.setdefault(destination_key, []).append(image_path)
        plan.append((image_path, text_path))

    collisions = [paths for paths in destinations.values() if len(paths) > 1]
    if collisions:
        details = "; ".join(
            ", ".join(os.path.basename(path) for path in paths)
            for paths in collisions[:10]
        )
        if len(collisions) > 10:
            details += f"; ... ({len(collisions) - 10} more collisions)"
        raise OutputNameCollisionError(
            "Multiple images would overwrite the same .txt file. "
            f"Rename the conflicting files first: {details}"
        )

    return plan


def _atomic_write_text(path, text):
    """Replace a caption atomically so interruption cannot leave a partial file."""
    output_dir = os.path.dirname(path) or os.curdir
    basename = os.path.basename(path)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            prefix=f".{basename}.",
            suffix=".tmp",
            dir=output_dir,
            delete=False,
        ) as temporary_file:
            temporary_path = temporary_file.name
            temporary_file.write(text)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.unlink(temporary_path)


def _throw_if_interrupted():
    """Honor ComfyUI's cancel button without requiring ComfyUI during tests."""
    try:
        from comfy.model_management import throw_exception_if_processing_interrupted
    except ImportError:
        return
    throw_exception_if_processing_interrupted()


class _ProgressReporter:
    def __init__(self, total):
        try:
            from comfy.utils import ProgressBar
        except ImportError:
            self._progress = None
        else:
            self._progress = ProgressBar(total)

    def update(self):
        if self._progress is not None:
            self._progress.update(1)


class BatchAnimeTimmTagger:
    """Tag every image in one folder and save a matching UTF-8 text file."""

    @classmethod
    def INPUT_TYPES(cls):
        model_list = _get_model_list()
        default_model = DEFAULT_MODEL if DEFAULT_MODEL in model_list else model_list[0]
        return {
            "required": {
                "folder_path": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Folder containing images to tag (top level only)",
                    },
                ),
                "output_dir": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Where to save .txt files. Leave empty to use folder_path",
                    },
                ),
                "threshold": (
                    "FLOAT",
                    {"default": 0.35, "min": 0.0, "max": 1.0, "step": 0.01},
                ),
                "model_repo": (model_list, {"default": default_model}),
                "include_general": ("BOOLEAN", {"default": True}),
                "include_character": ("BOOLEAN", {"default": False}),
                "include_artist": ("BOOLEAN", {"default": False}),
                "include_rating": ("BOOLEAN", {"default": True}),
                "replace_underscore": ("BOOLEAN", {"default": False}),
                "use_custom_threshold": ("BOOLEAN", {"default": False}),
            },
            "optional": {
                "file_extensions": (
                    "STRING",
                    {
                        "default": DEFAULT_EXTENSIONS,
                        "multiline": False,
                        "tooltip": "Comma-separated extensions. Animated GIFs use the first frame",
                    },
                ),
                "skip_existing": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "Skip images whose destination .txt already exists",
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("summary",)
    FUNCTION = "batch_tag"
    OUTPUT_NODE = True
    CATEGORY = "AnimeTimm"
    DESCRIPTION = (
        "Tag all images in a folder with AnimeTimm and save matching UTF-8 .txt files."
    )
    SEARCH_ALIASES: ClassVar[list[str]] = [
        "folder anime tagger",
        "dataset tagger",
        "batch caption",
    ]

    def batch_tag(
        self,
        folder_path,
        output_dir,
        threshold,
        model_repo,
        include_general,
        include_character,
        include_artist,
        include_rating,
        replace_underscore,
        use_custom_threshold,
        file_extensions=DEFAULT_EXTENSIONS,
        skip_existing=False,
    ):
        if not folder_path:
            raise ValueError("folder_path is empty.")

        folder_path = os.path.abspath(
            os.path.expandvars(os.path.expanduser(folder_path))
        )
        if not os.path.isdir(folder_path):
            raise FileNotFoundError(f"Image folder does not exist: {folder_path}")

        if not any(
            (include_general, include_character, include_artist, include_rating)
        ):
            raise ValueError("Enable at least one tag category.")

        if output_dir:
            output_dir = os.path.abspath(
                os.path.expandvars(os.path.expanduser(output_dir))
            )
        else:
            output_dir = folder_path
        os.makedirs(output_dir, exist_ok=True)

        extensions = _normalize_extensions(file_extensions)
        image_files = _scan_images(folder_path, extensions)
        if not image_files:
            raise FileNotFoundError(f"No matching image files found in: {folder_path}")

        output_plan = _build_output_plan(image_files, output_dir)

        tagger, func = _get_tagger()
        if tagger is None:
            raise AnimeTimmDependencyError(
                "AnimeTimmNode was not found. Install ComfyUI-animetimm first: "
                "https://github.com/MakkiShizu/ComfyUI-animetimm"
            )

        total = len(output_plan)
        print("[BatchAnimeTimm] =======================================")
        print(f"[BatchAnimeTimm] Folder:  {folder_path}")
        print(f"[BatchAnimeTimm] Output:  {output_dir}")
        print(f"[BatchAnimeTimm] Model:   {model_repo}")
        print(f"[BatchAnimeTimm] Images:  {total}")
        print("[BatchAnimeTimm] =======================================")

        success_count = 0
        skip_count = 0
        fail_count = 0
        results = []
        progress = _ProgressReporter(total)

        for index, (image_path, text_path) in enumerate(output_plan, start=1):
            _throw_if_interrupted()
            basename = os.path.splitext(os.path.basename(image_path))[0]

            if skip_existing and os.path.exists(text_path):
                skip_count += 1
                results.append(f"- {basename}.txt (skipped)")
                progress.update()
                continue

            percent = index * 100 // total
            print(
                f"[BatchAnimeTimm] ({index}/{total}) {percent}%  {basename}...",
                end=" ",
                flush=True,
            )

            try:
                image_tensor = _load_image_as_tensor(image_path)
                with torch.inference_mode():
                    result = func(
                        image=image_tensor,
                        threshold=threshold,
                        model_repo=model_repo,
                        include_general=include_general,
                        include_character=include_character,
                        include_artist=include_artist,
                        include_rating=include_rating,
                        replace_underscore=replace_underscore,
                        use_custom_threshold=use_custom_threshold,
                    )

                _validate_tagger_ready(tagger)
                tags = _extract_tags(result)
                _atomic_write_text(text_path, tags)

                success_count += 1
                preview = tags[:60] + ("..." if len(tags) > 60 else "")
                print(f"OK {preview}")
                results.append(f"OK {basename}.txt")
            except AnimeTimmDependencyError:
                print("FAILED (AnimeTimm model unavailable)")
                raise
            # Per-file failures should be reported after the remaining images run.
            except Exception as exception:  # noqa: BLE001
                fail_count += 1
                error_message = str(exception)[:160]
                print(f"FAILED {error_message}")
                results.append(f"FAILED {basename}: {error_message}")
            finally:
                progress.update()

        summary = (
            "Batch AnimeTimm Tagging Complete\n"
            f"{'=' * 50}\n"
            f"Folder:  {folder_path}\n"
            f"Output:  {output_dir}\n"
            f"Model:   {model_repo}\n"
            f"Threshold: {threshold}\n"
            f"{'-' * 50}\n"
            f"Total:   {total}\n"
            f"Success: {success_count}\n"
            f"Skipped: {skip_count}\n"
            f"Failed:  {fail_count}\n"
            f"{'=' * 50}\n"
        )
        summary += "\n".join(results[:50])
        if len(results) > 50:
            summary += f"\n... ({len(results) - 50} more)"

        print("[BatchAnimeTimm] =======================================")
        print(
            f"[BatchAnimeTimm] Done! Success: {success_count}  "
            f"Skipped: {skip_count}  Failed: {fail_count}"
        )
        print("[BatchAnimeTimm] =======================================")

        if fail_count:
            raise RuntimeError(summary)
        return (summary,)
