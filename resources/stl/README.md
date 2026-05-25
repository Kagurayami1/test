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

### STL 与点云/焊缝坐标

- 点云、焊缝 JSON 使用 **CAD 装配坐标（mm）**。
- 部分软件导出的 STL 会整体平移（与 PCD 包围盒一致但原点不同）。加载 `part.stl` 时，若同目录存在 `part.sampled.pcd` 或 `part.pcd`，程序会**自动平移 STL** 使与点云对齐；仅有 STL 时则按 `welds.json` 对齐。
- 最佳实践：从与点云相同的 CAD 坐标系导出 STL，或始终保留同主名 PCD。

CAD 源文件（STEP）请放在 `resources/data/`，转换后的 STL/PCD/焊缝 JSON 放在本目录。

缩略图缓存目录：`runtime/stl_thumbnails/`
