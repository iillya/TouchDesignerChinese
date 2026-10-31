# 2026-10-31：安装版 1.0.2 / TouchDesigner 2025.33230

本轮审查安装版的匹配与缓存、显示来源、字体／排版、切换与配置、启动器、安装归属／回滚及打包流程。插件 ZIP、插件说明和全局插件冻结，词库 16,453 项、84 项接口契约及 251 组官方定义均保持不变。只适配本轮实测的 Windows x64 2025.33230。

改动：模糊候选按共享三元组计数，避免重复候选索引的分配和排序，保持原候选顺序、阈值、歧义拒绝、关键字保护及工作预算。菜单释放／设置回调检查隐藏与禁用状态，待处理语言请求在查找菜单节点前轮询。没有为了清理而删除仍有引用的内部函数。安装升级测试改用包中的实际版本号命名步骤。

验证：最终 `/W4 /WX /O2` 构建与 3,342 项原生检查通过；4 个生产编译单元 `/analyze` 无告警；52 项维护检查、79 份 Python 语法检查及 26 项安装进程归属检查通过。当前宿主只读结构探针通过。新旧实现 2,001 组模糊查询结果一致，集中候选合成样本耗时 4,182.40→371.63 毫秒；这是匹配算法样本，不代表整个宿主提速比例。

23 类真实宿主功能场景通过，覆盖启动器与快捷键、按钮与主菜单、官方页签／Palette、固定标题 8 算子／39 页、长标签与展开菜单宽度、中文字体、参数／面板提示、帮助生命周期、节点标题、算子创建、匹配副本、用户输出、生产路径、接入失败回滚、切换刷新和配置重载。最终嵌入菜单脚本改动后复测受影响的启动器、快捷键、按钮、刷新和重载。正常／悬停菜单截图已检查，字形完整且没有边界截断。参数、用户文字、原模型及输出像素保护断言保留。

曾加入的前台主窗口限制在初轮导致两项 SDK 虚拟交互失败，已撤回并通过最终回归；未修改输入保护断言掩盖失败。重载夹具首轮缺少预存配置，补齐新的独立英文配置后通过；原失败日志保留。历史独立旧字节参考夹具缺失，未伪造或计为通过，也不据此承诺其他宿主版本。

最终隔离安装包的 36 步功能检查通过，包含 1.0.1→1.0.2 升级、配置保留、关联备份／恢复、快捷方式碰撞保护、重复安装、取消选项、用户修改保护、文件占用、错误宿主与未归属文件拒绝，原宿主副本哈希不变。安装测试与宿主退出分开串行执行。生产包、源码提交、实际升级和发布资产校验信息以发行资产 `release-manifest.json`、`SHA256SUMS.txt` 为准。

独立串行性能：214 个标签，540 个请求合并为 34 次实际切换；SDK 轮询 p95 0.93 毫秒，帧间隔 p95 28.05 毫秒。80 次同步调用 p95 1.81 毫秒，最大冷启动样本 374.29 毫秒。最终语言与保存配置一致，偏好、用户文字及输出像素不变；不保证复杂工程没有峰值。

核心 SHA-256：`3bd0f075a06ff7a8bb762ee027882c5893c58e16efee5e50a826ad36b19f8b9c`。证据：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/review-1.0.2-20261031-160513`，见 `handoff.md`、`build-final.log`、`static-analysis/`、`matching-differential.log`、`host-results.json`、`final-host-results.json`、`reload-host-results.json`、`performance-results.json`、`installer-features/installer-features.json` 和发布清单。完整窗口、其他 DPI、其他版本及完整词库审校不在已完成声明内。

以下为历史记录，旧哈希、计数、未发布状态和插件描述不代表 1.0.2。

---

# 2026-10-31：安装版 1.0.1 / TouchDesigner 2025.33230（历史）

本轮仅维护 Windows x64 安装版；插件包、插件说明和全局插件冻结。以下旧记录均属历史证据，不代表当前宿主或当前 DLL 的验收。

当前核心 SHA-256：`68ef98dd46627cf5cb85550dfca754a2fdacc752dcfdbc2a789bf7621d3026e1`。`/W4 /WX /O2` 构建及 3,342 项原生检查通过，51 项维护检查通过。词库 16,453 项（新增 104 项），共享官方组件定义 251 组，保留原有 235 组。

当前构建实测：固定标题 8 个算子 / 39 页 / 12 项指定标题全部通过；主菜单、YaHei UI 实际字形绘制、参数提示、用户输出保护通过。此前 18 个新版内置算子与 16 个变更 Palette 资源的定点采集全部通过；旧 DLL 的通过记录不能代替本次新增显示路径的回归。菜单测试已去除旧版固定 12 项数量约束，仍要求每个实际标签全部命中译文。展开菜单夹具经有界尾部结构识别及只读指令图核对后，实际行绘制、长译文宽度、字体、英文恢复和用户菜单保护全部通过；未知结构仍拒绝。缺失独立旧字节夹具的测试不计入通过。51 项维护及 79 份 Python 语法检查通过。

当前版本测试模式安装包 30 步功能检查通过，宿主副本原文件哈希不变。当前核心的官方页签、Palette、长标签宽度、内置标签来源隔离和生产路径复测通过。旧测试中两项预期译文已校准到现有上下文词条“按编号”和“负值标志”，保留原词库。生产包清单与哈希见 `dist/package-build.json`；真实安装升级的结果另记于上述证据目录的 `install-final.log` 及安装后核验报告。未执行 GitHub 发布、推送或提交。

独立串行性能样本：214 个标签、540 个输入请求合并为 28 次实际切换，SDK 轮询累计 21.80 毫秒、p95 0.79 毫秒；帧间隔 p95 26.04 毫秒。80 次同步调用的 p95 为 1.83 毫秒，存在 350.13 毫秒冷启动最大样本。最终语言与保存配置一致，参数、偏好、用户文字及输出像素不变。此样本不保证复杂工程没有峰值。

证据目录：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/installer-33230-20261031-142507`，见 `build-final2.log`、`verify-host-results.json`、`final2/verify-constant_label_boundary/parameter-display-catalog.json`、`installer-features-final2/installer-features.json`、`final2/verify-language_switch_performance/language-switch-performance.json`、`handoff-current.md`。完整窗口、其他 DPI、其他版本和完整词库审校未完成，不宣称全部 UI 已覆盖。

---

# 2026-10-27：独立插件版 1.0.1（启动器版保留，历史记录）

新增 `TDChinesePlugin.dll` 官方 Custom DAT 加载入口，复用同一套显示层核心、16,349 条词典和共享兼容资源。正常启动原版 TouchDesigner 时自动初始化，无需启动器、无需在工程里放置插件节点。可选 Chinese UI Status DAT 仅提供状态信息，删除该节点不停止汉化。

- 官方注册函数不直接调用私有显示接口；等待宿主解释器可用后排队回调，再在 SDK 帧中完成接入。传递实际 HMODULE 绑定 ctypes，重命名 DLL 的测试也通过。
- 对当前 PID 的有效启动映射让位，避免与保留的旧启动器重复安装钩子。工程切换继承旧进程标记时，验证映射归属后清理失效标记，新进程自动加载插件。支持 `TDCH_PLUGIN_DISABLED=1`；资源错误保留原界面与输入。
- 保留全部菜单按钮、悬停、快捷键设置、配置持久化、匹配、字体和输出保护；没有编辑正式程序、用户工程、系统插件目录或工程关联。
- 12 类插件场景覆盖自动加载、可选状态 DAT 生命周期、重命名入口、损坏资源回退、菜单、快捷键与重启读取、八页语言刷新、540 次输入请求的性能／数据保护、禁用和旧启动器共存。后续补充真实工程进程交接：插件→新进程、旧启动器→新进程、失效启动标记三项通过。源码的启动器模式构建和实际启动也通过。
- 初版工程切换测试只得到旧进程退出 0，未产生后继完成报告，不作为通过证据。修正测试为 Job 管理初始进程及所有后继，并要求第二个工程实际生成完成报告；直接／旧启动器两条路线都确认新 PID、菜单、语言切换与输出保护，最终活动进程为 0。另验证退出 0 但没有报告会被拒绝。先前三个私有测试后继仅在核对命令行与创建时间后关闭，证据保存为 `successor-cleanup.json`。
- 插件与启动器模式的原有 C++ 检查通过；两项新增／修改编译单元静态分析无告警，18 项插件打包／原子发布检查、51 项维护检查、78 份 Python 语法检查通过。打包核对构建输入、版本、x64 插件导出、JSON 词库、ZIP CRC 与逐文件 SHA-256，普通 DLL 改名不能作为插件发布。
- 测试通过官方的工程级 Plugins 目录完成隔离自动扫描；全局安装路径依照官方用户 Plugins 机制，不向当前用户的真实插件目录写入测试文件。仅使用私有桌面窗口消息，没有系统鼠标／键盘输入。

插件 DLL SHA-256：`888b28351a70f352b850205134a0cc5c5eb85a91f4c099619b0da46306b3455d`。交付为 `dist/TouchDesignerChinesePlugin.zip` 与 `dist/plugin-build.json`。保留 `dist/TouchDesignerChineseInstaller1.0.1.exe`，其 SHA-256 仍为 `fbc4e62cf59e093dde1e03caa3053f2d540c2639d42520572b863303646f684f`；旧包清单和用户的 `更新连接.txt` 也逐字节保留。

实测范围仍为 **Windows x64 / TouchDesigner 2025.32460**。插件封装不消除私有显示 ABI、调用与布局约束；其他版本未完成本插件版完整验证，不能承诺全部兼容。未改译文或两项兼容资源。安装与卸载说明见 [PLUGIN.md](PLUGIN.md)。

证据目录：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/plugin-20261027-214518`。主要报告为 `plugin-final-host-results.json`、`handoff-host-results.json`、`host-handoff-*/plugin-project-boundary.json`、`host-handoff-*/job-completion.json`、`missing-receipt-rejection.json`、`plugin-packaging-final.log`、`maintenance-final.log`、`static-analysis/` 与 `final-summary.json`。

---

# 2026-10-27：1.0.1 全面审查与本地交付

本轮审查原生显示与字体、资源与缓存、接口解析与回滚、SDK／Windows 输入线程、快捷键窗口、启动器、安装与工程关联、打包和配套工具。先冻结现有工作区到外部证据目录；没有重置既有改动，也未修改 Nuke、八猴或正式软件文件。

## 修复与清理

- 快捷键面板五个按钮增加原生鼠标移入／移出跟踪和高亮；按下、禁用、键盘焦点独立处理，普通点击松开保留悬停，取消／失焦／销毁清除。仍使用独立 UI 线程，宿主保持可响应。
- 修复普通词条新增后覆盖用户自定义页签显示的问题。绑定到含自定义参数的非官方定义时，整组页签保留原文；完整匹配官方组件定义时保留限定翻译。该保护也作用于测量和绘制，作用域退出及嵌套后恢复，不污染全局缓存。该组内通用页签也会保留原文，这是对未能证明来源的文字采取的保守边界。
- 翻译查找缓存从满 2048 项整批清空改为有界 LRU；两个来源作用域及线程缓存继续隔离，保留未命中结果，目录代次变化才整体失效。持续插入 10,000 个一次性键时常用键仍命中，容量保持有界；不据此声称所有工程的帧率提高。
- 有界资源快照／组件定义解析独立到 `display_resources.h`，解析完整成功后才替换已校验定义；失败保留原值。查找缓存独立到 `display_cache.h`。
- 删除 0.1.0 自动卸载迁移、TSV 主词库迁移及专用旧迁移测试。保留 1.0.0 正常升级、归属检查、回滚和现用卸载 ABI；`v1` 协议名不是旧宿主兼容分支。
- 修复备份清理仅凭日期目录名认定归属的问题。新备份记录 Owner 与逐文件 SHA-256；无标记、未登记或哈希变化的备份保留。用户独立词库和设置不归安装器接管。
- DLL、启动器、安装支持模块、安装包和版本文件统一为 1.0.1。打包前读取暂存 PE 的固定文件／产品版本，拒绝旧二进制混入新版本，仍按同一快照生成白名单和哈希。

## 验证结果

- 最终构建 `/W4 /WX /O2` 通过；4 个生产编译单元 `/analyze` 无告警。共 3,368 项 C++ 检查、51 项维护检查、70 份 Python 语法检查通过。
- 本轮覆盖 **32 类真实宿主场景**。最终改动后对受影响的 13 类重新运行，全部通过；其余复用本轮未受后续改动影响的通过结果。覆盖快捷键与窗口生命周期、菜单与匹配、官方／用户页签、选择菜单、字体与排版、面板与表格、帮助生命周期、节点标题、算子创建、输出保护、未知结构拒绝、失败回滚和生产路径。
- 快捷键面板 443 项消息／像素检查通过；30 次窗口生命周期 GDI 数保持稳定，所有组件拥有的字体和画刷释放。真实宿主录入、Esc、取消、保存、恢复默认、Return 与重复按键通过。
- 最终版本化测试包 **36 步安装功能检查通过**，包括 1.0.0→1.0.1、同名文件／目录、未知备份、修改备份、图标／快捷方式、工程关联恢复及卸载。安装→已安装启动器启动→卸载端到端通过。只运行 TEMP 副本与专用 HKCU 命名空间，原软件哈希保持。
- 早期安装测试与宿主批量退出联跑时有一次无法确认进程状态，安装器安全拒绝且未继续替换。随后独立测试两次完整通过；保留严格拒绝规则，未用重试或放宽断言掩盖该结果。
- 当前核心库只读结构探针通过，确认 12 项推导与字体 COW 布局。历史独立字节对照测试因外部 `legacy-native-ui-v1.sig` 参考夹具缺失未完成，未将其计入通过；当前真实接入、结构探针、移动槽位／字段及歧义拒绝检查已完成。
- 使用测试进程的窗口消息与隐藏控件；未移动鼠标、发送系统键盘输入或切换用户桌面。

## 性能与兼容范围

最终六面板、214 个标签测试中，540 个输入请求形成 26 次实际切换，SDK 轮询累计 16.33 毫秒、p95 0.518 毫秒；帧间隔 p95 23.01 毫秒。用户文字、参数、偏好与输出像素不变，最终语言配置保存通过。原生同步刷新仍有约 16.3 毫秒的本地最大样本，不保证复杂工程没有冷启动峰值。

真实软件范围为 **TouchDesigner 2025.32460**。单份资源仍含 84 项接口（72 项签名、12 项结构推导）及 235 组官方组件定义，仍存在私有字符串 ABI、部分调用与布局约束；未识别结构拒绝接入。2025.33230 未完成本轮完整界面验证，不能声称任意历史或未来版本均支持。未重新执行全量 924 项界面采集，也未声称 UI 已全部翻译。

16,349 条词典及两项共享兼容资源与本轮开始时逐字节一致。最终 DLL SHA-256：`95e09c4711d6ac10a69a021147332d36a8cbc43174dce48851cb6f55b47aaed0`。唯一安装器文件名为 `dist/TouchDesignerChineseInstaller.exe`，完整安装器哈希见旁边 `package-build.json`。未执行 GitHub Release 或推送；本轮交付为本地安装包。

证据目录：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/review-1.0.1-20261027-172642`。主要文件为 `handoff.md`、`review-checks-summary.json`、`host-final-results.json`、`installer-features-versioned/installer-features.json`、`installer-full-versioned.log`、`current-host-structural.json`、`static-analysis-final/`、`maintenance-final.log`、`unchanged-resources.json`。

---

以下保留历史构建记录，仅作追溯；旧版功能、数量和“当前交付”字样不代表 1.0.1。

# 2026-10-27：词典更新与连发切换优化（历史 1.0.0 构建）

用户提供的词典已逐字节更新为运行词库，14,476 项增至 **16,349 项**：新增 1,873 项，修订 4 项，原有键无缺失。修订为两条带缩进的 Amplitude／dB 文案、ZigZag 和 Rerange。严格格式、UTF-8、上下文键及大小限制检查通过。词典 SHA-256：`c1a88f483374f9e8f826e5cc6bb8df31aea8ca3c39930689f83b183fc9ccad37`。

切换修改：

- 普通单次输入立即在 SDK 线程处理。连续输入保留最终请求，持续连发时以约 100 毫秒间隔合并刷新；末次输入静默约 40 毫秒后可在下一 SDK 帧落地。请求结果等于当前实际语言时跳过原生刷新，外部已选择相同语言时仍同步控件配置状态。
- 配置文件移到后台线程池串行保存。一次只运行一个写入者，排队请求合并为最新值；写入期间的新值按顺序补写，提交或保存失败保留待写状态并在一秒后重试。SDK 与窗口输入线程不再执行该文件 I/O。
- 菜单模块以 `ctypes.PyDLL` 保持 SDK 回调的 Python 锁，避免调用可回到 SDK／Python 的原生入口时反复释放／获取锁。[Python ctypes 文档](https://docs.python.org/3.12/library/ctypes.html#ctypes.PyDLL) 说明了这一调用行为。保留 SDK 线程限制、刷新重入保护和原有源数据／输出隔离。

对照使用同一份新词典、同一 DLL 接口资源，以及首选项、错误、影片导出、MIDI、窗口设置、性能监视六个实际面板，共跟踪 214 个系统标签；180 个连续帧中发送 540 条注册消息，不发送系统输入。

| 指标 | 修改前 | 修改后 |
| --- | ---: | ---: |
| 实际显示切换／刷新次数 | 180 | 26 |
| SDK 轮询累计耗时 | 353.39 ms | 15.93～34.59 ms（两次运行） |
| SDK 轮询耗时第 95 百分位 | 2.70 ms | 0.50～0.79 ms |
| 帧间隔第 95 百分位 | 23.42 ms | 22.75～23.96 ms |

最终语言与请求一致，后台保存完成，用户文本、偏好和非空用户输出像素不变。这些是本地输入连发场景的单轮对照，说明重复刷新和 SDK 占用减少；整体帧间隔仍约 23～24 毫秒，不能据此宣称全软件帧率提升。直接调用原生同步接口的冷缓存测试曾出现约 195 毫秒峰值，本轮未将此成本记作已消除。带明确等待的 400 条切换边界测试中，第 95 百分位约 48 毫秒、最大约 51 毫秒，包含连发末次输入的静默合并时间。

验证结果：

- `/W4 /WX /O2 /MT` 构建通过：40 项 JSON、2,584 项匹配／模板、407 项菜单／快捷键、26 项新增调度／后台保存、9 项启动器、86 项指令图、131 项解析契约、26 项安装进程检查。新增测试覆盖首次立即响应、静默与持续连发期限、偶数连发不刷新、刷新重入、外部语言状态同步、写入合并、写入中改值、后台线程、提交／保存失败和延迟重试。面板生命周期 GDI 48→48。
- 47 项维护检查和 71 个 Python 文件语法检查通过；本轮变更的 `ui_control.cpp` 及其新增头文件通过 MSVC `/analyze /W4 /WX`，无告警。
- **12 类真实宿主回归通过**：切换性能、八个参数页的 400 条切换边界、启动器、快捷键、署名菜单、主菜单、缓存标签、窗口标题、原生参数菜单、用户输出、关闭诊断的生产模式、保存英文状态后的新进程读取。保留中英还原、参数／命令／快捷键、原始模型与偏好、非空用户输出保护断言。重启读取验证 SDK 绑定保持 Python 锁，保存文件不被启动过程重写。

模糊与占位符匹配层沿用原逻辑：精确匹配后再做规范化／高置信模糊匹配，歧义保留原文；动态模板支持 `%1`～`%99` 并校验变量一致性。本轮不改变这两层算法。原生显示 Hook、两份共享兼容资源、安装策略和版本号未改；实测仍为 **2025.32460**，没有扩大其他宿主版本的兼容性结论。

证据目录：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/language-switch-20261027-155051`。包含进入本轮前的源代码、词典和安装包快照，词典差异、基线／最终性能记录、失败重试夹具、构建与静态分析、宿主回归；汇总见 `switch-summary.json`，阶段状态见 `handoff.md`。交付仍为唯一 `dist/TouchDesignerChineseInstaller.exe`，版本 1.0.0。

---

# 2026-10-26：面板与查看器词条补全（历史词典构建）

本轮只补充 JSON 词条与更新交付文档、安装包。运行时 DLL、启动器、安装辅助 DLL、版本号及两份共享兼容资源沿用已验证构建，没有修改源代码、系统界面定义、命令、快捷键、参数键或用户文件。

- 逐项检查安装目录 `Config/Applications` 的 66 份 `.ui` 定义，覆盖 `LOOKTEXT`、`LOOKTEXTSHORTCUT`、`LOOKICONTEXT`、`HELP` 和窗口标题，共 1,040 处文字、651 个不同标题／标签。补齐可翻译文字对应的词条；`x`、`y`、`z`、`N`、`x+90`、`y+90`、`%s` 和 TouchDesigner 产品名保持原样。数量是定义清单覆盖，未作为实际绘制覆盖率。
- 在新建私有桌面中读取初始系统界面，并打开首选项、性能监视、窗口设置、错误、影片导出与 MIDI 映射面板，检查 1,200 条显示模型记录。模型、文字源及偏好保持不变。另补 MIDI／窗口表头、导出面板的空白／换行变体；FPS、GPU、ID、快捷符号、路径、内部类型键和布局名称不按漏译处理。
- 共新增 **458 项**，词库从 14,018 项增至 **14,476 项**；原有 14,018 项译文逐项保持一致。原始 JSON 排列和换行格式保留，既有最后一项仅增加分隔逗号。没有修改属性名、脚本或快捷键标识。

补充范围包括三维查看器全部已提取菜单与子菜单、属性文字／向量／点／颜色、网格叠加、归位、导航、正交／透视、视口布局、显示选项、构造平面、吸附、选择／变换、TOP／CHOP／DAT 查看器、关键帧编辑器、连线／分组／参数菜单、模型／材质编辑、性能监视、窗口、MIDI 与影片导出。

| 原文 | 新增译文 |
| --- | --- |
| Display Attribute Text | 显示属性文本 |
| Display Attribute Vectors | 显示属性向量 |
| Grids & Overlays | 网格与叠加标记 |
| Homing Direction | 视图归位方向 |
| Adaptive Homing | 自适应视图归位 |
| Camera Navigation Modes | 摄像机导航模式 |
| Toggle Ortho/Perspective | 切换正交／透视 |
| Viewport Layout | 视口布局 |
| Ch / Par / Net | 通道／参数／网络 |

术语按实际用途审校：[Display Options](https://docs.derivative.ca/Display_Options) 的 Thin Attribute Range 是限制显示的索引范围，Thin Attribute Percentage 是稀疏比例；[Performance Monitor](https://derivative.ca/UserGuide/Performance_Monitor) 的 Long CHOPs 指超过 100 个采样的 CHOP；[TOP 查看器](https://derivative.ca/UserGuide/TOP) 的 Normalized Split 是各通道归一化分屏。新性能标签采用简短译文，避免固定宽度字段因解释性文字过长而拥挤。

验证：40 项严格 JSON 检查通过；真实宿主的原生临时文字对象检查覆盖全部 458 项及 **622 个原文／快捷键／空白变体**，逐项验证译文、原文不变、输出保护和英文还原。该检查验证原生取文与显示副本边界；实际面板绘制证据单独记录。主菜单、原生参数菜单、窗口设置、错误、影片导出、MIDI、系统窗口标题和带新增词条的用户输出回归通过，保留原始模型、偏好、命令／快捷键和非空用户输出像素断言。MIDI 的“通道”以及窗口表头另做实际绘制检查。

复测记录保留：快捷键首轮夹具在录入等待中超时，独立复跑通过；404 项隐藏菜单／快捷键检查通过，30 次面板生命周期 GDI 49→49。本轮没有修改快捷键代码，不将这些结果记作稳定性改进。窗口表头的临时夹具最初只识别标签绘制记录；其实际采用段落绘制，诊断记录中的原文字段已是绘制后的文字，临时夹具按该路径的实际记录语义检查，生产代码与用户保护断言不变。

实际宿主仍为 **2025.32460**。未逐个展开所有菜单、所有隐藏页面进行完整像素验收，也没有扩大已验证宿主版本范围。候选条目清单、622 项检查、实际面板绘制和未通过的中间诊断均保留在 `C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/panel-terms-20261026-110601`；最终结果见该目录 `panel-terms-summary.json`。交付保持唯一 `dist/TouchDesignerChineseInstaller.exe`，版本为 1.0.0。

---

# 2026-10-25：全面审查（历史运行时构建）

审查覆盖原生接入／回滚、PE 与接口解析、显示来源隔离、字符串／字体／缓存、菜单／快捷键、启动器、安装／关联／迁移，以及打包和词库工具。进入本轮前的修改与交付包已冻结保存；保留既有工作，未修改词库译文、第三方代码、版本号或共享兼容资源。

修复与清理：

- 实际宿主诊断发现 Windows 输入线程与 SDK／Python 线程可以不同，启动窗口线程还可能提前退出。旧路径从 Windows 消息 Hook 初始化私有 SDK 接口并创建菜单，实测在 `libTD+0x1e1f02c` 访问空指针；仅延迟创建仍会因错误线程限制而拒绝菜单操作。现在 Hook 仅通过宿主已加载解释器的 `Py_AddPendingCall` 排队，在 SDK 帧完成接入，再将输入 Hook 转接实际编辑器窗口线程。解释器按稳定导出识别、去重转发 DLL；缺失或多运行时歧义时拒绝，不猜测 Python 文件名、不另加载解释器。
- 快捷键面板由独立 UI 线程创建和分派消息，主窗口保持启用。移除 Hook 内的面板消息分派、主窗口禁用及 SDK 刷新。语言请求合并后由 SDK 帧处理，并防止刷新重入吞掉后续请求；Windows 标题只在其拥有线程刷新。配置写入移出输入 Hook。菜单定义未就绪时延后，缺字宽时不创建零宽按钮，根面板销毁时停止刷新。
- 词库、接口资源和组件参数模板统一按文件大小读取有界快照，拒绝增长、截断及超限；固定位置字节校验和调用点读取先验证 `.text` 边界。保留原有严格 ABI、刷新回调就绪和歧义拒绝条件，明确未就绪可重试，永久不兼容不放宽接入。
- 升级备份名称同时检查目录和普通文件，解决同名文件使安装中断。进程路径查询的 64 KiB 栈缓冲改为堆分配。删除重复 Handle 封装、未使用导入／访问器、死迁移标记和安装侧未用声明；保留已有卸载器仍使用的导出 ABI。可选工程关联冲突沿用安装策略：核心安装继续，保留原关联并警告。
- 审校工具对合法但超长的未知数字元数据只验证 JSON 语法，避免 Python 整数位数限制与原生运行时不一致；非字符串译文仍拒绝。组件模板改用快照切片解析；受保护、英文及无别名的节点标题／图标保留原字符串；关闭诊断时不再为记录复制显示文本。

构建与隔离检查：`/W4 /WX /O2 /MT` 通过；40 项严格 JSON、2,584 项匹配／模板、404 项菜单／快捷键、9 项启动器窗口／线程／引号、86 项指令图、131 项解析契约、26 项安装进程检查通过。菜单夹具包含真实 Hook、双线程接管、100 条排队请求合并、刷新重入、保存失败和 30 次面板生命周期；插件持有 GDI 归零，进程 GDI 49→49。四个生产编译单元 `/analyze /W4 /WX` 无告警；47 项维护检查和 69 个 Python 文件语法检查通过。

最终 DLL 在 **2025.32460 的 20 类真实宿主回归通过**：完整快捷键、启动器自动接入、署名菜单、语言控制刷新、生产模式、字体副本、原生选择菜单、用户输出、缓存标签、主菜单、字体布局、面板提示、系统标签、节点标题、创建算子列表、兼容拒绝、接入回滚、窗口标题、自带组件参数面板、匹配副本。快捷键另以新进程验证已保存 F9 的重启读取。实际右键入口、录入、Esc／取消、保存、重置、Return 录入、自动重复和中英切换通过，主窗口保持启用；面板截图已视觉检查。语言控制在八个参数页完成 16 次真实注册消息切换，布局、用户输出和英文恢复断言通过。14 个接入故障注入点逐一验证代码／虚表指纹完全恢复，之后可正常接入。

所有宿主仅使用本轮新建私有桌面及 TEMP 工程；未切换桌面、发送系统输入、接管现有进程、修改用户工程或覆盖已安装软件。测试保留参数／名称／脚本引用／偏好及非空用户输出保护断言。三处旧译文常量按现有词库修正；语言组合夹具改为等待启动器接入及实际显示状态生效，不以期望语言标记提前判定完成。测试编排失败、旧断言失败和诊断候选均保留日志，不计为最终通过。

安装策略回归通过 36 步功能检查与 10 步迁移检查，12 份恢复文件逐项验证。覆盖同名普通文件、工程图标／关联／快捷方式、可选关联冲突、TSV→JSON、独立用户词库保留、重复升级及卸载。测试使用本轮 TEMP 编译的旧格式契约夹具与专用 HKCU 命名空间；不声称重新测试了已发布的历史安装包。生产安装器逻辑完成测试后未再修改。

局部性能对照：235 组组件模板解析的 C++ 分配从 5,144 次降至 475 次；有界快照使累计请求字节从 450,329 增至 745,130，这是边界安全与峰值分配方式的取舍。18,000 次受保护标题／图标调用从 18,000 次分配降至 0，原文不变。72 条宿主签名与参考搜索结果完全相同；只读结构探针通过，未执行宿主代码。局部计数与单轮计时不表示整体帧率或稳定加速比。

当前实际复测宿主为 **2025.32460**。同一 DLL 与同一套资源仍包含 72 条机器码签名、12 项结构推导及部分固定布局／字段约束；未知结构安全拒绝，不能宣称支持所有版本。2025.33230 本轮未复测。词库 SHA-256 保持 `36c65475a0c3a884b82ce6a8589408ec225edf09f399581fe28ed60e0fc84f1d`，版本保持 1.0.0。

最终 DLL SHA-256：`271358bfc2645a80ff6b47ad702fb0f23a636eebfe56dd2c5063968c41e65ab1`。唯一交付为 `dist/TouchDesignerChineseInstaller.exe` 及其校验清单。证据目录：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/full-audit-20261025-090351`。包含进入本轮前的源代码／交付快照、缺陷前后对照、最终构建、静态分析、宿主及安装结果；`audit-summary.json` 汇总最终结果，`handoff.md` 保存阶段状态。

---

# 2026-10-25：快捷键面板打开卡死回归修正（历史候选构建）

- 用户报告上轮安装包打开面板卡死。上轮在宿主 `WH_GETMESSAGE` 内分派插件窗口全部消息，并禁用主窗口；独立旧夹具没有复现真实卡死，不能据此认定唯一死锁根因。现已移除这两条路径：Hook 只异步发起面板线程后立即返回，窗口创建、录入和消息分派均在独立 UI 线程；主窗口始终保持原有启用状态，不进入插件模态循环。
- SDK／语言显示操作仍在宿主线程，面板保存只更新自身配置及原子快捷键。退出面板会结束专用线程并释放字体／画刷；类重复注册校验窗口过程和模块归属。保留紧凑深色样式、Tab／回车／Esc、录入确认、默认 F12 和 DPI 缩放。
- `/W4 /WX /O2 /MT` 构建通过；38 项严格 JSON、2,584 项匹配／模板、86 项指令图、91 项解析检查以及 11 项安装进程检查通过。最终隐藏原生夹具通过 **381 项菜单／快捷键检查**：安装真实 `WH_GETMESSAGE`，验证独立 UI 线程、宿主心跳、排队鼠标／键盘、组合键拒绝、Esc、取消、保存、回车录入、重置及写入失败。30 次开关后插件 GDI 归零，进程 GDI 49→49。
- 私有桌面补测真实注册菜单命令 → Hook → 可见面板入口，录入／保存 F9、关闭和重新打开通过；检查了自身 `PrintWindow` 导出的面板截图。可见入口回归仅允许在 `TDCH_Entry_` 私有桌面执行，默认构建检查始终隐藏窗口。
- **验证限制：真实 TouchDesigner 在私有 Windows 桌面再次启动超时（120 秒），未进入工程启动回调。此次完整宿主回归未完成，不能声称实际软件中的卡死已验证消失。** 超时只终止本次测试创建的进程；没有接管现有 TouchDesigner。
- 未移动鼠标、发送系统输入、修改用户工程或覆盖已安装软件。词库 SHA-256 保持 `36c65475a0c3a884b82ce6a8589408ec225edf09f399581fe28ed60e0fc84f1d`，版本仍为 1.0.0，仅交付 `dist/TouchDesignerChineseInstaller.exe`。本轮日志、源快照和截图：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/shortcut-hang-20261025-083440`；汇总见 `handoff.md`。

# 2026-10-16：全面复审（历史构建）

审查范围包括原生显示／字体／字符串与来源隔离、接口解析、菜单／快捷键、启动器、安装／关联／迁移，以及词库审校和配套工具。工作区先冻结保存，保留既有未提交内容；未修改第三方代码、Nuke、八猴、13,892 条译文、版本号或单套兼容资源。

修复与清理：

- 独立夹具复现了审校工具接受非法代理项和超过 64 层的未知 JSON 元数据，而原生运行时拒绝的问题。现在元数据字段名和值同样校验 Unicode 及深度；文件读取由先检查大小再无界读取改为最多读取 16 MiB 加一字节，并验证实际读取的快照。
- 原打包器未验证词库，非法元数据会到达安装编译器。现在在编译前校验实际暂存的词库字节，拒绝坏输入；回归确认编译器未启动，原安装包及清单保持原字节。
- 删除 JSON 词条解析中与输出映射重复的键集合，以插入结果检查重复；删除 Python 中已由前序检查保证的重复／数量／非空检查。加载各作用域词条时移动译文，减少冗余复制，仍完整校验后才接入。
- 受保护用户标签、输出调用及英文模式的标签 setter 不再进行不会采用结果的翻译查询。4096 字节用户标签的独立前后对照中，大于 4096 字节的 C++ 分配由 9 次降为 0 次，仍调用原 setter 一次且原文字节不变。系统标签切换与解锁／重新锁定回归通过。
- 对超长文字缓存的初步怀疑经独立复现否定：原有入口长度保护有效，没有修改该路径或将它计为已修复问题。

验证结果：

- `/W4 /WX /O2 /MT` 构建通过：38 项严格 JSON、2,584 项匹配／模板、62 项菜单／快捷键、86 项指令图、91 项解析／分派及 9 项安装进程检查。40 项维护检查和 69 个 Python 文件语法检查通过。
- MSVC `/analyze /W4 /WX` 分析显示 Hook、菜单控制、启动器和安装辅助 DLL 四个生产编译单元，无告警。当前真实 libTD.dll 的结构只读探针通过，分析未执行宿主入口。
- 当前最终 DLL 在 **2025.32460 的 17 组宿主回归通过**：字体副本、生产模式、原生选择菜单、用户输出、署名按钮、快捷键、缓存标签、语言控制刷新、接入回滚、兼容拒绝、匹配副本、主菜单、字体布局、面板提示、系统标签、节点标题和创建算子列表。测试只运行在自有私有桌面／TEMP 工程；用户文字、参数、节点模型、偏好及非空用户输出的保护断言通过。
- **33 步安装功能和 10 步初版迁移通过**，包括有归属记录的 TSV→JSON 升级、用户独立词库保留、工程关联／图标／快捷方式、升级／卸载、12 份恢复文件逐项校验。安装测试只使用 TEMP 宿主副本和专用 HKCU 命名空间。正式宿主的 TouchDesigner.exe 与 libTD.dll 哈希保持不变。
- 真实 13,892 条词库连续解析 12 次，前后 C++ 分配次数为每次 109,146／82,475，累计请求字节为每次 10,391,101／8,224,019；同轮平均耗时为 22.9219／18.8671 毫秒。分配计数是本基准的局部证据，单轮时间不表示整体帧率或稳定加速比。

最终 DLL SHA-256：`182a680933d0473ca5ff5bb764eb8c2f8d75c5072adb22737c84405ec022072f`。词库 SHA-256 仍为 `2aa32f6f8fb9e8874e01f565a7a802b3142045d50f32ea9c4ca3b106ce32c9f8`。证据目录：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/full-review-20261016-00f8022b`，汇总见 `audit-summary.json`，包含前后探针、性能计数、静态分析、宿主及安装回归。

当前真实测试范围为 2025.32460；2025.33230 本轮未复测，不将历史结构／接入记录视为当前完整界面通过。仍存在字符串 ABI、调用点及部分布局约束；未知结构拒绝接入，不能据本轮审查宣称支持全部版本。版本保持 1.0.0，唯一交付文件名为 `TouchDesignerChineseInstaller.exe`，旧版记录仅作历史证据。

---

# 2026-10-16：JSON 词库统一（历史构建）

- 唯一交付词库为 `translations/dictionary_zh.json`，根对象采用仓库现有 `$schema: "sp-translation-v1"`、`language: "zh-CN"` 和 `translations` 字符串映射。移除源目录 `ui.tsv`；不在构建时生成另一份运行时 TSV。13,892 条逻辑原文、译文及上下文键与转换前逐项相同，包含上一轮的 174 条译文校订。JSON 标准转义替代旧的多行包装；换行、制表符和字面反斜杠保持原义。
- 原生 JSON 读取器沿用八猴词库解析器的设计，在本工程内实现，未修改八猴或 Nuke。拒绝重复 JSON 键、错误格式／语言、空词条、非字符串译文、非法 UTF-8／代理项及大小超限；剥离上下文前缀后再次拒绝空原文。文件读取有 16 MiB 上限，读取期间长度变化拒绝；查找、匹配及 UI 接入规则不变。
- 启动器默认路径、资源复制、安装载荷、审校／采集工具和测试词库夹具同步改为 JSON。旧版迁移代码中保留 TSV 文件名，仅用于识别和校验备份旧载荷；受管理且旧清单明确登记的主词库在新安装成功后退役，独立用户 TSV 文件不删除。初版迁移仍保留 12 份原文件恢复副本。
- `/W4 /WX` 构建通过：34 项 JSON 检查、2,584 项匹配／模板、62 项菜单／快捷键、86 项指令图、89 项解析／分派和 9 项安装进程检查。33 项维护检查及 69 个 Python 文件语法检查通过。
- 最终 DLL 在 2025.32460 的 **8 组宿主回归通过**：错误词库／资源拒绝、原生文字副本、多行帮助、网络节点名称、创建算子列表、原生参数菜单、关闭诊断的生产模式，以及真实启动器自动读取 JSON 并中英切换。参数、创建类型键、自定义文字、原始帮助／表格和用户输出隔离断言保留。新版 2025.33230 本轮未复测，不扩大兼容性结论。
- **33 步安装功能及 10 步初版迁移检查通过**：覆盖有归属记录的 TSV→JSON 升级、用户修改的旧主词库逐字节备份、独立 TSV 保留、工程关联／图标／快捷方式、重复升级和卸载。所有安装只运行在 TEMP 宿主、私有桌面和专用 HKCU 测试命名空间，未替换正式安装。

最终 DLL SHA-256：`503d184e6227e4ac58fae6088dbf31d38245b14358cecc698ac65704834b0c1e`。证据目录：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/json-dictionary-20261016`，汇总见 `migration-summary.json`。版本保持 1.0.0，交付安装包固定命名 `TouchDesignerChineseInstaller.exe`。

---

# 2026-10-16：子菜单标题回归（历史构建）

版本保持 1.0.0，安装包固定命名为 TouchDesignerChineseInstaller.exe，只保留当前安装包与校验清单。

修复网络编辑器右键菜单中的 Display／Layout 标题不翻译：词库已有“显示”“布局”，但静态 MENUBUTTON 的缓存绘制路径在识别级联标题后，仍把 unknown 来源传给会拒绝 unknown 的词库查询。现将已识别的级联绘制上下文用于查询，保持参数绑定、自定义菜单、表格、用户输出和英文模式的保护；不修改宿主菜单定义或新增机器码签名。

验证：原生构建通过 2,584 项匹配／模板、62 项菜单／快捷键、86 项指令图、89 项解析／分派检查（新增 10 项级联与隔离边界）。2025.32460 私有桌面的 56 项原生文字副本检查通过，包含 Display／Layout、中英还原及输出保护；原生参数菜单回归确认参数值、菜单元数据、自定义菜单标签、用户输出像素及偏好不变。以上是针对性回归，未声称已完成截图中弹出菜单的视觉验收。词库、共享兼容资源和安装辅助 DLL 未变。

当前 DLL SHA-256：`78595540c28a35db7336161e63600c4e5dfe9efc7813e56e3d68e9ca6f243ced`。证据目录：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/submenu-20261016`。

---

# 2026-10-15：全面复审（历史构建）

本轮审查运行时原生接入／绘制／字体／字符串、菜单与快捷键、启动器、兼容解析、安装关联与旧版迁移，以及配套采集／验证工具。第三方 Zydis 源码、13,892 条词库及单套兼容资源保持原样；不更改 Nuke 或八猴工程。原有未提交内容已先冻结保存，没有重置工作区。

修复与清理：

- 刷新回调解析除指令数量外，必须证明控制器→函数→上下文→调用之间的连续有效路径。原构建会接受分支绕过上下文、RAX 函数指针被覆写和 RCX 控制器部分寄存器被覆写；独立前后对照已复现，修复后全部拒绝，原有效路径继续通过。
- 中文缓存标签无显式来源的绘制路径，原生 getter 和临时销毁均从 2 次减为 1 次，绘制仍为 1 次；生产模式省去诊断显示字符串及直接用户面板的诊断计数。真实绘制、字体和输出回归通过。该局部对照不代表全软件帧率提高百分比。
- 工程关联冲突／异常默认值在任何旧版自动卸载前检查，避免先移除旧补丁再报错。旧卸载程序按登记的同目录 uninsNNN.exe 及配套日志校验，不再写死 unins000；两种编号的真实卸载／升级流程均通过。保留既有 OpenWith 项的内容及类型，覆盖自定义 REG_SZ 和 REG_BINARY 的安装／卸载测试。
- 并发测试复现了无关进程恰好退出时安装器误报“正在使用”。占用检查现持有可等待的自有句柄，在进程名称、模块快照、首个模块和后续枚举失败时核对是否已经退出；活进程无法确认时仍拒绝。9 个确定性原生用例及完整安装回归通过。
- 安装检查拒绝把同名 libTD.dll 目录当作动态库。移除安装辅助 DLL 两个 32,768 字符的栈缓冲区，修复 MSVC C6262 告警；清理从 Nuke 多模式移植后遗留的单元素循环。
- 删除仅为单个锚点而复制的 84 项签名文本向量，改为只保存需要的锚点；删除未使用协调器参数、单次菜单包装和重复 OP 命名。版本号统一由 source/version.h 提供，安装器和启动器文件信息同步。
- 帮助测试不再把 @derive-v1 当十六进制解析，也不再假定帮助 feel 是主基类。改用独立 PE RTTI 识别真实次基类，保留原始显示、三次中英切换、用户／系统共用来源、节点元数据、原生缓存及偏好不变断言。

验证：

- `/W4 /WX /O2 /MT` 构建通过：2,584 项匹配／模板、62 项菜单／快捷键、86 项指令图、79 项解析和 9 项安装进程检查；33 项维护检查、69 个 Python 文件语法通过。四个原生编译单元及包含的头文件经 MSVC 静态分析，修复后零告警。
- 当前 **2025.32460 的 14 组宿主回归通过**：独立字体副本、生产模式、原生选择、用户输出、菜单署名、快捷键、缓存标签、语言刷新、注入失败回滚、错误资源拒绝、匹配副本、四个主菜单、完整组件字体及共享面板帮助。完整字体回归本轮通过，不沿用此前混合目录中的失败结论；原始失败记录保留作历史证据。
- 当前核心的 64 组只读共享接口／独立旧字节断言／畸形资源拒绝检查通过，没有执行被检查 PE 的入口。**2025.33230 的核心文件已不在当前测试目录，本轮未重测新版**；此前构建的 127 组新旧结构及新版接入记录仍仅代表当时构建。新版完整界面、更多历史／未来版本和全量词库审校未完成。未知结构继续拒绝接入，未增加按宿主版本分包或替换核心库的逻辑。
- 27 步安装功能和 21 步旧版迁移回归通过（原编号与非 000 编号两组），包括冲突时旧版原文件不动、进程占用、用户关联修改、自加文件／字典、UTF-16 设置、12 份持久恢复文件校验、重复升级和卸载。测试仅操作新建 TEMP 宿主、私有桌面和专用 HKCU 注册表；未安装到正式目录。

运行 DLL SHA-256：`1aefed68b658bd07286d226d13c00a8c351bf7689782718acbd4a9ebf523bdf3`。证据：[审查汇总](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/audit-summary.json)、[最终宿主回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/final-host-regressions.json)、[接口误判前](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/refresh-before.json)、[修复后](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/refresh-after.json)、[绘制前](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/draw-before.json)、[绘制后](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/draw-after.json)、[64 组只读检查](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/compatibility-old/summary.json)、[安装回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/installer-features-final/installer-features.json)、[迁移回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/migration-first/migration-boundary.json)、[静态分析](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/static/analyzer-final.log)。

[非 000 卸载编号迁移](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261015-268e2d73/migration-renumbered-final/migration-boundary.json)。

---

# 2026-10-15：修复已安装 0.1.0 无法升级（0.1.2 当前安装包）

用户截图的旧文件冲突已在临时安装中重现：正式目录登记的是我们交付的 0.1.0，初版没有 install-state.ini，0.1.1 将其误判为未知文件。0.1.2 根据同一 AppId 的安装目录、版本和准确的本地卸载路径识别初版，先校验备份，再自动迁移，不要求手工卸载。未知文件或外来归属记录仍拒绝接管。

迁移保留持久恢复副本（ChineseLauncher/.inno/legacy-backups），包括原 DLL、启动器、原词库、说明、清单、settings.ini 和原卸载记录。备份失败不会启动旧卸载程序。迁移先退役旧卸载日志，再建立新日志，避免最早版本“卸载删除整个 settings.ini”的规则遗留到新版；用户自加字典留在原处，settings.ini 在旧卸载后按原字节恢复，然后更新宿主路径。新版再次升级及卸载均保留恢复副本和用户配置。未修改翻译 DLL、启动器运行逻辑或兼容资源。

使用带旧删除规则的真实 0.1.0 隔离安装器，在中文与空格目录中验证：无注册记录、注册目录不匹配、卸载命令夹带参数、外来归属和备份目录不可写均拒绝；原安装逐项哈希不变。正常自动迁移、再次升级及新版卸载通过；12 个恢复文件逐项与迁移前一致，用户修改过的主词库可从备份恢复，自加词典及 UTF-16 用户设置保留，宿主二进制不变。桌面和开始菜单快捷方式带图标重建并在新版卸载时移除。所有执行和登记仅在自有 TEMP 宿主、私有桌面及专用测试注册表进行；正式 0.1.0 安装未被自动改动。

9 步迁移检查和 20 步完整安装回归通过。证据：[迁移与恢复校验](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/installer-migration-20261015/case-final/migration-boundary.json)、[完整安装回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/installer-migration-20261015/features-final/installer-features.json)。

---

# 2026-10-15：完整安装功能（0.1.1）

参照 Nuke 移植完整安装生命周期：中文向导、作者署名、10 组原版图标资源（安装器／启动器／快捷方式／卸载／工程）、`.toe` 工程关联与“打开方式”、升级前校验备份、单宿主管理、占用检查、链接目录拒绝和卸载恢复。只允许 x64 宿主；不按版本拆分兼容资源。启动器仅增加图标及文件描述资源，运行逻辑不变；翻译 DLL 仍为 `e60a61880ddd102672d93010ab4d846aab4bcd6c3924237aa42d1a9186d019e1`。

关联只使用 HKCU 私有 ProgID，不改写官方 ProgID 或 Windows UserChoice。卸载／取消任务恢复原默认值，正确区分原值不存在和空字符串；用户后改的默认程序、私有图标或自加命令保留。已有同名快捷方式和自加文件保留；升级前备份校验通过才替换载荷，成功后只清理自有备份。初版 0.1.0 没有归属记录，须先卸载旧补丁再安装；拒绝直接接管未知文件。编译输出与发布清单成对更新，发布失败保留旧完整包。

安装功能回归使用新建 TEMP 宿主、真实独立复制的两个宿主二进制、私有 Windows 桌面和专用 HKCU 测试命名空间；不修改正式关联或正式安装。当前运行时验证范围继续以原通用适配记录为准，不因补齐安装功能宣称全部版本或新版完整界面通过。

最终功能回归 20 个步骤通过，另有 33 项维护检查通过；安装后使用注册表实际关联命令（不传 --host）正确打开“工程 空格 & 测试.toe”，主窗口标题确认完整路径，接入 state=1、slots=11、windowsError=0。为避免复制整套宿主，该测试仅在临时安装的 settings.ini 中指定现有宿主，完成后恢复并卸载。启动器内嵌的 10 个图标图像逐字节与交付 ICO 一致，发布成功／失败回滚检查通过。工程启动成功不代表完整界面功能回归。

证据：[20 步安装回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/installer-full-20261015/features3/installer-features.json)、[实际工程关联启动](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/installer-full-20261015/association-launch/attachment-boundary.json)、[安装及卸载](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/installer-full-20261015/association-lifecycle.json)、[图标及发布回滚](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/installer-full-20261015/icon-and-publish.json)。

---

# 2026-10-15：通用版安装包

采用与 Nuke 相同的 Inno Setup 7.1 中文向导、微软雅黑、Windows 11 浅色样式及作者署名。默认提供桌面／开始菜单快捷方式；已有同名快捷方式保留。选择宿主安装根目录，安装文件限于 ChineseLauncher 子目录，不替换 TouchDesigner.exe 或 libTD.dll。交付继续使用同一份通用 DLL 和共享资源，没有按版本拆包。

隔离安装包已验证：无效目标拒绝、首次安装、重复安装、8 项载荷逐项哈希、宿主路径配置、两处快捷方式、实际原生接入、卸载及快捷方式移除全部通过。测试模式的快捷方式重定向至临时目录，不登记系统卸载项。卸载后自加文件及 settings.ini 中的其他配置保留，宿主二进制哈希不变。测试开始时当前安装的启动程序为 2025.32460；安装后的 DLL SHA-256 仍为 `e60a61880ddd102672d93010ab4d846aab4bcd6c3924237aa42d1a9186d019e1`，接入报告为 state=1、slots=11、windowsError=0。此次只验证安装生命周期和原生接入，不新增新版完整界面兼容结论。

证据：[安装生命周期](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/installer-20261015/installer-validation.json)、[安装后接入](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/installer-20261015/attachment/attachment-boundary.json)。正式包使用相同脚本和载荷，仅使用正式权限、快捷方式位置和卸载登记。没有在正式宿主目录运行安装或卸载。

---

# 2026-10-15：单套通用适配（当前交付）

当前交付使用同一份 DLL、同一份 `native-ui-v1.sig` 和同一份组件定义资源；运行时没有按 TouchDesigner 版本号或核心库哈希选择资源、分支下载或回退旧核心库的逻辑。它是通用适配验证版，不能据此宣称全部历史／未来版本均已支持。

最终 DLL SHA-256：`e60a61880ddd102672d93010ab4d846aab4bcd6c3924237aa42d1a9186d019e1`；共享接口资源 SHA-256：`79334008e289570b712ae953131dee7da5b4797a6629d47ff4655c51a78bd689`。词库仍为 13,892 条，词库与组件定义没有改动。开发时保留的完整旧签名只作附加断言及回归参考，没有随运行目录交付。

本轮将机器码签名从 80 条减至 **72 条**，结构推导从 4 项增至 **12 项**，84 项必需契约仍完整：

- 系统表格布局、选择控件绘制和节点预览绘制通过共同主基类及已确认的方法身份解析覆盖关系，槽位由当前虚表推导。独立旧字节参考逐项核对，避免误选同类中另一个合法绘制方法。
- 选择控件绑定根据 `this` 的指针访问关系定位；跨分支汇合只保留各入口一致的来源，调用清除易失寄存器，隐式及部分寄存器写入同样失效。帮助绑定由至少两个独立事件方法共同证明唯一拥有者虚表及相关字段，不在多个有效方法间任取地址。
- 默认字体工厂由已确认的 UI 类、字体类、分配／构造及字体面调用关系定位；构造及析构接口不再依赖完整函数字节。旧／新核心分别解析出 `0x168`／`0x198` 字节，字体副本按实际大小分配且保持 16 字节对齐，私有虚表按实际方法数及字形方法位置建立。
- 保留字体头部、COW 参数块、字体面及坐标字段的指令语义校验；字段移动、错误拥有者、未知来源及布局不一致均拒绝。`OBJ_Window` 不再要求恰好 315 个方法，仍核对类型及已有构造／标题绑定。其他字符串 ABI、部分字段和长签名约束仍存在。

**验证结果和边界：**

- `/W4 /WX /O2 /MT` 构建通过；2,584 项匹配／模板、62 项菜单／快捷键、77 项指令图、78 项解析／生命周期及 33 项维护检查通过，67 个 Python 文件语法通过。三个原生编译单元及头文件的 MSVC 静态分析无告警。94 个冻结输入与最终源码／资源逐项哈希一致。
- 同一资源在两份真实核心 PE 上的 **127 组只读检查通过**，包含完整旧签名的独立地址参考、共享资源、错误断言和畸形定义拒绝。分析时没有执行宿主入口或安装 Hook；不能代替运行测试。
- **2025.33230 实际原生接入通过**：使用最终 DLL，`state=1`、`slots=11`、`windowsError=0`、消息为空，取得结果后清理自有测试进程。窗口仍为 Key Manager，用户已说明尚未激活，因此新版工程回调、完整界面、快捷键、输出和稳定性回归尚未完成。
- **旧核心的 10 组适用真实宿主检查全部退出 0**，同一最终 DLL：共享及旧断言资源、错误资源拒绝、独立字体副本、生产模式、原生选择菜单、节点标题、Palette、菜单栏交互及用户输出。临时宿主使用 2025.32460 的原始核心／启动程序，加上从当前安装独立复制的外围依赖及资源，**不是完整原版 2025.32460 安装**。仅确认该自有临时宿主的复制资源加载提示，不操作注册激活或用户工程。
- 首轮混合环境中的完整 `ui_font_boundary.py` 及 `panel_tooltip_boundary.py` 分别出现 `0xC0000005` 和退出 11；上一轮原样 DLL、原样源码夹具在同一环境复现相同失败，不能计入兼容通过。原失败断言未删除或放宽。新增不加载外部 Palette 资产的 `font_copy_boundary.py` 单独验证真实字体构造、中文测量、COW、英文恢复及析构，最终构建通过；这不替代失败的完整组件字体／帮助回归。完整原版旧宿主及新版激活后的回归仍有待补齐。

测试及构建只写源码、交付目录和自有临时文件。安装目录核心与启动程序的哈希保持不变。自动审批曾拒绝硬链接方案，随后改用独立复制；复制出的约 9.34 GB 临时宿主在测试结束后清理，保留报告。没有修改八猴工程或第三方解码器源码。

交付：[通用测试版](C:/Users/win10/Desktop/Chinese/TouchDesignerChinese-通用测试版)。证据：[最终构建](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/universal-resolver-20261015-98636ace/final-build-v2.log)、[127 组只读检查](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/universal-resolver-20261015-98636ace/structure-final-v2/summary.json)、[新版实际接入](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/universal-resolver-20261015-98636ace/verify-final-attachment-v2/attachment-boundary.json)、[旧核心 10 组回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/universal-resolver-20261015-98636ace/old-core-regression-results-v2.json)、[混合环境原始失败](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/universal-resolver-20261015-98636ace/old-core-regression-results.json)、[原样字体基线](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/universal-resolver-20261015-98636ace/baseline-runtime/verify-baseline-ui-font/owned-warning-observer.json)、[原样帮助基线](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/universal-resolver-20261015-98636ace/baseline-runtime/verify-baseline-panel-tooltip/owned-warning-observer.json)、[静态分析](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/universal-resolver-20261015-98636ace/static-final-v2/analyzer.log)、[冻结输入](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/universal-resolver-20261015-98636ace/final-inputs-v2.json)。

---

# 2026-10-15：新版 2025.33230 兼容性检查（通用改造前）

**当前交付不支持本次更新后的 Windows x64 TouchDesigner 2025.33230。** 使用上一轮交付的原样 DLL／启动器和资源检查，没有修改汉化代码、兼容定义、安装目录或用户工程。

安装目录为 `C:/Program Files/Derivative/TouchDesigner`。启动程序产品版本为 `0.99.2025.33230`，私有桌面测试窗口也显示 `TouchDesigner 2025.33230`。新版 `libTD.dll` 为 137,803,544 字节，SHA-256 为 `00e368467066b4a7b005f5aa972960845e030725234ce3b97b27a86fdad8d55e`；本次检查前确认核心库已经替换，不能沿用替换前旧核心库的结果。汉化 DLL SHA-256 仍为 `c733c4e3ab6076a5fe1d0888d0334a0dec5ef1c53eb1e285dcb8ee3366eac892`。

- **实际接入失败**：独立私有桌面中的交付启动器报告 `state=-1`、`slots=0`，原始错误为 `System table display boundary is unknown`，即系统表格显示接口未通过识别；没有进入成功接入状态。
- **只读扫描**：84 项定义中的 80 条机器码签名有 70 条在整个代码节唯一匹配，8 条没有匹配，2 条全局多重匹配；4 项结构推导未计入这次纯签名扫描。未匹配的零基索引为 `13,29,30,48,53,64,65,66`，其中索引 13 为当前资源的系统表格布局接口；独立原生只读探针也返回未匹配状态 `5`。全局多重匹配不等于所有使用它的虚表内匹配必然失败，不能将本次扫描比例当作功能覆盖率。
- **测试边界**：原生启动及汉化启动的自有测试实例停在 Key Manager 注册激活窗口，工程启动回调未执行；因此没有进行新版的完整界面、快捷键、输出及稳定性回归。注册状态和接口失配分别记录，不能将激活完成视为汉化已兼容。测试超时只清理各自拥有的测试进程。

本次只确认支持状态，不用放宽签名、选择歧义候选或替换旧核心库来宣称支持。仍以 2025.32460 的既有验证为可用范围；2025.33230 需要适配接口、继续核对布局约束，并在宿主完成正常激活后重新实测。

证据：[本次检查目录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/new-host-2025.33230-20261015-bee01658)、[启动器实际结果](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/new-host-2025.33230-20261015-bee01658/build/verify-launcher/launcher.json)、[完整只读签名扫描](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/new-host-2025.33230-20261015-bee01658/signature-scan.json)、[安装文件元数据](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/new-host-2025.33230-20261015-bee01658/host-before.json)。

---

# 2026-10-15：全面代码审查（当前交付）

本轮审查自有原生运行时、兼容定位、菜单／快捷键、启动器、安装打包及采集／审计工具。只修改 TouchDesignerChinese；第三方 Zydis 源码、词库和两项兼容资源保持原样。当前交付构建为 `build-final-reviewed-v2`，后文为历史记录。最终 DLL SHA-256：`c733c4e3ab6076a5fe1d0888d0334a0dec5ef1c53eb1e285dcb8ee3366eac892`。

已修复：

- **语言刷新中的失效标签访问**：刷新前拍下的队列可能被前一个原生回调同步销毁或改绑；现逐项重新核对存活登记及原文，再读取对象。保护页夹具在修复前复现 `0xC0000005`，修复后通过，真实宿主连续刷新也通过。
- **兼容定位误判**：寄存器写入检查纳入 MUL／CPUID 等隐式操作数；追溯文字、字面量和 RIP 参数时要求没有绕过赋值的其他入口。分支绕过原始 R8 赋值的失败用例现被拒绝，保留重复和歧义拒绝。PE 校验新增所有非空节区之间及与头部的重叠检查；异常头部修复前被接受、现拒绝。
- **只读工具与基准输入错误**：运行时、只读探针及签名基准共用严格字节解析，错误十六进制不再按零处理；`34oops`、负数、超长索引等不再按合法索引处理。基准能跳过 4 项自动推导定义，探针无法完整解码时返回非零。
- **回调栈与边界**：启动及消息回调中的 64／128 KiB 路径缓冲区改用堆内存；补齐启动令牌长度、GUID 转换结果及刷新回调空指针检查。中继分配显式标注实际 30 字节容量，并保留独立页面和原有写入／执行保护步骤。

首轮扩展直接面板检查发现，专用参数标签绘制绕过 getter 后，直接面板记录会漏记这些实际绘制文字。现将同一输出／直接面板作用域内的真实绘制参数补入有界记录，继续排除 TOP 输出；未修改检查断言。首轮 49 组通过、1 组诊断采集检查失败的证据保留在 first-pass，最终以新版 DLL 重新运行全部 50 组。

已清理重复的节点图标 getter 指针、仅初始化时使用的全局输出槽位、重复的签名解析器和未使用导入／头文件。保留仍被测试、诊断或外部调用的导出接口，未按文本引用数量误删它们。

性能改动包括英文／输出保护下普通缓存标签直接沿用原生绘制路径、限定词条先匹配后再查通用词库、去除重复精确查找，并复用一次字体参数比较结果。受控回调基准中，每种模式 10 万次绘制保留 10 万次原生调用，原有额外 getter 20 万次或临时字符串操作 20–30 万次降为 0；同一输入的 4 万次签名解析由 `1379.16` ms 降为 `102.50` ms，解析字节数均为 10,338,500。这是局部基准，不代表 TouchDesigner 总启动耗时或真实界面帧率提升。

验证：`/W4 /WX /O2 /MT` 构建通过；2,584 项匹配／模板、59 项指令、63 项解析／生命周期、62 项菜单／快捷键、33 项维护及 65 个 Python 文件语法检查通过。三个原生编译单元及其头文件的 MSVC 静态分析无告警。只读探针 6 组输入检查和当前宿主 80 条原始签名的双算法一致性比较通过。

冻结源码的 **50 组真实宿主回归全部退出 0**，使用同一份最终 DLL。覆盖新旧接口资源、错误资源拒绝、安装失败回滚、生产模式、用户输出、直接用户面板、字体／测量、缓存标签、参数／帮助／弹出菜单、系统表格／标签／窗口、七类创建列表、Palette、菜单栏署名、快捷键与重启读取，以及连续语言刷新。另通过测试模式安装包的隔离安装、安装后实际启动及卸载检查：原宿主哈希和额外用户文件保持不变，仅移除自身载荷。没有安装到原程序目录。

兼容性结论：仍只实测 Windows x64 TouchDesigner **2025.32460**、桌面缩放 150%；保留 80 条签名、4 项结构推导和部分字符串 ABI／字段／对象布局约束。新增边界检查提高拒绝错误定位的可靠性，不代表已支持其他真实构建。槽位／字段移动的合成检查不能替代跨版本实测。

交付：[运行目录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/comprehensive-audit-20261015/preview-reviewed)，只含 7 个必要运行文件。证据：[构建](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/comprehensive-audit-20261015/final-reviewed-build-v2.log)、[50 组宿主回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/comprehensive-audit-20261015/final-native-results.json)、[静态分析](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/comprehensive-audit-20261015/static-v2/analyzer.log)、[基准原版](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/comprehensive-audit-20261015/benchmark-baseline.json)、[基准新版](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/comprehensive-audit-20261015/benchmark-reviewed.json)、[隔离安装检查](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/comprehensive-audit-20261015/installer-fixture/installer-boundary.json)、[冻结输入](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/comprehensive-audit-20261015/final-inputs.json)、[交付哈希](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/comprehensive-audit-20261015/verified-review-summary.json)。安装目录 `libTD.dll` 哈希仍为 `9990aabba2cf4b4a065ef80a5ec12ef8a6ebba859ef05e66bd74f0f2e79562ae`；早期失败夹具和构建记录保留。

---

# 2026-10-15：结构化接口定位（当前交付）

本轮只修改 TouchDesignerChinese。八猴工程仅作只读参考，未修改其源码；Zydis／Zycore 合并源码原样复制到本工程并静态链接，MIT 声明随 README 交付。本轮没有新增其他版本的实机支持，当前仍仅验证 Windows x64 TouchDesigner 2025.32460、桌面缩放 150%。

接口资源仍有 84 项定义，其中机器码签名由 84 条减至 80 条。ASCII 绘制、段落记录、字体获取和字体更新这 4 项改为通过指令、调用关系及虚表结构推导；也兼容旧的 84 条完整签名，但其结果必须与结构推导一致。20 项调用点定位改为根据已确认的目标函数或文字参数来源解析，替代原固定 CALL 偏移；文字／字体等虚表槽位按函数身份定位，刷新回调的成员偏移从解码指令取得。拒绝重复、歧义、截断、解码超限和来源不明的候选，不以“第一个命中”代替验证。

仍保留 80 条签名、字符串 ABI、部分专用字段／偏移及对象布局校验；这次是减少版本耦合，不能据此宣称所有版本通用。合成夹具中移动槽位、字段和指令位置，只证明解析规则能处理这些受控变化，不等于已经验证其他真实构建。未知或不一致时仍整体拒绝接入，安装回滚、用户内容与输出隔离检查保留。

最终 DLL SHA-256：`75134cc72ef9673bc57e50b9c99c94945b81cf5786f0e5124bb72669eba84218`；当前构建为 `build-final-adaptive`。词库仍为 13,892 条，SHA-256：`84bdf1fa0c7213645eb5bbe1a74f83803e333a49d956f09fd6cba7186daee3b3`。后文为历史交付记录。

- 构建及检查通过：2,570 项匹配／模板、62 项菜单／快捷键、56 项指令图、56 项解析器契约检查。后两组覆盖移动的调用、虚表槽位／缓存字段、分支、文字参数来源、重复与歧义；合成机器码只用于解析，不会执行。正常 Windows 环境的弹窗生命周期检查中 GDI 对象保持 9 → 9。
- 最终选取的 41 组独立宿主回归全部退出 0，使用同一份最终 DLL。覆盖新旧接口资源、生产接入、拒绝加载及失败回滚、显示／测量／字体、参数与帮助、原生菜单、七类创建列表、菜单栏署名与右键快捷键、重启读取、Palette、确认按钮、用户输出和连续语言刷新。39 组采用初始冻结夹具；快捷键及重启读取两组采用修正后的冻结夹具，其余输入一致。宿主测试使用自有私有桌面与窗口，不发送系统输入。
- 当前宿主中，自动解析的 20 项 CALL 定位结果与旧版已验证定位逐项一致；3 个直接函数地址、段落槽位 166 和刷新成员 `0x2258` 也一致。新旧资源各验证 22 种错误定义被拒绝，旧完整签名不会绕过结构校验。实际输出见接口专项报告。
- 33 项维护检查、65 个 Python 文件语法检查、90 个冻结输入哈希复核及 `git diff --check` 通过。只读 PE 探针能区分同一目标的两处调用，按原始 R8 文字来源选择对应调用，未执行宿主入口或安装 Hook。

首次快捷键检查在宿主尚无活动面板时调用 SDK 虚拟右键失败，未进入右键回调。夹具参照菜单实绘检查打开自己的 Viewer 并跨帧等待，再调用真实面板回调；正式 DLL 没有因此修改，弹窗实绘、控件消息、录入、取消、保存和重启读取断言全部保留。原失败记录见 [初始回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/adaptive-interfaces-20261015/final-native-initial-results.json)。

交付：[运行目录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/adaptive-interfaces-20261015/preview-adaptive)，只含 7 个必要文件，不含测试资源、旧接口包或编译中间产物。证据：[构建检查](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/adaptive-interfaces-20261015/final-build.log)、[41 组回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/adaptive-interfaces-20261015/final-native-results.json)、[接口专项](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/adaptive-interfaces-20261015/build-final-adaptive/verify-adaptive/adaptive-boundary.json)、[旧资源兼容检查](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/adaptive-interfaces-20261015/build-final-adaptive/verify-adaptive-legacy/adaptive-boundary.json)、[初始冻结输入](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/adaptive-interfaces-20261015/final-inputs.json)、[交付冻结输入](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/adaptive-interfaces-20261015/delivery-inputs.json)、[交付哈希](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/adaptive-interfaces-20261015/verified-adaptive-summary.json)。原安装目录未修改，`libTD.dll` 哈希仍为 `9990aabba2cf4b4a065ef80a5ec12ef8a6ebba859ef05e66bd74f0f2e79562ae`。此前的调试失败记录保留，未以放宽最终断言处理。

---

# 2026-10-15：右键修改中英切换快捷键

右键菜单栏「中/英」按钮现打开“中英切换快捷键”弹窗。参照 Nuke 的录入、Esc 取消录入、重置、取消和确定行为，沿用浅色标题栏、深色正文及蓝色确定边框。只录入单个字母、数字、F1–F24 或导航键；不接受组合键、Esc 或标点。录入及弹窗打开期间不触发语言快捷键，自动重复只切换一次，已截获的按键释放继续被消费。作者按钮的右键行为保持不变。

弹窗属于宿主 GUI 线程，并只在打开期间禁用自己的宿主所有者窗口；重复打开复用同一弹窗。右键回调仅投递消息，窗口在宿主消息处理中打开，避免在 SDK 回调中启动嵌套消息循环。设置先作为待保存值，只有“确定”成功写入后才替换当前快捷键；取消不保存，重置也需确定。配置位于 `%LOCALAPPDATA%/TouchDesignerChinese/hotkeys.ini`，临时文件写入并刷新后同目录原子替换；保存失败保留旧值并在弹窗显示错误。无效或缺失配置回退为 F12。没有修改宿主快捷键定义或工程。

最终 DLL SHA-256：`b42dab9ff0d9115579684bbd8b0031847f7b943a7381ee2f51d90af629ea276e`。词库仍为 13,892 条，SHA-256：`84bdf1fa0c7213645eb5bbe1a74f83803e333a49d956f09fd6cba7186daee3b3`；接口契约仍为 84 项。当前构建为 `build-final-shortcut`，后文为历史构建。

- `/W4 /WX /O2 /MT` 构建、2,570 项核心检查、62 项菜单／快捷键检查、33 项维护检查及 Python 语法检查通过。原生检查验证有效／无效单键、重复按下、组合键、释放配对、取消、重置、保存失败及坏配置回退。正常 Windows 环境中，30 次隐藏弹窗开关后 GDI 对象数保持 9 → 9；弹窗复用固定的一份字体与背景画刷。
- 冻结源码的 7 组独立宿主回归全部退出 0：快捷键全流程、保存配置后新实例读取、菜单实绘／交互、真实启动、Palette、生产模式及连续切换。实际右键回调打开拥有正确宿主所有者的弹窗；标准按钮点击与键盘消息经过真实控件和消息钩子。录入 Return 不会同时按下默认确定按钮；录入 F9、保存后 F9 切换而原 F12 放行，长按不重复切换；新宿主读取同一保存配置后显示 F9。
- 弹窗图像验证确有按钮文字与蓝色确定边框，人工检查布局无裁切；原菜单命令／定义和宿主偏好保持不变。宿主测试仅使用 SDK 虚拟鼠标及发给自有窗口的消息，不发送系统输入；作者网页仅在菜单测试夹具中拦截。

沙箱内的整体 GDI 计数曾随窗口重建递增，但自建资源跟踪没有未释放的临时字体／画刷；相同检查在正常 Windows 环境中计数稳定，最终构建及宿主测试均在正常环境完成。早期编译和夹具失败记录保留，没有降低最终资源或实绘断言。

交付：[运行目录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/shortcut-dialog-20261015/preview-shortcut)，只含 7 个必要文件。证据：[构建检查](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/shortcut-dialog-20261015/final-build.log)、[7 组回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/shortcut-dialog-20261015/final-native-results.json)、[弹窗实绘](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/shortcut-dialog-20261015/build-final-shortcut/verify-shortcut/shortcut-dialog.png)、[快捷键全流程](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/shortcut-dialog-20261015/build-final-shortcut/verify-shortcut/shortcut-boundary.json)、[重启读取](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/shortcut-dialog-20261015/build-final-shortcut/verify-shortcut-reload/shortcut-boundary.json)、[冻结输入](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/shortcut-dialog-20261015/final-inputs.json)、[交付哈希](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/shortcut-dialog-20261015/verified-shortcut-summary.json)。原安装目录未修改，`libTD.dll` SHA-256 仍为 `9990aabba2cf4b4a065ef80a5ec12ef8a6ebba859ef05e66bd74f0f2e79562ae`。

---

# 2026-10-15：菜单栏位置与 Nuke 光标行为修正（历史构建）

两个按钮现位于原生顶部菜单栏“帮助”后、原“帮助文档”前，不再创建浮动语言窗口。使用宿主原生 `linkselect` 手形光标；父菜单栏保持普通光标。蓝色文字为 `#66aaff`，悬停背景按 Nuke 的 `(原背景 × 3 + 蓝色) / 4` 混合，移出或窗口失焦清除悬停。左键松开时触发，拖出再松开取消；作者链接不响应右键。F12 及原作者网址保留；未新增 Nuke 的右键快捷键设置功能。

按钮通过宿主 SDK 创建自己的面板，连接到经核对的菜单栏父容器，保留原菜单定义、命令和快捷键。私有脚本编译时嵌入 DLL，经已有验证的宿主运行时及脚本锁执行；未增加机器码入口，接口契约仍为 84 项。Microsoft YaHei 字体文件用于实际绘制，文字宽度按相同字体测量。

最终 DLL SHA-256：`8c6e329221e82de5a1e3bd939354399d5c084410277943d2f996b81a386891ad`；词库 13,892 条，SHA-256：`84bdf1fa0c7213645eb5bbe1a74f83803e333a49d956f09fd6cba7186daee3b3`。本节对应 `build-final-menu`，后文为历史构建。

- `/W4 /WX /O2 /MT` 构建、2,570 项匹配检查、20 项菜单动作检查及 33 项维护检查通过。最终冻结源码的 7 组独立隐藏宿主回归全部退出 0：菜单像素／交互、真实启动、Palette、生产模式、同名用户标签、内置标签、连续语言刷新。
- 菜单专项核对实际父容器及相邻顺序、两个标题的蓝色实绘、悬停背景、移出恢复、失焦清除、连续点击切换、拖出取消及右键行为。使用宿主 SDK 虚拟鼠标事件；原生光标参数已核对，未移动系统鼠标。作者动作仅在测试夹具中拦截，真实 DLL 保留默认浏览器打开。
- Palette 的 `Derivative → 官方组件` 实绘与英文恢复通过；同名用户标签、原表格、节点名、偏好及非空输出像素保持不变。连续刷新覆盖 8 页、144 条命令和 128 次语言变化，布局与英文恢复通过。

初次菜单渲染检查只读取了 OP Viewer 的首次纹理，误将字体尚未完成的黑帧判作文字缺失。夹具现先预热，再跨帧读取稳定图像，仍严格要求两个按钮都有蓝色字形；最终生产代码未保留诊断用的字体反复改值。早期高度、回调及按钮默认切换状态的失败记录保留，不计入最终通过结果。实际宿主为 2025.32460、桌面缩放 150%；其他版本及跨显示器缩放未实机验证。

交付：[运行目录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/menu-credits-20261015/preview-menubar)，只含 7 个必要文件。证据：[最终回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/menu-credits-20261015/final-native-results.json)、[菜单专项](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/menu-credits-20261015/build-final-menu/verify-menu/menu-credit-boundary.json)、[正常实绘](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/menu-credits-20261015/build-final-menu/verify-menu/normal.png)、[悬停实绘](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/menu-credits-20261015/build-final-menu/verify-menu/hover.png)、[冻结输入](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/menu-credits-20261015/final-inputs.json)、[交付哈希](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/menu-credits-20261015/verified-menu-summary.json)。原安装目录未修改，`libTD.dll` 哈希仍为 `9990aabba2cf4b4a065ef80a5ec12ef8a6ebba859ef05e66bd74f0f2e79562ae`；预览使用自己的空白工程。

---

# 2026-10-15：组件库标题与早期浮动按钮（已由上节替代）

当前词库 **13,892 条**；新增 Palette 限定词条 `Derivative → 官方组件`。截图中的标题实际由 `/ui/dialogs/palette/palette/list/treebrowser/tree/table` 绘制，单独接入该目录树中的标题文字；组件名别名仍仅用于原组件列表。原目录、表格、节点名及用户内容保持原值，输出绘制继续受保护。没有增加机器码入口，接口契约仍为 84 项。

参照 [Nuke 源码](../NukeChinese/source/hook.cpp)，将现有浮动语言控制栏改为「中/英」和「Bilibili 神说要凑数汉化」两个蓝色按钮，文字颜色为 `#66aaff`。作者按钮使用相同的 Bilibili 主页网址，点击通过 Windows 默认浏览器打开；语言按钮使用原宿主线程命令，F12 保留。按钮按系统字体测量并适配 DPI；布局检查在控制栏自己的线程执行，字体缓存最多保存两个系统字体定义，销毁时释放。

最终 DLL SHA-256：`aeae9879a4d6bbea31ee4ea3630addff1290122197e459ca816ee7f959798484`；词库 SHA-256：`84bdf1fa0c7213645eb5bbe1a74f83803e333a49d956f09fd6cba7186daee3b3`。本节对应 `build-final-credits`，后文为历史交付。

- `/W4 /WX /O2 /MT` 构建、2,570 项匹配检查、52 项按钮检查通过。按钮夹具验证真实点击分派、准确作者网址、蓝色像素、四档文字及尺寸缩放（96／120／144／192 DPI）、1,000 次重复缩放下的自有字体／测量 DC 生命周期；外部打开动作仅在夹具编译时拦截，未打开浏览器。四档夹具不代表完整的跨显示器实机验证。
- 最终 6 组独立隐藏宿主回归全部退出 0：Palette、真实启动与按钮、生产模式、同名用户标签、内置标签、连续语言刷新。实际桌面 150% 缩放下两个按钮均无裁切或重叠；通过实际语言按钮完成英文到中文切换，署名文字三阶段保持一致。
- Palette 实际记录并验证 50 个可见别名的中文绘制与英文恢复，其中包含截图中的 `Derivative → 官方组件`。两个借用 Palette 输出及用户输出的非空像素保持不变；原始表格、节点名和偏好保持不变。13 个同名用户参数标签（含 `Derivative`）继续保持原文。
- 连续刷新检查覆盖 8 页、144 个语言命令、128 次实际状态变化，原生布局及英文恢复通过。61 个 Python 文件语法、33 项维护检查及 `git diff --check` 通过。

初次 Palette 检查只命中组件列表，没有取得目录树标题观察；该失败记录保留，随后限定准确目录树路径并完成实际翻译／恢复检查。尺寸夹具初次发现边框与字体 DPI 不一致，已按窗口实际 DPI 计算边框。资源检查最终核对代码自行创建的字体和测量 DC；早期进程整体 GDI 数量假设未用作自有资源释放的证明。

交付：[新版运行目录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/palette-credits-20261015/preview-credits)，只含 7 个必要文件。证据：[最终回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/palette-credits-20261015/native-results.json)、[目录树实际观察](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/palette-credits-20261015/build-final-credits/verify-palette/palette-boundary.json)、[启动与按钮](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/palette-credits-20261015/build-final-credits/verify-launcher/launcher-boundary.json)、[构建检查](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/palette-credits-20261015/final-build.log)、[冻结输入](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/palette-credits-20261015/inputs.json)。原安装目录 `libTD.dll` 哈希仍为 `9990aabba2cf4b4a065ef80a5ec12ef8a6ebba859ef05e66bd74f0f2e79562ae`；测试、构建和预览工程均在 TEMP，未修改已打开的用户工程。

---

# 2026-10-15：词条补全交付

当前词库 **13,891 条**，本轮新增 **813 条**。最终词库 SHA-256：`df2ed7d146f85aa7da0d3ddef7780b9fb79c84fed3271ab74f0e472fe3b8070e`；最终 DLL SHA-256：`bc81b5cd97e992bdd0a3eb4856c6d949f469dbd8254a379b54bdbdc242dd769e`。本节对应 `build-final-vocabulary`，后文的代码审计交付是较早的 DLL／词库。

新增包含 62 条组件限定显示文字、314 条原生菜单限定文字、1 条内置参数键／标签限定文字及 436 条普通词条／帮助。补齐基础控件内部标签、OpenCV 校准开关、几何形状、日志级别、数学函数与数据类型菜单；数学表达式本身逐字保留，仅在经验证的菜单中增加中文说明。补齐现有 277 个组件元数据中的 397 条缺失帮助，使该元数据清单的 398 个不同帮助原文全部有译文；完整翻译保留条件、代码名、URL、数值、输入输出和警告含义，没有用中文摘要替代原帮助。

术语按原组件和官方说明核对：`Back` 为背景，popViewer 的 `Over-Render` 根据原渲染分辨率表达式译为“超采样倍率”；[synchroFrameOut 的 Hog](https://derivative.ca/UserGuide/Palette%3AsynchroFrameOut) 为“模拟丢帧”；[Basis SOP 的 Knotslide](https://derivative.ca/UserGuide/Basis_SOP) 为“结点滑移”；[Line SOP 的 Unit](https://docs.derivative.ca/Line_SOP) 为“单位区间”。同名品牌和用户内容保持原文。

实绘时发现 Curve POP 的 `Segment` 标签没有普通 `UI_Value` 订阅值。通过已验证的父控件绘制接口取得同一 look 的完整原参数键／标签定义，仅在单次同步绘制中复用来源资格；没有跨帧 owner 缓存或新机器码入口。较长副本若超过原分配宽度则保留原文，防止没有布局来源时截断。最终 `Segment → 分段` 已在真实原生绘制、测量、英文恢复及输出隔离中通过。接口契约仍为 84 项。

验证结果：

- `/W4 /WX /O2 /MT` 构建与 2,570 项核心检查通过；最终 19 组隐藏宿主回归全部退出 0。涵盖新增词条原生副本、生产、匹配、用户标签、语言命令／缓存刷新、多行帮助、提示，以及 6 个实际展开菜单案例。
- 436 条新普通词条／帮助逐项通过原生 COW 副本、原字符串保留、输出保护和英文恢复检查。限定词条另使用真实原生控件及菜单绘制检查，不能把字典存在当作实绘通过。
- 9 个组件／节点的 39 页复采完成；489 次尺寸观察无宽度溢出或页签重叠，未发现译文不符或未审校显示。各页面的原参数、偏好和非空用户输出保持不变。仅取文、未绘制元数据、未取得中文观察和保留技术项继续单列，未遍历全部菜单状态。
- 最终额外检查 13 个同名用户标签，包括 `Segment`；即使测试词库故意包含相同用户参数键／标签，实际用户绘制仍保持原文，模型、偏好、非空输出像素与英文恢复均通过。

旧失败记录保留：旧用户夹具要求 getter 命中而没有认可实际绘制，已改为严格要求每个用户标签的原生绘制证据；第一次 Segment 专项发现旧 DLL 缺来源上下文，随后在最终 DLL 修复并复验。临时诊断夹具与页面配置记录保留在工程外，不计为最终回归通过。没有删除失败记录或降低显示断言。

交付：[新版运行目录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/vocabulary-completion-20261015/preview-vocabulary)，只含 7 个必要文件。证据：[词条变更](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/vocabulary-completion-20261015/complete-reviewed-additions.json)、[最终 19 组回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/vocabulary-completion-20261015/final-vocabulary-native-results.json)、[39 页实绘审计](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/vocabulary-completion-20261015/final-display-audit/summary.json)、[词库元数据核对](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/vocabulary-completion-20261015/vocabulary-metadata-summary.json)、[同名用户 Segment 保护](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/vocabulary-completion-20261015/build-final-vocabulary/verify-user-segment/builtin-label-boundary.json)。原安装目录 libTD.dll 哈希仍为 `9990aabba2cf4b4a065ef80a5ec12ef8a6ebba859ef05e66bd74f0f2e79562ae`；测试与构建留在 TEMP，源码未提交修改均保留。

范围说明：本轮补齐的是上述组件清单的帮助缺项和这一批可见词条。内置算子元数据仍有 5,884 条帮助未命中；另有 810 项未命中普通精确键，其中包含数字、公式、字体、技术名称和已通过限定来源翻译的内容。它们不能直接视作 810 个待翻译中文标签。Search 纹理提示、Confirm 原生标题、部分家族多义位置、完整动态窗口、其他版本和 DPI 仍需后续接入或验证；本轮数量不代表全 UI 汉化率。

---

# 2026-10-15：代码审计最终交付

本节对应当前源码和 `build-delivery`，覆盖此前 `build-final`、`build-repaired2` 的阶段性结果。最终 DLL SHA-256：`f8d6ca425051b6d73ee1922487277fdbe451f8482332537e6a943d2ab07eca1f`。源码与测试在运行前冻结，所有 35 组宿主回归使用这份 DLL，结束后复核源码、构建资源及宿主哈希。未重放旧图片或恢复暂停的全 UI 采集队列。

本轮修复与清理：

- 参数窗口切换语言后主动失效原生显示缓存，解决已有窗口继续显示英文的问题。刷新在首次绘制后、宿主 UI 线程同步执行，重新核对回调和 owner，禁止输出阶段或重入刷新。
- 修复快速连续切换崩溃：原生刷新可能执行宿主脚本回调，进入前取得已验证宿主运行时的脚本线程锁，返回后释放。不依赖固定 Python DLL 文件名，不修改节点参数、脚本或选择状态。接口资源从 82 项增加到 84 项；缺少刷新契约的旧资源拒绝接入。
- 修复带快捷键文字的限定译文缓存串用。普通和自带组件范围分别缓存，保留统一容量上限；未知参数／菜单来源保留原文。精确优先、模糊和整句占位符匹配，以及歧义、数字、方向、路径、表达式和用户输出保护均保留。
- 校验 x64 PE 头、节表和内存区域，限制资源文件大小、行长及条数，补空指针边界；初始化互斥，非 UI 线程切换请求不改动显示状态。
- 字体热路径复用已有副本，仅参数变化时重新判断符号字体，生产模式省去诊断字符串构造。合并重复的串行采集分支，保留检查记录锁、失败拆分重试和断点完整性验证；删除重复声明和导入。
- 启动器验证宿主窗口及 PE 类型，检查命令行缺值、环境变量长度和共享状态；测试等待模式先建立进程所有权，再恢复子进程，避免失败或超时遗留宿主。编译输出拒绝链接重定向回源码。安装器最低版本调整为 Windows 10 1607 x64，与现用 DPI API 一致。

最终验证：

| 范围 | 结果 |
| --- | --- |
| 构建／静态检查 | `/W4 /WX /O2 /MT` 编译通过；2,570 项核心检查；读取实际宿主后共 2,668 项；33 项维护检查在普通及 `-O` 模式通过；25 项显示审计检查；61 个 Python 文件可解析 |
| 原生宿主回归 | 35／35 退出 0；含生产、匹配、输出、缓存标签、字体、四个主菜单、参数与窗口标题、节点标题、提示生命周期、来源限定、展开菜单、七类创建列表及普通／长退出按钮 |
| 连续切换及缓存重绘 | 普通直接调用、真实语言命令和连续命令分别走完 8 个参数页；压力测试 528 条命令产生 512 次实际语言变化，期间不等待下一帧；实际中文绘制、英文恢复、页签尺寸、开关字形、模型、偏好及非空输出像素断言通过 |
| 兼容拒绝与事务恢复 | 236 项异常词库、组件定义和接口拒绝通过；14 个安装故障点的代码／虚表精确恢复；随后正常接入及幂等初始化通过 |
| 安装包隔离验证 | 测试包仅装入 TEMP 宿主副本；安装、已安装启动器和卸载均退出 0；载荷哈希一致，宿主副本不变，用户自添文件保留，拥有的载荷移除 |

性能记录：本机单次 84 项签名扫描，参考完整扫描 5,833.23 ms，索引扫描 4,424.61 ms，结果完全一致，耗时约少 24.1%。这只衡量签名查找，不代表启动或 FPS 提升。连续命令测试中，单条命令中位数 0.82 ms、P95 1.52 ms、最大 8.51 ms；包含消息处理和同步原生刷新，属于该隐藏夹具的观测值。

失败记录保留：本轮恢复时首次在进程沙箱内启动的两个宿主未进入测试脚本；核对进程身份后终止自己的进程，同一 DLL 在常规 Windows 环境通过。旧构建的缓存／脚本锁失败、旧汇总及其日志仍在外部工作目录，未删除或计入本次通过数。当前构建此前失败的内置标签、参数提示、可编辑提示、面板提示、窗口标题和帮助生命周期均已复验通过。

交付：[干净可运行目录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/code-audit-20261015/preview-audited)，只含 DLL、启动器、三项资源、README 和 LICENSE 共 7 个文件；从其中启动 `TDChineseLauncher.exe`，F12 或语言按钮切换。未修改原安装目录、未操作用户已打开工程，未发布或安装正式安装包。源码中的未提交修改均保留；构建、测试工程和日志全部在 TEMP 工作目录。

证据：[最终汇总](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/code-audit-20261015/verified-audit-summary.json)、[35 组宿主结果](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/code-audit-20261015/delivery-native-results.json)、[冻结输入及哈希](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/code-audit-20261015/delivery-inputs.json)、[连续切换记录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/code-audit-20261015/build-delivery/verified-control-stress/language-control-refresh.json)、[安装验证](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/code-audit-20261015/installer-delivery-fixture/installer-boundary.json)。原 `libTD.dll` SHA-256 仍为 `9990aabba2cf4b4a065ef80a5ec12ef8a6ebba859ef05e66bd74f0f2e79562ae`；`TouchDesigner.exe`、`python311.dll` 和 `python3.dll` 的本轮前后哈希也一致。词库保持 13,078 条，未在代码审计中批量改词。

验证边界：本轮发现并复现的代码缺陷已修复，以上最终回归没有未通过项。全 UI 汉化仍未完成；Search 纹理提示、Confirm 原生标题、Clip／Field／Add／Fit 等家族限定、完整词库与动态窗口覆盖仍属于待完成的显示范围。其他 TouchDesigner 版本、其余 DPI 和全部物理窗口未实机验证，安全拒绝规则不能替代跨版本实测。后文为历史记录，旧失败项以本节复验结果为准。

---

# 2026-10-15：优先修复可见界面文字

本批增加 93 条直接显示词条：右键“显示／排列”菜单 21 项、创建算子列表 72 项。词库总数为 13,078；新增记录数量不是全 UI 汉化率。音频均衡／动态处理、环境贴图光、灯具输入输出、POP 属性及线条处理、DAT 通信客户端等短名称优先于长帮助文本。名词参考 [Audio Binaural CHOP](https://derivative.ca/UserGuide/Audio_Binaural_CHOP)、[Audio Dynamics CHOP](https://derivative.ca/UserGuide/Audio_Dynamics_CHOP)、[Pan Tilt CHOP](https://derivative.ca/UserGuide/Pan_Tilt_CHOP) 和 [Environment Light COMP](https://derivative.ca/UserGuide/Environment_Light_COMP)。

默认“Save & Quit”使用 `UI_LabeledLook` 及已有缓存文字绘制函数，普通标签测试不能代表这个按钮。只对已确认的默认动作替换显示副本；同名用户内容和未知标签保持来源保护。增加该类测量接口的完整签名／RTTI／共同 getter、字体及基类调用关系验证，完整接口契约为 82 项。旧的 81 项资源拒绝接入，避免错误解释新入口。

测量在单次同步调用中选择较宽的英文或中文副本，并使用对应字体，交给原生方法完成回车图标和文字布局。测量状态按控件身份限定，结束后恢复；不保存跨帧原生 owner。绘制重新核对原文和已有显示副本，实际传入的文字与记录相同。早期长译文测试发现重复测量累积宽度；已去除宽度增量方案，最终必须同时满足足够宽、宽度有合理上限及三阶段稳定。失败实验没有并入工程，只保留在外部测试目录。

已知剩余项：`Search` 是 `/ui/dialogs/menu_op/search/textfield/bg1` 的 Text TOP 纹理文字，当前不能以改写该 TOP 的参数或输出替代显示层接入；原生 `Confirm..` 标题缺少来源限定；`Clip`、`Field` 及创建列表中的 `Add`／`Fit` 还需要算子家族限定。GLSL、JSON、NDI、设备品牌等保留技术名称。创建列表实绘记录验证文字和原始表格／创建键／借用输出，不能代表所有窗口、弹出状态或 DPI 都完成。

本次交付验证：最终构建的 17 组检查通过，包括真实默认按钮的普通／长译文三阶段切换、七类创建列表、显示副本及新增 21 项菜单匹配、同名用户输出、生产模式、82 项资源拒绝规则、安装故障第 1 至 77 步中的 14 个关键点回滚、四个主菜单、参数标题及主界面。匹配／占位符核心 2,049 项、维护 25 项、显示审计 25 项通过；Python 源码可解析。

七类创建列表共记录 588 个中文名称／分类观察（含此前已有译文），原表格、创建类型键及借用输出像素保持不变。默认按钮普通译文为 60／72 像素（所需／分配）；较长的测试译文为 156／156 像素，三个语言阶段宽度稳定，原文及用户输出保留。

**未通过项必须单列**：`font-layout` 的 moviePlayer Control 页在切换语言后没有取得新的中文参数绘制。使用上轮未经本次修改的构建对照，同样在同一检查处失败。这是待解决的参数窗口缓存重绘问题，不能据此宣布整个参数界面或所有字体检查通过。失败文件和对照都保留于工程外，测试没有降低断言。

新版可运行目录：[preview-visible](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/visible-ui-20261015/preview-visible)。包含 7 个必要文件，无测试工程和编译中间文件。详细机器记录：[verified-visible-summary.json](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/visible-ui-20261015/verified-visible-summary.json)。安装目录原始 libTD.dll 哈希保持不变。

最终构建与真实验证结果见本节末尾的交付说明。全程只操作自有隐藏测试进程，未控制用户鼠标或键盘、未修改安装目录或用户工程。

---

# 2026-10-14：两小时内的现有译文审校

本轮从 21:57（UTC+8）开始，23:48 前完成本批修正和验证，截止上限 23:57。范围为现有翻译质量，没有恢复暂停的全 UI 采集队列；全程没有 OS 鼠标或键盘输入。临时工程、构建和报告均位于工程外。

- 修正 **297 条现有记录**，包括 212 条普通文字、42 条节点标题、42 条节点图标及 1 条既有参数限定文字；新增 **59 个限定使用位置**，均用于已有英文词语的多义纠正。总词库 12,985 条，旧词条及原文键均保留。
- `Cook Every Frame` 从“每帧烹调”改为“每帧计算”；`Cook Times` 从“计算次数”改为“计算耗时”。实际 SDK 验证 `Normal Position XYZ` 在原 tx／ty／tz 不变的情况下增加 0–1 的 ntx／nty／ntz，因此改为“归一化位置 XYZ”。刚体 `Cue Velocity` 改为“保持指定速度”，不与媒体定位点混同。
- 菜单增加 `@tdch-menu-v1:参数键|选项原文`。沿既有原生绑定、内置标记／完整自带定义取得实时参数键，不新增机器码接口或跨帧 owner 缓存；测量、当前选项绘制和展开行使用同一限定结果。数学 Square／Root／Inverse 分别为平方／平方根／倒数，波形 Square／Triangle／Pulse 为方波／三角波／脉冲，几何方形和路径根保留原译。Mono 在音频为单声道，在图像检索为单色。
- 专业语义参考 [Math CHOP](https://derivative.ca/UserGuide/Math_CHOP)、[Pattern CHOP](https://derivative.ca/UserGuide/Pattern_CHOP)、[Divide SOP](https://derivative.ca/UserGuide/Divide_SOP)、[Project SOP](https://derivative.ca/UserGuide/Project_SOP)、[Profile SOP](https://derivative.ca/UserGuide/Profile_SOP)、[Perform CHOP](https://derivative.ca/UserGuide/Perform_CHOP)、[Actor COMP](https://derivative.ca/UserGuide/Actor_COMP)、[Light COMP](https://derivative.ca/UserGuide/Light_COMP)、[Privacy](https://derivative.ca/UserGuide/Privacy) 和 [Composite TOP](https://derivative.ca/UserGuide/Composite_TOP)，同时以安装版本的既有元数据为实际参数键依据。
- 14 个真实菜单语义案例（Math CHOP／TOP、LFO、Pattern、Composite）完成实际原生菜单行绘制、宽度、英文恢复、断开 owner 后保留原文、同名用户菜单及非空用户输出保护。另有长噪声译文行测试通过。此项不包含展开弹窗的 OS 激活或完整屏幕截图。
- 修正的 42 类节点图标分别在 CHOP、COMP、DAT、MAT、POP、SOP、TOP 中实际绘制并恢复英文；节点实际名称、参数模型及非空用户输出均未改变。创建列表 TOP 原有代表案例，以及 SOP 的多边形分割／曲面投影／轮廓曲线、CHOP 的性能／滤波／脉冲、COMP 的 IK 控制柄、DAT 的性能等限定案例通过；创建键、表格、帮助模型及借用输出保持原样。
- 6 个重点内置节点的 **27 页参数界面**复采无采集错误，**790 次原生尺寸观察**无溢出或页签重叠；已观察文字无译文不符或未审校显示。16 条未命中字典原文、18 条仅取文以及未观察到中文的上下文继续单列，不计为全界面完成。未遍历这些节点的全部菜单状态。
- 最后复核又将 Fit SOP 统一为“样条拟合”（包括曲线和曲面），将 Join 改为“拼接”以区别 Merge／合并；新增的 3 个节点图标专用复验覆盖最终译文。27 页和通用回归使用此前冻结词库，最后这些文字微调另有专项记录，原生 DLL 相同。
- 生产模式、原生显示副本／占位符／用户输出保护、资源拒绝、长菜单和安装失败回滚检查通过。新增菜单来源的空键、空选项、重复键、额外分隔符及叠加来源拒绝测试通过。编译 `/W4 /WX /O2`、2,049 项匹配／模板检查、25 项维护检查、25 项显示审计检查及 59 个 Python 文件语法检查通过。

限制与剩余：MIDI Velocity 与运动 Velocity 使用相同键／标签，仍需算子类型限定；Add／Fit 的创建列表文字跨家族共用，SOP 节点标题／图标已修正（Fit 为样条拟合，同时包含曲线和曲面），列表仍需要家族限定。Actor 的独立 Cue Pulse 元数据已审校，但默认合并行没有单独实绘该标签，本轮不计为验证通过。完整词库、全 UI、全部动态状态、其他版本和 DPI 验证仍未完成。初始失败及缺少观察的记录保留在工程外；其中包含测试菜单的 None 值处理、原生窗口初始化后才选择家族、测试预期／夹具配置以及上述未实绘标签，不能删除失败记录冒充全通过。

当前可运行构建：[build-reviewed](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261014/build-reviewed)。词库 SHA-256：`67f6741dbf43b1d8aa732a6996b785be95c3840dc20ec7231b6e7b02f6278195`；DLL SHA-256：`c3a43e54eaa805f417b6d853cb60c49efd2ff7448041c2cd4435ea597a8785e0`。安装目录 `libTD.dll` 仍为原始 SHA-256 `9990aabba2cf4b4a065ef80a5ec12ef8a6ebba859ef05e66bd74f0f2e79562ae`。

证据：[现有译文最终差异](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261014/final-reviewed-existing.json)、[限定译文记录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261014/qualified-corrections.json)、[菜单语义验证](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261014/semantic-popup-results-r2.json)、[节点图标验证](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261014/node-icon-results.json)、[参数实绘审计](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261014/quality-label-audit/summary.json)、[未验证／剩余位置](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261014/unverified-quality-contexts.json)、[最终资源哈希](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261014/final-build-hashes.json)。另提供仅含 DLL、启动器、词库、兼容资源和说明的 [干净可运行目录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261014/preview-reviewed)，复制后原生显示副本检查再次退出 0；测试工程已移出该目录。未发布最终安装包。

---

# 2026-10-13：专业术语与匹配质量修正

用户要求提升翻译质量，本轮仅在代码、词库及自建隐藏宿主中进行，没有鼠标键盘输入，也没有恢复此前暂停的全界面长任务。

- 核对截图及 [TOP 定义](https://derivative.ca/UserGuide/TOP)、[Level TOP](https://derivative.ca/UserGuide/Level_TOP)、[Over TOP](https://derivative.ca/UserGuide/Over_TOP)、[Lookup TOP](https://derivative.ca/UserGuide/Lookup_TOP) 和 [Notch TOP](https://derivative.ca/UserGuide/Notch_TOP) 官方说明。修正／补入 50 条记录，包含类别缩写、专业算子名称及对应节点标题／图标。
- TOP、CHOP、SOP、DAT、MAT、COMP、POP 保留缩写。匹配器保护技术标识，防止 TOP 被大小写归一化误匹配为 Top／上；普通位置词 Top 仍保留原译。
- 新增创建算子表格专用来源，不将色阶、上覆／下覆合成、查表映射等专业名称泛用到其他参数。Notch 品牌与普通参数中的陷波区分；空节点和 SSAO 使用较短、明确的名称，节点标题／图标同步修正。
- 补入 Confirm..、保存并退出、退出和完整保存确认句的占位符；中文文件名、空格和完整路径逐字保留。宿主原生显示副本／输出保护／英文恢复通过。此项尚未以实际退出确认窗口完整截图验收，不宣称退出弹窗所有绘制路径均已通过。
- 创建算子列表的 17 个审校／代表性名称实际绘制并恢复英文，原表格、帮助模型、创建类型键和非空借用输出保持不变。节点标题跨族别保护及 9 种审校节点图标实际绘制／恢复通过。
- 7 组相关宿主验证最终全部退出 0，另有 2,049 项匹配／模板基础检查、23 项维护检查及 59 个 Python 源文件语法检查通过。新来源的空键、重复键和组合来源拒绝测试通过。最初三项失败分别来自保留品牌被错误计为中文、旧空节点预期、未传入图标语料；修正测试预期／夹具后复验，失败记录保留在工程外。

当前词库 12,926 条，SHA-256：`96c6b0b265e74eabddd6ca11cd584f6f5e4cadc131ed921ebe6fe86678e27674`。DLL SHA-256：`0411b53d263f76d91d8049af39aa44d9e4e5c3ad2120171059539c17a7adbbb4`。当前构建：[build-quality](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261013/build-quality)。证据：[50 条审校记录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261013/reviewed-terms.json)、[最终通过的相关验证](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261013/successful-quality-results.json)、[源码与资源记录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/quality-review-20261013/quality-progress.json)。

全部词条的上下文审校、其他多义参数、动态窗口和全界面布局仍未完成；未发布最终安装包。

---

# 2026-10-13：系统窗口语言切换缓存修复

扩展系统窗口验证发现：窗口布局、错误列表和 MIDI 映射中的部分标签切换语言后仍使用已缓存的面板纹理。仅 Windows 窗口重绘没有让这些原生标签重新绘制。现在切换时使用已跟踪的、锁定且属于系统窗口的实时标签视图，通过私有显示 setter 刷新缓存；不调用编辑／提交 setter，不修改文字参数。该操作仅在语言改变时进行。

窗口布局、错误列表、电影导出和 MIDI 映射四个独立隐藏宿主复验均退出 0，指定实际标签取得译文并能恢复英文；原模型、偏好和用户／借用系统标签的非空输出像素保持不变。没有 OS 鼠标键盘输入，没有执行电影导出或 MIDI 硬件操作。测试证明指定标签及其恢复，不代表全部窗口内容、排版或整个 UI 完成。

当前可运行构建：[build-dialog-refresh](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/popup-review-20261013/build-dialog-refresh)，DLL SHA-256：`657b5fd176a20c5c0489f880615887f975fd2e299ea09a4671f8d670afff9369`。证据：[系统窗口复验](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/popup-review-20261013/dialog-refresh-results.json)、[相关回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/popup-review-20261013/dialog-refresh-regression.json)。当前接口和词库见下方展开菜单及上下文译文记录。完整汉化仍在进行，未发布最终安装包。

---

# 2026-10-13：展开菜单绘制与宽度

当前阶段不操作用户鼠标或键盘。已修复自带组件展开菜单只走通用取文、没有传递限定来源的问题，并给 `si_parmtextchoicelook` 增加原生测量与实际绘制处理。

- 每次从菜单行返回到真实回调控件，验证原生列表成员、按钮和参数绑定，再用完整原参数定义限定自带组件来源。未知绑定及用户菜单保留原文；不跨帧缓存对象或来源资格。
- 测量与绘制使用同一译文和微软雅黑 UI；保留中英两种所需尺寸。同一次同步调用复用已取得的资格，英文／输出在生产模式直接转交原方法。
- 新夹具用独立宿主构造真实菜单行，临时抑制该宿主的基础输入处理，再按原生列表布局取得的像素尺寸绘制真实行。没有 OS 输入或弹窗激活；证明菜单行绘制和测宽，不代表完整弹窗截图或全部 UI 验收。
- 25 个自带噪声项与 2 个同名用户项通过；测试专用长译文“二维细胞噪声的距离与边界模式”实际需 168 像素，原生布局分配 176 像素。用户原文、断开绑定后保留原文、模型／偏好、非空输出像素及英文恢复均通过。长译文不在正式词库。
- 新菜单夹具及 10 组相关宿主回归全部退出 0：参数标签、收起菜单、页签、主菜单、缓存标签、字体、输出／生产模式、兼容拒绝和故障回滚。11 个安装阶段故障注入精确恢复代码和虚表；216 项异常资源／接口拒绝通过。
- 81 项实际宿主签名与参考扫描结果一致，原生检查共 2,135 项通过；最终构建自带 2,040 项基础检查通过。21 项实绘审计及 22 项维护检查通过；58 个 Python 源文件语法通过，工程垃圾文件为 0。

原生 DLL SHA-256：`27ffd8eb4fe8276962406d22c40b079bb400dd3ccd02ffcf9feb541f4741f5d7`。接口资源 SHA-256：`73da9d64fb47fd169b5878fc54da48c032e9549f71fbc14211104433a918c412`。

原生回归构建：[build-popup-final](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/popup-review-20261013/build-popup-final)。证据：[菜单行绘制与测宽](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/popup-review-20261013/build-popup-final/popup-layout-1/popup-menu-layout-boundary.json)、[宿主回归](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/popup-review-20261013/host-results.json)、[当前源码与资源记录](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/popup-review-20261013/current-ui-progress.json)。

译文继续按上下文审校：本机 `TDBitwig/bitwigClip.tox` 的 `Shuffle` 是片段律动开关，按 [Bitwig 官方说明](https://www.bitwig.com/userguide/latest/the_inspector_panel_on_arranger_clips/) 增加原参数键限定的“摇摆节奏”；CHOP 的“通道重排”保持原义。另补齐原参数键限定的“Clip／片段”及保留末尾空格的“Record ／录制 ”。当前词库 12,904 条，SHA-256：`2dcc71164c37786790e99d9d2ff00c7b450095178a3b6ef06ef17270a63f3e22`；完整词库审校未完成。

该组件完成 3 页、13 个额外菜单状态的实际复采，模型／偏好、非空输出像素及英文恢复通过。54 个不同实绘原文中，46 个取得对应译文、8 个为原菜单中的数值／节奏分数；已观察场景没有词库缺项、已知词漏译、错误／未审校译文或宽度溢出，共 894 条尺寸观察。8 个仅取文原文和 11 个未取得中文观察的上下文仍待验证，不能当作全 UI 完成。证据：[实际界面审计](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/popup-review-20261013/bitwig-quality-audit-2/summary.json)。含当前词库的可运行构建在工程外 `build-popup-quality-2`。

完整 UI、帮助、动态来源、其他版本及完整词库审校仍在长任务中，没有发布最终安装包。

---

# 实际 UI、字体宽度与译文审查（2026-10-13）

本轮在独立临时宿主中进行，没有操作用户鼠标或键盘。完整汉化长任务继续进行，下述证据仅覆盖指定场景。

- 修复参数标签专用译文只在绘制阶段获得来源、测量阶段缺少来源的问题。通过已验证的实时订阅关系读取原始参数键／标签及完整组件定义，测量预留中英两种尺寸。
- 查明 SI_ParmLabelLook 的部分标签直接调用 UI_Text 的缓存绘制，绕过原来的 getter／虚表绘制观察。新增受验证的原生绘制入口，在私有字符串副本中替换显示文字；其他控件转交原方法，用户自定义标签和所有输出保持原文。
- 入口替换前验证完整调用关系、16 个可完整搬移且不含相对寻址的原生前导字节及原子修改条件；原始方法使用独立跳转内存。9 个安装阶段注入故障，包含该入口安装，整段代码和虚表精确回滚；不能恢复时仍保留被引用内存。
- 长译文夹具中，“Source Type”实际绘制为“媒体来源类型与文件选择方式”，需要 156 像素，分配 204 像素；微软雅黑 UI 字形、同词用户标签保护、模型／偏好、非空输出像素和英文恢复通过。该长词条只在测试词库中，未加入正式翻译。
- 16 组最新宿主回归全部退出 0；79 项接口签名优化查找与参考扫描一致；共 2,133 项原生检查、22 项维护检查及 17 项显示审计检查通过。210 项异常资源／接口拒绝矩阵通过。
- 统一 26 条播放器定位点、预览帧及节奏术语。以本机原参数定义及 [moviePlayer 官方说明](https://docs.derivative.ca/Palette%3AmoviePlayer)、[Timeline CHOP 官方说明](https://docs.derivative.ca/Timeline_CHOP) 为依据；未以机械同词替换代替上下文审校。
- 显示审计不再把任意不同于原文的字符串计为翻译成功，也不把 getter 命中计为实绘。每个页面／菜单状态独立保留漏译、错误／未审校显示、用户文字保护及尺寸问题；字体家族名按实际字体菜单来源保留。

最新构建：`C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/ui-review-20261013/build-reviewed-ui`。

DLL SHA-256：`0d02dfd297b2b8e4a7d4606048f9af4209a4d03cd81eda5478372810355c8162`。

词库仍为 12,901 条，SHA-256：`3e7487c60a21083618b320838fecc81bc367f2deded0bd81a88a08f8e35075e0`；接口资源现有 79 项，SHA-256：`bf96ba15739c1b2361fb81ada8efa3c78f86ba811c84352fabacffd345f10383`。235 组组件定义保持不变。

三个指定组件的一轮实绘采集完成：moviePlayer、moviePlaylist、masterStringMenu 的 21 页及 61 个额外菜单状态，82 个状态中共 1,855 条控件尺寸观察，未发现宽度溢出或页签重叠。只证明已观察场景；181 条未绘制元数据、238 个未取得中文观察的上下文、仅取文结果和 8 个未遍历菜单仍单列，不能计为全 UI 完成。补入实际字体菜单来源后的复采完成，字体名称等技术项明确保留；已观察到的 248 个不同实绘原文中，245 个取得对应译文，3 个属于保留的技术／字体名称；没有已知词漏译或错误译文。

证据：[host-results.json](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/ui-review-20261013/host-results.json)、[实绘与宽度审计](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/ui-review-20261013/paint-width-audit-2/summary.json)、[26 条术语改动](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/ui-review-20261013/translation-quality-changes.json)。这些数量不代表完整汉化率。动态展开菜单、其他窗口、帮助及完整词库审校继续处理；没有发布最终安装包。

---

# 2026-10-07：历史代码审查与验证

本轮日期：2026-10-07。宿主：Windows x64，TouchDesigner 2025.32460。本轮完成代码审查、修复、性能优化与工程清理；完整界面汉化长任务仍暂停。

## 本轮变更

- 删除未使用的原生字体查找、重复初始化字段、无用头文件／导入，以及只为 Nuke 服务、TouchDesigner 词库没有使用的特例模板。保留通用模糊匹配、整句占位符、重复捕获及顺序重排。
- 移除缺失／空组件定义、截断接口资源等旧的宽松接入。统一来源前缀、UTF-8、转义、数量和长度校验；资源不完整时拒绝接入。
- 原生接口识别复用一次 RTTI 索引及签名缓存；签名搜索先定位最长固定字节段，再完整验证通配符及唯一性。成功初始化后释放识别索引。
- 生产模式跳过诊断计数、取文记录和不必要的字体／翻译处理；自带组件识别及页签重排复用已取得的来源资格。
- 规范安装事务和回滚：修改前预留并登记回滚信息；检查代码、虚表及保护恢复。若无法完整回滚，保留仍被引用的跳转内存、禁用翻译并拒绝重新接入，避免悬空回调。
- 修复尺寸记录清空遗漏、达到记录上限后无法更新、页签输出标记缺失、语言按钮跨线程发布及线程创建失败后残留消息 hook。
- 批量工具统一串行／并行检查记录锁；拒绝半写 JSON、重复／缺失组件和运行中变动的冻结资源。修复冻结脚本误认源码目录、字面路径被当成通配符等问题。
- 宿主测试检查展开／折叠实际产物及退出约定；限制临时工程位置，清理持有句柄的自建进程。两个会被 SDK 查看器遮挡的测试加入有界重绘等待，原显示和模型断言保持严格。
- 精简 README、忽略规则及本验证文件。旧逐构建历史、原始源码快照、失败和成功记录保存在工程外，工程没有编译、字节码、日志或临时工程文件。

## 当前构建证据

验证构建位于 `C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261007/build-reviewed`，DLL SHA-256：

`35c01f05fcd5dfdaf03b4d103a848dc6d952eefb5a053330f0cf57dd19312e09`

编译使用 VS 2022 x64、`/W4 /WX /O2 /MT`，无编译警告。`-Check` 的 2,040 项匹配／模板及随机签名回归通过；读取实际 libTD.dll 后共 2,131 项检查通过，77 项接口签名的优化查找与参考完整扫描结果一致。

单次签名扫描基准为参考 5,404.24 ms、优化 3,806.14 ms，约减少 30% 耗时。这是签名搜索基准，不代表整机启动或 FPS 同等提升。有效安装在同时运行另一私有宿主时耗时约 2.17 秒。

55 个 Python 文件语法检查通过；维护工具 22 项检查在普通和 `-O` 模式均通过。源码范围检查独立于冻结脚本位置，优化模式不会跳过协调器的所有权和完整性检查。

## 最新宿主回归

15 组均退出 0，使用自建临时工程和独立 Windows 桌面，不控制鼠标键盘。汇总：[host-results.json](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261007/host-results.json)。

| 测试 | 验证内容 |
| --- | --- |
| installation_rollback_boundary | 7 个安装阶段注入失败；整段代码及虚表字节精确恢复、无 hook 调用，正常恢复、幂等初始化及临时副本通过 |
| compatibility_rejection | 38 种异常词库、77 项实际失效接口、11 种异常组件定义、2 种段落记录及 76 种短／通配首字节签名，共 204 项拒绝；随后正常接入 |
| factory_tabs_boundary | 限定自带组件页签的取文、绘制和宽度；同词用户内容保护 |
| selector_layout_boundary | 下拉框当前值的取文、绘制、宽度及英文恢复 |
| ui_font_boundary | Microsoft YaHei UI 字形、页签／开关排版、英文恢复及原字体／输出保护 |
| cached_label_boundary | 缓存标签绘制与尺寸一致，标题不再使用旧英文绘制缓存 |
| main_menu_boundary | 主菜单原生取文与中文显示副本 |
| matching_copy_boundary | 模糊／占位符显示匹配、原模型和用户输出保护 |
| help_multiline_boundary | LF、CRLF、空行与字面反斜杠的完整帮助绘制、英文恢复 |
| system_label_boundary | 内置标签真实绘制、用户同词保护、缓存生命周期 |
| node_caption_boundary | 节点显示标题翻译及真实节点名称保护 |
| editable_tooltip_boundary | 可编辑内容与参数提示的来源边界 |
| panel_tooltip_boundary | 面板提示来源、可见中文及用户文字保护 |
| launcher_boundary | 独立启动器、GUI 线程接入与语言控制 |
| production_boundary | 关闭诊断后中文 UI 字体及英文恢复；原字体参数、模型、偏好及非空输出像素保持，诊断计数不活动 |

各项只证明对应夹具中已观察到的场景，不等于全窗口、全词条或全目录通过。安装失败注入证明常规事务恢复；操作系统拒绝恢复页保护的极端路径进行了代码审查，未强行制造该系统故障。

批量协调器的独立小样分别验证串行 1 项及双宿主并行 2 项，报告、冻结哈希和检查记录均通过。这些小样未恢复旧的 924 项队列。

白名单测试安装包的安装、已安装启动器和卸载均退出 0；载荷哈希匹配、宿主文件保持、用户自添文件保留、拥有的载荷移除。该试验只在 TEMP 的宿主副本中进行，证据：[installer-boundary.json](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261007/installer-fixture/installer-boundary.json)。没有发布或安装最终版本。

## 资源与原程序保持

本轮未改动三项翻译／识别资源：

| 文件 | 数量 | SHA-256 |
| --- | ---: | --- |
| translations/ui.tsv | 12,901 条 | `6f8155cddcd4171d012c4cd3314dc19e7083ef0687eb739811b23ab3e6dfe47f` |
| compatibility/native-ui-v1.sig | 77 项 | `7a3aa236fbc81b1cd69ca9b269c586039319e0d8cd636e713e19c4011a6a58aa` |
| compatibility/palette-ui-v1.templates | 235 组 | `ddd69ea4610b9f757c3512ab953a29d89c7e384af924d68dbc197f73206bb407` |

已安装宿主 `libTD.dll` SHA-256 保持：

`9990aabba2cf4b4a065ef80a5ec12ef8a6ebba859ef05e66bd74f0f2e79562ae`

## 尚未完成的汉化范围

- 内置元数据仍有 818 条标签／页签／菜单未命中精确词条，其中包括需保留的技术名称；5,940 条帮助待补。此统计不是全界面汉化率。
- 限定自带组件的展开菜单、部分动态状态及完整窗口／对话框还需补齐和实绘验证。
- 全目录队列此前停于 152／924 项，结果属于旧冻结构建；未检查项不得计为当前构建通过。
- 其他 TouchDesigner 版本、其余字体引擎、DPI 和完整物理窗口视觉效果尚未实机验证。当前结构识别和安全拒绝策略不是跨版本实测证明。

旧历史记录备份：[原 VALIDATION.md](C:/Users/win10/AppData/Local/Temp/TouchDesignerChinese-work/audit-20261007/before/VALIDATION.md)。当前证明、变更差异和清理记录均保存在同一个工程外审查目录。
