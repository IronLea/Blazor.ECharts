# Blazor.ECharts

## 介绍

**Blazor版本的ECharts图表组件**

### 重新出发

**本项目源自[https://github.com/caopengfei/BlazorECharts](https://github.com/caopengfei/BlazorECharts)，由于原作者有好长一段时间没有更新和处理PR，故在此基础上，重新做了这个**

[![GitHub license](https://img.shields.io/github/license/lishewen/Blazor.ECharts.svg)](https://github.com/lishewen/Blazor.ECharts/blob/master/LICENSE)

开源地址：[https://github.com/lishewen/Blazor.ECharts](https://github.com/lishewen/Blazor.ECharts)

国内镜像：[https://gitee.com/lishewen/Blazor.ECharts](https://gitee.com/lishewen/Blazor.ECharts)

ECharts配置请参考：

[https://echarts.apache.org/examples/zh/index.html](https://echarts.apache.org/examples/zh/index.html)

## 使用方式
1. 创建Blazor项目。
2. 在NuGet中安装包`Blazor.ECharts` [![NuGet](https://img.shields.io/nuget/v/Blazor.ECharts.svg?style=flat-square&label=nuget)](https://www.nuget.org/packages/Blazor.ECharts/) ![downloads](https://img.shields.io/nuget/dt/Blazor.ECharts.svg)。
3. 在`_Imports.razor`中添加`@using Blazor.ECharts.Components`。
4. 在`wwwroot/index.html`文件的`Head`中引入：
```html
<script src="https://cdn.bootcdn.net/ajax/libs/echarts/6.1.0/echarts.min.js"></script>
```
选项模型按照 ECharts 6.1 的配置项手册补全。手册中标注"从 v6.0.0 开始支持"的配置项（`matrix`、`thumbnail` 等）在 5.x 中不可用。
**需要使用地图相关功能的则需要额外添加地图js的引用**
```html
<script type="text/javascript" src="https://api.map.baidu.com/api?v=2.0&ak=[Your Key Here]"></script>
<script type="text/javascript" src="https://cdn.bootcdn.net/ajax/libs/echarts/6.1.0/extension/bmap.min.js"></script>
```
5. 在`wwwroot/index.html`文件的`Body`中引入：
```html
<script type="module" src="_content/Blazor.ECharts/core.js"></script>
```
6. 修改`Program.cs`增加
```csharp
builder.Services.AddECharts();
```
7. 在页面中使用组件（可参考Demo项目）。

**注意：因为没有设置默认的样式，所以需要在组件上设置`Class`或者`Style`来控制宽度和高度**

**Demo中也提供示范样式**
```css
.chart-container {
    display: flex;
    flex-direction: row;
    flex-wrap: wrap;
    justify-content: flex-start;
    padding-left: 20px;
    padding-bottom: 20px;
    padding-right: 0px;
    padding-top: 0px;
    height: 95%;
    width: 95%;
}

.chart-normal {
    border-radius: 4px;
    height: 300px;
    width: 400px;
    margin-top: 20px;
}

.chart-fill {
    width: 100%;
    height: 720px;
    margin-top: 20px;
    margin-right: 20px;
}
```

## JS function的输出问题
由于function不是json的标准数据类型，所以json数据中若含function，则转换后，function会丢失。此库为解决这个问题通过`JFuncConverter`来实现转译输出。使用时传入一个`JFunc`对象即可。例如：
```csharp
Position = new JFunc()
{
    RAW = """
    function (pt) {
        return [pt[0], '10%'];
    }
    """
}
```

## 功能实现进度
选项模型按照 [ECharts 配置项手册](https://echarts.apache.org/zh/option.html) 的数据核对并补全：手册里列出的组件、系列和配置项，在 `Blazor.ECharts.Options` 下都有对应的类型或属性。补全的部分位于 `Blazor.ECharts/Options/Generated`，属性的 XML 注释取自手册，并附有文档链接。

`data` 数据项的内部结构、`rich` 富文本、格式化函数等取值形态不固定的配置保持为 `object`，按手册中的写法直接赋值即可。

- [x] **公共配置**
  - [x] title
  - [x] legend
  - [x] grid
  - [x] xAxis
  - [x] yAxis
  - [x] polar
  - [x] radiusAxis
  - [x] angleAxis
  - [x] radar
  - [x] dataZoom
  - [x] visualMap（`VisualMapContinuous` / `VisualMapPiecewise`）
  - [x] tooltip
  - [x] axisPointer
  - [x] toolbox
  - [x] brush
  - [x] geo
  - [x] parallel
  - [x] parallelAxis
  - [x] singleAxis
  - [x] timeline
  - [x] graphic
  - [x] calendar
  - [x] dataset
  - [x] aria
  - [x] matrix（v6）
  - [x] thumbnail（v6）
  - [x] series
  - [x] color / backgroundColor / textStyle
  - [x] animation / animationThreshold / animationDuration / animationEasing / animationDelay
  - [x] animationDurationUpdate / animationEasingUpdate / animationDelayUpdate / stateAnimation
  - [x] blendMode / hoverLayerThreshold / useUTC / darkMode / media
- [x] **图表**
  - [x] 折线图 line
  - [x] 柱状图 bar
  - [x] 饼图 pie
  - [x] 散点图 scatter
  - [x] 涟漪散点图 effectScatter（`EEffectScatter`）
  - [x] 地理坐标/地图 map
  - [x] K线图 candlestick
  - [x] 雷达图 radar
  - [x] 盒须图 boxplot
  - [x] 热力图 heatmap（`EHeatmap`）
  - [x] 关系图 graph
  - [x] 路径图 lines
  - [x] 树图 tree
  - [x] 矩形树图 treemap
  - [x] 旭日图 sunburst
  - [x] 平行坐标系 parallel（`EParallel`）
  - [x] 桑基图 sankey
  - [x] 漏斗图 funnel
  - [x] 仪表盘 gauge
  - [x] 象形柱图 pictorialBar（`EPictorialBar`）
  - [x] 主题河流图 themeRiver（`EThemeRiver`）
  - [x] 和弦图 chord（`EChord`）
  - [x] 自定义系列 custom（`ECustom`）
  - [x] 词云图(使用方法：[Blazor.ECharts.WordCloud/README.md](Blazor.ECharts.WordCloud/README.md))

### Nuget Package中没有打包echarts.js的原因
1. 减少包的体积
2. 方便自由更换cdn
3. 方便echarts小版本更新时，作者没有来得及更新Package内的js时，可自行在页面上更换