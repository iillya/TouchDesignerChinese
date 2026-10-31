# TouchDesigner 中文显示插件 1.0.1

这是独立插件版，使用 TouchDesigner 官方 Custom OP 扫描入口自动启动现有显示层汉化。无需专用启动器，也无需在工程内创建节点、DAT 或脚本。现有 1.0.1 启动器版另行保留，两种交付共用词库与显示层实现。

## 安装和使用

1. 关闭 TouchDesigner。
2. 将压缩包内的 **TouchDesignerChinese 文件夹**放到 Windows“文档”目录下的 `Derivative/Plugins`。最终路径为 `文档/Derivative/Plugins/TouchDesignerChinese/TDChinesePlugin.dll`。文档目录可能被 Windows 重定向至 OneDrive，请以实际“文档”位置为准。
3. 正常启动原版 TouchDesigner，首次出现“New Plugin Detected”时核对插件路径并允许加载。以后更新 DLL 时，软件可能再次询问。

默认中文显示；顶部“帮助”后的「中/英」或 F12 切换语言，右键「中/英」设置快捷键；作者署名按钮、悬停效果、词条匹配、字体测量与输出保护均保留。语言和快捷键设置仍保存在 `%LOCALAPPDATA%/TouchDesignerChinese`，与启动器版共用。

工程切换不需要重新放置插件。普通使用不创建任何汉化节点；DAT 创建列表中的 **Chinese UI Status** 只是可选诊断算子，创建或删除它不会启用／卸载全局汉化。它输出版本、状态和错误信息。

如果仍通过旧中文启动器打开软件或 `.toe`，插件会主动让位，由原启动器版工作。需要使用插件版时，直接通过原版 TouchDesigner 打开工程。切换工程导致软件启动新进程时，插件会在新进程中重新自动加载，不会因为继承旧启动标记而停用。不要在全局和工程 Plugins 目录中同时放置多份插件。

卸载时关闭所有使用该插件的 TouchDesigner 进程，再移除本插件文件夹。无需改注册表或工程文件；用户语言／快捷键配置保留。需要临时停用时，可以在启动该进程前设置环境变量 `TDCH_PLUGIN_DISABLED=1`，或关闭软件后移出插件文件夹。

## 兼容与边界

当前实测为 Windows x64 **TouchDesigner 2025.32460**，编译使用该安装自带的 C++ SDK。插件加载接口的兼容性不等于底层显示接口全部兼容；仍使用一套共享接口资源，未知结构或无效资源会安全停止汉化。2025.33230 及其他版本尚未完成本插件版完整验证。

只修改显示副本、字体与测量，不修改参数键、脚本、节点真实名称、用户文字和输出。插件 DLL 在进程内保持加载，关闭软件后再更新或卸载，不支持运行中强制热卸载。

本插件不是 Derivative 官方汉化。官方加载机制说明：<https://docs.derivative.ca/Custom_Operators>。Zydis／Zycore 许可见 `THIRD_PARTY_LICENSES.txt`，项目许可见 `LICENSE`。

## 构建

```powershell
.\source\build.ps1 -OutputDirectory "$env:TEMP\TDChinese-plugin-build" -Plugin -Check
python -B .\source\package_plugin.py --build "$env:TEMP\TDChinese-plugin-build" --output "$env:TEMP\TDChinese-plugin-package"
```

可用 `-SdkDirectory` 指定官方 DAT SDK 头文件目录。构建与打包均在工程外进行，打包验证代码来源、版本、插件导出、词库和归档哈希。安装目录中无需 Python 环境或额外运行库。
