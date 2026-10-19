# TouchDesignerChinese

TouchDesigner 简体中文显示补丁，开发中。只替换显示副本及其字体和测量；保留参数键、脚本、节点实际名称、路径、用户文字和输出。菜单按钮、快捷键及安装器的快捷方式／工程关联属于附加功能。当前交付版本统一为 1.0.0，安装包固定命名为 TouchDesignerChineseInstaller.exe，正式发布前保持此版本号。同一份 DLL 和同一套兼容资源按结构识别接口，不按宿主版本号或哈希选择资源。当前审查构建在 2025.32460 完成 17 组宿主回归；2025.33230 只有此前构建的结构和接入证据，本轮未复测，完整界面待正常激活后验证。实际范围见 [VALIDATION.md](VALIDATION.md) 首节。

2026-10-16 全面复审统一了审校工具与原生运行时对 JSON 元数据的 Unicode 和嵌套深度校验；打包器在启动编译器前验证实际打包的词库字节，避免生成运行时无法加载的安装包。清理重复键集合及不可达的重复校验，加载时移动译文以减少复制；用户标签、输出保护和英文模式下不再进行注定不会采用的标签翻译查询。实际词库解析的 C++ 分配次数由 109,146 次降至 82,475 次；该局部结果不代表全软件帧率。四个生产编译单元静态分析无告警，17 组宿主、33 步安装和 10 步旧版迁移回归通过。词库译文、版本号和共享兼容资源保持不变。

词库已统一为 `translations/dictionary_zh.json`，采用仓库通用的 `sp-translation-v1` 格式。13,892 条逻辑词条与格式转换前逐项一致，包含上一轮校订的 174 条译文。运行时直接加载 JSON，构建、审校、采集和安装打包同步使用该文件。受管理的旧主词库在升级前校验备份，安装成功后退役；用户独立添加的文件保留。

此前修复网络编辑器右键菜单 Display／Layout 已有词条未用于级联标题缓存绘制的问题，显示为“显示”“布局”。新增分派边界检查和两组宿主针对性回归；版本仍为 1.0.0。

2026-10-15 的全面复审修复了刷新接口识别的寄存器失效／分支绕过误判，以及安装占用检查中的进程退出竞态；工程关联冲突提前至旧版迁移之前检查，并保留用户既有“打开方式”项的数据及类型。中文缓存标签绘制的无显式来源路径由两次原生取文／临时销毁降至一次，生产模式不再更新多余诊断计数；清理重复签名文本副本、无用参数、菜单包装与重复命名代码。大路径缓冲区移到堆，版本号由 source/version.h 统一。未改动词库和兼容资源，未据局部调用次数变化宣称整体帧率提升。

采用原生 UI 的 RTTI、虚表、指令解码和调用关系识别接口。未识别或资源不完整时拒绝接入，保留英文。当前资源包含 84 项接口定义，其中 72 项保留机器码签名，12 项按结构和调用关系自动推导；另有 235 组自带组件参数键／标签定义和 13,892 条词条。这些数量不代表界面汉化率。

2026-10-15 的通用改造使用 Zydis 指令解码：除原有 4 项结构推导外，系统表格布局、参数选择绘制及绑定、面板帮助绑定、节点预览绘制、默认字体工厂与字体构造／析构也改为结构识别。通过共同主基类确定虚表覆盖关系，通过控制流及指针来源验证成员访问，拒绝绕过赋值、调用后失效或歧义的候选。帮助绑定由多个事件方法共同证明同一张拥有者虚表，不任取一个方法地址。

字体对象大小从实际工厂的分配及构造调用取得，字体副本按实际大小分配并对齐；其私有虚表按实际方法数量和字形方法身份建立。构造头部、COW 参数块、字体面及坐标字段另做指令语义校验，防止仅找到新函数后仍按错误布局读写。调用点、字符串 ABI、部分字段及对象布局约束仍保留；未知结构会拒绝接入。通用适配不等于已经验证所有历史或未来版本。

同日全面代码审查进一步修复了语言刷新队列中的失效标签访问、指令隐式寄存器写入遗漏、分支绕过参数赋值的误判，以及 PE 节区重叠的拒绝校验。合并运行时和只读探针的签名解析，修复探针错误索引被当作合法输入及签名基准不识别自动推导项的问题；删除重复的接口指针和未使用导入。补齐专用参数标签绘制路径的直接用户面板诊断，防止只记录 getter 而漏掉真实绘制。英文／输出保护下的普通缓存标签绘制直接沿用原生路径，减少多余取文与临时字符串，字体参数比较复用单次结果；启动与消息回调的大路径缓冲区改用堆内存。实际检查与性能测量见 [VALIDATION.md](VALIDATION.md) 首节。

显示匹配从 Nuke 移植，包含精确优先、空白／大小写／全角拉丁规范化、名称别名、有界模糊匹配和整句 `%1` 至 `%99` 占位符。不同译文存在歧义时保留原文；方向、开关、输入／输出、数字、路径和表达式受保护。中文字体使用 Microsoft YaHei UI，测量与绘制使用相同显示文字。自带组件多义词按完整参数键／标签定义限定来源。

2026-10-15 按用户截图补入组件库目录树标题 `Derivative → 官方组件`，使用 Palette 限定词条，保留原目录、数据、节点名及其他位置的同名文字。参照 Nuke，在顶部菜单栏“帮助”后、原“帮助文档”前加入两个蓝色按钮「中/英」和「Bilibili 神说要凑数汉化」。悬停使用宿主原生手形光标和 Nuke 的蓝色混合背景，移出及失焦清除悬停；左键松开时触发，拖出后松开取消。作者按钮打开 Nuke 使用的主页链接。右键「中/英」打开快捷键设置：点击当前按键开始录入，Esc 取消录入，“确定”保存，“取消”放弃，“重置”恢复待保存的 F12。支持与 Nuke 相同的单个字母、数字、功能键及导航键，不接受组合键；录入时不切换语言。默认 F12，修改后立即生效，重启保留。按钮按实际字体和 DPI 测量，不再创建浮动语言窗口；验证和交付见 [VALIDATION.md](VALIDATION.md) 首节。

2026-10-15 补词轮新增 813 条：62 条组件限定文字、314 条菜单限定文字、1 条参数键限定文字，以及 436 条普通词条／帮助。组件库已采集的 398 个不同帮助原文均有译文，其中本轮补齐 397 条；数学公式保留原式并增加中文说明，品牌、格式名、数字、路径及用户命名继续保留。同步修复无普通订阅值的原生参数标签接入，Curve POP 的 Segment 已实绘为“分段”。交付和实际绘制证据见 [VALIDATION.md](VALIDATION.md) 首节。

2026-10-15 的代码审计修复了语言切换后的参数窗口缓存重绘，以及连续切换调用原生刷新时缺少宿主脚本锁的崩溃。刷新只在已绘制的宿主 UI 线程执行，并重新检查原生回调；未知运行时拒绝接入。另修复限定译文缓存串用、未知参数来源误译、PE／资源读取边界及测试启动器子进程生命周期，合并重复采集分支，减少字体热路径的重复处理。当前构建、回归、性能及原程序哈希证据见 [VALIDATION.md](VALIDATION.md) 首节；后续历史记录中的旧构建不代表当前交付。

2026-10-07 的代码审查清理了未使用的 Nuke 专用模板分支、旧的缺省资源接入和重复回滚代码；修复了测试尺寸记录未清空、失败回滚释放仍被引用的跳转内存、协调器并发写检查记录等问题。接口识别现在复用一次 RTTI 索引及签名结果，生产运行减少诊断计数和无效翻译工作。验证证据和边界见 [VALIDATION.md](VALIDATION.md)。


2026-10-13 补入参数标签的真实缓存绘制路径与专用测量接口。测量和绘制按同一份实时参数绑定选择组件限定译文；用户自定义参数标签保持原文。新增的长中文标签回归验证实际原生绘制、双语恢复和非空用户输出，不能以 getter 命中代替绘制通过。显示审计逐页面／菜单状态区分实绘、仅取文、错误译文、未审校显示及宽度溢出。播放器定位点、预览帧和 BPM 相关 26 条译文已按上下文统一；完整词库审校仍未完成。

同日修复展开菜单行的来源、取文、测量和绘制。通过菜单行、按钮、列表、回调控件及原参数定义的实时关联判定来源，未知绑定保持原文；只在单次同步调用中复用判定。独立隐藏宿主中，25 个自带噪声菜单项和 2 个同名用户项验证通过，长译文需要 168 像素、原生布局分配 176 像素。10 组相关回归和新增菜单测试通过；这些证据不代表所有窗口完成。

Bitwig 片段组件另完成 3 页、13 个额外菜单状态的实绘复采；修正摇摆节奏的错译并补齐片段标签，894 条尺寸观察没有溢出。数字和节奏分数按原菜单元数据保留；已观察的 54 个不同实绘原文中，46 个取得对应译文，8 个为数值。仅取文和未取得中文观察的上下文继续单列。

语言切换还会刷新已跟踪的系统标签显示副本，解决原生面板纹理未失效而继续显示英文的问题。窗口布局、错误列表、电影导出和 MIDI 映射的指定标签实际重绘与双语恢复通过，原文字参数及输出保持不变。

2026-10-13 的术语审校另修正／补入 50 条记录：类别 TOP 等缩写与普通位置词 Top 区分；创建算子列表使用专用 `@tdch-op-caption-v1:` 译文，色阶、合成、查表映射等名称与普通参数分开。Notch 软件名保留，空节点和 SSAO 使用清楚、较短的显示名；同步修正节点标题和图标。退出确认按钮及带动态文件名的保存提示已补齐，文件名与路径保持原样。创建列表、节点标题和九种节点图标的实际绘制／英文恢复通过；这批审校不代表全词库或全部窗口完成。

2026-10-14 按两小时上限审校现有译文：修正 297 条现有记录，为 59 个已有词语的使用位置增加限定译文。数学平方／倒数／平方根、音频方波／脉冲、合成模式等通过真实菜单所属参数键区分；保持几何方形、路径根等原含义。纠正每帧计算、计算耗时、归一化位置、刚体速度、内容保护及几何节点名称。42 类节点图标跨 7 个算子家族绘制／英文恢复通过；14 个语义菜单案例及 27 页、790 次尺寸观察通过相应检查。未识别或用户定义的菜单不采用限定译文，原参数和输出保持不变。已知剩余多义位置和未实绘标签见 [VALIDATION.md](VALIDATION.md)，这些修正数量不代表完整 UI 覆盖率。

2026-10-15 优先补用户直接可见的文字：右键显示／排列菜单增加 21 项，七类创建列表增加 72 项短名称译文。修复原生退出默认按钮绕过普通标签路径的问题：对确认过的 `UI_LabeledLook` 默认保存退出动作使用受限显示副本；测量由原生布局使用较宽的中英文副本和对应字体，保留回车图标及原始动作。参数窗口缓存重绘已在后续代码审计中修复。完整 UI 仍未完成：创建窗口的 Search 纹理提示、原生 Confirm 标题，以及 Clip／Field／Add／Fit 等需要按算子家族进一步限定的位置仍在待处理列表中。

## 工程结构

- `source/native/display_hook.cpp`：来源识别、显示副本、字体／宽度、中英切换、安装及回滚。
- `source/native/signature_search.h`：有界、唯一的签名查找。
- `source/native/instruction_graph.h`：有界指令解码、可达调用图、参数来源及刷新绑定解析。
- `source/native/host_image.h`：受长度限制的 x64 PE 头、节表和导入范围校验。
- `source/native/interface_profile.h`：单套接口契约及结构推导角色，不包含宿主版本分支。
- `source/native/translation_matching.h`、`translation_templates.h`：模糊与占位符匹配，不依赖 Qt。
- `source/native/ui_control.cpp`、`menu_control.py`、`launcher.cpp`：GUI 线程接入、菜单栏按钮和独立启动器；菜单脚本编译时嵌入 DLL。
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
.\source\build.ps1 -OutputDirectory "$env:TEMP\TouchDesignerChinese-build" -Check
python -B .\source\tests\maintenance_boundary.py
```

编译使用 `/W4 /WX /O2`。`-Check` 编译并运行独立的匹配和签名搜索回归。`-FontPixelProbe` 仅供专门的字形像素检查；正常构建不包含该输出字体探针。

`-Check` 还验证指令边界、分支、重复调用、文字参数来源、移动的虚表槽位／缓存字段，以及歧义拒绝。`-InterfaceProbe` 可额外构建只读的 `ProbeNativeCalls.exe`，用于映射 PE 并检查指定签名之间的调用关系；它不执行宿主入口或安装 Hook。运行时诊断可用 `TDCH_WriteCompatibilityReport` 输出当前实际解析的接口和调用点。

安装器最低系统要求为 Windows 10 1607 x64，与语言控制使用的 DPI API 一致；当前只实机验证上述 TouchDesigner 版本，不能将安全拒绝规则当作其他版本兼容证明。

原生中文字体接入会检查宿主字体目录中的 Microsoft YaHei UI 常规和粗体；菜单文字还需要 Windows 的 `Fonts/msyh.ttc` 文件。缺少相应字体时拒绝对应接入，不以空白或方框文字作为成功。

```powershell
python -B .\source\tests\run_host.py --installation "C:\Program Files\Derivative\TouchDesigner" --root "$env:TEMP\TouchDesignerChinese-build\test-production" --script .\source\tests\production_boundary.py --timeout 180
```

宿主测试只创建自己的临时工程和进程，使用独立 Windows 桌面，不控制鼠标键盘。测试目录拒绝指向源码工程，重复工程拒绝覆盖；退出或超时后清理所持有的进程句柄。全目录协调器冻结构建与采集源码，同时校验报告、哈希及记录数量；串行和并行运行均受同一检查记录锁保护。

启动 `TDChineseLauncher.exe`；默认 F12 或左键「中/英」切换，右键「中/英」修改快捷键。设置保存到 `%LOCALAPPDATA%/TouchDesignerChinese/hotkeys.ini`，保存失败时保留旧快捷键并在弹窗提示。「Bilibili 神说要凑数汉化」按钮打开作者主页。可用 `--host` 指定 TouchDesigner 可执行文件。安装包 `TouchDesignerChineseInstaller.exe` 使用与 Nuke 相同的完整中文 Inno Setup 安装流程，包含产品图标、署名、快捷方式、工程关联、安装占用检查、升级前备份和卸载恢复。选择 TouchDesigner 安装根目录（包含 bin 文件夹），默认创建带 TouchDesigner 图标的桌面和开始菜单快捷方式，并提供 `.toe` 工程关联选项；之后从“TouchDesigner 中文版”或工程启动。Windows 已指定其他默认应用时，在工程“打开方式”中选择 TouchDesigner 中文版；安装器不改写 Windows UserChoice。原关联在卸载或取消关联任务时恢复，用户随后更换的默认应用保留。已有同名快捷方式保留。安装包只向该目录的 ChineseLauncher 子目录写入 DLL、启动器、词库、两项共享兼容资源、图标、说明、验证记录和许可证。卸载不改动原程序，并保留自行添加的文件及 settings.ini 中的其他配置。安装器可直接升级已登记的初版 0.1.0：安装器核对同一目录的注册记录和卸载路径，先逐文件校验备份，再移除旧补丁的卸载记录并安装新版（支持登记的 uninsNNN 卸载编号）；原设置和用户自加词典保留。旧文件、原词库和设置的恢复副本保存在 ChineseLauncher/.inno/legacy-backups，卸载新版也会保留。未登记的独立文件仍需先备份或移开，避免接管未知文件。当前仍是通用适配验证版，新版完整界面回归待正常激活后完成。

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
