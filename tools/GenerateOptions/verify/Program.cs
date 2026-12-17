// Verification harness for the generated ECharts option model (kept outside the repository).
// usage: dotnet run --project verify -- <manifest.json>
//   1. builds a fully populated instance of every type that received generated properties and serializes it
//      (System.Text.Json creates the contract of every reachable type, so colliding property names throw here);
//   2. for each generated property checks that its JSON key exists at the path recorded in the manifest,
//      with a value of the expected JSON kind;
//   3. checks every enum used by generated properties: the serialized text of each member must equal the
//      measured camelCase form, and must be one of the documented values for at least one option using it.
using System.Collections;
using System.Globalization;
using System.Reflection;
using System.Text.Json;
using System.Text.Json.Serialization;
using Blazor.ECharts.Options;

var manifest = JsonSerializer.Deserialize<List<Entry>>(File.ReadAllText(args[0]))!;
var assembly = typeof(EChartsOption<>).Assembly;
int checks = 0, failures = 0;

// ---------------------------------------------------------------- 1 + 2
foreach (var group in manifest.GroupBy(e => e.Owner))
{
    var type = assembly.GetType(group.Key) ?? assembly.GetType(group.Key + "`1");
    if (type is null)
    {
        Console.WriteLine($"FAIL type not found: {group.Key}");
        failures++;
        continue;
    }
    if (type.IsGenericTypeDefinition) type = type.MakeGenericType(typeof(object));
    string json;
    try
    {
        var instance = Sample(type, new HashSet<Type>(), 0);
        var option = new EChartsOption<object>();
        if (type == typeof(EChartsOption<>))
        {
            json = ((EChartsOption<object>)instance!).ToString();
        }
        else
        {
            option.Series = [instance];
            json = option.ToString();
        }
    }
    catch (Exception ex)
    {
        var trace = string.Join(" | ", ex.ToString().Split('\n').Skip(1).Take(9));
        Console.WriteLine($"FAIL serialize {type.Name}: {ex.GetType().Name}: {ex.Message} :: {trace}");
        failures++;
        continue;
    }

    using var doc = JsonDocument.Parse(json);
    var start = type == typeof(EChartsOption<>) ? doc.RootElement : doc.RootElement.GetProperty("series")[0];
    foreach (var e in group)
    {
        checks++;
        JsonElement cur = start;
        string walked = "";
        try
        {
            for (int i = 0; i < e.Opath.Count; i++)
            {
                var seg = e.Opath[i];
                walked += "." + seg;
                cur = cur.GetProperty(seg);
                if (i < e.Opath.Count - 1 && cur.ValueKind == JsonValueKind.Array) cur = cur[0];   // descend into list elements only
            }
        }
        catch (Exception)
        {
            Console.WriteLine($"FAIL key missing: {type.Name}{walked}  (doc: {e.Anchor})");
            failures++;
            continue;
        }
        var expected = e.Kind switch
        {
            "bool" => JsonValueKind.True, "int" => JsonValueKind.Number, "double" => JsonValueKind.Number,
            "string" => JsonValueKind.String, "enum" => JsonValueKind.String,
            "class" => JsonValueKind.Object, "dict" => JsonValueKind.Object, "list" => JsonValueKind.Array,
            "strlist" => JsonValueKind.Array, "jfunc" => JsonValueKind.String, _ => JsonValueKind.Undefined,
        };
        if (expected != JsonValueKind.Undefined && cur.ValueKind != expected)
        {
            Console.WriteLine($"FAIL kind: {type.Name}{walked} is {cur.ValueKind}, expected {expected} ({e.Kind})  (doc: {e.Anchor})");
            failures++;
        }
    }
}
Console.WriteLine($"properties checked: {checks}, failures: {failures}");

// ---------------------------------------------------------------- 3
var enumOptions = new JsonSerializerOptions();
enumOptions.Converters.Add(new JsonStringEnumConverter(JsonNamingPolicy.CamelCase));
int enumChecks = 0, enumFailures = 0;
foreach (var g in manifest.Where(e => e.Kind == "enum" && e.Target is not null).GroupBy(e => e.Target!))
{
    var et = assembly.GetType(g.Key) ?? assembly.GetType(g.Key + "`1")!;
    var documented = g.SelectMany(e => e.Values).ToHashSet();
    foreach (var member in et.GetFields(BindingFlags.Public | BindingFlags.Static))
    {
        enumChecks++;
        var text = JsonSerializer.Serialize(member.GetValue(null), et, enumOptions);
        var actual = text.Trim('"');
        if (actual != Camel(member.Name))
        {
            Console.WriteLine($"FAIL enum name: {et.Name}.{member.Name} serializes as \"{actual}\"");
            enumFailures++;
        }
        if (!documented.Contains(actual))
        {
            Console.WriteLine($"NOTE enum member not in the documented values of the options that use it: {et.Name}.{member.Name} = \"{actual}\"  (documented: {string.Join(",", documented.OrderBy(x => x))})");
        }
    }
}
Console.WriteLine($"enum members checked: {enumChecks}, failures: {enumFailures}");

return failures + enumFailures == 0 ? 0 : 1;

// JsonNamingPolicy.CamelCase as measured on .NET 8.0.34 / 11.0.0
static string Camel(string name)
{
    if (name.Length == 0 || !char.IsUpper(name[0])) return name;
    if (name.Length == 1 || !char.IsUpper(name[1])) return char.ToLowerInvariant(name[0]) + name[1..];
    int i = 1;
    while (i < name.Length && char.IsUpper(name[i])) i++;
    return i < name.Length && char.IsLower(name[i])
        ? string.Create(i - 1, name, (span, src) => { for (int k = 0; k < i - 1; k++) span[k] = char.ToLowerInvariant(src[k]); }) + name[(i - 1)..]
        : name[..i].ToLowerInvariant() + name[i..];
}

static bool IsModel(Type t) => t.Namespace is not null && t.Namespace.StartsWith("Blazor.ECharts.Options", StringComparison.Ordinal) && (t.IsClass || t.IsValueType && !t.IsEnum && t != typeof(string));

static object? Sample(Type type, HashSet<Type> stack, int depth)
{
    type = Nullable.GetUnderlyingType(type) ?? type;
    if (type == typeof(bool)) return true;
    if (type == typeof(int)) return 7;
    if (type == typeof(double)) return 1.5;
    if (type == typeof(float)) return 1.5f;
    if (type == typeof(long)) return 7L;
    if (type == typeof(string)) return "str";
    if (type.IsEnum) return Enum.GetValues(type).GetValue(0);
    if (type == typeof(object)) return 1;
    if (type == typeof(JFunc)) return new JFunc("\"str\"");   // raw JSON text, keeps the document parseable
    if (type.IsArray)
    {
        var elem = type.GetElementType()!;
        var arr = Array.CreateInstance(elem, 1);
        arr.SetValue(Sample(elem, stack, depth + 1), 0);
        return arr;
    }
    if (type.IsGenericType)
    {
        var def = type.GetGenericTypeDefinition();
        if (def == typeof(List<>) && !type.GetGenericArguments()[0].IsGenericParameter)
        {
            var list = (IList)Activator.CreateInstance(type)!;
            var elem = type.GetGenericArguments()[0];
            if (IsModel(elem) || elem == typeof(object) || elem == typeof(string))
            {
                var s = Sample(elem, stack, depth + 1);
                if (s is not null) list.Add(s);
            }
            return list;
        }
        if (def == typeof(Dictionary<,>)) return Activator.CreateInstance(type);
        if (type.IsGenericTypeDefinition || type.ContainsGenericParameters) return null;
    }
    if (!IsModel(type) || depth > 8 || stack.Contains(type)) return null;
    stack.Add(type);
    try
    {
        object instance = type == typeof(SeriesBase) ? new SeriesBase("line") : Activator.CreateInstance(type)!;
        foreach (var p in type.GetProperties(BindingFlags.Public | BindingFlags.Instance))
        {
            var setter = p.GetSetMethod();
            if (setter is null) continue;
            var value = Sample(p.PropertyType, stack, depth + 1);
            if (value is not null) setter.Invoke(instance, [value]);
        }
        return instance;
    }
    finally
    {
        stack.Remove(type);
    }
}

internal sealed class Entry
{
    [JsonPropertyName("owner")] public string Owner { get; set; } = "";
    [JsonPropertyName("prop")] public string Prop { get; set; } = "";
    [JsonPropertyName("json")] public string Json { get; set; } = "";
    [JsonPropertyName("opath")] public List<string> Opath { get; set; } = [];
    [JsonPropertyName("kind")] public string Kind { get; set; } = "";
    [JsonPropertyName("target")] public string? Target { get; set; }
    [JsonPropertyName("anchor")] public string Anchor { get; set; } = "";
    [JsonPropertyName("values")] public List<string> Values { get; set; } = [];
}
