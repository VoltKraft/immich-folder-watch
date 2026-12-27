"""Read the ordinary application's native StatusNotifierItem on the test desktop's bus."""
from gi.repository import Gio, GLib


class Tooltip:
    def __init__(self, bus, pid):
        self.bus = bus
        dbus = 'org.freedesktop.DBus'
        service = bus.call_sync
        def daemon(method, argument=None):
            args = GLib.Variant('(s)', (argument,)) if argument else None
            return service(dbus, '/org/freedesktop/DBus', dbus, method, args, None,
                           Gio.DBusCallFlags.NONE, 2500, None).unpack()[0]
        names = [n for n in daemon('ListNames') if n.startswith('io.github.voltkraft.ImmichFolderWatch.Prototype.')]
        self.owner, = [daemon('GetNameOwner', n) for n in names if daemon('GetConnectionUnixProcessID', n) == pid]
        self.updates = 0
        self.signal = bus.signal_subscribe(self.owner, 'org.kde.StatusNotifierItem', 'NewToolTip',
                                          '/StatusNotifierItem', None, Gio.DBusSignalFlags.NONE, self.changed)

    def changed(self, connection, sender, path, interface, signal, parameters):
        assert sender == self.owner and parameters.unpack() == ()
        self.updates += 1

    def read(self):
        context = GLib.MainContext.default()
        while context.pending():
            context.iteration(False)
        args = GLib.Variant('(ss)', ('org.kde.StatusNotifierItem', 'ToolTip'))
        result = self.bus.call_sync(self.owner, '/StatusNotifierItem', 'org.freedesktop.DBus.Properties',
                                    'Get', args, None, Gio.DBusCallFlags.NONE, 2500, None)
        value = result.get_child_value(0).get_variant()
        assert value.get_type_string() == '(sa(iiay)ss)'
        _, _, title, description = value.unpack()
        assert title == 'Immich Folder Watch'
        return description.splitlines()

    def close(self):
        self.bus.signal_unsubscribe(self.signal)
