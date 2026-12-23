// Optional local reader. Never use asset-supplied names as output paths.
using CodeWalker.GameFiles;
using CodeWalker.Utils;
using System.Text.Json;

foreach (var name in File.ReadLines(Path.Combine(AppContext.BaseDirectory, "strings.txt"))) JenkIndex.Ensure(name.Trim());
var textures = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
var sources = new Dictionary<string, List<string>>(StringComparer.OrdinalIgnoreCase);
void Collect(TextureDictionary dict, string resource)
{
    if (dict?.Textures?.data_items == null) return;
    foreach (var t in dict.Textures.data_items)
    {
        if (t?.Name == null) continue;
        if (!sources.TryGetValue(t.Name, out var dictionaries))
            sources.Add(t.Name, dictionaries = new List<string>());
        dictionaries.Add(Path.GetFileName(resource));
        if (textures.ContainsKey(t.Name)) continue;
        var path = $"{textures.Count}.dds";
        t.Levels = 1; // Only the top level is exported to glTF.
        File.WriteAllBytes(path, DDSIO.GetDDSFile(t));
        textures.Add(t.Name, path);
    }
}
foreach (var path in args)
{
    var data = File.ReadAllBytes(path);
    var version = BitConverter.ToUInt32(data, 4);
    var model = path.EndsWith(".yft");
    RpfManager.IsGen9 = version == (model ? 171u : 5u);
    if (model)
    {
        var file = new YftFile();
        file.Load(data);
        Collect(file.Fragment.Drawable?.ShaderGroup?.TextureDictionary, path);
        File.WriteAllText(path + ".xml", YftXml.GetXml(file));
    }
    else
    {
        var file = new YtdFile();
        file.Load(data);
        Collect(file.TextureDict, path);
    }
}
File.WriteAllText("textures.json", JsonSerializer.Serialize(textures));
File.WriteAllText("textureSources.json", JsonSerializer.Serialize(sources));
