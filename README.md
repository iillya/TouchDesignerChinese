# TouchDesignerChinese

[下载正式版 v1.0.6](https://github.com/iillya/TouchDesignerChinese/releases/tag/v1.0.6)

安装前请保存工程。软件运行时，只要补丁文件可安全写入就能继续安装，重启软件后生效。仅在文件确实被占用且确认对应进程时，安装器才会询问是否强制关闭。工程关联失败时可用中文快捷方式启动。

TouchDesigner 简体中文显示补丁，当前正式版本 **1.0.6**，适用于 Windows x64 **TouchDesigner 2025.32460 / 2025.33230**。安装版和插件版共用一份核心，均包含参数面板宽度修复。

两种交付：

安装步骤见 [安装说明.txt](source/install-guide.txt)。

- 安装版：`dist/TouchDesignerChineseInstaller1.0.6.exe`，安装后通过「TouchDesigner 中文版」启动，或使用已配置的 `.toe` 工程关联。已安装的插件会让位给启动器，避免重复接入。
- 插件版：`dist/TouchDesignerChinesePlugin1.0.6.zip`，版本 1.0.6，包含代码审查及参数面板宽度修复；版本与文件哈希见 `dist/plugin-build1.0.6.json`。薄适配器 `TDChinesePlugin.dll` 通过官方 Custom DAT 扫描入口加载同目录的 `TDChinese.dll`，无需在工程中创建节点。使用方式见 [PLUGIN.md](PLUGIN.md)。交付文件名自动使用统一版本号。

由同一构建生成的两种包装共用同一个 `TDChinese.dll` 二进制及三份词库／接口／组件资源。插件适配器只负责官方入口、核心 ABI／版本检查及可选状态 DAT，不包含翻译或 Hook 实现。启动器负责启动接入；控制、语言／快捷键配置、字体、测量、匹配、输出保护及兼容解析都在共享核心中维护。`build.ps1 -Plugin` 一次构建输出核心、启动器和适配器；安装器和插件打包从同一构建目录读取载荷，`sharedCore` 清单逐文件记录哈希。安装版与插件版 1.0.6 从同一次构建打包，版本和共享载荷分别记录在 `dist/installer-build1.0.6.json` 与 `dist/plugin-build1.0.6.json`。

只替换界面显示副本、字体及测量结果，保留参数键、脚本、节点实际名称、路径、用户文字和输出。菜单按钮、快捷键、快捷方式及工程关联属于附加功能。

快捷键设置面板的关闭、录入、恢复默认、取消、确定按钮支持悬停高亮，保留按下、键盘焦点及禁用状态。窗口在独立 UI 线程运行，宿主保持可响应。默认 F12，右键菜单栏「中/英」可修改。

普通单次语言切换立即处理；连发请求合并，在 SDK 帧中刷新，返回当前语言的请求跳过刷新。配置后台串行保存。未匹配官方组件定义、且包含自定义参数的页签组保留原文，防止普通词条覆盖用户页签。翻译缓存满时只淘汰最久未使用的一项，避免整批清空。

词库采用仓库统一的 UTF-8 `sp-translation-v1` JSON，共 16,453 项。此前新增的 104 项可见 UI 译文覆盖 glTF、POP、布局和新版官方组件，1.0.4 保持词库不变。`v1` 表示词库或接口协议，不是软件交付版本。匹配包含精确优先、规范化、有界模糊匹配和 `%1`～`%99` 占位符；来源隔离及歧义拒绝规则保持。

1.0.2 改为按共享三元组计数筛选模糊候选，避免重复存储和排序同一候选；阈值、候选顺序、歧义拒绝和计算预算保持。隐藏或禁用的菜单按钮忽略延迟到达的释放／设置回调。待处理的语言请求先于菜单节点查找轮询，避免节点消失时跳过本帧请求处理。性能样本与验收范围见 VALIDATION.md。

同一份 DLL 和一套兼容资源按结构识别接口，不按宿主版本选择资源。现有 84 项接口契约中，72 项保留签名、12 项结构推导；统一资源现含 251 组官方组件定义，保留此前 235 组并加入新版的 16 组变更。安装版本轮实测 **2025.33230**，此前实测为 **2025.32460**；不据此承诺任意版本或所有 UI 均已覆盖。验证结果与限制见 [VALIDATION.md](VALIDATION.md)。

## 工程结构

- `source/native/display_hook.cpp`：来源识别、显示副本、字体／宽度、中英切换、安装及回滚。
- `source/native/display_resources.h`：有界文件快照与组件定义解析，失败时保留已校验的数据。
- `source/native/display_cache.h`：按线程及来源隔离的有界 LRU 查找缓存，包含未命中结果。
- `source/native/language_switch.h`：SDK 刷新节流及后台串行配置保存。
- `source/native/signature_search.h`：有界、唯一的签名查找。
- `source/native/instruction_graph.h`：有界指令解码、可达调用图、参数来源及刷新绑定解析。
- `source/native/host_image.h`：受长度限制的 x64 PE 头、节表和导入范围校验。
- `source/native/interface_profile.h`：单套接口契约及结构推导角色，不包含宿主版本分支。
- `source/native/translation_matching.h`、`translation_templates.h`：模糊与占位符匹配，不依赖 Qt。
- `source/native/ui_control.cpp`、`menu_control.py`、`launcher.cpp`：GUI 线程接入、菜单栏按钮和独立启动器；菜单脚本编译时嵌入 DLL。
- `source/native/plugin_api.h`、`plugin_entry.cpp`：核心与薄插件之间的版本化 ABI、官方 DAT 入口和状态节点。
- `source/package_common.py`：两种包装共用的版本、核心构建来源校验、资源清单和可回滚发布工具；`source/package_plugin.py` 与 `source/inno/package.py` 只处理各自交付格式。
- `source/native/hotkey_dialog.h`、`hotkey_config.h`：右键快捷键弹窗、单键录入、配置校验及原子保存。
- `source/inno`：白名单打包和隔离安装脚本。
- `source/tests`：匹配、来源、字体、排版、输出、生命周期、失败回滚及生产模式回归。
- `source/tools`：只读宿主检查、元数据采集、缺项审计、组件定义生成及可续跑批处理。
- `translations/dictionary_zh.json`：与仓库其他汉化项目一致的 UTF-8 `sp-translation-v1` JSON 词库；`translations` 保存原文到译文的映射，上下文限定键保留，换行、制表符与反斜杠使用 JSON 标准转义。
- `compatibility/native-ui-v1.sig`：当前完整的原生接口契约。
- `compatibility/palette-ui-v1.templates`：自带组件识别资源。
- `third_party/zydis`：未修改的 Zydis／Zycore 合并源码及 MIT 声明，编译时静态链接。

## 编译与验证

需要 Visual Studio 2022 C++ x64 Build Tools。构建、测试工程、报告和模型必须放在工程外：

```powershell
python -B .\source\tools\workspace_hygiene.py
.\source\build.ps1 -OutputDirectory "$env:TEMP\TouchDesignerChinese-build" -Check
python -B .\source\tests\maintenance_boundary.py
python -B .\source\tools\workspace_hygiene.py
```

编译使用 `/W4 /WX /O2`。`-Check` 编译并运行独立的匹配和签名搜索回归。`-FontPixelProbe` 仅供专门的字形像素检查；两种打包入口均拒绝该诊断构建及未明确记录探针状态的旧构建。正常发布前需重新构建并通过校验。

工作区检查不删除文件，也不依赖 Git 忽略规则判断干净状态。它检查构建目录、缓存、诊断日志和过期交付；保留 `source/tests` 的回归源码。诊断报告必须写到工程外，Python 命令入口会在导入本地模块前禁用字节码缓存。当前占位符匹配会检查同一模板的不同有效拆分，出现不同译文时保留原文，仍受原有候选与计算预算限制。

`-Check` 还验证指令边界、分支、重复调用、文字参数来源、移动的虚表槽位／缓存字段，以及歧义拒绝。`-InterfaceProbe` 可额外构建只读的 `ProbeNativeCalls.exe`，用于映射 PE 并检查指定签名之间的调用关系；它不执行宿主入口或安装 Hook。运行时诊断可用 `TDCH_WriteCompatibilityReport` 输出当前实际解析的接口和调用点。

安装器最低系统要求为 Windows 10 1607 x64，与语言控制使用的 DPI API 一致；当前只实机验证上述 TouchDesigner 版本，不能将安全拒绝规则当作其他版本兼容证明。

原生中文字体接入会检查宿主字体目录中的 Microsoft YaHei UI 常规和粗体；菜单文字还需要 Windows 的 `Fonts/msyh.ttc` 文件。缺少相应字体时拒绝对应接入，不以空白或方框文字作为成功。

```powershell
python -B .\source\tests\run_host.py --installation "C:\Program Files\Derivative\TouchDesigner" --root "$env:TEMP\TouchDesignerChinese-build\test-production" --script .\source\tests\production_boundary.py --timeout 180
```

宿主测试只创建自己的临时工程和进程，使用独立 Windows 桌面，不控制鼠标键盘。测试目录拒绝指向源码工程，重复工程拒绝覆盖；退出或超时后清理所持有的进程句柄。全目录协调器冻结构建与采集源码，同时校验报告、哈希及记录数量；串行和并行运行均受同一检查记录锁保护。

启动 `TDChineseLauncher.exe`；默认 F12 或左键「中/英」切换，右键「中/英」修改快捷键。设置保存到 `%LOCALAPPDATA%/TouchDesignerChinese/hotkeys.ini`，保存失败时保留旧快捷键并在弹窗提示。「Bilibili 神说要凑数汉化」按钮打开作者主页。可用 `--host` 指定 TouchDesigner 可执行文件。安装包 `TouchDesignerChineseInstaller1.0.6.exe` 使用与 Nuke 相同的完整中文 Inno Setup 安装流程，包含产品图标、署名、快捷方式、工程关联、安装占用检查、升级前备份和卸载恢复。选择 TouchDesigner 安装根目录（包含 bin 文件夹），默认创建带 TouchDesigner 图标的桌面和开始菜单快捷方式，并提供 `.toe` 工程关联选项；之后从“TouchDesigner 中文版”或工程启动。Windows 已指定其他默认应用时，在工程“打开方式”中选择 TouchDesigner 中文版；安装器不改写 Windows UserChoice。原关联在卸载或取消关联任务时恢复，用户随后更换的默认应用保留。已有同名快捷方式保留。安装包只向该目录的 ChineseLauncher 子目录写入 DLL、启动器、词库、两项共享兼容资源、图标、说明、验证记录和许可证。卸载不改动原程序，并保留自行添加的文件及 settings.ini 中的其他配置。安装器支持有归属记录的 1.0.0 正常升级。升级前校验备份，成功后只清理本安装器记录且哈希未改变的备份；未知文件、用户修改的备份及独立词库保留。0.1.x 自动迁移与 TSV 主词库迁移已移除，未归属的旧文件请先自行备份或移开。当前验证范围与已知边界见 VALIDATION.md。

## 词库格式

词库根对象使用 `$schema: "sp-translation-v1"`、`language: "zh-CN"` 和 `translations` 字符串映射。换行、制表符、反斜杠和引号只按 JSON 标准转义一次；不再使用 TSV 的 `@tdch-escaped-v1:` 包装。组件名、组件限定文字、参数键／标签、节点标题和节点图标各有独立的 `@tdch-…-v1:` 来源前缀。`@tdch-op-caption-v1:` 只用于真实创建算子表格，不能用于改写普通标签或用户表格。 `@tdch-menu-v1:参数键|选项原文` 只在通过原生实时绑定检查的内置或完整自带定义菜单中使用；收起的选项和展开行采用相同限定译文及测量。未知或叠加来源前缀、重复键、错误格式标识、非字符串译文、非法 UTF-8、无效 JSON 转义和超限内容拒绝加载。

接口资源 `native-ui-v1.sig` 保留 84 项的完整顺序。第 14、28、30、31、39、49、54、64、65、66、67、71 项允许精确的 `@derive-v1` 指令，其他位置或畸形指令拒绝加载。开发检查可提供旧的完整签名作为附加断言，仍须与结构证明一致；交付始终只有一份共享接口资源。未减少对象布局及输出边界的必需接口。

`-InterfaceProbe` 还生成 `ProbeInterfaceStructure.exe`：它以不执行入口的方式映射宿主 PE，验证这 12 项结构接口及字体 COW 布局，输出 JSON。该只读结果不能代替实际接入及界面／输出回归。`source/tests/interface_structure_boundary.py` 使用新旧核心库、独立旧字节参考及错误断言检查；`font_copy_boundary.py` 不加载外部 Palette 资源，单独验证字体构造、中文测量、COW 和析构。

## 尚未完成

完整 UI 汉化仍在开发：历史元数据审计列出 818 条标签／页签／菜单未命中精确词条（含需保留英文的技术名称），5,940 条帮助待补；本次代码审计未重跑全量元数据采集。展开菜单已补入限定来源与中文测量／绘制，其他组件和动态状态仍需扩大实绘验证；完整窗口、DPI、其他版本及完整词库审校未完成。此前全目录队列停于 152／924 项，是采集进度，不能当作汉化率或当前构建的完整验证。

## 第三方声明

本补丁静态链接 Zydis／Zycore 用于指令解码。其合并源码与原许可保存在 `third_party/zydis`。以下 MIT 声明随二进制一并提供；本项目原有许可证见 LICENSE。

```text
The MIT License (MIT)

Copyright (c) 2014-2024 Florian Bernd
Copyright (c) 2014-2024 Joel Höner

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

安装器构建先准备工程外运行目录，再编译带图标的启动器及安装检查 DLL：

```powershell
.\source\build_inno.ps1 -BuildDirectory "$env:TEMP\TouchDesignerChinese-build" -Check
python -B .\source\inno\package.py --build "$env:TEMP\TouchDesignerChinese-build" --output "$env:TEMP\TouchDesignerChinese-package"
```

`--test-mode` 将关联登记重定向至专用测试注册表、将快捷方式重定向至临时安装内，且不登记系统卸载项。`source/tests/installer_features_boundary.py` 验证关联备份／恢复、重复安装、取消选项、用户修改保护、图标载荷、文件占用、错误宿主和未归属文件拒绝。正式关联只在 HKCU 注册私有 ProgID，不修改官方 ProgID；一个安装器同时管理一个宿主目录。
