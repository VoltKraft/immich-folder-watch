// Fixed actions for a disposable Shell. No application or path is accepted from a caller.
import Gio from 'gi://Gio';
import Shell from 'gi://Shell';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const id = 'io.github.voltkraft.immich-folder-watch.desktop';
const xml = `<node><interface name="org.example.IfwGrid">
    <method name="Hide"/>
    <method name="Show"/>
    <method name="Inspect"><arg type="s" direction="out"/></method>
    <method name="Activate"/>
</interface></node>`;

function gridItem() {
    const grid = Main.overview._overview.controls.appDisplay;
    const items = grid.getAllItems().filter(item => item.id === id);
    if (items.length > 1)
        throw new Error('Duplicate application icons');
    return [grid, items[0]];
}

export default class GridObserver extends Extension {
    enable() {
        this._proxy = Gio.DBusExportedObject.wrapJSObject(xml, this);
        this._proxy.export(Gio.DBus.session, '/org/example/IfwGrid');
    }

    disable() {
        this._proxy.unexport();
        this._proxy = null;
    }

    Hide() {
        Main.overview.hide();
    }

    Show() {
        Main.overview.showApps();
    }

    Inspect() {
        const system = Shell.AppSystem.get_default();
        const app = system.lookup_app(id);
        const installed = system.get_installed().filter(info => info.get_id() === id);
        const [grid, icon] = gridItem();
        const windows = app?.get_windows() ?? [];
        return JSON.stringify({
            entries: installed.map(info => info.get_filename()),
            desktop: app?.get_app_info()?.get_filename() ?? null,
            overview: Main.overview.visible || Main.overview.animationInProgress,
            gridMapped: grid.mapped && !Main.overview.animationInProgress,
            icon: Boolean(icon),
            mapped: Boolean(icon?.mapped && icon.app === app),
            windows: windows.map(window => window.get_title()),
            stopped: !app || app.state === Shell.AppState.STOPPED,
        });
    }

    Activate() {
        const [, icon] = gridItem();
        if (!icon?.mapped || icon.app !== Shell.AppSystem.get_default().lookup_app(id) ||
            icon.app.state !== Shell.AppState.STOPPED)
            throw new Error('The installed app icon is not ready to launch');
        icon.activate(1);
    }
}
