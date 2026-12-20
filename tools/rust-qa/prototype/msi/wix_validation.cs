// Linux-only observer for two temporary source builds. No MSI engine or product code runs.
using System;
using System.Linq;
using System.Reflection;
using WixToolset.Data.WindowsInstaller;

internal static class ValidationProbe
{
    // Use the binder's own row generator with the table names exported from the MSI.
    public static void Main(string[] names)
    {
        var definitions = new TableDefinitionCollection(WindowsInstallerTableDefinitions.All);
        var data = new WindowsInstallerData(null);
        foreach (var name in names)
            data.EnsureTable(definitions[name]);

        var type = Assembly.Load("WixToolset.Core.WindowsInstaller")
            .GetType("WixToolset.Core.WindowsInstaller.Bind.GenerateDatabaseCommand", true);
        var command = Activator.CreateInstance(type, null, null, null, null, data, null,
            definitions, null, false, false, false);
        type.GetMethod("AddValidationRows", BindingFlags.NonPublic | BindingFlags.Instance)
            .Invoke(command, null);
        foreach (var row in data.Tables["_Validation"].Rows)
            Console.WriteLine(string.Join("\t", Enumerable.Range(0, 10).Select(i => Convert.ToString(row[i]))));
    }
}
