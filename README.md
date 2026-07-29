# ComfyUI-BatchAnimeTimm

[中文说明](README_zh.md)

A ComfyUI custom node that **batch-tags all images in a folder** using [ComfyUI-animetimm](https://github.com/MakkiShizu/ComfyUI-animetimm) and saves the results as per-image `.txt` files.

> **Requires [ComfyUI-animetimm](https://github.com/MakkiShizu/ComfyUI-animetimm) to be installed first.** This node is a companion extension that reuses the model loading and inference logic from `AnimeTimmNode`.

## Features

- 📁 **Folder batch processing** — point at a directory, tag every image inside
- 📝 **Per-image `.txt` output** — each `image.png` → `image.txt`, same name
- ♻️ **Model reuse** — loads the model once via AnimeTimmNode, reuses for all images
- ⏭️ **Skip existing** — optionally skip images that already have a `.txt` file (resume support)
- 🎛️ **Full parameter control** — threshold, model selection, tag categories, underscore replacement

## Installation

### Prerequisites

Install [ComfyUI-animetimm](https://github.com/MakkiShizu/ComfyUI-animetimm) first — this node depends on it.

### Recommended

- Install via [ComfyUI-Manager](https://github.com/ltdrdata/ComfyUI-Manager).

### Manual

- Navigate to `ComfyUI/custom_nodes` in your terminal.
- Clone the repository:
  ```bash
  git clone https://github.com/zzczzcx1/ComfyUI-BatchAnimeTimm.git
  ```
- Restart ComfyUI.

## Usage

1. Add the **📁 Batch AnimeTimm Tagger** node to your workflow (search `Batch AnimeTimm` or look under the `AnimeTimm` category)
2. Set the parameters:

| Parameter | Type | Default | Description |
|---|---|---|---|
| `folder_path` | STRING | *(empty)* | Folder containing images to tag |
| `output_dir` | STRING | *(empty)* | Where to save `.txt` files. Leave empty = same as `folder_path` |
| `threshold` | FLOAT | `0.35` | Confidence threshold (lower = more tags) |
| `model_repo` | Dropdown | `convnextv2_huge` | AnimeTimm model to use |
| `include_general` | BOOL | `True` | Include general tags |
| `include_character` | BOOL | `False` | Include character tags |
| `include_artist` | BOOL | `False` | Include artist tags |
| `include_rating` | BOOL | `True` | Include rating tags |
| `replace_underscore` | BOOL | `False` | Replace `_` with space in tags |
| `use_custom_threshold` | BOOL | `False` | Use custom threshold instead of model default |
| `file_extensions` | STRING | `.png,.jpg,.jpeg,.webp,.bmp,.gif` | Comma-separated extensions to process |
| `skip_existing` | BOOL | `False` | Skip images that already have a `.txt` file |

3. Click **Queue Prompt**
4. The `summary` output shows processing statistics

## Output Format

Each image generates a same-named `.txt` file containing comma-separated tags:

```
long_hair, breasts, looking_at_viewer, blush, open_mouth, multiple_girls, ...
```

## How It Works

The node internally:
1. Scans `folder_path` for all files matching the given extensions
2. Loads each image as a ComfyUI IMAGE tensor
3. Calls the already-loaded `AnimeTimmNode` inference function (model loaded once, reused)
4. Writes the resulting tags to `output_dir/{basename}.txt`

## Acknowledgements

- [ComfyUI-animetimm](https://github.com/MakkiShizu/ComfyUI-animetimm) by [MakkiShizu](https://github.com/MakkiShizu) — this node reuses its `AnimeTimmNode` class at runtime
- Models from [animetimm](https://huggingface.co/animetimm) on HuggingFace

## License

MIT
