# MH4G-Relink 单 APK 与日版源码构建

最终交付采用一个 Android APK，在启动入口选择 MH4U 美欧版或 MH4G 日版。两个游戏分别使用自己的本体、更新、游戏代码库、MOD、设置和存档；切换游戏时重启运行环境。开发用的单游戏 flavor 仍保留，便于分别维护和排查。

日版最终只交付一套已应用日版代码适配的 SO、配套 ID、代码 MOD 和 HUD 资源。游戏内字体及消息／任务文本保留用户日版本体和原汉化更新的内容，实验 `font`／`text` 转换停用。游戏内点击既有的下屏显隐按钮（用户截图红圈处）显示或隐藏下屏，使用同一套文件，不需要替换 SO、切换 MOD 或重启。

仓库包含启动器、运行引擎、转换工具、版本定义和地址映射源码。游戏库由用户本地游戏机器码重新编译生成，这是日版自己的游戏代码转换产物，不是 Capcom 原始游戏源码。APK 不包含游戏本体、更新或游戏 SO。

## 安装身份与资源边界

最终 Android flavor 为 `combined`，桌面显示名为 **MH4G-Relink**，包名沿用 `com.mh4u.native`，版本 `1.0.4-relink.3`、versionCode `23`。启动后选择 MH4U 或 MH4G，再分别指定两个游戏文件夹。已安装应用签名必须一致才能覆盖更新，不要通过卸载原应用解决签名问题，以免丢失应用数据。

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

## 原生设置菜单的简体中文

进入游戏后打开齿轮设置，依次选择 **System（系统）→ Language（语言）→ 简体中文**，再选择 **Save（保存）**。语言选项位于 System 页，不在 This menu 子页。保持 **Phone's（跟随手机）** 时，简体中文系统区域会自动使用中文；也可手动选择 English 或 Español。语言保存到当前游戏 profile 的设置中，两区设置分别维护。

原生中文由 `app_native/locales/zh_cn/` 独立提供。内嵌 OFL 字库分别向现有正文和标题字体合并中文字形，保留 `Fonts[0]`／`Fonts[1]` 身份与原有英文字形，不依赖手机系统有中文字库。这个模块只影响启动器的原生 UI；游戏 ARC 中的字体、游戏汉化文本和 HUD 转换仍各自独立。

删除整个 `app_native/locales/zh_cn/` 目录并重新配置／构建后，`__has_include` 和 CMake 可选接入会移除中文翻译与字库，原有英文／西语仍可构建；已保存但不再可用的中文选择回退到原有语言规则。字体来源、OFL 许可、生成方式和检查见该目录的 `FONT.md`；`python app_native/locales/zh_cn/check_font.py` 检查所有翻译 `.inc` 的非拉丁字形覆盖。

## 2026-12-07 资源修复重打包

已针对原日版本体的三处单比特资源损坏，另存完整修复本体：`build/MH4G-JPN-repaired-20261207/MH4GV2.cci`。同目录包含原样复制的配套更新、使用说明、SHA-256 和完整校验报告；原始 CCI 与已有解包目录保留。修复本体 SHA-256 为 `fcee4adb18a6c2b83c79e9875a7bbd3e201ce67c0c5a4b0d4166749f245c1fce`，只恢复三个错误字节，原游戏代码及哈希表未改变。修复后 RomFS 三层分别为 `39/39`、`4885/4885`、`625233/625233` 块全部通过日版原记录校验，配套更新也完整通过。

本次安卓测试总包为 `build/MH4G-Relink-Android-buttons.zip`，安装包为 `build/MH4G-Relink-Android-20261207-buttons/MH4G-Relink.apk`。日版独立纯资源 MOD `mods/mh4g-base-repair` 用于已有未修复 CCI 或解包目录的资源覆盖，仅包含 `data/em113.arc`、`mov/17.moflex`、`sound/bgm/lobby/wav/bgm_syuukai_05.mca`；使用完整修复本体时可停用。它与仅启用 `hud` 的 `mh4g-resources` 没有资源路径重叠。两区 SO／ID 及日版代码 MOD 保持配套，APK 更新为前述 MH4G-Relink 版本，保留双区选择和同一套日版文件的下屏按钮机制。

新建手机游戏文件夹时只放一份本体及匹配更新，再合并总包内 `game-code/MH4G-JPN/` 的内容，避免旧、新两个本体同时被扫描。内部哈希校验通过不等于真机验收，仍需在手机确认实际运行。

## 布局编辑精简

布局编辑只保留 **Attacks: buttons（攻击：按钮）** 的 A/X 分离按钮布局，作为只读标签；删除胶囊、角落、模拟器及远程布局的选择／创建入口，也不再随武器自动切换远程布局。远程专用触控项移出设置，所有武器共用这一套按钮布局。

旧配置及导入配置中的 `attack_style`／`layout_kind` 一律归一为按钮布局，旧远程开关不能重新启用。保留按键位置、大小、图片、组合键、HUD 编辑、10 个配置槽及导入导出；保留旧控件编号以免坐标和位图错位，不删除配置文件。2026-12-07 的布局精简版仅更新 APK；2026-12-08 的道具栏移动框版还需更新下面列出的两区 SO／ID。回归检查：`python scripts/test_touch_buttons_layout.py`。

## 道具栏移动框（2026-12-08）

进入“自定义按键与 HUD”，拖动道具栏上的青色实线框或中央四向箭头，实际游戏道具栏会随框移动；点击“保存”后，下次启动和进入任务仍使用该位置。“取消”恢复进入编辑器时的位置，“重置”恢复原位置。位置沿用 `hud_items`，兼容旧 `item_bar`，并随现有 10 个配置槽保存、加载和导入导出，不增加另一套坐标文件。

美版沿用原 HUD 钩子。日版在 `mh4g/item_bar.h` 内独立实现，只在精确标题、代码段大小及 CRC、函数名及地址全部匹配时安装 `nLayout::objectConstants` 钩子；统一移动道具选择、名称、数量以及弹药／瓶栏，未启用其它美版玩法钩子。日版当前只支持移动和原有隐藏功能，未核验的缩放不启用，编辑器的 -／+ 灰显，移动框保持实际尺寸。移动范围按主道具栏限制在顶屏内；弓、弩的附属弹药栏在主栏上方，向顶边移动过多时可能超出画面。

本次安装包为 `build/MH4G-Relink-Android-20261208-itembar/MH4G-Relink.apk`，完整包为 `build/MH4G-Relink-Android-itembar.zip`。此次构建工具新增日版钩子，使两区工具 ID 均更新：美版 `95f67b6ffac6e068`、日版 `7f1df78f3407126d`。覆盖安装 APK 后，还要把包内对应游戏目录的 SO 和 `.id` 成对替换到手机游戏文件夹；若库是手动导入的，也要重新导入新库。美版使用自己的代码 MOD 时，应按相同新工具重新构建匹配库。此前版本的代码 MOD、HUD 资源、字体及文本内容保持原样。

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

最终日版库配套日版单屏代码和完整 HUD 资源，由原有按钮控制下屏显隐。源码保留 `mh4g_basic` 无 MOD 构建路径，供开发和排查使用；目前只生成已核对的计时、道具栏坐标钩子及基础运行时地址，它不作为最终交付的另一套玩法配置。其他 4U 宽屏、自动瞄准、一键采集等依赖内部结构的增强，仍需分别适配日版。

## 开发排查：编译日版 PC／Android 无 MOD 基础库

最终交付库的代码 MOD 构建方式见下文“日版游戏库、MOD 与下屏按钮”和 `modules/mh4g/single_screen/README.md`。以下保留无 MOD 基础库的源码构建命令，供开发和排查使用。使用已有 Python 3.10+，在 PowerShell 中运行：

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

版本记录 `build/mh4g/<平台>/recomp/src/game_version.c` 应为 `jpn_mh4g_v120_cn`。这些无 MOD 基础库留在独立的开发输出目录，避免覆盖最终交付库。PC DLL 和 Android SO 不能互换。只生成游戏库不需要 SDK／NDK，构建 APK 才需要。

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

本次整理的安装包为 `build/MH4G-Relink-Android-20261207/MH4G-Relink.apk`，测试文件总包为 `build/MH4G-Relink-Android-test.zip`。测试包中的 `game-code/MH4G-JPN/` 只有一套配套库、ID、代码 MOD 和保留原游戏字体／汉化文本的 HUD 资源，另附独立基础资源修复 MOD；复制进日版游戏文件夹后，使用既有按钮显示或隐藏下屏。`game-code/MH4U-USA-1.3/` 为美版无代码 MOD 基础库；美版若使用原有单屏等代码 MOD，可保留美版资源并通过应用内构建器按当前 MOD 生成匹配库。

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

最终日版统一使用此日版代码 MOD、保留原游戏字体与原汉化文本的 `hud` 资源组合，以及按该代码 MOD 重新编译的 `libmh4g_code_native.so`／`.id`。本次字体和文本回滚无需修改或重编代码 SO／ID。保持这套文件启用，在游戏内点击现有下屏显隐按钮即可显示或隐藏下屏；再次点击切回，过程不换库、不换资源、不重启。

无 MOD 基础库的代码 CRC 与交付库不同，仅供前面的开发排查流程使用。后续主动修改或删除代码模块时，需要重新编译与之匹配的游戏库；仅修改或删除字体、文本等资源模块时，重新合成资源即可。这些源码维护操作与下屏显隐按钮分别工作。

这些转换通过文件结构、成员身份、指令对应、边界和生成库检查；下屏按钮来回切换、实际显示、触控与任务交互仍需手机确认。

## 手机 CRC 报错及验证限制

2026-12-07 手机日志中，旧应用加载了 `chinese-4g-single-screen/exefs/code.ips`。对本地日版更新应用同一 IPS，精确复现了日志 CRC：

| 代码来源 | .text 大小 | CRC32 |
| --- | --- | --- |
| 原始日版汉化更新 | `0xCCDCD4` | `ABC3B6DB` |
| 日版更新加该单屏 IPS | `0xCCDCD4` | `E4D8E56B` |
| 美版 1.3 对照 | `0xCEC734` | `C151C5ED` |

代码 MOD 改变了游戏指令，原始日版库不能与它通过同一 CRC 检查。错误页的 **Turn code mods off and retry** 将代码 MOD 写为当前 profile 的 `user/load/mods/load_order.txt` 停用项后重试，保留文件、存档和独立纯资源 MOD。例如 `# off: chinese-4g-single-screen`。该开关用于故障恢复；正常显示或隐藏下屏使用游戏内按钮。最终日版代码 `.text` CRC 为 `88AEC4EC`，须保持与其配套的日版库及代码 MOD 一起启用。

原始本体的三处差异已确认为各一个 bit 的资源损坏，涉及 `romfs/data/em113.arc`、`romfs/mov/17.moflex`、`romfs/sound/bgm/lobby/wav/bgm_syuukai_05.mca`。三个恢复值各自精确匹配日版镜像自身保存的 IVFC 哈希；前述修复 CCI 的全部 `630157` 个 RomFS 块现已通过校验，原始文件保留。修复事实与逐字节记录见 `build/MH4G-JPN-repaired-20261207/repair-verification.json`、`independent-byte-comparison.json`；早期 `build/romfs-investigation/` 报告记录的是修复前的只读调查阶段。编译启动器或游戏库本身不会修复未更换的原始游戏文件。

此前精确日版 PC／Android 转换均通过，各生成 `39481` 个函数、`1` 个计时钩子、`3` 个已核对地址、`45` 个原生着色器入口，另 `47` 个入口解释执行。三种 Android flavor 的真实 Java GameProfile 回归已通过，检查身份、切换、本区本体／更新与外区及 DLC 拒绝；combined 两个构建器包的解包 ID 检查已通过。

可重复运行 `python scripts/test_android_variants.py`、`python scripts/test_code_mod_recovery.py` 和 `python -m unittest modules.mh4g.test_resources modules.mh4g.test_text -v`。资源模块的 10 项回归覆盖 ARC 成员隔离／冲突、字体指针、日版布局比例、任务文本指针及 LMD 控制码和消息身份。新单 APK 尚需真机验证游戏选择、两套资源独立、进村／任务、存读档和联机；PC 日版运行也尚未验证。不要把转换或编译通过视为可正常游玩的证明。

分享源码时排除 build、缓存、临时文件、转换生成的游戏 C／着色器与游戏 DLL／SO，保留启动器源码、工具、配置、地址映射和构建说明。
