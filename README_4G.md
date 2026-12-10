# MH4G-Relink Android／Windows 与日版源码构建

2026-12-09 本轮最小修改同时用于 PC 与 Android：保留原作者和贡献者署名，新增修改作者 `faltflish`；指令修改类金手指统一使用普通开关，启用并保存后按条件在运行中生效，无需为每项金手指重建游戏代码。停用只停止后续写入，恢复已写入指令需恢复码或重新加载游戏。

1.6 同时更新 PC 程序与 Android APK，复用已有兼容游戏代码库，不因更换代码 MOD 重新生成游戏代码。启用 MOD、保存并重启游戏后直接应用；已有关闭项继续保持关闭。下文旧日期段落保留为开发记录，旧 MOD 库、旧工具 ID 和旧交付路径不作为本轮安装依据。

2026-12-09 日版内置单屏接入位于 `mh4n/port/src/mh4g/`，模块说明见 [日版原生布局模块](mh4n/port/src/mh4g/README.md)。日版帧入口为 `0x00ADE220`，绘制入口为 `0x00ACF458`，日版布局表由日版自身资源生成。PC 与 Android 共用接入源码，美版继续选择自己的地址和布局表。下文较早版本中“日版必须使用单屏代码 MOD”的说明不适用于本次 PC 构建。

内置单屏使用同一份日版 1.2 原始游戏代码库，通过设置开关切换；使用内置单屏时须停用旧 `single-screen` 代码 MOD 及改过单屏几何的 `mh4g-resources` HUD 资源。原始库 `.text` CRC32 为 `ABC3B6DB`；1.6 根据已有库的页元数据检测 MOD 指令差异并解释执行，保留未修改函数的原生路径。游戏内字体和文本由日版自己的本体与更新提供。

本轮目标版本为 1.6，启动器路径为 `build/pc/MH4G-Relink/MH4G-Relink.exe`。代码 MOD 将在游戏启动时直接应用；更换 MOD 无需重新生成游戏代码库。

2026-12-09 在独立 profile 和存档副本实测：日版从原始代码启动到标题、存档选择页，开启时将下屏存档列表合并到人物画面，运行中关闭后恢复原屏幕分配，再开启后重新合并，测试进程正常退出（status 0）。日志与截图在 `build/pc-native-single-screen-20261209/`。运行中的旧游戏进程及其文件、存档保持原样。完整进村、任务、联机和本轮 Android 包未验收。

可复现的 PC 游戏库构建（复用 D 盘现有 llvm-mingw，不下载依赖）：

```powershell
$env:TEMP = 'D:/Temp/Codex/mh4g-pc'
$env:TMP = $env:TEMP
$env:PYTHONPYCACHEPREFIX = 'D:/Caches/Codex/python'
$env:CLANG_MODULE_CACHE_PATH = 'D:/Caches/Codex/clang-modules'
$cc = 'D:/Temp/Codex/mh3g-runtime-20261127/game-jpn/toolchain/llvm-mingw-20241217-ucrt-x86_64/bin/x86_64-w64-mingw32-clang.exe'
python mh4n/tools/build_game.py --profile mh4g --pc --dump 'D:/BaiduNetdiskDownload/4G/4g1.2汉化升级补丁（已解密）.cia' --romfs 'build/MH4G-JPN-repaired-20261207/MH4GV2.cci' --no-mods --out build/pc-native-single-screen-20261209/mh4g --cc $cc --jobs 5
python mh4n/tools/build_game.py --profile mh4u --pc --dump 'D:/新建文件夹/MH4U/MH4U/MH4U_update.cia' --romfs 'D:/新建文件夹/MH4U/MH4U/MH4U.cci' --no-mods --out build/pc-native-single-screen-20261209/mh4u --cc $cc --jobs 5
```

最终交付采用一个 Android APK，在启动入口选择 MH4U 美欧版或 MH4G 日版。两个游戏分别使用自己的本体、更新、游戏代码库、MOD、设置和存档；切换游戏时重启运行环境。开发用的单游戏 flavor 仍保留，便于分别维护和排查。

游戏内字体及消息／任务文本保留用户日版本体和原汉化更新的内容，实验 `font`／`text` 转换停用。内置单屏通过游戏内既有下屏显隐按钮显示或隐藏下屏，使用同一套文件，不需要替换 SO、切换 MOD 或重启；代码 MOD 开关仍按保存后重启游戏的流程应用。

仓库包含启动器、运行引擎、转换工具、版本定义和地址映射源码。游戏库由用户本地游戏机器码重新编译生成，这是日版自己的游戏代码转换产物，不是 Capcom 原始游戏源码。APK 不包含游戏本体、更新或游戏 SO。

## Windows PC 1.6

Windows x64 启动器为 `build/pc/MH4G-Relink/MH4G-Relink.exe`，发布包为 `build/pc/MH4G-Relink-PC-1.6.zip`。一个程序支持两区：首次选择 MH4U 美欧版或 MH4G 日版，之后记住选择；游戏内按 F1，进入“系统 → 你的游戏 → 切换游戏”，也可用 `MH4G-Relink.exe --choose-game` 重新选择，或 `--profile=mh4g`／`--profile=mh4u` 直接指定。启动器和构建器主要页面提供简体中文。

每区使用自己游戏目录里的本体、同区更新、DLL、ID、`mods/` 与 `textures/`。当前游戏的设置、布局预设、图标、日志、提取文件、MOD 状态和缓存分别保存在启动器旁的 `profiles/mh4u/`、`profiles/mh4g/`；默认存档在各自的 `user/sdmc/`，备份在各自的 `save_backups/`。已有 PC 版存档可从“导入存档”显式导入；旧 `%APPDATA%/MH4U` 不会自动移入新目录。自选外部存档根时，导入／导出／备份只处理当前游戏 title。

| 项目 | 美版／欧版 | 日版 |
| --- | --- | --- |
| PC 构建工具包 | `builder_tools_mh4u.zip` | `builder_tools_mh4g.zip` |
| PC 工具 ID | 见包内 `code_library_id_mh4u.txt` | 见包内 `code_library_id_mh4g.txt` |
| 兼容游戏库 | 本区已有 DLL 与 `.id` | 本区已有 DLL 与 `.id` |
| 本次代码配置 | 美版 1.3 原始代码基础库 | 日版 1.2 汉化更新原始代码基础库 |

代码 MOD 在启用后随游戏启动直接应用，无需按 MOD 重生成游戏代码 DLL。MOD 仍需适用于当前地区和更新版本，冲突代码补丁仍须自行避免。内置单屏使用原始代码库与游戏内原有地址钩子；启用旧单屏 MOD 时需要其配套 HUD 资源。PC DLL 与 Android SO 不能互换。

PC 启动器包由构建脚本输出为 `build/pc/MH4G-Relink-PC-1.6.zip`。代码 MOD 的默认开关取游戏文件夹 `mods/load_order.txt`；未列入的代码 MOD 默认启用，已有明确关闭项会继续关闭，之后尊重用户在加载顺序中的选择。

编译启动器需要 llvm-mingw `20241217` UCRT x86_64、CMake 3.25+、Ninja、Python 3.10+ 和 Git Bash／MSYS2 Bash。工具放在 D 盘，使用下列入口会显式设置 D 盘临时与依赖缓存目录；首次运行下载并校验 SDL 3.4.18，再编译原生界面与引擎、核对两区构建工具 ID、打包程序与许可证：

```powershell
Set-Location D:/GIT/4u-native
# 按本机实际工具链位置指定；也可设置 LLVM_MINGW 环境变量。
powershell -NoProfile -ExecutionPolicy Bypass -File ./scripts/build_pc.ps1 -LLVM_MINGW 'D:/Tools/llvm-mingw/llvm-mingw-20241217-ucrt-x86_64' -Pack
if ($LASTEXITCODE -ne 0) { throw 'Windows 启动器构建失败。' }
```

游戏 DLL 的源码生成与编译独立于启动器。1.6 日常更换代码 MOD 无需执行此步骤。以下保留旧版带单屏 MOD 游戏库的构建命令，仅供开发排查，输出保留生成的 C／着色器源码及构建记录：

```powershell
$env:TEMP = 'D:/Temp/Codex/mh4g-pc'
$env:TMP = $env:TEMP
$env:PYTHONPYCACHEPREFIX = 'D:/Caches/Codex/python'
$env:CLANG_MODULE_CACHE_PATH = 'D:/Caches/Codex/clang-modules'
New-Item -ItemType Directory -Force -Path $env:TEMP, $env:PYTHONPYCACHEPREFIX, $env:CLANG_MODULE_CACHE_PATH | Out-Null
$cc = 'D:/Tools/llvm-mingw/llvm-mingw-20241217-ucrt-x86_64/bin/x86_64-w64-mingw32-clang.exe'
python ./mh4n/tools/build_game.py --profile mh4g --pc --dump 'D:/BaiduNetdiskDownload/4G/4g1.2汉化升级补丁（已解密）.cia' --romfs ./build/MH4G-JPN-repaired-20261207/MH4GV2.cci --game-mods ./build/mh4g-modules/single-screen --out ./build/pc-game-libraries-1.05/mh4g --cc $cc --jobs 4
if ($LASTEXITCODE -ne 0) { throw '日版单屏 PC 游戏库构建失败。' }
```

单屏代码 MOD 的生成方法在 `modules/mh4g/single_screen/README.md`，HUD 生成方法在本文后面的资源模块一节。启动器源码可单独分享；生成的游戏 C、DLL、SO、MOD 资源与本地游戏文件留在 `build/` 中。

## 安装身份与资源边界

最终 Android flavor 为 `combined`，桌面显示名为 **MH4G-Relink**，包名沿用 `com.mh4u.native`，当前版本 `1.6`、versionCode `28`。启动后首次选择 MH4U 或 MH4G，之后直接进入上次选择的版本；设置或快捷方式仍可重新选择。两区分别指定游戏文件夹。已安装应用签名必须一致才能覆盖更新，不要通过卸载原应用解决签名问题，以免丢失应用数据。

1.6 APK 包含两区各自的构建工具，不包含游戏代码库。已有兼容的游戏库可继续使用；缺少运行时代码元数据的旧库仍需一次兼容升级。代码 MOD 在两端采用相同的启动应用流程，无需随 MOD 变化重新生成各自的游戏代码库及 `.id`。

美版沿用 `Android/data/com.mh4u.native/files/`；日版使用 `Android/data/com.mh4u.native/files/games/mh4g/`。各自目录内的 `game_folder.txt`、设置、日志、`user/`、MOD 顺序和存档相互独立。需要退回应用内部存储时也保持相同边界：美版使用内部 `files/`，日版使用内部 `files/games/mh4g/`，缓存同样分开。外部游戏文件夹由用户分别选择，不要求把大文件复制进 Android/data。

当前游戏选择保存在应用内部根目录的 `selected_game.txt`，在 Java/JNI 初始化之前加载。切换美版／日版会重新启动游戏进程；游戏正在运行或代码库正在编译时，需先保存退出或等待构建结束，才可切到另一个版本。下屏显隐由游戏内按钮即时控制。

| 项目 | MH4U 美版／欧版 | MH4G 日版 |
| --- | --- | --- |
| 游戏 profile | `mh4u` | `mh4g` |
| Android 游戏库 | `libmh4u_code_native.so` | `libmh4g_code_native.so` |
| Android 配套 ID | `libmh4u_code_native.id` | `libmh4g_code_native.id` |
| Windows 游戏库 | `mh4u_code_native.dll` | `mh4g_code_native.dll` |
| Windows 配套 ID | `mh4u_code_native.id` | `mh4g_code_native.id` |
| 本体 Title ID | USA `0004000000126300`、EUR `0004000000126100` | JPN `000400000011D700` |
| 默认外部存档子目录 | `MH4U save` | `MH4G save` |
| 存档使用标记 | `.mh4u-in-use` | `.mh4g-in-use` |

本体、更新、构建器的 profile 必须一致。日版接受自己的本体及 `0004000E0011D700` 更新，美欧版接受对应更新；其他地区及 DLC 不会被误认作游戏本体。选择两个不同的游戏文件夹，分别放入各自资源和代码库，不要混用 SO、DLL、ID 或 MOD。

库与同次构建的 `.id` 必须成对使用。ID 检查转换工具兼容性，代码 CRC 检查实际游戏指令；重命名美版库或替换 ID 不能把它变成日版库。

## 模块及可独立维护的部分

| 路径 | 职责 |
| --- | --- |
| `android/app/src/combined/` | 单 APK 的运行时游戏选择策略、名称和两套构建资产。 |
| `android/app/src/mh4u/` | 美欧版独立开发 flavor、GameProfile、名称和专属 assets。 |
| `android/app/src/mh4g/` | 日版独立开发 flavor、GameProfile、名称和专属 assets。 |
| `android/app/src/main/`、`app_native/`、`mh4n/` | 共用界面、系统服务、图形、音频、输入、运行引擎及转换器。 |
| `mh4n/tools/game_profiles.py` | 标题范围、库文件名及可选构建输入。 |
| `mh4n/config/versions.json` | 原美欧版版本定义。 |
| `mh4n/config/profiles/mh4g.json` | 可选日版版本定义。 |
| `mh4n/config/shifts/jpn_mh4g_v120_cn.txt` | 本次日版更新专用地址映射。 |
| `scripts/build_4g_libraries.ps1` | 日版文件预检、PC／Android 游戏库构建。 |
| `app_native/locales/zh_cn/` | 独立的原生设置中文翻译、帮助文本和内嵌 UI 字库；不改游戏资源。 |
| `app_native/settings_language.h` | 保持稳定的语言配置键，中文模块删除后恢复英文／西语选择与回退。 |
| `app_native/item_bar_move_frame.h` | 可选的道具栏移动框绘制与命中，位置、保存及配置槽沿用 HUD 编辑器。 |
| `mh4n/port/src/mh4g/item_bar.h` | 日版独立道具栏坐标钩子与状态快照，只处理已核验的五组 ui205 根对象。 |
| `modules/mh4g/font.py`、`font.json` | 可选实验游戏字体合并，本次交付停用；不改游戏指令或 HUD。 |
| `modules/mh4g/text.py`、`quest.py` | 可选游戏文本转换，本次交付停用；启用时保留日版消息及任务结构。 |
| `modules/mh4g/hud.py` | 日版单屏布局几何转换，保留日版资源引用和菜单树。 |
| `modules/mh4g/single_screen/` | 日版单屏指令移植、补丁生成、库验证，独立于基础映射。 |
| `scripts/convert_mh4g_mods.py`、`modules/mh4g/resources.py` | 选取资源模块，按 ARC 成员合成一次运行用 MOD。 |

共用引擎与游戏库分别构建。Java 命名空间 `com.mh4u.port` 为 JNI 接口保留，不决定当前使用哪份游戏代码。日版版本、地址和专属资源放在日版模块；美版游戏库 ID 不纳入日版版本模块或映射，美版构建器 ZIP 也不包含这两项。

删除日版可选 JSON 和映射后，美版识别、ID 与打包仍可工作。只需要美版时可构建 `mh4u` flavor。彻底移除日版选择功能时，还需删除 combined 的日版入口和资产，或仅保留美版 flavor；保留共用引擎、原转换表和美版模块。不要只删除日版必需资源，却继续向用户提供日版入口。

## 启动器与原生设置的简体中文

简体中文手机系统默认使用中文。手动切换时，进入游戏后打开齿轮设置，依次选择 **System（系统）→ Language（语言）→ 简体中文**，再选择 **Save（保存）**，返回启动器后生效。语言选项位于 System 页，不在 This menu 子页。保持 **Phone's（跟随手机）** 时，简体中文系统区域会自动使用中文；也可手动选择 English 或 Español。语言保存在当前游戏 profile 的 `mh4u-app.ini` 中，键为 `[Interface] Language`，两区分别维护。

Android 启动器通过 `LauncherLanguage.java` 读取同一语言设置，`LauncherLocale.java` 提供统一查表与模板格式化入口。`LauncherCoreZh.java` 和 `LauncherExtrasZh.java` 分别存放启动／文件选择与构建／存档等界面的中文，不改变游戏路径或文件格式。删除其中任一中文词典文件后，相关 Java 页面回退到原文，英文／西语仍可编译。动态路径、文件名、数值先翻译提示模板再填入，开源许可原文及诊断日志保留原样。

历史记录（2026-12-08，1.6 之前）：中文补全版输出为 `build/MH4G-Relink-Android-20261208-chinese/MH4G-Relink.apk`。当时仅更新 APK，继续使用道具栏移动框版的美版 `95f67b6ffac6e068`、日版 `7f1df78f3407126d` 游戏库和资源。这些旧 ID 不作为 1.6 的安装依据。

原生中文由 `app_native/locales/zh_cn/` 独立提供。内嵌 OFL 字库分别向现有正文和标题字体合并中文字形，保留 `Fonts[0]`／`Fonts[1]` 身份与原有英文字形，不依赖手机系统有中文字库。这个模块只影响启动器的原生 UI；游戏 ARC 中的字体、游戏汉化文本和 HUD 转换仍各自独立。

删除整个 `app_native/locales/zh_cn/` 目录并重新配置／构建后，`__has_include` 和 CMake 可选接入会移除中文翻译与字库，原有英文／西语仍可构建；已保存但不再可用的中文选择回退到原有语言规则。字体来源、OFL 许可、生成方式和检查见该目录的 `FONT.md`；`python app_native/locales/zh_cn/check_font.py` 检查所有翻译 `.inc` 的非拉丁字形覆盖。

## 2026-12-07 资源修复重打包

本节为 1.6 之前的历史记录，保留旧交付目录及配套库说明；当前安装与代码 MOD 流程以上文 1.6 为准。

已针对原日版本体的三处单比特资源损坏，另存完整修复本体：`build/MH4G-JPN-repaired-20261207/MH4GV2.cci`。同目录包含原样复制的配套更新、使用说明、SHA-256 和完整校验报告；原始 CCI 与已有解包目录保留。修复本体 SHA-256 为 `fcee4adb18a6c2b83c79e9875a7bbd3e201ce67c0c5a4b0d4166749f245c1fce`，只恢复三个错误字节，原游戏代码及哈希表未改变。修复后 RomFS 三层分别为 `39/39`、`4885/4885`、`625233/625233` 块全部通过日版原记录校验，配套更新也完整通过。

本次安卓测试总包为 `build/MH4G-Relink-Android-buttons.zip`，安装包为 `build/MH4G-Relink-Android-20261207-buttons/MH4G-Relink.apk`。日版独立纯资源 MOD `mods/mh4g-base-repair` 用于已有未修复 CCI 或解包目录的资源覆盖，仅包含 `data/em113.arc`、`mov/17.moflex`、`sound/bgm/lobby/wav/bgm_syuukai_05.mca`；使用完整修复本体时可停用。它与仅启用 `hud` 的 `mh4g-resources` 没有资源路径重叠。两区 SO／ID 及日版代码 MOD 保持配套，APK 更新为前述 MH4G-Relink 版本，保留双区选择和同一套日版文件的下屏按钮机制。

新建手机游戏文件夹时只放一份本体及匹配更新，再合并总包内 `game-code/MH4G-JPN/` 的内容，避免旧、新两个本体同时被扫描。内部哈希校验通过不等于真机验收，仍需在手机确认实际运行。

## 布局编辑精简

布局编辑只保留 **Attacks: buttons（攻击：按钮）** 的 A/X 分离按钮布局，作为只读标签；删除胶囊、角落、模拟器及远程布局的选择／创建入口，也不再随武器自动切换远程布局。远程专用触控项移出设置，所有武器共用这一套按钮布局。

旧配置及导入配置中的 `attack_style`／`layout_kind` 一律归一为按钮布局，旧远程开关不能重新启用。保留按键位置、大小、图片、组合键、HUD 编辑、10 个配置槽及导入导出；保留旧控件编号以免坐标和位图错位，不删除配置文件。2026-12-07 的布局精简版仅更新 APK；2026-12-08 的道具栏移动框版还需更新下面列出的两区 SO／ID。回归检查：`python scripts/test_touch_buttons_layout.py`。

## 道具栏移动框（2026-12-08）

进入“自定义按键与 HUD”，拖动道具栏上的青色实线框或中央四向箭头，实际游戏道具栏会随框移动；点击“保存”后，下次启动和进入任务仍使用该位置。“取消”恢复进入编辑器时的位置，“重置”恢复原位置。位置沿用 `hud_items`，兼容旧 `item_bar`，并随现有 10 个配置槽保存、加载和导入导出，不增加另一套坐标文件。

美版沿用原 HUD 钩子。日版在 `mh4g/item_bar.h` 内独立实现，只在精确标题、代码段大小及 CRC、函数名及地址全部匹配时安装 `nLayout::objectConstants` 钩子；统一移动道具选择、名称、数量以及弹药／瓶栏，未启用其它美版玩法钩子。日版当前只支持移动和原有隐藏功能，未核验的缩放不启用，编辑器的 -／+ 灰显，移动框保持实际尺寸。移动范围按主道具栏限制在顶屏内；弓、弩的附属弹药栏在主栏上方，向顶边移动过多时可能超出画面。

历史记录（2026-12-08，1.6 之前）：安装包为 `build/MH4G-Relink-Android-20261208-itembar/MH4G-Relink.apk`，完整包为 `build/MH4G-Relink-Android-itembar.zip`。当时新增日版钩子并更新两区工具 ID：美版 `95f67b6ffac6e068`、日版 `7f1df78f3407126d`，要求 SO 与 `.id` 成对更新。1.6 更换代码 MOD 已改为启动时直接应用，无需按 MOD 重编匹配库。

独立移除方式：删除 `app_native/item_bar_move_frame.h` 并重新编译，会移除新增移动框，原有 HUD 编辑继续工作；删除 `mh4n/port/src/mh4g/item_bar.h` 并重新编译，会停用日版道具栏移动，不影响美版或其它日版模块。日版 JSON 的 `native_hooks` 中可同时去掉 `nLayout::objectConstants` 并重编日版库，避免保留未使用的钩子检查。两个可选头文件均通过 `__has_include` 接入，保存的坐标不被删除。

回归入口：`python scripts/test_item_bar_move_frame.py`、`python scripts/test_mh4g_item_bar.py`、`python scripts/test_mh4g_hooks.py`、`python scripts/test_touch_buttons_layout.py`。前两项分别编译实际移动框／拖动逻辑和日版钩子；集成测试检查预览、取消、保存值重载及美日切换隔离。Android 包、两区游戏库和 16 KiB 对齐均已核验，本次未在手机安装新包验收拖动的实际画面；PC 代码同步保留，本次只编译 Android。

## 本次支持的日版文件

- 本体：`D:/BaiduNetdiskDownload/4G/MH4GV2.cci`
- 更新：`D:/BaiduNetdiskDownload/4G/4g1.2汉化升级补丁（已解密）.cia`

构建按解压代码 SHA-1 与 exheader SCI 确认精确版本，不依赖文件名猜测。

| 项目 | 本体 | 更新 |
| --- | --- | --- |
| 版本键 | `jpn_mh4g_base_cn` | `jpn_mh4g_v120_cn` |
| NCCH Title ID | `000400000011D700` | `0004000E0011D700` |
| 解压代码大小 | `0xF54000` | `0xF63000` |
| 代码 SHA-1 | `9730afa14c1ebeb70d3321241d2f59454dc25eda` | `f00840e97a70165e5abd7171b3db5e050314778f` |
| exheader SCI SHA-1 | `e94a7bdb39f88538ac2d203fc70c57d006a99905` | `62159ad8ad2257886e7c537a5a70af2efa71592a` |

更新文件名写“1.2”，其 CIA TMD 版本字段是 `4096`，按字段格式解读为 `4.0.0`；本文以哈希指代该文件。其他日版或汉化版需要另行核对。本体提供 RomFS，尚无单独运行本体代码的地址映射，必须配合匹配更新。不要用 `--any-version` 或 `--game-version` 强制绕过识别。

1.6 的默认日版库使用原始代码，内置单屏由设置开关控制；旧单屏 MOD 与配套 HUD 仍可作为另一种选择，在游戏启动时应用。其他 4U 宽屏、自动瞄准、一键采集等依赖内部结构的增强，仍需分别适配日版。

## 开发排查：编译日版 PC／Android 无 MOD 基础库

以下保留无 MOD 基础库的源码构建命令，供开发和排查使用；日常启用、更换或关闭代码 MOD 不需要执行这些命令。使用已有 Python 3.10+，在 PowerShell 中运行：

```powershell
Set-Location D:/GIT/4u-native
powershell -NoProfile -ExecutionPolicy Bypass -File ./scripts/build_4g_libraries.ps1 -Target Both -Jobs 4
if ($LASTEXITCODE -ne 0) { throw 'MH4G 游戏库构建失败。' }
```

只编 Android，或显式指定输入：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ./scripts/build_4g_libraries.ps1 -Target Android -Game 'D:/BaiduNetdiskDownload/4G/MH4GV2.cci' -Update 'D:/BaiduNetdiskDownload/4G/4g1.2汉化升级补丁（已解密）.cia' -Jobs 4
if ($LASTEXITCODE -ne 0) { throw 'MH4G Android 游戏库构建失败。' }
```

脚本先预检类别、代码哈希、exheader SCI 和地址映射，再调用 `build_game.py --profile mh4g --no-mods`。PC 使用 `--pc`，Android 使用 `--android --native`，不覆盖输入文件。

| 参数 | 行为 |
| --- | --- |
| `-Target PC`、`Android`、`Both` | 默认 Both，平台输出独立。 |
| `-Game <路径>` | 默认使用前面的本体。 |
| `-Update <路径>` | 省略时要求本体目录恰好只有一个 CIA。 |
| `-Compiler <路径>` | 复用已有兼容编译器；省略时允许下载固定版本并校验 SHA-256。 |
| `-Jobs <数量>` | 1 至 256，内存有限时使用 2 或 4。 |
| `-TranslateOnly` | 仅校验并生成游戏 C／着色器源码，不编译库、不下载编译器。 |

| 平台 | 输出目录 | 文件名 |
| --- | --- | --- |
| Windows x64 | `build/mh4g/pc/recomp/pc/` | `mh4g_code_native.dll`、`mh4g_code_native.id` |
| Android ARM64 | `build/mh4g/android/recomp/android/` | `libmh4g_code_native.so`、`libmh4g_code_native.id` |

版本记录 `build/mh4g/<平台>/recomp/src/game_version.c` 应为 `jpn_mh4g_v120_cn`。开发输出留在独立目录，避免覆盖正在使用的游戏库。PC DLL 和 Android SO 不能互换。只生成游戏库不需要 SDK／NDK，构建 APK 才需要。

## 原美版游戏库的生成方式

美版更新为 `usa_v130`（USA 1.3.0），欧版为 `eur_v110`（EUR 1.1.0），本体与更新必须同区。先把临时和缓存显式设为 D 盘，再使用本机原美版文件构建：

```powershell
Set-Location D:/GIT/4u-native
$env:TEMP = 'D:/Temp/Codex/mh4u-build'
$env:TMP = $env:TEMP
$env:TMPDIR = $env:TEMP
$env:PIP_CACHE_DIR = 'D:/Caches/Codex/pip'
$env:PYTHONPYCACHEPREFIX = 'D:/Caches/Codex/python'
$env:ZIG_GLOBAL_CACHE_DIR = 'D:/Caches/Codex/zig/global'
$env:ZIG_LOCAL_CACHE_DIR = 'D:/Caches/Codex/zig/mh4u'
$env:CLANG_MODULE_CACHE_PATH = 'D:/Caches/Codex/clang-modules'
New-Item -ItemType Directory -Force -Path $env:TEMP, $env:PIP_CACHE_DIR, $env:PYTHONPYCACHEPREFIX, $env:ZIG_GLOBAL_CACHE_DIR, $env:ZIG_LOCAL_CACHE_DIR, $env:CLANG_MODULE_CACHE_PATH | Out-Null
$base4u = 'D:/新建文件夹/MH4U/MH4U/MH4U.cci'
$update4u = 'D:/新建文件夹/MH4U/MH4U/MH4U_update.cia'
python ./mh4n/tools/build_game.py --profile mh4u --dump $update4u --romfs $base4u --out ./build/mh4u/pc --pc --no-mods --fetch-compiler
if ($LASTEXITCODE -ne 0) { throw 'MH4U PC 游戏库构建失败。' }
python ./mh4n/tools/build_game.py --profile mh4u --dump $update4u --romfs $base4u --out ./build/mh4u/android --android --native --no-mods --fetch-compiler
if ($LASTEXITCODE -ne 0) { throw 'MH4U Android 游戏库构建失败。' }
```

输出分别在 `build/mh4u/pc/recomp/pc/`、`build/mh4u/android/recomp/android/`。已有编译器时，将 `--fetch-compiler` 换成 `--cc <D盘路径>`；日版 PowerShell 包装脚本使用 `-Compiler <路径>`。

## 编译最终单 APK

需要 SDK platform 35、NDK `27.0.12077973`、JDK 17、CMake 3.25+、Ninja 和 Python 3.10+。以下复用本机工具；其他机器按实际 D 盘位置调整：

```powershell
Set-Location D:/GIT/4u-native
$env:ANDROID_SDK_ROOT = 'D:/Android/Sdk'
$env:ANDROID_HOME = $env:ANDROID_SDK_ROOT
$env:ANDROID_NDK_HOME = 'D:/Android/Sdk/ndk/27.0.12077973'
$env:JAVA_HOME = 'D:/Tools/Java/jdk-17.0.21.9-hotspot'
$env:CMAKE = 'D:/Tools/msys64/ucrt64/bin/cmake.exe'
$env:NINJA = 'D:/Tools/msys64/ucrt64/bin/ninja.exe'
$env:GRADLE_USER_HOME = 'D:/Caches/Codex/Gradle'
$env:ANDROID_USER_HOME = 'D:/Android/.android'
$env:TEMP = 'D:/Temp/Codex/mh4g-android'
$env:TMP = $env:TEMP
$env:TMPDIR = $env:TEMP
$env:PIP_CACHE_DIR = 'D:/Caches/Codex/pip'
$env:PYTHONPYCACHEPREFIX = 'D:/Caches/Codex/python'
New-Item -ItemType Directory -Force -Path $env:GRADLE_USER_HOME, $env:ANDROID_USER_HOME, $env:TEMP, $env:PIP_CACHE_DIR, $env:PYTHONPYCACHEPREFIX | Out-Null
$env:PYTHON = (Get-Command python).Source.Replace('\', '/')
$env:PATH = "$env:JAVA_HOME/bin;D:/Tools/msys64/usr/bin;D:/Tools/msys64/ucrt64/bin;$env:PATH"
& 'D:/Tools/msys64/usr/bin/bash.exe' scripts/build_sdl3.sh
if ($LASTEXITCODE -ne 0) { throw 'SDL3 构建失败。' }
& 'D:/Tools/msys64/usr/bin/bash.exe' scripts/build_apk.sh combined
if ($LASTEXITCODE -ne 0) { throw 'APK 构建失败。' }
```

`build_sdl3.sh` 在首次构建或 SDL3 输入变化时运行。`build_apk.sh` 默认 combined；`mh4u`、`mh4g` 分别构建单游戏开发 APK，`both` 一次构建两个开发 APK。无自有签名配置时，最终 APK 位于 `android/app/build/outputs/apk/combined/debug/app-combined-debug.apk`；配置签名后使用对应 release 目录。

combined 构建资产分别为 `code_library_id_mh4u.txt`、`code_library_id_mh4g.txt` 和 `builder/mh4u/tools.zip`、`builder/mh4g/tools.zip`。打包器支持 `--profile <游戏> --out-dir <ZIP所在目录> --id-file <ID文件>`，每个 ZIP 解包后计算出的 ID 必须与自己的资产 ID 一致。不要混用两个 profile 的构建工具包。

历史记录（2026-12-07，1.6 之前）：安装包为 `build/MH4G-Relink-Android-20261207/MH4G-Relink.apk`，测试文件总包为 `build/MH4G-Relink-Android-test.zip`。当时日版包带配套库、ID、代码 MOD 与 HUD，美版为无代码 MOD 基础库。当前 1.6 代码 MOD 在启动时应用，不再要求使用构建器按 MOD 生成匹配库。

新增下载、安装、解压、缓存和临时文件均放 D 盘。日版库包装脚本还设置 D 盘 pip／Python／Zig／Clang 缓存，退出时恢复环境。原 PC 启动器构建入口仍为 `bash scripts/build_pc.sh`，见根目录 README；`-Target PC` 生成游戏 DLL，不代替 PC 启动器编译。

## 从原 mods.zip 生成日版资源模块

输入为用户提供的 `D:/新建文件夹/MH4U/MH4U/mods.zip`，SHA-256 为 `23c97abca3223ea9238076c125eacfd88fe562fe30dca9bcb5c078ab04729e4a`。转换器只读原 ZIP、美版对照及日版本体／更新，每次从干净日版资源重新组合；输入文件和美版资源不会被覆盖。以下命令在仓库根目录运行，输出必须选择 D 盘上全新或空的目录：

```powershell
$env:PYTHONPYCACHEPREFIX = 'D:/Caches/Codex/python'
python scripts/convert_mh4g_mods.py --modules hud --game D:/GIT/4u-native/build/MH4G-JPN-repaired-20261207/MH4GV2.cci --update 'D:/GIT/4u-native/build/MH4G-JPN-repaired-20261207/4g1.2汉化升级补丁（已解密）.cia' --out D:/GIT/4u-native/build/mh4g-resources-original-font-text-relink
if ($LASTEXITCODE -ne 0) { throw '日版单屏资源生成失败。' }
```

本次输入为修复目录中当前名为 `MH4GV2.cci` 的本体和同目录匹配更新；其他位置通过 `--game`、`--update`、`--us-game`、`--us-update` 和 `--mods` 显式指定。转换器默认只选 `hud`，上面的命令仍显式写出以便核对；实验 `font` 和游戏 `text` 转换仅在通过 `--modules` 明确选择时才启用。

| 源模块 | 生成行为与独立边界 |
| --- | --- |
| `font` | 可选实验模块，本次交付停用。合并时保留日版原有 21,706 个字形和 6 张图，合并 3,872 个中文字形及独立图页；增加 112 个字形，共 21,818 个、7 页。仅改字体成员。 |
| `text` | 可选模块，本次交付停用。校对 44,513 个日版消息、61,855 条消息字符串及 3,556 条任务字符串；本机日版更新已有汉化，启用时会修改 36 条消息字符串和 119 条任务字符串。保留日版消息表、控制码和任务参数，省略 213 个美版专有消息。 |
| `hud` | 将上下屏整合所需的布局几何移植到 10 个日版布局，改动 5,734 个几何字段；保留日版资源名、字符串、面板树，省略 36 个日版不存在的美版语言／扩展面板。需要日版单屏代码与配套游戏库。 |

当前日版交付使用 `build/mh4g-resources-original-font-text-relink`，只选 `hud`，包含 4 个 ARC、10 个布局改动成员。游戏内字体已回滚为日版原字库的 21,706 个字形／6 页，消息和任务文本也恢复为用户日版本体／原汉化更新的内容，保留原更新自带的汉化。旧 `build/mh4g-resources-full-test` 和只回滚字体的 `build/mh4g-resources-original-font-relink` 保留供对比，不再作为交付资源。输出的 `resource_manifest.json` 记录选中模块、原始和生成哈希以及逐成员改动，`resource_rollback_verification.json` 记录字体、文本和 HUD 的逐成员验证。

游戏内字形和图页来自游戏 ARC；APK 设置菜单的简体中文字库由原生界面模块单独加载。两套字体独立，回滚游戏字体不影响原生设置菜单的简体中文。

先移走旧的 **`mods/mh4g-resources` 整个文件夹**，再把本次输出的同名文件夹放入日版游戏文件夹的 `mods/` 下，结果应为 `<日版游戏文件夹>/mods/mh4g-resources/romfs/data/*.arc`。本次目录只有 4 个 ARC，不能直接合并到旧的 9 个 ARC 目录，否则旧的消息／任务覆盖文件仍会生效。也可在选中 MH4G 的 MOD 界面移除旧组合后导入这个包含 `romfs` 的文件夹。不要改动其它 MOD、存档或把它导入美版。

字体、文本、HUD 在源码上分开，运行时对同一个 ARC 的改动只合成一次。不要把分别生成的几份整 ARC MOD 一起启用，否则加载顺序可能让后者覆盖前者。后续修改或删除源模块时，重新选取剩余模块并写入新目录。以下是开发回归示例；日常下屏显隐直接点击按钮，不需要重新生成资源：

```powershell
# 开发回归：移除 HUD 成员转换，检查其余模块保持一致。
python scripts/convert_mh4g_mods.py --modules font text --out D:/GIT/4u-native/build/mh4g-without-hud
# 移除字体：保留文本和 HUD，恢复日版原字库。
python scripts/convert_mh4g_mods.py --modules text hud --out D:/GIT/4u-native/build/mh4g-without-font
# 只保留字体。
python scripts/convert_mh4g_mods.py --modules font --out D:/GIT/4u-native/build/mh4g-font-only
```

用新生成的 `mh4g-resources` 替换旧组合，关闭旧组合后只启用这一份。未选中的转换模块不会导入或执行；可以在不再选择它后删除其源文件。合成器拒绝两个模块修改同一个成员，且校验原始日版成员哈希；未改动成员保留原始内容和压缩字节。已对真实游戏分别执行去字体、去 HUD 回归，确认剩余模块的逐成员 SHA 完全一致，去字体后恢复原日版 21,706 个字形／6 页。

## 日版游戏库、MOD 与下屏按钮

单屏将上下屏信息整合到同一屏幕，需要指令修改和 HUD 布局一起工作。代码生成、构建及最终 ELF 验证见 `modules/mh4g/single_screen/README.md`。本次代码 MOD 位于 `build/mh4g-modules/single-screen`，其中 `exefs/code.bin`、`exefs/code.ips`、`exheader.bin` 和验证记录属于同一组。原 ZIP 的美版单屏 IPS 不作为日版成品复制。

选择这套旧单屏 MOD 时，同时启用日版代码 MOD 与保留原游戏字体、原汉化文本的 `hud` 资源组合。1.6 直接在启动时应用其代码修改，使用兼容的 `libmh4g_code_native.so`／`.id` 即可，无需按该 MOD 重新编库。游戏内点击现有下屏显隐按钮显示或隐藏下屏；再次点击切回，过程不换库、不换资源、不重启。使用内置单屏时停用这套旧 MOD 和 HUD。

1.6 使用代码页元数据识别代码 MOD 对基库的修改，修改或删除 MOD 后保存并重新启动游戏即可。修改字体、文本等资源模块时，只需按模块规则重新合成资源。这些源码维护操作与下屏显隐按钮分别工作。

这些转换通过文件结构、成员身份、指令对应、边界和生成库检查；下屏按钮来回切换、实际显示、触控与任务交互仍需手机确认。

## 手机 CRC 报错及验证限制

2026-12-07 手机日志中，旧应用加载了 `chinese-4g-single-screen/exefs/code.ips`。对本地日版更新应用同一 IPS，精确复现了日志 CRC：

| 代码来源 | .text 大小 | CRC32 |
| --- | --- | --- |
| 原始日版汉化更新 | `0xCCDCD4` | `ABC3B6DB` |
| 日版更新加该单屏 IPS | `0xCCDCD4` | `E4D8E56B` |
| 美版 1.3 对照 | `0xCEC734` | `C151C5ED` |

以上 CRC 报错来自 1.6 之前仅接受完全相同代码的检查流程。1.6 已通过代码页元数据检测 MOD 差异，并转入解释器执行实际指令。错误页的 **Turn code mods off and retry** 仍可将代码 MOD 写为当前 profile 的 `user/load/mods/load_order.txt` 停用项后重试，保留文件、存档和独立纯资源 MOD，例如 `# off: chinese-4g-single-screen`。该开关用于故障恢复；正常显示或隐藏下屏使用游戏内按钮。

原始本体的三处差异已确认为各一个 bit 的资源损坏，涉及 `romfs/data/em113.arc`、`romfs/mov/17.moflex`、`romfs/sound/bgm/lobby/wav/bgm_syuukai_05.mca`。三个恢复值各自精确匹配日版镜像自身保存的 IVFC 哈希；前述修复 CCI 的全部 `630157` 个 RomFS 块现已通过校验，原始文件保留。修复事实与逐字节记录见 `build/MH4G-JPN-repaired-20261207/repair-verification.json`、`independent-byte-comparison.json`；早期 `build/romfs-investigation/` 报告记录的是修复前的只读调查阶段。编译启动器或游戏库本身不会修复未更换的原始游戏文件。

此前精确日版 PC／Android 转换均通过，各生成 `39481` 个函数、`1` 个计时钩子、`3` 个已核对地址、`45` 个原生着色器入口，另 `47` 个入口解释执行。三种 Android flavor 的真实 Java GameProfile 回归已通过，检查身份、切换、本区本体／更新与外区及 DLC 拒绝；combined 两个构建器包的解包 ID 检查已通过。

可重复运行 `python scripts/test_android_variants.py`、`python scripts/test_code_mod_recovery.py` 和 `python -m unittest modules.mh4g.test_resources modules.mh4g.test_text -v`。资源模块的 10 项回归覆盖 ARC 成员隔离／冲突、字体指针、日版布局比例、任务文本指针及 LMD 控制码和消息身份。新单 APK 尚需真机验证游戏选择、两套资源独立、进村／任务、存读档和联机；PC 日版运行也尚未验证。不要把转换或编译通过视为可正常游玩的证明。

分享源码时排除 build、缓存、临时文件、转换生成的游戏 C／着色器与游戏 DLL／SO，保留启动器源码、工具、配置、地址映射和构建说明。

## 指令修改类金手指

`1.0.4-relink.5`（versionCode 25）增加独立的运行时指令修改支持。Gateway 引擎照常处理按键、条件、循环和动态地址；真实写入改变游戏库依赖的指令或折叠常量页后，由游戏库执行点检测，并转入现有 ARM／Thumb 解释器执行修改后的代码。未受影响的函数保留 AOT 路径；页全部恢复为写入前字节后，后续执行可回到 AOT。停用金手指仅停止后续写入，不自动恢复内存。

源码、模块边界、两区 Android／PC 构建命令及删除回退见 [指令金手指模块说明](modules/instruction_cheats/README.md)。使用兼容游戏库及同次生成的 `.id`；1.6 的代码 MOD 和指令金手指共用已有解释执行支持，不需要为每项 MOD 或金手指重新生成游戏代码。两区继续使用自己的代码和资源。
