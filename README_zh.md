# ComfyUI-BatchAnimeTimm

[English](README.md)

一个 ComfyUI 自定义节点，**批量给文件夹内所有图片打标签**，使用 [ComfyUI-animetimm](https://github.com/MakkiShizu/ComfyUI-animetimm) 进行推理，并将结果保存为与图片同名的 `.txt` 文件。

> **需要先安装 [ComfyUI-animetimm](https://github.com/MakkiShizu/ComfyUI-animetimm)。** 本节点是其扩展插件，运行时复用 `AnimeTimmNode` 的模型加载和推理逻辑。

## 功能

- 📁 **文件夹批量处理** — 指定一个目录，自动处理其中所有图片
- 📝 **逐图保存 .txt** — 每个 `image.png` → `image.txt`，文件名完全对应
- ♻️ **模型复用** — 通过 AnimeTimmNode 加载模型一次，后续所有图片复用
- ⏭️ **跳过已存在** — 可选跳过已有 `.txt` 的图片（支持中断续跑）
- 🎛️ **完整参数控制** — 阈值、模型选择、标签类别、下划线替换

## 安装

### 前置要求

先安装 [ComfyUI-animetimm](https://github.com/MakkiShizu/ComfyUI-animetimm)。

### 推荐方式

- 通过 [ComfyUI-Manager](https://github.com/ltdrdata/ComfyUI-Manager) 安装。

### 手动安装

- 在终端中进入 `ComfyUI/custom_nodes` 目录。
- 克隆仓库：
  ```bash
  git clone https://github.com/zzczzcx1/ComfyUI-BatchAnimeTimm.git
  ```
- 重启 ComfyUI。

## 使用方法

1. 在工作流中添加 **📁 Batch AnimeTimm Tagger** 节点（搜索 `Batch AnimeTimm` 或在 `AnimeTimm` 分类下查找）
2. 设置参数：

| 参数 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `folder_path` | STRING | *(空)* | 图片所在文件夹路径 |
| `output_dir` | STRING | *(空)* | txt 保存目录，留空则同 folder_path |
| `threshold` | FLOAT | `0.35` | 置信度阈值，越低 tag 越多 |
| `model_repo` | 下拉列表 | `convnextv2_huge` | AnimeTimm 模型 |
| `include_general` | BOOL | `True` | 通用标签 |
| `include_character` | BOOL | `False` | 角色标签 |
| `include_artist` | BOOL | `False` | 画师标签 |
| `include_rating` | BOOL | `True` | 评级标签 |
| `replace_underscore` | BOOL | `False` | 下划线替换为空格 |
| `use_custom_threshold` | BOOL | `False` | 使用自定义阈值 |
| `file_extensions` | STRING | `.png,.jpg,.jpeg,.webp,.bmp,.gif` | 要处理的扩展名 |
| `skip_existing` | BOOL | `False` | 跳过已有 txt 的图片 |

3. 点击 **Queue Prompt** 运行
4. `summary` 输出口显示处理统计

## 输出格式

每张图片生成一个同名 `.txt` 文件，内容为逗号分隔的标签：

```
long_hair, breasts, looking_at_viewer, blush, open_mouth, multiple_girls, ...
```

## 鸣谢

- [ComfyUI-animetimm](https://github.com/MakkiShizu/ComfyUI-animetimm) by [MakkiShizu](https://github.com/MakkiShizu) — 本节点运行时复用其 `AnimeTimmNode` 类
- 模型来自 HuggingFace [animetimm](https://huggingface.co/animetimm)

## 许可证

MIT
