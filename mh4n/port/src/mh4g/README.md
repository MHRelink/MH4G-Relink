# MH4G 日版原生布局模块

`single_screen.h` 只为已验证的日版 1.2 原始代码注册内置单屏入口。它核对 title、代码段大小、CRC、六个布局地址，以及唯一的帧／绘制钩子。代码 MOD 或未知修改版本不启用该模块；运行中打开选项也不能绕过检查。

- `sMhMain::frame`：`0x00ADE220`，日版虚表 `0x00E4B2C0 + 0x1C` 的实际值。
- `nLayout::objectConstants`：`0x00ACF458`。
- 原始代码段：`0x00100000`、长度 `0x00CCDCD4`、CRC32 `ABC3B6DB`。
- 旧日版单屏代码 MOD 的 CRC32 为 `88AEC4EC`，须关闭该 MOD 并重建原始代码库后使用内置单屏。

`onescreen_table.h` 来自日版自己的布局资源。美版继续使用上一级 `onescreen_table.h`，两表由同一布局算法读取；每次启动清除上一局的指针和变更记录。日版不调用美版主循环中的人物、任务、奖励或特效修改。

重新生成日版表时，在仓库根目录执行（更新在本体之前，路径按实际位置调整）：

```powershell
$env:TEMP = 'D:/Temp/Codex'
$env:TMP = $env:TEMP
$env:PYTHONPYCACHEPREFIX = 'D:/Caches/Codex/python'
python mh4n/tools/onescreen_table.py --lang jpn --romfs 'D:/BaiduNetdiskDownload/4G/4g1.2汉化升级补丁（已解密）.cia' --romfs 'build/MH4G-JPN-repaired-20261207/MH4GV2.cci' --out mh4n/port/src/mh4g/onescreen_table.h
```

`item_bar.h` 保持独立，单屏绘制回调在原函数执行后组合它的移动处理。只删除 `single_screen.h` 可停用日版内置单屏而保留道具栏移动；只删除 `item_bar.h` 则保留内置单屏。删除日版布局表会使日版单屏注册失败，不会回退到美版布局表。修改源码后重新编译启动器。

回归入口为 `scripts/test_mh4g_hooks.py`、`scripts/test_mh4g_item_bar.py`、`mh4n/tools/tests/test_mh4g_profile.py`、`mh4n/tools/tests/test_onescreen_directory.py` 和 `scripts/test_pc_game_profiles.py`。钩子测试编译实际 C++，检查切换恢复、代码身份、原函数调用、道具栏组合及两区切换。
