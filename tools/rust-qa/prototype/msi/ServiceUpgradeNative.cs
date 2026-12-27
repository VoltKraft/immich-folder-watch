// Native probes for the disposable service upgrade trial (PowerShell 5.1).
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Win32.SafeHandles;

public static class ServiceUpgradeNative
{
    [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern SafeFileHandle CreateFile(string path, uint access, uint share,
        IntPtr security, uint disposition, uint flags, IntPtr template);
    [DllImport("kernel32", SetLastError = true)]
    private static extern bool GetFileInformationByHandleEx(SafeFileHandle h, int kind, [Out] byte[] result, uint size);
    [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern uint GetFinalPathNameByHandle(SafeFileHandle h, StringBuilder result, uint size, uint flags);
    [DllImport("shell32", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr CommandLineToArgvW(string command, out int count);
    [DllImport("kernel32")]
    private static extern IntPtr LocalFree(IntPtr memory);
    [DllImport("msi", CharSet = CharSet.Unicode)]
    private static extern uint MsiEnumRelatedProducts(string family, uint reserved, uint index, StringBuilder product);
    [DllImport("msi", CharSet = CharSet.Unicode)]
    private static extern uint MsiGetProductInfoEx(string product, string sid, uint context, string field, StringBuilder value, ref uint length);
    [DllImport("msi", CharSet = CharSet.Unicode)]
    private static extern int MsiGetComponentPathEx(string product, string component, string sid, uint context, StringBuilder path, ref uint length);
    [DllImport("msi", CharSet = CharSet.Unicode)]
    public static extern uint MsiInstallProduct(string msi, string properties);
    [DllImport("msi")]
    public static extern uint MsiSetInternalUI(uint level, IntPtr owner);
    [DllImport("msi", CharSet = CharSet.Unicode)]
    public static extern uint MsiEnableLog(uint mode, string path, uint attributes);

    private static byte[] Info(SafeFileHandle h, int kind, uint length)
    {
        byte[] bytes = new byte[length];
        if (!GetFileInformationByHandleEx(h, kind, bytes, length)) throw new Win32Exception();
        return bytes;
    }

    private static SafeFileHandle Open(string path, bool directory, uint share)
    {
        // Reject reparse points without first following them. Directories are kept
        // open without delete sharing until the protected pathname is no longer used.
        uint flags = 0x00200000u | (directory ? 0x02000000u : 0u);
        var h = CreateFile(path, directory ? 0x80u : 0x80000000u, share, IntPtr.Zero, 3, flags, IntPtr.Zero);
        if (h.IsInvalid) throw new Win32Exception();
        try {
            uint attrs = BitConverter.ToUInt32(Info(h, 9, 8), 0);
            if ((attrs & 0x400) != 0 || ((attrs & 0x10) != 0) != directory)
                throw new IOException("Unexpected reparse point or file kind.");
            if (!directory && BitConverter.ToUInt32(Info(h, 1, 24), 16) != 1)
                throw new IOException("A migration input must have a single link.");
            var actual = new StringBuilder(32768);
            uint n = GetFinalPathNameByHandle(h, actual, (uint)actual.Capacity, 0);
            var expected = @"\\?\" + Path.GetFullPath(path);
            if (n == 0 || n >= (uint)actual.Capacity || !String.Equals(actual.ToString(), expected, StringComparison.OrdinalIgnoreCase))
                throw new IOException("Unexpected physical pathname.");
            return h;
        } catch { h.Dispose(); throw; }
    }

    public static SafeFileHandle Directory(string path) { return Open(path, true, 3); }
    public static FileStream File(string path, bool executable)
    {
        // Registered .exe images allow rename/delete for MSI rollback and deny
        // new image reads; user data and the selected installer allow reads only.
        return new FileStream(Open(path, false, executable ? 4u : 1u), FileAccess.Read);
    }
    public static string[] Identity(FileStream file)
    {
        byte[] id = Info(file.SafeFileHandle, 18, 24);
        return new string[] {BitConverter.ToUInt64(id, 0).ToString("x16"), BitConverter.ToString(id, 8).Replace("-", "").ToLowerInvariant()};
    }
    public static string[] CommandArguments(string command)
    {
        int count;
        var argv = CommandLineToArgvW(command, out count);
        if (argv == IntPtr.Zero) throw new Win32Exception();
        try {
            var args = new string[count];
            for (int i = 0; i < count; ++i)
                args[i] = Marshal.PtrToStringUni(Marshal.ReadIntPtr(argv, i * IntPtr.Size));
            return args;
        } finally { LocalFree(argv); }
    }

    public static string[] Family(string family)
    {
        var found = new List<string>();
        for (uint i = 0; ; ++i) {
            var code = new StringBuilder(39);
            uint rc = MsiEnumRelatedProducts(family, 0, i, code);
            if (rc == 259) return found.ToArray();
            if (rc != 0) throw new Win32Exception((int)rc);
            found.Add(code.ToString());
        }
    }
    public static string Property(string product, string name)
    {
        var b = new StringBuilder(32768);
        uint n = (uint)b.Capacity;
        uint rc = MsiGetProductInfoEx(product, null, 4, name, b, ref n);
        if (rc != 0) throw new Win32Exception((int)rc);
        return b.ToString();
    }
    public static string Component(string product, string id)
    {
        var b = new StringBuilder(32768);
        uint n = (uint)b.Capacity;
        if (MsiGetComponentPathEx(product, id, null, 4, b, ref n) != 3)
            throw new IOException("The original per-machine component is unavailable.");
        return b.ToString();
    }
}
