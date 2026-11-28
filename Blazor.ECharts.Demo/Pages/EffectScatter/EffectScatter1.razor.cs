using Blazor.ECharts.Demo.Utils;
using Blazor.ECharts.Options;
using Blazor.ECharts.Options.Enum;
using E = Blazor.ECharts.Options.Series.EffectScatter;

namespace Blazor.ECharts.Demo.Pages.EffectScatter
{
    [RouteName("effectScatter/effectScatter1")]
    public partial class EffectScatter1
    {
        private readonly EChartsOption<E.EffectScatter> Option = new()
        {
            Tooltip = new()
            {
                Trigger = TooltipTrigger.Item,
                AxisPointer = new() { Type = AxisPointerType.None }
            },
            Legend = new() { Data = new[] { "Beijing", "Shanghai" } },
            Grid = new() { new() { Left = "3%", Right = "4%", Bottom = "3%", ContainLabel = true } },
            XAxis = new()
            {
                new() { Type = AxisType.Value, Scale = true, SplitLine = new() { Show = false } }
            },
            YAxis = new()
            {
                new() { Type = AxisType.Value, Scale = true, SplitLine = new() { Show = false } }
            },
            Series = new()
            {
                new E.EffectScatter
                {
                    Name = "Beijing",
                    Data = new[]
                    {
                        new[] { 121.5, 39.9 }, new[] { 116.4, 40.5 }, new[] { 117.1, 39.4 }, new[] { 118.9, 39.1 }, new[] { 120.3, 41.2 }
                    },
                    SymbolSize = 12,
                    ItemStyle = new() { Color = "#dd6b66" },
                    RippleEffect = new RippleEffect { BrushType = RippleBrushType.Stroke, Scale = 2.5 }
                },
                new E.EffectScatter
                {
                    Name = "Shanghai",
                    Data = new[]
                    {
                        new[] { 121.47, 31.23 }, new[] { 120.15, 30.28 }, new[] { 121.9, 30.9 }, new[] { 119.57, 32.2 }
                    },
                    SymbolSize = 12,
                    ItemStyle = new() { Color = "#2f4554" },
                    RippleEffect = new RippleEffect { BrushType = RippleBrushType.Stroke, Scale = 2.5 }
                }
            }
        };
    }
}
