# Todo：工件导入与操作对话流程

- ID：W03
- 状态：`[x]`
- 依赖：W01-W02、C03
- 界面：文件选择、重命名、删除确认及缩略图反馈

交付：导入 STL/PCD、sidecar 处理、重命名、删除和异步缩略图。

当前实现：`REMAKE/pages/workpiece_manager/WorkpieceCommandController.*`、`WorkpieceManagerPage.*`、`WorkpieceCatalogModel.*`、`WorkpieceCardView.*`、`REMAKE/services/WorkpieceDataService.*`、`ThumbnailService.*`。重命名与删除对话框的固定布局已经存在于 `WorkpieceManagerPage.ui`，本 Todo 直接接线，不重复创建第二套对话框 UI。

验收：

- [x] 文件由用户选择并交给服务处理，不写死示例路径。
- [x] 取消、同名、只读、非法名称和 sidecar 同步有测试。
- [x] 每个缩略图任务拥有独立上下文，过期结果不覆盖新选择。
- [x] 导入/重命名/删除成功后只刷新当前工件页模型。

## 交付边界

- 导入使用系统文件选择器；STL/PCD 在后台分块复制到当前分类，同名文件按旧主线追加序号，源目录存在同名 weld sidecar 时同步复制，并保留源修改时间。
- 重命名和删除在后台执行；非法名、Windows 保留名、目标同名和只读文件均返回明确失败，成功时同步处理 weld sidecar 与缩略图缓存。
- STL 缩略图使用 C03 的 CPU 几何数据生成等轴实体预览并写入版本化缓存；每个请求携带独立 path/request-id/generation，后发请求会使旧结果失效。PCD 继续显示明确的格式占位，不伪造点云截图。
- 默认缓存位于应用运行目录的 `workpiece-thumbnails/`，可用 `NEWVISI_WORKPIECE_THUMBNAIL_ROOT` 指定部署或测试目录；不使用旧仓库绝对路径。
- 分类新建不在 W03 当前范围内；持久 VTK 大预览与焊缝工具条仍由 W04-W05 交付。
