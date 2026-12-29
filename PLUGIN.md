# TouchDesigner 中文显示插件 1.0.6：共享核心版

当前源码维护共享核心插件，面向 Windows x64 **TouchDesigner 2025.32460 / 2025.33230**。本地交付包为 `dist/TouchDesignerChinesePlugin1.0.6.zip`，版本 **1.0.6**，包含本轮代码审查修复；`dist/plugin-build1.0.6.json` 记录版本、载荷和 ZIP 哈希。ZIP 和配套清单的文件名由打包脚本读取统一版本号自动生成。

两种入口共用同一个 `TDChinese.dll` 二进制、词库、接口资源和官方组件定义。`TDChinesePlugin.dll` 只是官方 Custom DAT 加载适配器和可选状态 DAT，不包含第二套翻译或 Hook 实现。菜单、快捷键、语言保存、字体／测量、匹配、输出保护、兼容解析及回滚均在共享核心维护。

## 安装与使用

安装步骤见随包 `安装说明1.0.6.txt`（[单独查看](dist/安装说明.txt)）。

1. 关闭使用该插件的 TouchDesigner。
2. 解压 `TouchDesignerChinesePlugin1.0.6.zip`，将其中的 **TouchDesignerChinese 文件夹**放入 Windows“文档”目录的 `Derivative/Plugins`，保留两个 DLL 及资源目录。文档位置可能重定向至 OneDrive。
3. 同目录须同时存在 `TDChinesePlugin.dll` 和 `TDChinese.dll`。正常启动原版 TouchDesigner，首次出现“New Plugin Detected”时核对路径后允许加载；更新 DLL 后可能再次询问。

不要同时在全局和工程 `Plugins` 中放置同名插件，也不要将旧版 DLL 与新核心混装；新版宿主会报告同名算子冲突。备份和移除旧插件时保留用户自行添加的文件，勿在运行中强制替换或卸载。

默认中文；F12 或顶部“帮助”后的「中/英」切换，右键设置快捷键。配置仍在 `%LOCALAPPDATA%/TouchDesignerChinese`，与启动器共用。无需专用启动器，也无需在工程里放置节点、DAT 或脚本。

**Chinese UI Status** DAT 仅供诊断；删除它不会关闭汉化。工程切换创建新进程时插件重新自动加载。通过中文启动器或已关联 `.toe` 打开工程时，插件适配器让位，避免重复接入。

临时停用可在启动进程前设置 `TDCH_PLUGIN_DISABLED=1`。卸载时关闭相关宿主，再移除插件拥有的文件；语言和快捷键配置保留。此前已按用户要求安装共享核心开发版供测试，本轮代码审查未替换正在测试的安装文件。

## 构建与统一维护

```powershell
.\source\build.ps1 -OutputDirectory "$env:TEMP\TDChinese-shared" -Plugin -Check
.\source\build_inno.ps1 -BuildDirectory "$env:TEMP\TDChinese-shared" -Check
python -B .\source\package_plugin.py --build "$env:TEMP\TDChinese-shared" --output "$env:TEMP\TDChinese-plugin-package"
python -B .\source\inno\package.py --build "$env:TEMP\TDChinese-shared" --output "$env:TEMP\TDChinese-installer-package" --test-mode
python -B .\source\tests\plugin_packaging_boundary.py --build "$env:TEMP\TDChinese-shared" --classic-build "$env:TEMP\TDChinese-shared" --installer-manifest "$env:TEMP\TDChinese-installer-package\package-build.json"
```

只构建安装版时省略 `-Plugin`，不需要 Custom DAT SDK。薄适配器固定使用 2025.32460 的 common-v1 / DAT-v4 官方 SDK，以兼容两种宿主；`-SdkDirectory` 可指定该 SDK 的头文件目录（默认 `C:\Program Files\Derivative\TouchDesigner.2025.32460\Samples\CPlusPlus\DAT`）。编译期拒绝误用 common-v3 头文件；核心编译不依赖该 SDK，也不因入口选择改变实现或资源。

两种打包通过 `package_common.py` 共用版本、核心来源校验、四项文件清单、暂存快照校验和可回滚发布工具。`sharedCore` 记录 ABI 与 DLL／资源哈希，配对检查要求两种包装完全一致。编译期间源码变化、陈旧／修改过的核心或资源、混装适配器均拒绝打包。运行时适配器校验 ABI 和版本；缺失或不兼容时保留英文，不从其他目录搜索替代核心。

两种交付各自携带核心文件，但核心只编译和维护一份。测试同样复用快捷键、菜单、参数刷新、配置、性能和输出断言，仅加载、工程重载及让位行为有专用检查。

## 验证边界

2026-11-24 的 1.0.4 修正版与安装版共用更新后的 SDK 引导。暂停工程的插件核心启动、菜单与中英切换在 2025.32460 和 2025.33230 通过。此项测试调用真实共享核心接口，首次自动发现插件的 Allow 流程另行处理。

注册入口另有独立回归，直接调用 DLL 的 `FillDATPluginInfo`，检查真实 SDK 的支持／拒绝分支和重复注册。`Tdchinese` 符合名称规则；接口协商拒绝时不能读取或填写不兼容结构。此时插件状态为 `-4`，具体原因保存在 `%LOCALAPPDATA%\TouchDesignerChinese\plugin-registration-error.log`（仅失败时写入）。宿主仍可能用“无效 opType”提示这类拒绝；日志用于区分接口不兼容和名称问题，不代表支持其他 TD 版本。2026-11-05 修复 32460 的加载失败：原适配器使用 33230 的 common-v3 头文件，32460 只支持 common-v1，导致 API 被拒绝、注册名留空。现改用 32460 官方 SDK 编译同一适配器，并保留失败诊断；核心仍共用一份。

2026-11-03 修复标题宽度补偿的像素／布局单位混用，避免参数面板被额外撑宽。新增真实宿主回归：原版普通窗口宽 622 像素，旧核心变为 2301，修复后中英文均保持 622；参数模型和偏好未变。缓存标题、字体布局及生产路径／用户输出检查通过。当前本地 ZIP 已包含此修复，更新后需重新启动 TouchDesigner。

本轮实际自动加载、无常驻节点、可选状态 DAT、菜单／快捷键、参数刷新、配置重载、用户输出、工程切换、无效资源／缺失核心拒绝、停用、启动器共存及性能场景通过。详情见 [VALIDATION.md](VALIDATION.md)。不承诺所有窗口、DPI、历史／未来版本或全部词条均已覆盖。

只改显示副本、字体和测量，保留参数键、脚本、节点真实名称、路径、用户文字与输出。核心在进程内保持加载，不支持运行中热卸载。本插件不是 Derivative 官方汉化。官方机制见 [Custom Operators](https://docs.derivative.ca/Custom_Operators)，Zydis／Zycore 许可随包提供。
