<p align="center"><img src="docs/images/icon.png" alt="LINA Reader" width="112"></p>

# LINA Reader · 英文原著阅读器

[下载 v0.9.4 Windows EXE](release/LINA-Reader-v0.9.4.exe) · [English](README.md) · [更新日志](CHANGELOG.md)

一款极简的本地阅读器：划词即保存、离线词典优先、积累生词并复习。不使用 Electron。

![阅读与生词栏界面示意](docs/images/reader-overview.png)

*使用原创示例书绘制的界面示意，非真实个人阅读截图。*

## 快速开始

- Windows x64，已安装 Python 3.9+ 和 Python Launcher（pyw.exe）。
- EXE 943,216 字节，约 **0.94 MB**，不包含 Python 解释器。
- 双击 EXE 自动安装到独立程序目录，首次创建桌面快捷方式。
- 安装后按 **Win + R → `LINA`** 启动；可删除下载的 EXE 或桌面快捷方式，不影响数据。
- 点击 **+ Import** 导入 [原创示例 PDF](examples/The%20Glasshouse%20at%20Dawn.pdf) 或 [EPUB](examples/The%20Glasshouse%20at%20Dawn.epub)。

## 核心功能

| 功能 | 操作 |
| --- | --- |
| 书架 | PDF、EPUB、TXT、Markdown；自定义封面、分类、删除书籍时选择是否保留生词 |
| 即时划词 | 多词自动拆分、边界补全、颜色标签与悬停翻译 |
| 自定义阅读 | 单页、双页、连续滚动；宽高、边距、背景、透明度、字体可调 |
| Focus | 拖动分隔线收起工具栏/生词栏，双击恢复；F 切换 Focus |
| 笔记 | + Note；单页底部展开当页词汇和笔记 |
| 生词本 | 日期、书籍、颜色索引；原文定位；HTML 生词本与复习 |

PDF 为文字提取重排，不支持无文字层扫描 PDF 或受 DRM 保护的电子书。

## 词典与复习

![离线词典和复习功能界面示意](docs/images/dictionary-review.png)

- 内置 **3,630 个 YAYA 英中词条**。离线直接查询。
- 顶栏 **+ Dictionary**：选择语言后导入 JSON、CSV、TSV、TXT、YAYA/LINA HTML。
- 自定义词典优先，未翻译的生词联网后自动补充。已有手工修改的词义不会被导入覆盖。
- 在线翻译使用 Google/MyMemory 等端点，无需 API Key；免费端点可用性和限额取决于网络。选中的文字会发送到服务商；选择 Offline dictionary 可避免联网查询。
- 生词本支持编辑、掌握、删除和 20 词一轮的复习；正确淡绿、错误淡红。自动切换时间可设为 5/20/50/100 ms，正误一致，复习结束显示完整结果。
- Download HTML 是独立快照；需要修改用户数据库时使用 Open vocabulary 在线本地页面。

[下载示例词典 CSV](examples/dictionary-sample.csv)。CSV 前两列为 `word,meaning`，IPA 可选。

## 数据与更新

![软件和用户资料分离示意](docs/images/storage.png)

- 程序本体：`%LOCALAPPDATA%\Programs\LINA Reader\LINA.exe`
- 用户数据：`%LOCALAPPDATA%\LINA Reader`
- `Library` 收纳导入的原始书籍；删除桌面的原文件不影响导入副本。
- `data/reader.sqlite3` 保存生词、笔记、封面、进度、自定义词典与设置。
- Settings → Backup profile 生成完整 `.lina` 备份；Restore profile 恢复。
- 更新前备份，关闭旧程序（Settings → Quit Reader），双击新版即可替换本体。

发布包不包含个人书架、原文批注、生词学习记录、阅读进度或隐私路径。YAYA 仅包含用户授权提供的词典条目。

## 构建及公开发布

```bash
python build.py --verify-official
```

依赖已内置。输出位于 `dist/`。完整源码、预构建 EXE、样例和测试均已收录。

详见 [开发与发布说明](docs/DEVELOPMENT.md)、[许可证说明](LICENSE.md) 与 [第三方素材](docs/THIRD-PARTY.md)。正式公开仓库前需确认 YAYA 词典及背景图的公开分发权限，并选择希望授予他人的开源许可证。项目目前未擅自授予通用开源许可。
