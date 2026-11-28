using Blazor.ECharts.Demo.Utils;
using Blazor.ECharts.Options;
using Blazor.ECharts.Options.Enum;
using T = Blazor.ECharts.Options.Series.ThemeRiver;

namespace Blazor.ECharts.Demo.Pages.ThemeRiver
{
    [RouteName("themeRiver/themeRiver1")]
    public partial class ThemeRiver1
    {
        // 每一项是 [时间, 数值, 主题]
        private static readonly object[][] Data =
        [
            ["2015/11/08", 10, "DQ"], ["2015/11/09", 15, "DQ"], ["2015/11/10", 35, "DQ"],
            ["2015/11/11", 20, "DQ"], ["2015/11/12", 9, "DQ"], ["2015/11/13", 6, "DQ"],
            ["2015/11/08", 35, "TY"], ["2015/11/09", 46, "TY"], ["2015/11/10", 12, "TY"],
            ["2015/11/11", 27, "TY"], ["2015/11/12", 34, "TY"], ["2015/11/13", 21, "TY"],
            ["2015/11/08", 21, "SS"], ["2015/11/09", 5, "SS"], ["2015/11/10", 27, "SS"],
            ["2015/11/11", 38, "SS"], ["2015/11/12", 19, "SS"], ["2015/11/13", 24, "SS"],
        ];

        private readonly EChartsOption<T.ThemeRiver> Option = new()
        {
            Tooltip = new()
            {
                Trigger = TooltipTrigger.Item,
                AxisPointer = new() { Type = AxisPointerType.Line }
            },
            Legend = new() { Data = new[] { "DQ", "TY", "SS" } },
            SingleAxis = new()
            {
                new SingleAxis
                {
                    Type = AxisType.Time,
                    Top = 60,
                    Bottom = 60,
                    AxisTick = new() { Show = false },
                    SplitLine = new() { Show = false }
                }
            },
            Series = new()
            {
                new T.ThemeRiver
                {
                    Data = Data,
                    Label = new() { Show = false },
                    ItemStyle = new() { Opacity = 0.8 }
                }
            }
        };
    }
}
