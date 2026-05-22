# 工件 STL 库

将 `.stl` 模型文件放在本目录，可用子文件夹做**二级分类**：

```
stl/
  结构件/
    子类型A/
      part1.stl
  焊接件/
    part2.stl
  root_part.stl          → 归入「未分类」
```

启动软件后打开 **工件管理**：左侧分类与工件列表会同步扫描结果，中间为缩略图网格，点击可在右侧预览 3D 模型。

焊缝高亮（大窗口预览）仅读取与工件同主名的 **`*.welds.json`**（如 `part.stl` 或 `part.sampled.pcd` 配 `part.welds.json`），不会从 STL 网格自动提取棱边。

CAD 源文件（STEP）请放在 `resources/data/`，转换后的 STL/PCD/焊缝 JSON 放在本目录。

缩略图缓存目录：`runtime/stl_thumbnails/`
