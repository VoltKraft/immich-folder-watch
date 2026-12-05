using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

internal static class RegexCaseReference
{
    private const RegexOptions Options = RegexOptions.CultureInvariant | RegexOptions.IgnoreCase;

    public static void Main(string[] args)
    {
        using var profile = JsonDocument.Parse(File.ReadAllBytes(args.Single()));
        var units = Enumerable.Range(0, char.MaxValue + 1).ToArray();
        var lower = (int[])units.Clone();
        foreach (var row in profile.RootElement.GetProperty("lower").EnumerateArray())
        {
            var original = row[0].GetInt32();
            if (original <= char.MaxValue)
                lower[original] = checked((char)row[1].GetInt32());
        }

        var sameClassMatches = 0;
        foreach (var group in units.GroupBy(unit => lower[unit]).Where(group => group.Count() > 1))
        {
            foreach (var member in group)
            {
                var literal = new Regex(@"\A" + EscapeUnit(member) + @"\z", Options);
                foreach (var other in group)
                {
                    if (!literal.IsMatch(((char)other).ToString()))
                        throw new InvalidDataException($"Missing regex equivalence {member:X4}/{other:X4}");
                    sameClassMatches++;
                }
            }
        }

        // Distinct lowercase representatives differ in at least one bit. A
        // spurious equivalence would therefore expand one of these classes.
        for (var bit = 0; bit < 16; bit++)
        {
            var mask = 1 << bit;
            var pattern = new StringBuilder(@"\A[");
            for (var unit = 0; unit <= char.MaxValue; unit++)
            {
                if ((lower[unit] & mask) == 0)
                    continue;
                var first = unit;
                while (unit < char.MaxValue && (lower[unit + 1] & mask) != 0)
                    unit++;
                pattern.Append(EscapeUnit(first));
                if (unit != first)
                    pattern.Append('-').Append(EscapeUnit(unit));
            }
            var classProbe = new Regex(pattern.Append(@"]\z").ToString(), Options);
            foreach (var unit in units)
            {
                if (classProbe.IsMatch(((char)unit).ToString()) != ((lower[unit] & mask) != 0))
                    throw new InvalidDataException($"Unexpected regex equivalence for {unit:X4} in bit {bit}");
            }
        }
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            codeUnits = units.Length,
            canonicalBits = 16,
            aggregateMatches = 16 * units.Length,
            sameClassMatches,
            regexAssembly = typeof(Regex).Assembly.GetName().Version!.ToString()
        }));
    }

    private static string EscapeUnit(int value) => @"\u" + value.ToString("X4", CultureInfo.InvariantCulture);
}
