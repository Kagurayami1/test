# Todo：工件管理页

- ID：W01-W02
- 状态：`[x]`
- 依赖：S01-S03、C01、C03
- 旧项目：`WorkpieceManagerPage.qml`、`WorkpieceBridge`
- 当前实现：`REMAKE/pages/workpiece_manager/WorkpieceManagerPage.*`、`WorkpieceManagerController.*`、`WorkpieceCatalogModel.*`、`WorkpieceCategoryModel.*`、`WorkpieceFilterModel.*`、`WorkpieceCardView.*`

## W01 目录、分类和搜索

交付：STL/PCD 扫描、分类计数、搜索、选择保持和刷新。

验收：页面首次激活扫描，手动刷新重新扫描；大目录在后台且可取消；空目录、嵌套分类、大小写扩展名和搜索组合有测试。

## W02 卡片与详情

交付：工件卡片网格、缩略图槽、焊缝徽标、元数据、详情开关、双击预览和选中定位。

建议文件：`pages/workpiece/WorkpieceManagerPage.*`、`WorkpieceCatalogModel.*`、`WorkpieceCategoryModel.*`、`WorkpieceCardView.*`、`WorkpieceDetailPanel.*`。

验收：

- [x] 使用 Model/View，不保留模板卡片作为真实数据。
- [x] 刷新、筛选、重命名后选择同步正确。
- [x] 无选择时详情不显示陈旧数据。
- [x] 布局按 B00 基准重新核对，不把当前草稿当完成依据。

## 交付边界

- 首次激活和手动刷新均通过可取消后台任务扫描；目录可由 `NEWVISI_WORKPIECE_ROOT` 配置，未配置时使用应用运行数据目录下的 `workpieces/`。
- 卡片与详情保留 1:1 尺寸的 STL/PCD 缩略图槽，当前使用明确的格式占位图，不在本 Todo 中加载 VTK。
- 双击卡片和“大窗口预览”只发出稳定的工件路径请求；持久 VTK 页面由 W04-W05 交付。
- 新增、重命名、删除和分类修改按钮保留原槽位但明确禁用；文件操作由 W03 交付。
