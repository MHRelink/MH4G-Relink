MH4G-Relink 1.6 — Windows x64
================================

一个启动器支持 MH4U 美版／欧版与 MH4G 日版，分别使用各自的游戏文件、代码库、MOD、设置和存档。
此启动器压缩包只含程序、构建工具源码和许可证，不含游戏本体、更新或游戏代码库。

开始使用
--------
1. 将压缩包完整解压到 D 盘可写目录，例如 D:\Games\MH4G-Relink，不要直接在压缩包里运行。
2. 运行 MH4G-Relink.exe。首次选择 MH4U 或 MH4G；后续启动记住上次选择。
3. 选择对应游戏目录，其中放本区已解密本体（.3ds／.cci／.cxi）、匹配更新（.cia）与本区 PC 代码库。
   MH4U：美版 1.3.0 或欧版 1.1.0，使用 mh4u_code_native.dll 和 mh4u_code_native.id。
   MH4G：本项目已核对的日版汉化更新，使用 mh4g_code_native.dll 和 mh4g_code_native.id。
4. 缺少代码库时，使用游戏目录页的“在此电脑构建游戏代码”，或 F1 > 系统 > 游戏代码进入构建器。
   首次构建会下载并校验 Python 和 Zig；工具、临时文件及缓存保存在当前游戏自己的 builder 目录。
   Android 的 .so 不能用于 Windows；两区 DLL、ID 和构建工具也不能互换。
5. 代码 MOD 放进本区 mods 目录，或在 F1 > 模组与金手指 > 模组中导入并启用，保存并重新启动游戏即可应用。
   添加、更换或关闭代码 MOD 无需重新生成游戏代码库；已有明确关闭项仍保持关闭。MOD 必须匹配所选地区与更新版本。
   内置单屏使用原始游戏代码库和游戏自己的 HUD 资源，通过设置开关控制；使用旧单屏 MOD 时仍需配套 HUD 资源。
   旧代码库若缺少当前版本需要的元数据，需要先升级到本版兼容库。

切换游戏与操作
--------------
F1 打开设置，F2 显示操作列表，F11 或 Alt+Enter 切换全屏。
切换游戏：F1 > 系统 > 你的游戏 > 切换游戏；也可使用下面的命令行参数：
  MH4G-Relink.exe --choose-game
  MH4G-Relink.exe --profile=mh4g
  MH4G-Relink.exe --profile=mh4u

资源与存档隔离
--------------
两区游戏目录分别选择，MOD 放进各自游戏目录的 mods，DLL 与 .id 也放在各自游戏目录。
启动器旁的 profiles/mh4u 和 profiles/mh4g 分别保存对应游戏的数据：
  game/              从本区本体、更新提取的小文件与来源记录
  user/              运行时设置、导入的 MOD／配信、缓存等
  user/sdmc/         默认存档目录（可通过设置显式选择其它存档目录）
  user/cache/        本区着色器缓存
  builder/           本区构建工具、下载、工作目录、缓存与临时文件
  save_backups/      导入或更换存档目录时保留的备份
  log.txt            本区日志；上两次日志也保存在同一目录
  其它设置文件       对应游戏的按键布局、预设、语言和启动器设置
删除某一 profile 前请自行备份其中存档。正常切换游戏不会删除另一游戏的数据。
旧 PC 版 %APPDATA%\MH4U 的存档不会自动搬迁：先保留备份，再选择 MH4U，通过“导入存档”显式导入。
手机导出的存档同样在选中正确游戏后使用导入存档功能，不要将美版存档直接覆盖到日版目录。

从源码编译
----------
源码保存在项目目录 D:\GIT\4u-native；构建入口为 scripts/build_pc.sh，PowerShell 入口为 scripts/build_pc.ps1。
使用 Python 3.10+、CMake 3.25+、Ninja、Git Bash／MSYS2 Bash 及 llvm-mingw 20241217 UCRT x86_64。
先在 D 盘准备工具链，然后在项目根目录运行（工具路径按实际位置调整）：
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_pc.ps1 -LLVM_MINGW D:\Tools\llvm-mingw\llvm-mingw-20241217-ucrt-x86_64 -Pack
脚本将下载、依赖缓存和临时目录固定在 D 盘；输出 build/pc/MH4G-Relink 与 build/pc/MH4G-Relink-PC-1.6.zip。
源码包含启动器与两区游戏库构建工具。游戏 DLL 需从自己的本区游戏文件生成，完整命令与日版模块要求见 README_4G.md。

本改版基于 khorne-hub/4u-native；原作者署名、许可证及附加条款保留在 licenses 目录。
licenses/Windows.txt 说明程序、SDL3、两区 builder 工具及第三方代码所适用的许可证。
本包未签署 Windows 数字签名。日版已用隔离目录启动至首次存档格式化画面，美版已启动至标题菜单；任务流程、续接用户存档、设备输入和联机仍需在目标电脑上验证。
