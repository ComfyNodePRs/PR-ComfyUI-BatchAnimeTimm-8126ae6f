# ComfyUI-BatchAnimeTimm

[English](README.md)

一个专门用于数据集打标的 ComfyUI 输出节点：调用
[ComfyUI-animetimm](https://github.com/MakkiShizu/ComfyUI-animetimm)，批量处理文件夹中的图片，并为每张图片写入同名 UTF-8 `.txt` 标签文件。

> **必须先安装配套节点 ComfyUI-animetimm。** 本项目复用它的模型加载和推理逻辑，不会再打包或下载一份重复的 AnimeTimm。

## 功能特点

- 一个节点、一次排队即可处理整个数据集目录
- `image.png` 对应生成 `image.txt`
- 模型只加载一次，整个批次持续复用
- `skip_existing` 支持中断续跑
- 可设置阈值、模型、标签类别和下划线格式
- 支持 ComfyUI 取消按钮
- 提前检测同名冲突，避免静默覆盖标签
- 原子写入，任务中断时不会留下只写了一半的 TXT

## 安装

### ComfyUI Manager / Registry

1. 安装 **ComfyUI-animetimm**。
2. 安装 **ComfyUI-BatchAnimeTimm**（Registry ID：`batch-anime-timm`）。
3. 重启 ComfyUI。

### 手动安装

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/MakkiShizu/ComfyUI-animetimm.git
git clone https://github.com/zzczzcx1/ComfyUI-BatchAnimeTimm.git
```

在 ComfyUI 使用的同一个 Python 环境中安装上游依赖，然后重启：

```bash
python -m pip install -r ComfyUI-animetimm/requirements.txt
```

## 使用方法

1. 在 `AnimeTimm` 分类中添加 **Batch AnimeTimm Tagger**。
2. 填写图片目录；如需分开保存，再填写输出目录。
3. 选择模型和标签参数。
4. 点击运行；`summary` 输出包含最终统计。

仓库内提供可导入的示例：[`workflow_example.json`](workflow_example.json)。

| 参数 | 默认值 | 说明 |
|---|---|---|
| `folder_path` | 空 | 图片目录，只扫描目录顶层 |
| `output_dir` | 空 | TXT 保存目录；留空表示和图片相同目录 |
| `threshold` | `0.35` | 最低置信度阈值 |
| `model_repo` | `animetimm/convnextv2_huge.dbv4-full` | AnimeTimm 模型 |
| `include_general` | `True` | 通用标签 |
| `include_character` | `False` | 角色标签 |
| `include_artist` | `False` | 画师标签 |
| `include_rating` | `True` | 分级标签 |
| `replace_underscore` | `False` | 把下划线替换为空格 |
| `use_custom_threshold` | `False` | 忽略模型提供的逐标签最佳阈值 |
| `file_extensions` | `.png,.jpg,.jpeg,.webp,.bmp,.gif` | 逗号分隔的扩展名 |
| `skip_existing` | `False` | 已有目标 TXT 时跳过，不覆盖 |

## 输出与安全规则

- TXT 使用 UTF-8，内容为逗号分隔标签。
- 默认会替换已有 TXT；启用 `skip_existing` 后保留已有文件。
- 动态 GIF 只使用第一帧。
- `cat.jpg` 与 `cat.png` 都会对应 `cat.txt`。节点会在推理前发现该冲突并停止，同时列出冲突文件。
- 模型加载失败时任务会立即失败，不会创建空 TXT，也不会把失败统计成成功。
- 损坏或无法读取的图片会在汇总中列出，并让 ComfyUI 任务显示失败；已经成功写入的文件会保留，可启用 `skip_existing` 后继续。

## 开发与测试

使用具备 ComfyUI 常规 `torch`、`numpy`、Pillow 依赖的 Python 环境运行：

```bash
python -m unittest discover -s tests -v
```

## 鸣谢

- [ComfyUI-animetimm](https://github.com/MakkiShizu/ComfyUI-animetimm)，作者 [MakkiShizu](https://github.com/MakkiShizu)
- [animetimm](https://huggingface.co/animetimm) 模型

## 许可证

MIT
