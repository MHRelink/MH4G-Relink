# 日版特典和配信重打包

独立离线工具，只处理用户提供的 `4G 特典和配信.zip` 这种固定的10文件日版备份，
不修改 APK、原生库、游戏资源或现有存档。只使用 Python 标准库。
删除此目录不会影响启动器或其他模块。

在仓库根目录运行，输出目录和同名 ZIP 必须不存在：

```powershell
& 'C:/Users/a9726/AppData/Local/Python/bin/python.exe' `
  modules/mh4g/distribution/repack.py `
  'D:/QQ/4G 特典和配信.zip' `
  'D:/GIT/4u-native/build/MH4G-Relink-JPN-Distribution-20261208'
```

产物含三个用途独立的目录：5文件的启动器任务导入目录，8文件的扩展数据合并目录，
以及2文件的系统数据合并目录。任务文件有意保留两份，全部10个原文件都保留原始字节。
现有 `ExtraImportActivity` 只导入 `quest*`；随从猫与系统数据须按附带说明，
合并到用户导出存档的副本，然后在日版选择该副本为存档文件夹。
具体步骤见 [README_导入说明.txt](README_导入说明.txt)。
游戏解包目录的 `saves/system`、`saves/user1` 是平铺导入来源；
需要先使用启动器“导出存档”生成含 `sdmc` 的目录，再合并扩展数据。
不要在这个平铺 `saves` 中创建 `sdmc`，相邻的 `extdata` 也不会被人物导入器自动关联。

工具验证日版路径、文件集及大小，拒绝重复、越界、混区和已有输出；
写入后逐文件及逐 ZIP 成员核对 SHA256，并再次检查源包未变。
`conversion.json` 保存10条源文件到输出路径的映射，`SHA256SUMS.txt` 保存产物校验值。
失败时可能留下不完整的新输出，排查后请使用另一个新输出名重试。

小测试使用 D 盘临时目录，验证完整保留、目录用途、拒绝覆盖、缺失文件和错误路径：

```powershell
& 'C:/Users/a9726/AppData/Local/Python/bin/python.exe' -B `
  modules/mh4g/distribution/test_repack.py
```

本工具不解释或改写 `system` 的内部特典字段，也不承诺原始数据在真机中的具体效果。
