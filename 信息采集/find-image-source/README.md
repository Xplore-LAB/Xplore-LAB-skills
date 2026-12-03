# 图片素材溯源

find-image-source 通过参考图或局部截图查找网上同款图标、插画和照片。两种模式均输出候选原图、匹配依据和可核实的来源链接。

- **视觉匹配**。用原图或局部截图反向搜图，再通过像素、轮廓和宽高比对候选排序。
- **理解后搜索**。提取对象、配件、配色和构图特征，到指定素材站查找并逐图核对。

## 安装与使用

将整个 find-image-source 目录复制到宿主的 skills 目录。视觉匹配和关键词检索的步骤、网站入口与交付格式见 [SKILL.md](SKILL.md)。

- 「用 $find-image-source 的视觉匹配模式找这张图里的同款图标」
- 「用 $find-image-source 的理解后搜索模式，只查 Flaticon」

## 本地比对工具

可选脚本依赖 Python 3 和 Pillow。它可混合读取本地图和公开图片直链，并支持裁剪参考图后排序。

    python scripts/compare_images.py reference.png candidate-a.png candidate-b.jpg --rank

完整参数见脚本的 --help。[网站与查询示例](references/search-sites.md)

## 许可证

[MIT](LICENSE)
