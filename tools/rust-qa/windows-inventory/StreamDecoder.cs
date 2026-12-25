// Offline x64 Kernel-File ETL reader for the streaming product inventory.
// The original PID-bound controller owns the session. This program only opens its closed ETL.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

internal sealed class StreamDecoder
{
    const int Directories = 100, Files = 1000, Total = Directories * Files;
    const uint NoMoreFiles = 0x80000006;
    readonly long[] stamps = new long[2 * Total];
    readonly long[] opened = new long[2 * Directories], closed = new long[2 * Directories];
    readonly int[] passes = new int[Directories];
    readonly int[] counts = new int[2 * Directories];
    readonly Dictionary<long, Operation> handles = new Dictionary<long, Operation>();
    readonly Dictionary<long, Operation> pending = new Dictionary<long, Operation>();
    long starts, ends, activeDirectory;
    int completed;

    sealed class Operation
    {
        internal int Id, Dir, File, Slot;
        internal long Object, Start;
        internal bool Identified;
    }

    static void Require(bool ok, string error)
    {
        if (!ok) throw new InvalidDataException(error);
    }

    void Start(int id, long at, long irp, long obj, int dir, int file)
    {
        Require(at > 0 && irp != 0 && obj != 0 && !pending.ContainsKey(irp)
                && pending.Count < 16384 && handles.Count < 16384, "Ambiguous pending operation");
        pending.Add(irp, new Operation { Id = id, Object = obj, Start = at, Dir = dir, File = file });
    }

    void End(long irp, long at, uint status)
    {
        ++ends;
        Operation op;
        if (!pending.TryGetValue(irp, out op)) return; // unrelated kernel I/O
        pending.Remove(irp);
        Require(at >= op.Start, "Non-monotonic operation");
        int dir = op.Dir;
        if (op.Id == 12) {
            Require(status == 0, "Failed create");
            if (op.File >= 0)
                Require(activeDirectory != 0 && handles[activeDirectory].Dir == dir,
                        "File opened outside the active enumeration");
            handles.Add(op.Object, op);
            return;
        }
        Operation handle;
        Require(handles.TryGetValue(op.Object, out handle) && handle.Dir == dir && handle.File == op.File,
                "Unmatched object or path");
        if (op.Id == 20) {
            if (status == 0) {
                if (activeDirectory == 0) {
                    int pass = passes[dir];
                    Require(pass == completed / Directories && pass < 2, "Overlapping or repeated pass");
                    handle.Slot = pass * Directories + dir;
                    opened[handle.Slot] = at;
                    activeDirectory = op.Object;
                }
                Require(activeDirectory == op.Object, "Overlapping directory cursors");
            } else {
                Require(status == NoMoreFiles && activeDirectory == op.Object && counts[handle.Slot] == Files
                        && at > opened[handle.Slot], "Incomplete directory, missing files or failed query");
                closed[handle.Slot] = at;
                ++passes[dir];
                ++completed;
                activeDirectory = 0;
            }
            return;
        }
        Require(op.Id == 22 && status == 0, "File identity query failed");
        if (handle.Identified) return; // Further queries on the same live lease are not another file.
        Require(activeDirectory != 0 && handles[activeDirectory].Dir == dir, "Identity outside directory");
        int slot = handles[activeDirectory].Slot;
        int index = slot * Files + op.File;
        Require(stamps[index] == 0 && opened[slot] <= handle.Start, "Duplicate file or invalid lease ordering");
        stamps[index] = at;
        ++counts[slot];
        handle.Identified = true;
    }

    void Finish()
    {
        Require(pending.Count == 0 && activeDirectory == 0 && completed == 2 * Directories,
                "Missing completions, end of directory or second pass");
        Require(starts >= 2 * Total && ends >= 2 * Total, "Incomplete trace counts");
        for (int i = 0; i < stamps.Length; i++)
            Require(opened[i / Files] > 0 && stamps[i] >= opened[i / Files] && stamps[i] <= closed[i / Files],
                    "Unverified file lease");
    }

    void Emit(int pid)
    {
        Finish();
        Console.WriteLine("READY {0} rust", pid);
        Console.WriteLine("COUNTS {0} {1} 0 0 0 0 0 0", starts, ends);
        for (int pass = 0; pass < 2; pass++) {
            for (int dir = 0; dir < Directories; dir++) {
                int slot = pass * Directories + dir;
                Console.WriteLine("D {0} {1} {2} {3}", pass, dir, opened[slot], counts[slot]);
                Console.WriteLine("E {0} {1} {2}", pass, dir, closed[slot]);
            }
            Array.Sort(stamps, pass * Total, Total);
            for (int i = pass * Total; i < (pass+1) * Total; i += 32)
                Console.WriteLine("B {0} {1} {2} 32", pass, stamps[i], stamps[i+31]);
        }
        Console.WriteLine("COMPLETE");
    }

    // x64 EVENT_RECORD points to an EVENT_HEADER, ETW_BUFFER_CONTEXT and payload descriptors.
    // Each event ID/version resolves its installed TDH layout separately, like file-observer.cpp.
    sealed class Layout
    {
        internal int Irp = -1, Object = -1, Options = -1, Info = -1, Status = -1, Name = -1;
    }
    readonly Dictionary<int, Layout> layouts = new Dictionary<int, Layout>();
    static readonly Guid Provider = new Guid("edd08927-9cc4-4e65-b970-c2560fb5c289");
    int owner;
    string[] roots;
    Exception error;

    [DllImport("tdh.dll")]
    static extern uint TdhGetEventInformation(IntPtr record, uint count, IntPtr context, IntPtr info, ref int size);

    static Layout Schema(IntPtr record)
    {
        int size = 0;
        Require(TdhGetEventInformation(record, 0, IntPtr.Zero, IntPtr.Zero, ref size) == 122
                && size >= 112 && size <= 262144, "Missing TDH metadata");
        IntPtr info = Marshal.AllocHGlobal(size);
        try {
            Require(TdhGetEventInformation(record, 0, IntPtr.Zero, info, ref size) == 0, "Unreadable TDH metadata");
            var layout = new Layout();
            int offset = 0, count = Marshal.ReadInt32(info, 104);
            Require(count > 0 && count <= (size - 112) / 24, "Invalid TDH field count");
            for (int i = 0; i < count; ++i) {
                int p = 112 + i * 24;
                if ((Marshal.ReadInt32(info, p) & 7) != 0 || Marshal.ReadInt16(info, p + 16) != 1) break;
                int name = Marshal.ReadInt32(info, p + 4), type = Marshal.ReadInt16(info, p + 8);
                Require(name > 0 && name < size - 1, "Invalid TDH name offset");
                string text = Marshal.PtrToStringUni(info + name, (size - name) / 2).Split('\0')[0];
                if (type == 1) {
                    if (text == "FileName" || text == "OpenPath") layout.Name = offset;
                    break;
                }
                bool word = type == 7 || type == 8 || type == 20;
                if (type == 16 && text == "Irp") layout.Irp = offset;
                if (type == 16 && text == "FileObject") layout.Object = offset;
                if (word && text == "CreateOptions") layout.Options = offset;
                if (word && text == "InfoClass") layout.Info = offset;
                if (word && (text == "Status" || text == "NtStatus")) layout.Status = offset;
                if (type == 16 || type == 9 || type == 10 || type == 21) offset += 8;
                else if (word) offset += 4;
                else break;
            }
            return layout;
        } finally { Marshal.FreeHGlobal(info); }
    }

    static int Field(int offset, int width, int length)
    {
        Require(offset >= 0 && offset <= length - width, "Missing or truncated ETW field");
        return offset;
    }

    bool PathIndex(IntPtr data, int length, int offset, out int dir, out int file)
    {
        dir = file = -1;
        Field(offset, 2, length);
        string path = Marshal.PtrToStringUni(data + offset, (length - offset) / 2);
        int end = path.IndexOf('\0');
        if (end < 0) return false;
        path = path.Substring(0, end).TrimEnd('\\');
        foreach (string root in roots) {
            if (!path.StartsWith(root, StringComparison.OrdinalIgnoreCase)) continue;
            string child = path.Substring(root.Length);
            if ((child.Length != 5 && child.Length != 15) || child[0] != 'd'
                    || !int.TryParse(child.Substring(1, 4), NumberStyles.None, CultureInfo.InvariantCulture, out dir)
                    || dir >= Directories) return false;
            if (child.Length == 5) return true;
            return child[5] == '\\' && child[6] == 'f'
                && int.TryParse(child.Substring(7, 4), NumberStyles.None, CultureInfo.InvariantCulture, out file)
                && file < Files && child.EndsWith(".jpg", StringComparison.OrdinalIgnoreCase);
        }
        return false;
    }

    void Record(IntPtr record)
    {
        if (error != null) return;
        try {
            if (Marshal.ReadInt32(record, 12) != owner ||
                    (Guid)Marshal.PtrToStructure(record + 24, typeof(Guid)) != Provider) return;
            Require((Marshal.ReadInt16(record, 4) & 0x20) == 0, "Unexpected 32-bit event");
            int id = Marshal.ReadInt16(record, 40);
            int key = id | Marshal.ReadByte(record, 42) << 16;
            Layout f;
            if (!layouts.TryGetValue(key, out f)) layouts[key] = f = Schema(record);
            long at = Marshal.ReadInt64(record, 16);
            int length = (ushort)Marshal.ReadInt16(record, 86);
            IntPtr data = Marshal.ReadIntPtr(record, 96);
            long irp = Marshal.ReadInt64(data, Field(f.Irp, 8, length));
            if (id == 24) {
                if (!pending.ContainsKey(irp)) { ++ends; return; }
                End(irp, at, (uint)Marshal.ReadInt32(data, Field(f.Status, 4, length)));
                return;
            }
            long obj = Marshal.ReadInt64(data, Field(f.Object, 8, length));
            if (obj == 0) return;
            if (id == 13 || id == 14) {
                Require(activeDirectory != obj, "Enumeration handle closed early");
                handles.Remove(obj);
                return;
            }
            Require(!pending.ContainsKey(irp), "Reused outstanding IRP");
            int dir, file;
            if (id == 12) {
                ++starts;
                Require(activeDirectory != obj, "Enumeration handle reused early");
                handles.Remove(obj);
                int options = Marshal.ReadInt32(data, Field(f.Options, 4, length));
                if (!PathIndex(data, length, f.Name, out dir, out file)) return;
                if ((options & (file < 0 ? 1 : 0x40)) == 0) return;
            } else {
                Operation handle;
                if (!handles.TryGetValue(obj, out handle)) return;
                dir = handle.Dir;
                file = handle.File;
                if (id == 20 && file >= 0) return;
                if (id == 22 && (file < 0 || Marshal.ReadInt32(data, Field(f.Info, 4, length)) != 59)) return;
                Require(id == 20 || id == 22, "Unexpected provider event");
            }
            Start(id, at, irp, obj, dir, file);
        } catch (Exception ex) { error = ex; }
    }

    [UnmanagedFunctionPointer(CallingConvention.Winapi)]
    delegate void Callback(IntPtr record);

    [DllImport("advapi32.dll", ExactSpelling = true, SetLastError = true)]
    static extern ulong OpenTraceW(IntPtr log);
    [DllImport("advapi32.dll")]
    static extern uint ProcessTrace(ref ulong trace, int count, IntPtr begin, IntPtr end);
    [DllImport("advapi32.dll")]
    static extern uint CloseTrace(ulong trace);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    static extern uint QueryDosDevice(string drive, StringBuilder target, int length);

    void Decode(string etl, string media)
    {
        var buffer = new StringBuilder(1024);
        Require(QueryDosDevice(media.Substring(0, 2), buffer, buffer.Capacity) != 0, "Missing NTFS volume name");
        roots = new [] { media + "\\", buffer + media.Substring(2) + "\\", "\\??\\" + media + "\\", "\\\\?\\" + media + "\\" };
        // EVENT_TRACE_LOGFILEW (x64) contains EVENT_TRACE at +32, TRACE_LOGFILE_HEADER at +120.
        Callback callback = Record;
        IntPtr filename = Marshal.StringToHGlobalUni(etl), log = Marshal.AllocHGlobal(448);
        try {
            Marshal.Copy(new byte[448], 0, log, 448);
            Marshal.WriteIntPtr(log, filename);
            Marshal.WriteInt32(log, 28, 0x10001000); // PROCESS_TRACE_MODE_EVENT_RECORD | RAW_TIMESTAMP
            Marshal.WriteIntPtr(log, 424, Marshal.GetFunctionPointerForDelegate(callback));
            ulong trace = OpenTraceW(log);
            Require(trace != ulong.MaxValue, "OpenTraceW failed: " + Marshal.GetLastWin32Error());
            try {
                Require(Marshal.ReadInt32(log, 164) == 8 && Marshal.ReadInt32(log, 168) == 0
                        && Marshal.ReadInt32(log, 396) == 0, "Unexpected ETL header or loss");
                uint status = ProcessTrace(ref trace, 1, IntPtr.Zero, IntPtr.Zero);
                Require(status == 0 && Marshal.ReadInt32(log, 416) == 0, "ProcessTrace failed or lost events: " + status);
                if (error != null) throw error;
            } finally { CloseTrace(trace); }
        } finally {
            GC.KeepAlive(callback);
            Marshal.FreeHGlobal(log);
            Marshal.FreeHGlobal(filename);
        }
    }

    // Exercise the same x64 callback path with known metadata offsets and emulated
    // EVENT_RECORD buffers. No ETW provider or real fixture directory is needed.
    static void SyntheticRecords()
    {
        var r = new StreamDecoder { owner = 23, roots = new [] { @"C:\files\" } };
        var fields = new Layout { Irp = 0, Object = 8, Options = 16, Status = 16, Info = 16, Name = 20 };
        foreach (int id in new [] { 12, 20, 22, 24 }) r.layouts[id] = fields;
        IntPtr record = Marshal.AllocHGlobal(112), data = Marshal.AllocHGlobal(128);
        try {
            Marshal.Copy(new byte[112], 0, record, 112);
            Marshal.Copy(new byte[128], 0, data, 128);
            Marshal.WriteInt32(record, 12, r.owner);
            Marshal.Copy(Provider.ToByteArray(), 0, record + 24, 16);
            Marshal.WriteInt16(record, 86, 128);
            Marshal.WriteIntPtr(record, 96, data);
            Marshal.WriteInt64(data, 0, 100);
            long tick = 0;
            Action<short, long, int, string> submit = delegate(short id, long obj, int value, string path) {
                byte[] name = Encoding.Unicode.GetBytes(path + "\0");
                Marshal.Copy(name, 0, data + 20, name.Length);
                Marshal.WriteInt64(data, 8, obj);
                Marshal.WriteInt32(data, 16, value);
                Marshal.WriteInt16(record, 40, id);
                Marshal.WriteInt64(record, 16, ++tick);
                r.Record(record);
                Marshal.WriteInt16(record, 40, 24);
                Marshal.WriteInt64(record, 16, ++tick);
                Marshal.WriteInt32(data, 16, 0);
                r.Record(record);
                if (r.error != null) throw r.error;
            };
            submit(12, 1, 1, @"C:\files\d0000");
            submit(20, 1, 0, "");
            submit(12, 2, 0, @"C:\files\d0000\f0000.jpg"); // metadata-only open
            submit(22, 2, 59, "");
            submit(12, 3, 0x40, @"C:\files\d0000\f0000.jpg");
            submit(22, 3, 4, ""); // basic information does not certify identity
            Require(r.counts[0] == 0, "Ineligible open counted");
            submit(22, 3, 59, "");
            Require(r.counts[0] == 1 && r.stamps[0] == tick, "Expected one completed identity");
        } finally {
            Marshal.FreeHGlobal(record);
            Marshal.FreeHGlobal(data);
        }
    }

    static void SelfTest()
    {
        SyntheticRecords();
        // A streaming directory interleaves successful data batches and file leases before EOF.
        // A separate lease for the same path must fail even though repeated queries on one are allowed.
        foreach (string fault in new [] { "early", "failed", "duplicate", "missing", "overlap", "pending", "" }) {
            var r = new StreamDecoder();
            long tick = 1;
            Action<int, long, int, int, uint> op = delegate(int id, long obj, int dir, int file, uint status) {
                if (id == 12) { ++r.starts; r.handles.Remove(obj); }
                r.Start(id, ++tick, 1, obj, dir, file);
                r.End(1, ++tick, status);
            };
            try {
                if (fault == "early") op(12, 2, 0, 0, 0);
                for (int pass = 0; pass < 2; pass++) {
                    for (int dir = 0; dir < Directories; dir++) {
                        op(12, 1, dir, -1, 0);
                        for (int file = 0; file < Files; file++) {
                            if (file % 300 == 0) op(20, 1, dir, -1, 0);
                            if (fault == "missing" && file == 42) continue;
                            int index = fault == "duplicate" && file == 42 ? 41 : file;
                            op(12, 2, dir, index, 0);
                            op(22, 2, dir, index, fault == "failed" ? 1U : 0U);
                            op(22, 2, dir, index, 0);
                        }
                        op(20, 1, dir, -1, NoMoreFiles);
                        if (fault == "overlap") dir = -1;
                    }
                }
                if (fault == "pending") r.Start(12, ++tick, 1, 3, 0, -1);
                if (fault == "") r.Emit(23);
                else r.Finish();
            } catch (InvalidDataException) {
                if (fault == "") throw;
                continue;
            }
            Require(fault == "", "Negative fixture was accepted: " + fault);
        }
    }

    static int Main(string[] args)
    {
        var reader = new StreamDecoder();
        try {
            Require(IntPtr.Size == 8, "Requires x64");
            if (args.Length == 1 && args[0] == "--selftest") {
                SelfTest();
                return 0;
            }
            Require(args.Length == 3 && int.TryParse(args[0], out reader.owner) && reader.owner > 0, "Expected PID ETL MEDIA");
            reader.Decode(args[1], args[2]);
            reader.Emit(reader.owner);
            return 0;
        } catch (Exception ex) {
            Console.Error.WriteLine("{0}: {1}, creates={2}, ends={3}, completed={4}, pending={5}",
                ex.GetType().Name, ex.Message, reader.starts, reader.ends, reader.completed, reader.pending.Count);
            return 1;
        }
    }
}
