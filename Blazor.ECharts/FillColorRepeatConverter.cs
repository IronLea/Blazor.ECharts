using Blazor.ECharts.Options.Enum;
using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Blazor.ECharts
{
    /// <summary>
    /// 平铺类型的枚举转换。
    /// <para><see cref="FillColorRepeat"/> 在文档中的取值是 'repeat-x'、'repeat-y'、'no-repeat'，带连字符，
    /// 通用的枚举命名策略只能输出 'repeatX' 这样的 camelCase，所以单独转换。</para>
    /// <para>使用它的属性声明为可空枚举，而通用的 <see cref="JsonStringEnumConverter"/> 也接受可空枚举，
    /// 所以本转换器必须在它之前注册（见 <c>EChartsOptionSerializer</c>）。</para>
    /// </summary>
    public class FillColorRepeatConverter : JsonConverter<FillColorRepeat>
    {
        private static readonly Dictionary<FillColorRepeat, string> names = new()
        {
            [FillColorRepeat.RepeatX] = "repeat-x",
            [FillColorRepeat.RepeatY] = "repeat-y",
            [FillColorRepeat.NoRepeat] = "no-repeat",
        };

        public override FillColorRepeat Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
        {
            throw new NotSupportedException();
        }

        public override void Write(Utf8JsonWriter writer, FillColorRepeat value, JsonSerializerOptions options)
        {
            writer.WriteStringValue(names.TryGetValue(value, out var name) ? name : value.ToString());
        }
    }
}
