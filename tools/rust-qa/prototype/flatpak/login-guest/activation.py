"""Observe one trayless Wayland editor across Close and a normal second launch."""


def primary(name):
    from gi.repository import Gio, GLib

    bus = Gio.bus_get_sync(Gio.BusType.SESSION)

    def query(method, target):
        result, = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                                method, GLib.Variant("(s)", (target,)), None,
                                Gio.DBusCallFlags.NONE, 3000, None).unpack()
        return result

    # Stock Workstation has no StatusNotifier watcher. The editor deliberately
    # shows its initial window when tray registration is unavailable.
    assert query("NameHasOwner", "org.kde.StatusNotifierWatcher") is False
    owner = query("GetNameOwner", name)
    assert owner.startswith(":")
    return owner


def surface(login):
    """Return a product AT-SPI address, False for no frame, or None while unsettled."""
    atspi = login.Atspi
    try:
        context = login.GLib.MainContext.default()
        while context.pending():
            context.iteration(False)
        desktop = atspi.get_desktop(0)
        desktop.clear_cache()
        matches = []
        count = desktop.get_child_count()
        if count <= 0:
            return None
        for index in range(count):
            app = desktop.get_child_at_index(index)
            if app is None:
                return None
            app.clear_cache()
            if app.get_name() == login.PROGRAM:
                assert app.get_role() == atspi.Role.APPLICATION and app.app.bus_name
                matches.append(app)
        if not matches:
            return False
        assert len(matches) == 1
        app, = matches
        children = app.get_child_count()
        if children == 0:
            return False
        if children != 1:
            return None
        frame = app.get_child_at_index(0)
        if not frame:
            return None
        frame.clear_cache()
        if frame.get_role() != atspi.Role.FRAME or frame.app.bus_name != app.app.bus_name:
            return None
        states = frame.get_state_set()
        rect = atspi.Component.get_extents(frame, atspi.CoordType.WINDOW)
        if (states.contains(atspi.StateType.VISIBLE) and states.contains(atspi.StateType.SHOWING)
                and rect.width > 0 and rect.height > 0):
            return app.app.bus_name
    except login.GLib.Error:
        return None


def visible(login, revision):
    application = login.wait_for(lambda: surface(login), 15, "No visible editor frame")
    title = f"Rust prototype version: 0.0.0 ({revision[:12]})"
    label = login.control(title, ("label",), application=application)
    assert label.app.bus_name == application and label.get_name() == title
    assert surface(login) == application
    return application


def settings(login, application):
    button = login.control("Settings", login.TABS, application=application)
    assert button.app.bus_name == application and login.Atspi.Action.do_action(button, 0)

    def checked():
        option = login.control(login.LABEL, ("check box",), application=application)
        assert option.app.bus_name == application
        return option.get_state_set().contains(login.Atspi.StateType.CHECKED)

    login.wait_for(checked, 12, "Login setting is not checked")
    assert surface(login) == application


def reopen(login, trial, profile, build, owner):
    name = owner["name"]
    elected = primary(name)
    visible(login, build["revision"])
    login.send(name, "close")
    login.wait_for(lambda: surface(login) is False, 12, "The original frame did not retire")
    assert login.images(profile, build, set(), None) == owner
    assert primary(name) == elected and surface(login) is False

    # Only the ordinary launcher can recreate the retired window here.
    trial.command(["flatpak", "run", "--user", trial.REF])
    application = visible(login, build["revision"])
    settings(login, application)
    assert login.images(profile, build, set(), None) == owner and primary(name) == elected
    return dict(tray=False, visibleAtLogin=True, hiddenBeforeLaunch=True, visibleAfterLaunch=True,
                revision=build["revision"][:12], settingsChecked=True, sameBusOwner=True, sameHiddenPair=True)
