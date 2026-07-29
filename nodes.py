import os
import sys
import torch
import numpy as np
from PIL import Image

# ── Model list (same as AnimeTimmNode) ──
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

# ── Cache for AnimeTimmNode instance ──
_anime_timm_instance = None
_anime_timm_func = None


def _get_tagger():
    """Find and cache the existing AnimeTimmNode instance from loaded modules."""
    global _anime_timm_instance, _anime_timm_func
    if _anime_timm_instance is not None:
        return _anime_timm_instance, _anime_timm_func

    # Search all loaded modules for AnimeTimmNode class
    # Use list() to snapshot — sys.modules can change during iteration
    for name, module in list(sys.modules.items()):
        if module is None:
            continue
        cls = getattr(module, "AnimeTimmNode", None)
        if cls is not None and isinstance(cls, type):
            _anime_timm_instance = cls()
            func_name = getattr(cls, "FUNCTION", "predict_tags")
            _anime_timm_func = getattr(_anime_timm_instance, func_name)
            print(f"[BatchAnimeTimm] Found AnimeTimmNode in module: {name}")
            return _anime_timm_instance, _anime_timm_func

    return None, None


def _load_image_as_tensor(path):
    """Load an image file as a ComfyUI IMAGE tensor (1, H, W, 3) float32 [0,1]."""
    img = Image.open(path).convert("RGB")
    arr = np.array(img).astype(np.float32) / 255.0
    return torch.from_numpy(arr).unsqueeze(0)


def _extract_tags(result):
    """Extract the tags STRING from a node function return value."""
    # Handle dict return (newer ComfyUI: {"result": (...), "ui": {...}})
    if isinstance(result, dict):
        result = result.get("result", result)

    # Handle tuple/list return → take first output (tags)
    if isinstance(result, (tuple, list)) and len(result) > 0:
        tags = result[0]
    else:
        tags = result

    # output_is_list=True → tags may be wrapped in a list
    if isinstance(tags, list):
        tags = tags[0] if tags else ""

    return str(tags)


class BatchAnimeTimmTagger:
    """Batch tag all images in a folder using AnimeTimmNode, save .txt per image."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "folder_path": ("STRING", {"default": "", "multiline": False,
                                           "tooltip": "Folder containing images to tag"}),
                "output_dir": ("STRING", {"default": "", "multiline": False,
                                          "tooltip": "Where to save .txt files. Leave empty = same as folder_path"}),
                "threshold": ("FLOAT", {"default": 0.35, "min": 0.0, "max": 1.0, "step": 0.01}),
                "model_repo": (MODEL_LIST, {"default": "animetimm/convnextv2_huge.dbv4-full"}),
                "include_general": ("BOOLEAN", {"default": True}),
                "include_character": ("BOOLEAN", {"default": False}),
                "include_artist": ("BOOLEAN", {"default": False}),
                "include_rating": ("BOOLEAN", {"default": True}),
                "replace_underscore": ("BOOLEAN", {"default": False}),
                "use_custom_threshold": ("BOOLEAN", {"default": False}),
            },
            "optional": {
                "file_extensions": ("STRING", {
                    "default": ".png,.jpg,.jpeg,.webp,.bmp,.gif",
                    "multiline": False,
                    "tooltip": "Comma-separated list of file extensions to process"}),
                "skip_existing": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Skip images that already have a .txt file"}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("summary",)
    FUNCTION = "batch_tag"
    OUTPUT_NODE = True
    CATEGORY = "AnimeTimm"

    def batch_tag(self, folder_path, output_dir, threshold, model_repo,
                  include_general, include_character, include_artist,
                  include_rating, replace_underscore, use_custom_threshold,
                  file_extensions=".png,.jpg,.jpeg,.webp,.bmp,.gif",
                  skip_existing=False):

        # ── Validate ──
        if not folder_path:
            return ("Error: folder_path is empty",)
        if not os.path.isdir(folder_path):
            return (f"Error: folder does not exist: {folder_path}",)

        if not output_dir:
            output_dir = folder_path
        os.makedirs(output_dir, exist_ok=True)

        # ── Get AnimeTimmNode ──
        tagger, func = _get_tagger()
        if tagger is None:
            return ("Error: AnimeTimmNode not found. Ensure ComfyUI-animetimm is installed.",)

        # ── Scan folder ──
        exts = [e.strip().lower() for e in file_extensions.split(",") if e.strip()]
        image_files = []
        for f in sorted(os.listdir(folder_path)):
            if os.path.splitext(f)[1].lower() in exts:
                full = os.path.join(folder_path, f)
                if os.path.isfile(full):
                    image_files.append(full)

        if not image_files:
            return (f"No image files found in: {folder_path}",)

        total = len(image_files)
        print(f"[BatchAnimeTimm] ═══════════════════════════════════════")
        print(f"[BatchAnimeTimm] Folder:  {folder_path}")
        print(f"[BatchAnimeTimm] Output:  {output_dir}")
        print(f"[BatchAnimeTimm] Model:   {model_repo}")
        print(f"[BatchAnimeTimm] Images:  {total}")
        print(f"[BatchAnimeTimm] ═══════════════════════════════════════")

        # ── Process each image ──
        success_count = 0
        skip_count = 0
        fail_count = 0
        results = []

        for i, img_path in enumerate(image_files):
            basename = os.path.splitext(os.path.basename(img_path))[0]
            txt_path = os.path.join(output_dir, f"{basename}.txt")

            # Skip existing
            if skip_existing and os.path.exists(txt_path):
                skip_count += 1
                continue

            pct = (i + 1) * 100 // total
            print(f"[BatchAnimeTimm] ({i+1}/{total}) {pct}%  {basename}...", end=" ", flush=True)

            try:
                # Load image → tensor
                img_tensor = _load_image_as_tensor(img_path)

                # Run inference (reuse existing AnimeTimmNode)
                with torch.no_grad():
                    result = func(
                        image=img_tensor,
                        threshold=threshold,
                        model_repo=model_repo,
                        include_general=include_general,
                        include_character=include_character,
                        include_artist=include_artist,
                        include_rating=include_rating,
                        replace_underscore=replace_underscore,
                        use_custom_threshold=use_custom_threshold,
                    )

                tags = _extract_tags(result)

                # Save .txt
                with open(txt_path, "w", encoding="utf-8") as f:
                    f.write(tags)

                success_count += 1
                preview = tags[:60] + ("..." if len(tags) > 60 else "")
                print(f"✓ {preview}")
                results.append(f"✓ {basename}.txt")

            except Exception as e:
                fail_count += 1
                err_msg = str(e)[:80]
                print(f"✗ {err_msg}")
                results.append(f"✗ {basename}: {err_msg}")

        # ── Summary ──
        print(f"[BatchAnimeTimm] ═══════════════════════════════════════")
        print(f"[BatchAnimeTimm] Done! Success: {success_count}  Skipped: {skip_count}  Failed: {fail_count}")
        print(f"[BatchAnimeTimm] ═══════════════════════════════════════")

        summary = (
            f"Batch AnimeTimm Tagging Complete\n"
            f"{'═' * 50}\n"
            f"Folder:  {folder_path}\n"
            f"Output:  {output_dir}\n"
            f"Model:   {model_repo}\n"
            f"Threshold: {threshold}\n"
            f"{'─' * 50}\n"
            f"Total:   {total}\n"
            f"Success: {success_count}\n"
            f"Skipped: {skip_count}\n"
            f"Failed:  {fail_count}\n"
            f"{'═' * 50}\n"
        )
        summary += "\n".join(results[:50])
        if len(results) > 50:
            summary += f"\n... ({len(results) - 50} more)"

        return (summary,)
