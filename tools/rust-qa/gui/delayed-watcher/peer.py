"""Own the SNI name before exporting its real method on the private session bus."""
import os

from gi.repository import Gio, GLib

WATCHER = "org.kde.StatusNotifierWatcher"
CONTROL = "org.example.IfwDelayedWatcher"
APP = "org.example.IfwGuiProbe"
DBUS = "org.freedesktop.DBus"
ITEM = "org.kde.StatusNotifierItem"
MENU = "com.canonical.dbusmenu"

if os.environ.get("DBUS_SESSION_BUS_ADDRESS") != "unix:path=/tmp/session-bus":
    raise RuntimeError("The delayed watcher requires the private fixture bus")

bus = Gio.bus_get_sync(Gio.BusType.SESSION)
description = Gio.DBusNodeInfo.new_for_xml(f"""
<node><interface name="{WATCHER}">
<method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method>
</interface><interface name="{CONTROL}">
<method name="Export"/><method name="Open"/><method name="Quit"/>
</interface></node>""")
registered = None


def call(dest, path, interface, method, args):
    return bus.call_sync(dest, path, interface, method, args, None,
                         Gio.DBusCallFlags.NO_AUTO_START, 3000, None).unpack()


def handle(connection, sender, path, interface, method, args, invocation):
    global registered
    try:
        if interface == WATCHER:
            service, = args.unpack()
            owner, = call(DBUS, "/org/freedesktop/DBus", DBUS, "GetNameOwner", GLib.Variant("(s)", (APP,)))
            if service != APP or owner != sender:
                raise ValueError("The item does not belong to the registering application")
            registered = sender
            print("REGISTERED", service, sender, flush=True)
        elif method == "Export":
            bus.register_object("/StatusNotifierWatcher", description.interfaces[0], handle, None, None)
            print("EXPORTED", bus.get_unique_name(), flush=True)
        else:
            if registered is None:
                raise ValueError("No registered tray item")
            menu_path, = call(registered, "/StatusNotifierItem", DBUS + ".Properties", "Get",
                              GLib.Variant("(ss)", (ITEM, "Menu")))
            _, (_, _, entries) = call(registered, menu_path, MENU, "GetLayout",
                                      GLib.Variant("(iias)", (0, 1, ["label"])))
            label = {"Open": "Open GUI", "Quit": "Quit"}[method]
            entry, = [idx for idx, properties, _ in entries if properties["label"] == label]
            call(registered, menu_path, MENU, "Event",
                 GLib.Variant("(isvu)", (entry, "clicked", GLib.Variant("s", ""), 0)))
            print("CLICKED", entry, label, registered, flush=True)
        invocation.return_value(None)
    except (GLib.Error, ValueError, KeyError) as error:
        invocation.return_dbus_error(CONTROL + ".Failed", str(error))


bus.register_object("/Observer", description.interfaces[1], handle, None, None)
result, = call(DBUS, "/org/freedesktop/DBus", DBUS, "RequestName", GLib.Variant("(su)", (WATCHER, 4)))
if result != 1:
    raise RuntimeError("Expected the vacant private watcher name")
print("OWNED", bus.get_unique_name(), flush=True)
GLib.MainLoop().run()
