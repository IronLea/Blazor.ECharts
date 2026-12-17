using Blazor.ECharts.Demo.Utils;
using Blazor.ECharts.Options;
using Blazor.ECharts.Options.Enum;
using ParallelOption = Blazor.ECharts.Options.Parallel;
using SeriesParallel = Blazor.ECharts.Options.Series.Parallel.Parallel;

namespace Blazor.ECharts.Demo.Pages.Parallel
{
    [RouteName("parallel/parallel1")]
    public partial class Parallel1
    {
        private readonly EChartsOption<SeriesParallel> Option = new()
        {
            Parallel = new()
            {
                new ParallelOption
                {
                    Left = 80,
                    Top = 60,
                    Bottom = 60,
                    ParallelAxisDefault = new ParallelAxis
                    {
                        Type = AxisType.Value,
                        NameLocation = Location.End,
                        NameGap = 20,
                        NameTextStyle = new() { FontSize = 12 }
                    }
                }
            },
            ParallelAxis = new()
            {
                new ParallelAxis { Dim = 0, Name = "Price" },
                new ParallelAxis { Dim = 1, Name = "Net Weight" },
                new ParallelAxis { Dim = 2, Name = "Amount" },
                new ParallelAxis { Dim = 3, Name = "Score", Type = AxisType.Category, Data = new[] { "Excellent", "Good", "OK", "Bad" } },
                new ParallelAxis { Dim = 4, Name = "Rate" }
            },
            Series = new()
            {
                new SeriesParallel
                {
                    LineStyle = new() { Width = 2 },
                    Data = new[]
                    {
                        new object[] { 12.99, 100, 82, "Good", 4.8 },
                        new object[] { 9.99, 80, 77, "OK", 6.2 },
                        new object[] { 20, 120, 60, "Excellent", 3.1 },
                        new object[] { 3.5, 42, 21, "Bad", 9.9 },
                        new object[] { 15.5, 71, 34, "OK", 5.5 }
                    }
                }
            }
        };
    }
}
