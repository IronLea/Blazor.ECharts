# 选项模型生成器

`Blazor.ECharts/Options/Generated` 下的代码由这里的脚本依据 [ECharts 配置项手册](https://echarts.apache.org/zh/option.html) 的数据生成：手册里每个配置项对应一个属性，属性的 XML 注释取自手册并附有文档链接。

ECharts 发布新版本、手册有增补时，重新生成并验证：

```shell
python tools/GenerateOptions/gen.py
dotnet run --project tools/GenerateOptions/verify -- <上一步打印的 manifest.json 路径>
```

- `gen.py` 读取类库里手写的类型（`Options/Generated` 除外），补全其中缺失的属性，新建手册里有而类库里没有的类型和枚举，给缺少手册取值的现有枚举补成员。重复运行，结果不变。只有 Python 3.10 及以上的标准库，不参与解决方案的构建。
- 文档数据首次运行时从 echarts.apache.org 下载到本目录下的 `doc-data/`（约 55 个文件、28 MB），不纳入版本库；之后直接使用缓存，可以用 `--doc-dir` 指定别的位置。
- `verify` 把每个生成的属性填上样例值后序列化，核对 JSON 键是否出现在对应的路径上，并核对枚举成员的序列化文本是否是手册里的取值。全部通过时退出码为 0。

`data` 数据项、`rich` 富文本、格式化函数等取值形态不固定的配置保留为 `object`，只生成属性本身，不为它们内部的结构建模。
