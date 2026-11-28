using Blazor.ECharts.Demo.Utils;
using Blazor.ECharts.Options;
using Blazor.ECharts.Options.Enum;
using P = Blazor.ECharts.Options.Series.PictorialBar;

namespace Blazor.ECharts.Demo.Pages.PictorialBar
{
    [RouteName("pictorialBar/pictorialBar1")]
    public partial class PictorialBar1
    {
        private readonly EChartsOption<P.PictorialBar> Option = new()
        {
            Tooltip = new() {},
            XAxis = new()
            {
                new() { Data = new[] { "apple", "orange", "banana", "grape", "peach" }, AxisTick = new() { Show = false } }
            },
            YAxis = new()
            {
                new() { SplitLine = new() { Show = false } }
            },
            Series = new()
            {
                new P.PictorialBar
                {
                    Symbol = "roundRect",
                    SymbolRepeat = true,
                    SymbolSize = new[] { 20, 6 },
                    SymbolMargin = 2,
                    Data = new[] { 3, 6, 4, 9, 5 },
                    Label = new() { Show = true, Position = LabelPosition.Top, Color = "#333" },
                    ItemStyle = new() { Color = "#c23531" }
                }
            }
        };
    }
}
