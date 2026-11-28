using System;
using System.Linq;
using Blazor.ECharts.Demo.Utils;
using Blazor.ECharts.Options;
using Blazor.ECharts.Options.Enum;
using H = Blazor.ECharts.Options.Series.Heatmap;
using Cal = Blazor.ECharts.Options.Calendar;

namespace Blazor.ECharts.Demo.Pages.Calendar
{
    [RouteName("calendar/heatmap")]
    public partial class CalendarHeatmap
    {
        // 2017 年每一天的数据，每一项是 [日期, 数值]
        private static object[] Data => Enumerable.Range(0, 365)
            .Select(i => new object[] { new DateTime(2017, 1, 1).AddDays(i).ToString("yyyy-MM-dd"), (i * 37) % 10 + 1 })
            .ToArray();

        private readonly EChartsOption<H.Heatmap> Option = new()
        {
            Tooltip = new()
            {
                Formatter = new JFunc("function (p) { return p.data[0] + ': ' + p.data[1]; }")
            },
            VisualMap = new VisualMapContinuous
            {
                Min = 0,
                Max = 10,
                Calculable = true,
                Orient = Orient.Vertical,
                Left = 30,
                Top = "center"
            },
            Calendar = new()
            {
                new Cal { Range = 2017 }
            },
            Series = new()
            {
                new H.Heatmap
                {
                    CoordinateSystem = CoordinateSystem.Calendar,
                    Data = Data
                }
            }
        };
    }
}
