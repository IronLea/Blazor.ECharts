using System.Linq;
using Blazor.ECharts.Demo.Utils;
using Blazor.ECharts.Options;
using Blazor.ECharts.Options.Enum;
using H = Blazor.ECharts.Options.Series.Heatmap;

namespace Blazor.ECharts.Demo.Pages.Heatmap
{
    [RouteName("heatmap/heatmap1")]
    public partial class Heatmap1
    {
        private static readonly string[] Hours = ["12a", "2a", "4a", "6a", "8a", "10a", "12p", "2p", "4p", "6p", "8p", "10p"];
        private static readonly string[] Days = ["Saturday", "Friday", "Thursday", "Wednesday", "Tuesday", "Monday", "Sunday"];

        // 每一项是 [x 下标, y 下标, 数值]
        private static int[][] Data => (from i in Enumerable.Range(0, Hours.Length)
                                        from j in Enumerable.Range(0, Days.Length)
                                        select new[] { i, j, (i * 7 + j * 5) % 11 }).ToArray();

        private readonly EChartsOption<H.Heatmap> Option = new()
        {
            Tooltip = new() { Position = "top" },
            Grid = new() { new() { Height = "50%", Top = "10%" } },
            XAxis = new()
            {
                new() { Type = AxisType.Category, Data = Hours, SplitArea = new() { Show = true } }
            },
            YAxis = new()
            {
                new() { Type = AxisType.Category, Data = Days, SplitArea = new() { Show = true } }
            },
            VisualMap = new VisualMapContinuous
            {
                Min = 0,
                Max = 10,
                Calculable = true,
                Orient = Orient.Horizontal,
                Left = "center",
                Bottom = "15%"
            },
            Series = new()
            {
                new H.Heatmap
                {
                    Data = Data,
                    Label = new() { Show = true },
                    Emphasis = new()
                    {
                        ItemStyle = new() { ShadowBlur = 9, ShadowColor = "rgba(0, 0, 0, 0.5)" }
                    }
                }
            }
        };
    }
}
