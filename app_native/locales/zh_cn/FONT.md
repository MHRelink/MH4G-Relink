# 简体中文原生 UI 字库

本目录的 `font.*`、`font_data.S.in`、`MH4N-UI-SC-Regular.otf` 和 `OFL.txt` 构成独立的原生 UI 字体模块。它服务于启动器内 ImGui 设置界面；不读取或修改游戏的字体 ARC、RomFS、代码库或纹理资源。

## 接入及移除

Android 的 `app_native/CMakeLists.txt`、PC 的 `app_native/pc/pc.cmake` 都只在 `font.cmake` 存在时调用 `mh4u_add_zh_cn_font()`。`ui.cpp` 通过 `__has_include("locales/zh_cn/font.h")` 接入。删除整个 `locales/zh_cn` 目录并重新配置/构建后，不再编译或引用中文字体模块；英文、西语继续使用原有字体。

模块先保留原有正文和标题 `ImFont*`，再通过 `MergeMode` 和显式 `DstFont` 分别增加中文字形。它不增加、替换或重新排列 `Fonts[0]` / `Fonts[1]`；系统没有独立标题字体时，仍沿用原来的正文回退行为。资源不包含 U+2000 以下码点，ASCII、重音拉丁字母和原有拉丁标点仍由原来的字体提供。已有字体支持的字形仍优先使用原字体。

字库是 native 二进制只读区中的一份静态数据，由两个字体源共享，`FontDataOwnedByAtlas=false`。无需字体下载、字体文件提取、运行时解压或手机系统自带中文字库。ImGui 1.92.9b 和 SDL renderer 后端按实际显示的字形及尺寸生成纹理，不一次烘焙全部中文。

`font.cmake` 把 OTF 路径写入一个很小的 `.S` 文件，通过现有编译器的 `.incbin` 嵌入资源：Windows 使用 `.rdata`，Android 使用 `.rodata`。当前项目已有 Android NDK Clang 和 Windows MinGW/LLVM 工具链均支持此方式。更换成 MSVC 工具链时需替换该嵌入方式。

## 来源与许可证

- 来源：本机已有 `D:/GIT/MHRise-Relink-MobileMods/source/SpiritBirds_Mobile/reframework/fonts/NotoSansSC-Regular.otf`，没有下载或安装新字体。
- 原文件 SHA-256：`a2b93e6c2db05d6bbbf6f27d413ec73269735b7b679019c8a5aa9670ff0ffbf2`。
- 字体内部版权：`© 2014-2020 Adobe (http://www.adobe.com/).`，在字体和附带 `OFL.txt` 中保留。原目录 OFL 文件中的 Google 2012 版权声明也保留。
- 授权：SIL Open Font License 1.1，全文见 `OFL.txt`，字体内部原有许可证信息也保留。
- Android 单独分发 APK 也附带 `assets/licenses/MH4N-UI-SC-OFL.txt`；重新生成字体及许可证时同步该副本。
- 子集改名为 **MH4N UI SC** / **MH4N-UI-SC-Regular**，未沿用原字体家族名。
- 子集保留原字体中 U+2000–U+FFFF 的全部 29,981 个非拉丁 BMP 码点，包含简繁汉字、扩展 A、日文假名、中文标点、全角符号和箭头等。BMP 以外的罕见汉字及 emoji 不在此字库范围。
- 字库大小：8,300,336 字节。SHA-256：`dfad8b317c463e83d7a26efbfae351940321bdad4fbdd8d398543270b650ecd5`。

## 开发检查

普通 Android/PC 构建不需要 Python、FontTools 或字体生成程序，仓库已经包含可直接嵌入的 OTF。

有 FontTools 的开发机可重新生成子集：

```powershell
python app_native/locales/zh_cn/prepare_font.py D:/path/to/NotoSansSC-Regular.otf
```

源目录须附有 `OFL.txt`，或通过 `--license` 指定它。脚本只读取原字体，输出本目录的改名子集及许可证，不执行下载。

检查目录内所有翻译 `.inc` 文件的非拉丁字形覆盖：

```powershell
python app_native/locales/zh_cn/check_font.py
```

也可在命令末尾显式传入任意 UTF-8 文本文件。英文和 U+2000 以下字符保留原字体，检查器不会要求本字库重复包含它们。

`test_font.cpp` 是独立的 ImGui 小测试，和 `font.cpp`、由 `font.cmake` 生成的资源及项目自带 ImGui 编译后运行。它检查正文/标题对象身份、原有英文字宽、中文字形的真实栅格化、20/32/48 像素尺寸和两字体共享静态数据的生命周期，也覆盖没有独立标题字体的情况。

2026-12-07 验证：Windows 原生小测试运行通过；Android API 28 / ARM64 / NDK 27 的同一小程序编译链接通过。原 `ui.cpp` 和不含中文模块的临时副本均通过 Android 编译参数的 `-Wall -Wextra -Werror -fsyntax-only` 检查。未在此模块检查中重编完整 APK，也没有 Android 真机屏幕验收。
