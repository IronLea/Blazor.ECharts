using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;

namespace Blazor.ECharts.Options
{
    public partial record Timeline
    {
        public List<object> Data { set; get; }
    }
}
