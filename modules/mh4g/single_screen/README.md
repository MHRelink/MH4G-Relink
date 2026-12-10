# MH4G 日版单屏代码模块

这个目录只负责把用户提供的 `mods.zip` 中单屏 IPS，移植到本机已核验的 MH4G 日版 1.2 汉化更新。生成物放在独立 MOD 文件夹，不修改日版、美版的原始游戏文件，也不修改基础地址表或启动器。字体、文本和 LYT 资源转换属于单独的资源模块。

原 ZIP 文件夹虽然叫 `chinese-4g-single-screen`，其中 IPS 的实际指令、常量池和注入位置对应美版 1.3。把它直接套进日版会得到手机日志中的 CRC `E4D8E56B`；日版原始 `.text` CRC 是 `ABC3B6DB`。此生成器逐项核验对应函数、原始指令、布局资源名和 JP 专用字段后生成日版补丁，生成后 `.text` CRC 是 `88AEC4EC`。

MH4G-Relink 1.6 的 PC 和安卓均在游戏启动时应用已启用的代码 MOD。先将对应平台的兼容日版基础代码库及其 `.id` 升级一次；之后在 MOD 管理中启用本模块及配套 HUD 资源、保存并重新启动游戏即可生效，更换或停用 MOD 无需重新生成代码库。使用内置单屏时，应停用旧单屏代码 MOD 及修改旧单屏几何的 HUD 资源。

以下是开发者生成日版 MOD 的命令；已有生成好的 MOD 时可直接导入。在仓库根目录执行，所有缓存和临时目录放在 D 盘：

```powershell
$env:PYTHONPYCACHEPREFIX = 'D:/Caches/Codex/python'
$env:TEMP = 'D:/Temp/Codex'
$env:TMP = $env:TEMP
python modules/mh4g/single_screen/build_patch.py `
  --usa-exheader D:/Caches/Codex/4g-adaptation/usa/exheader.bin `
  --usa-code D:/Caches/Codex/4g-adaptation/usa/code.bin `
  --jpn-exheader D:/Caches/Codex/4g-adaptation/update/exheader.bin `
  --jpn-code D:/Caches/Codex/4g-adaptation/update/code.bin `
  --source-mods 'D:/新建文件夹/MH4U/MH4U/mods.zip' `
  --out build/mh4g-modules/single-screen
python modules/mh4g/single_screen/test_patch.py
```

输入 `code.bin` 可以是提取工具输出的压缩文件，生成器按对应 exheader 解压后检查原始 SHA256。也可给 `--source-mods` 传入上述 ZIP 里的原始 `code.ips`。检测到输入版本、源 IPS 或函数上下文不一致时会停止。

生成的独立 MOD 包含：

- `exefs/code.bin`：原始日版代码加零填充的数据扩展，**还没有应用单屏补丁**。
- `exefs/code.ips`：日版专用单屏补丁。工具和运行时先读取上述替换代码，再应用一次此补丁。
- `exheader.bin`：仅用于这个 MOD 的段信息。把原 BSS 保持为零填充数据，再保留 `010FD000..010FDE00` 的独立暂存区。
- `verification.json`：原始输入、输出 SHA256、六个日版 hook、字段变化、重定位和内存范围的核验记录。

以下是可选的开发者验证流程：编译已包含本 MOD 的安卓独立代码库，用于核验生成结果。1.6 用户启用 MOD 不需要执行此步骤；此流程也保留了 1.6 之前按 MOD 构建代码库的用法。

```powershell
python mh4n/tools/build_game.py `
  --dump 'D:/BaiduNetdiskDownload/4G/4g1.2汉化升级补丁（已解密）.cia' `
  --profile mh4g --android --native `
  --game-mods build/mh4g-modules/single-screen `
  --romfs D:/BaiduNetdiskDownload/4G/MH4GV2.cci `
  --out build/mh4g-single-screen `
  --cc D:/Android/Sdk/ndk/28.2.13676358/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe `
  --jobs 4
python modules/mh4g/single_screen/verify_build.py `
  --module build/mh4g-modules/single-screen `
  --recomp build/mh4g-single-screen/recomp `
  --library build/mh4g-single-screen/recomp/android/libmh4g_code_native.so
```

结果在 `build/mh4g-single-screen/recomp/android/libmh4g_code_native.so` 和同目录 `.id`。PC 版用 `--pc` 替换 `--android --native`，另选 Windows 目标编译器和独立输出目录。1.6 之前的严格代码 CRC 校验要求这个 SO/DLL 与相同单屏代码 MOD 一起使用，停用或删除 MOD 后改用日版基础代码库；1.6 的兼容基础代码库按上述启动加载流程处理 MOD。美版代码库和资源使用自己的独立目录。

代码移植核验了 7 个完整区域对应函数、6 处原始 hook、501 条可达 ARM 指令和 131 处跳转/PC 引用，三条自定义字段读取从 `0x245` 改为日版 `0x249`。日本版多出来的 `ui820`、`ui821` 会影响布局开关数组，因此开关按资源名匹配，不能固定偏移。新增例程只写入 JP 已验证为零的 rodata 尾部 `00E9F250..00E9FE38`。

`verify_build.py` 另核验 506 条可达指令（501 条移植指令加 5 条边界保护）都已生成 C，且没有自定义代码陷阱。带 `--library` 时直接解析最终 ELF 的加载段和符号数据，核对日版 title、版本、构建 ID、文本 CRC、扩展暂存区 CRC，以及六个 hook 的函数入口确实存在于 `rc_func_table`；不会只相信文件名或 `.id` 文本。

原补丁的精灵备份缓冲区没有边界检查；本模块保留原来 136 条精灵记录的容量并增加保护，满后跳过额外精灵的变换，避免覆盖控制状态。实际界面上超过此容量时可能有额外精灵仍在原位置。

这些是静态验证和构建验证；完整 HUD 资源转换及手机实测分别核验，生成记录的 `runtime_tested` 在没有真机运行证据时始终为 `false`。
