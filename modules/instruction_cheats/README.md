# 指令修改类金手指

这个模块让金手指在运行中改写 ARM／Thumb 指令后，游戏实际执行改写后的指令。金手指仍由原有 Gateway 引擎解析并在原有时机处理条件、按键和循环；新增部分负责识别成功发生的代码写入，以及在受影响的游戏代码运行时转入现有解释器。普通道具、金钱等数据写入继续走原来的数据路径。
在应用中直接启用并保存此类金手指即可生效，无需为单个金手指重新生成游戏代码库。

## 模块边界

- `mh4n/native/src/cheats/instruction_cheats/`：独立的写入观察模块。`RuntimeTarget` 在写入前后调用它，其他 Gateway 执行规则不放在这里。
- `mh4n/tools/recomp/runtime/code_cheats.h`：游戏代码库侧的可选检测逻辑。生成的函数通过 `RC_CODE_WATCH`／`RC_CODE_GUARD` 检测依赖页；可选文件缺失时使用无操作宏。
- 共用 CPU 与重编译器只提供 ABI、指令恢复回调和生成检测点。区域识别、游戏资源、单屏 MOD、布局、字体、语言和存档不属于这个模块。

游戏库为编译后的 AOT 函数记录依赖页，包含指令本身和编译时被折叠读取的代码常量。运行中写入观察器在首次可能涉及代码页的金手指写入前，保存该页当前的基线字节；只有实际成功的写入才在之后比较字节并更新页状态。基线来自本次加载的游戏和代码 MOD，因此美版与日版分别使用自己的基线。

页内容与基线不同时，观察器通知游戏库把该页标为 dirty。函数中的检测点发现它依赖的页发生变化后，带上当前 PC、返回位置和栈信息，转入已有 ARM／Thumb 解释器执行当前内存里的指令。库内每个函数按更新代数缓存依赖页是否受影响，避免每次调用遍历全部页；没有代码修改时保留 AOT 执行路径。

原生替换 hook 额外记录自身指令及编译期读取字节的精确跨度。hook 入口先检查依赖页是否 dirty，再比较这些跨度的当前字节与生成时原字节；只有自身依赖实际改变时才转入解释器。同页其他函数的修改不会停用当前仍有效的原生 hook。函数主体的检测点继续按依赖页回退。

解释器恢复当前函数后，遇到子函数调用会通过既有 `CodeHost::Call` 分派。没有修改的子函数继续执行 AOT 或自己的原生 hook；被修改的子函数由自己的检测点恢复解释执行。因此，父函数进入解释器后，内部调用仍能保留计时、HUD 等原生 hook 的行为。

同一页的全部字节重新与基线一致时，dirty 状态清除，后续执行可回到 AOT。**关闭或删除一项金手指不会自动撤销它已经写入的字节**；需要对应金手指显式写回原值，或重新加载游戏。按键／条件未成立、重复写入相同值和写入失败都不应制造新的代码变化通知。

## 游戏库接口与兼容性

本次运行时接口使用 `RC_HOST_VERSION = 7`。`RHost` 追加恢复解释执行的九参数回调 `resume(ctx, pc, return_pc, return_sp, flags, local_targets, local_count, link_calls, link_count)`；`RCodeInfo` 追加依赖页表 `code_pages`、`code_page_count`，以及 `set_code_page_dirty(page, dirty)`。`RC_CODE_GUARD` 为十参数宏，包含当前检测点的预算返还量，避免同一段指令在 AOT 和解释器之间重复计费。字段与宏的具体类型以 `recomp.h`、`code_cheats.h` 和模块头文件为准。

RVCT 的多返回 helper 使用 `RC_RESUME_MRET` 和本函数的指令目标表：内部调用返回到本函数时继续解释；恢复原栈后返回到函数外部的描述符续接点时，把实际 PC 交还生成的调用者。生成器还以 `RCodeLink { pc, return_pc }` 记录手写 `MOV LR,PC` 加分支构成的调用，解释器结合当前分支事件和实际 LR 识别这些调用，保留嵌套 helper 的返回边界。普通函数仍按原始返回 PC 与入栈前 SP 判断结束，避免把已经压栈的中途位置误当成新函数入口。

旧库需要使用本次工具重新翻译和编译，美版和日版分别生成各自 SO／DLL 及 `.id`。APK 与游戏库必须使用同一批工具；不要通过修改 `.id` 让旧库跳过兼容检查。生成工具、runtime 头文件和库端检测实现都纳入工具兼容 ID。PC 与 Android 的目标 ID 也分别生成。

## 从源码重新构建

下面的路径针对当前机器，在 `D:/GIT/4u-native` 执行。原始游戏容器只读，输出使用本轮新目录；旧版交付目录和原始资源不覆盖。已有的 `dump/code.bin`、`exheader.bin` 可以作为人工核验材料，但 `build_game.py --dump` 接收原始 CIA／CCI／CXI 容器，不能直接传旧 dump 目录。新检测点必须重新生成，不能拿旧生成 C 配一个新 ID。提取只读取 ExeFS 和头部，不复制整个 4 GiB 本体。

先把临时目录与依赖缓存放到 D 盘：

```powershell
$env:TEMP = 'D:/Temp/Codex/4u-code-cheats-20261208'
$env:TMP = $env:TEMP
$env:TMPDIR = $env:TEMP
$env:PYTHONPYCACHEPREFIX = 'D:/Caches/Codex/python'
$env:PIP_CACHE_DIR = 'D:/Caches/Codex/pip'
$env:CLANG_MODULE_CACHE_PATH = 'D:/Caches/Codex/clang-modules'
New-Item -ItemType Directory -Force -Path $env:TEMP, $env:PYTHONPYCACHEPREFIX, $env:PIP_CACHE_DIR, $env:CLANG_MODULE_CACHE_PATH | Out-Null
```

美版 USA 1.3 Android 基础库：

```powershell
python mh4n/tools/build_game.py `
  --profile mh4u --android --native --no-mods `
  --dump 'D:/新建文件夹/MH4U/MH4U/MH4U_update.cia' `
  --romfs 'D:/新建文件夹/MH4U/MH4U/MH4U.cci' `
  --out build/code-cheats-20261208/libraries/mh4u/android `
  --cc D:/Android/Sdk/ndk/28.2.13676358/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe `
  --jobs 4
```

日版 1.2 与已适配的同一套单屏代码 MOD：

```powershell
python mh4n/tools/build_game.py `
  --profile mh4g --android --native `
  --dump 'D:/BaiduNetdiskDownload/4G/4g1.2汉化升级补丁（已解密）.cia' `
  --romfs D:/BaiduNetdiskDownload/4G/MH4GV2.cci `
  --game-mods build/mh4g-modules/single-screen `
  --out build/code-cheats-20261208/libraries/mh4g/android `
  --cc D:/Android/Sdk/ndk/28.2.13676358/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe `
  --jobs 4
python modules/mh4g/single_screen/verify_build.py `
  --module build/mh4g-modules/single-screen `
  --recomp build/code-cheats-20261208/libraries/mh4g/android/recomp `
  --library build/code-cheats-20261208/libraries/mh4g/android/recomp/android/libmh4g_code_native.so
```

日版不要加 `--no-mods`；上述库仍与原日版专用的 `exefs/code.bin`、`code.ips` 和 `exheader.bin` 配套，单屏与下屏显隐继续使用同一份日版代码。美版如使用自己的代码 MOD，改用 `--game-mods <美版 MOD 目录>` 替换 `--no-mods`，重新生成与该组合匹配的库。

PC Windows x64 库使用同样的各区输入、RomFS 和 MOD 参数，把 `--android --native` 换成 `--pc`，输出改为各自的 `pc` 目录，编译器改为已有 LLVM MinGW：

```powershell
$pcCompiler = 'D:/Temp/Codex/mh3g-runtime-20261127/game-jpn/toolchain/llvm-mingw-20241217-ucrt-x86_64/bin/x86_64-w64-mingw32-clang.exe'
python mh4n/tools/build_game.py `
  --profile mh4u --pc --no-mods `
  --dump 'D:/新建文件夹/MH4U/MH4U/MH4U_update.cia' `
  --romfs 'D:/新建文件夹/MH4U/MH4U/MH4U.cci' `
  --out build/code-cheats-20261208/libraries/mh4u/pc --cc $pcCompiler --jobs 4
python mh4n/tools/build_game.py `
  --profile mh4g --pc `
  --dump 'D:/BaiduNetdiskDownload/4G/4g1.2汉化升级补丁（已解密）.cia' `
  --romfs D:/BaiduNetdiskDownload/4G/MH4GV2.cci `
  --game-mods build/mh4g-modules/single-screen `
  --out build/code-cheats-20261208/libraries/mh4g/pc --cc $pcCompiler --jobs 4
```

Android 输出为各目录的 `recomp/android/libmh4u_code_native.so`／`libmh4g_code_native.so` 与同名 `.id`；PC 输出为 `recomp/pc/mh4u_code_native.dll`／`mh4g_code_native.dll` 与 `.id`。库和 ID 应成对导入各自游戏文件夹。重建 APK 后再使用这些新库。

本轮本地辅助脚本 `build/code-cheats-20261208/build_libraries.ps1` 默认仅打印命令；加 `-Execute` 才实际构建。`-Profile mh4u`／`mh4g` 可单独运行，`-Platform Android`／`PC` 分别构建；默认 `-Profile All` 在同一进程内顺序构建两区。该脚本位于本地 build 输出中，仓库可重复构建应以上面的直接命令为准。

APK 使用仓库入口 `scripts/build_apk.sh combined`，会在一个应用中分别打包美版与日版的构建工具和兼容 ID。它不会把游戏 SO、本体或更新编进 APK；两区游戏库仍按前述命令各自构建。先沿用本节开头的 D 盘临时目录与 Python／Clang 缓存设置，再配置本机已有工具及其余缓存：

```powershell
$env:ANDROID_SDK_ROOT = 'D:/Android/Sdk'
$env:ANDROID_HOME = $env:ANDROID_SDK_ROOT
$env:ANDROID_NDK_HOME = 'D:/Android/Sdk/ndk/27.0.12077973'
$env:JAVA_HOME = 'D:/Tools/Java/jdk-17.0.21.9-hotspot'
$env:CMAKE = 'D:/Tools/msys64/ucrt64/bin/cmake.exe'
$env:NINJA = 'D:/Tools/msys64/ucrt64/bin/ninja.exe'
$env:GRADLE_USER_HOME = 'D:/Caches/Codex/Gradle'
$env:ANDROID_USER_HOME = 'D:/Android/.android'
New-Item -ItemType Directory -Force -Path $env:GRADLE_USER_HOME, $env:ANDROID_USER_HOME | Out-Null
$env:PYTHON = (Get-Command python).Source.Replace('\', '/')
$env:PATH = "$env:JAVA_HOME/bin;D:/Tools/msys64/usr/bin;D:/Tools/msys64/ucrt64/bin;$env:PATH"
& 'D:/Tools/msys64/usr/bin/bash.exe' scripts/build_apk.sh combined
if ($LASTEXITCODE -ne 0) { throw 'APK 构建失败。' }
```

首次构建或 SDL3 输入变化时，先用同一环境运行 `scripts/build_sdl3.sh`。APK 默认输出至 `android/app/build/outputs/apk/combined/debug/app-combined-debug.apk`；配置自有签名时输出到对应 `release` 目录。构建环境和签名规则见根目录 `README_4G.md` 的 Android 构建说明；这里的命令是源码构建步骤，实际交付和验收结果以本轮构建报告为准。

## 验证与移除

回归应覆盖 ARM、Thumb、函数入口及函数内部的指令变化、按键条件触发、折叠代码常量依赖、跨页写入、原字节恢复和普通数据金手指。独立测试使用仓库里的合成程序，不需要把游戏数据加入源码或测试。日版仍需通过单屏模块的最终 ELF 验证；美版和日版的 title、文本 CRC、独立兼容 ID、目标平台和加载页对齐继续分别校验。

只移除这项功能时，删除 `mh4n/native/src/cheats/instruction_cheats/` 与可选的 `mh4n/tools/recomp/runtime/code_cheats.h`，重新配置 CMake 并重建 APK／PC 程序及两区游戏库。`__has_include` 和空宏接入让其余 Gateway 数据金手指、解释器和其他功能继续存在；共用 ABI 字段及恢复接口可以保留，不要求为删除可选模块再改 ABI。删除后，运行中修改指令的金手指不再获得这项支持。

页状态按本次游戏实例维护。修改或删除模块不应跨区共享基线、替换对方资源或改动存档。静态检查与 host 测试不能替代手机验收；没有真机运行证据时，交付记录中的 `runtime_tested` 应保持 `false`。

本机 host 回归使用 `MH4N_REQUIRE_TEST_DATA=1` 运行 `cheats_test`、`cpu_test`、`interp_test` 和 `instruction_cheats_test`。2026-12-08 本轮最终执行结果与用例统计以 `build/MH4G-Relink-Android-20261208-instruction-cheats/reports/test_native_runtime.txt` 为准。新增模块测试使用合成 AOT 库，覆盖条件按键、动态指针、ARM／Thumb、直接调用及已预热的间接缓存、SVC 中途恢复、代码常量页、原生替换 hook、跨页写入、失败写入、多返回 helper、双层手写调用、过期调用元数据和确定性预算。

生成器测试入口为 `python -m unittest discover -s mh4n/tools/recomp/tests -p test_code_cheats.py -v`，最终日志为同一报告目录下的 `test_code_cheats_generator.txt`。它还检查折叠常量与跳表依赖、手写调用元数据、精确 hook 检测和可选库端模块移除后的实际编译运行。

移除回退也经过实际编译：在 D 盘独立副本中不复制 `native/src/cheats/instruction_cheats/`，保留真实 CPU／内存／原 Gateway 引擎及其 CMake 依赖，使用最终九参数 ABI 源码成功构建 `mh4n_cheats` 静态库。过程及源码摘要记录在本轮报告目录的 `test_optional_module_removal.txt`。库侧测试另在不复制 `code_cheats.h` 的 runtime 副本中编译、运行合成生成代码，确认空宏回退可用。这些副本均没有移动或删除当前源码目录。
