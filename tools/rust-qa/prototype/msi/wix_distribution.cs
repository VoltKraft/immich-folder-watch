// Read metadata only. Neither Candle nor the isolated build is loaded as an assembly.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using System.Reflection.Metadata;
using System.Reflection.Metadata.Ecma335;
using System.Reflection.PortableExecutable;
using System.Security.Cryptography;
using System.Text;

var opcodes = typeof(OpCodes).GetFields(BindingFlags.Public | BindingFlags.Static)
    .Select(f => (OpCode)f.GetValue(null)).ToDictionary(op => (ushort)op.Value);

static string Digest(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));

static string TypeName(MetadataReader reader, EntityHandle handle)
{
    if (handle.Kind == HandleKind.TypeSpecification)
        return Convert.ToHexString(reader.GetBlobBytes(reader.GetTypeSpecification((TypeSpecificationHandle)handle).Signature));
    var type = reader.GetTypeReference((TypeReferenceHandle)handle);
    return reader.GetString(type.Namespace) + "." + reader.GetString(type.Name);
}

static string Operand(MetadataReader reader, EntityHandle handle)
{
    switch (handle.Kind)
    {
        case HandleKind.MemberReference:
            var member = reader.GetMemberReference((MemberReferenceHandle)handle);
            return TypeName(reader, member.Parent) + "." + reader.GetString(member.Name);
        case HandleKind.FieldDefinition:
            return reader.GetString(reader.GetFieldDefinition((FieldDefinitionHandle)handle).Name);
        case HandleKind.MethodSpecification:
            var spec = reader.GetMethodSpecification((MethodSpecificationHandle)handle);
            var method = reader.GetMethodDefinition((MethodDefinitionHandle)spec.Method);
            var arguments = reader.GetBlobReader(spec.Signature);
            // These five TryGetAttribute calls each take one class argument.
            if (arguments.ReadSignatureHeader().Kind != SignatureKind.MethodSpecification ||
                arguments.ReadCompressedInteger() != 1 || arguments.ReadSignatureTypeCode() != SignatureTypeCode.TypeHandle)
                throw new InvalidDataException("Unexpected generic call");
            var type = TypeName(reader, arguments.ReadTypeHandle());
            if (arguments.RemainingBytes != 0) throw new InvalidDataException("Extra arguments");
            return reader.GetString(method.Name) + "<" + type + ">";
        default:
            return TypeName(reader, handle);
    }
}

List<string> Trace(byte[] input)
{
    using var image = new PEReader(new MemoryStream(input, writable: false));
    var reader = image.GetMetadataReader();
    var type = reader.TypeDefinitions.Select(reader.GetTypeDefinition).Single(t =>
        reader.GetString(t.Name) == "WixDistribution" &&
        reader.GetString(t.Namespace) == "Microsoft.Tools.WindowsInstallerXml");
    var trace = new List<string>();
    foreach (var method in type.GetMethods().Select(reader.GetMethodDefinition))
    {
        var body = image.GetMethodBody(method.RelativeVirtualAddress);
        trace.Add(reader.GetString(method.Name) + " " + body.Size);
        var il = body.GetILReader();
        while (il.RemainingBytes > 0)
        {
            ushort code = il.ReadByte();
            if (code == 0xfe) code = (ushort)(0xfe00 | il.ReadByte());
            var op = opcodes[code];
            var arg = op.OperandType switch
            {
                OperandType.InlineNone => "",
                OperandType.ShortInlineBrTarget or OperandType.ShortInlineI or OperandType.ShortInlineVar =>
                    il.ReadByte().ToString(),
                OperandType.InlineBrTarget or OperandType.InlineI => il.ReadInt32().ToString(),
                OperandType.InlineString => reader.GetUserString(MetadataTokens.UserStringHandle(il.ReadInt32() & 0xffffff)),
                OperandType.InlineTok or OperandType.InlineMethod or OperandType.InlineType or OperandType.InlineField =>
                    Operand(reader, MetadataTokens.EntityHandle(il.ReadInt32())),
                _ => throw new InvalidDataException("Unexpected operand for " + op.Name)
            };
            trace.Add(op.Name + " " + arg);
        }
    }
    return trace;
}

var original = File.ReadAllBytes(args[0]);
if (Digest(original) != "37d76de9e12d1db940a40875170e6232f8665da543ba3f20790e13581c99d1db")
    throw new InvalidDataException("Different historical Candle");
var expected = Trace(original);
var actual = Trace(File.ReadAllBytes(args[1]));
if (!expected.SequenceEqual(actual) || !actual.Contains("call System.IO.File.Exists") ||
    !actual.Contains("ldstr wixver.dll"))
{
    Console.Error.WriteLine("Distribution trace differs");
    return 1;
}
Console.WriteLine($"{actual.Count} {Digest(Encoding.UTF8.GetBytes(String.Join("\n", actual)))}");
return 0;
