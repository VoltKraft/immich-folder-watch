"""Read the covering foreground after a refused installed WPF Quit on ARM64 Default."""
import ctypes as c
from ctypes import wintypes as w

from common import read, require
from reverse.evidence import QUIT_SOURCE
from reverse.foreground import verify_view
import quit_app_identity


def identity(hwnd, pid, tid):
    return dict(hwnd=hwnd, root=hwnd, pid=pid, rootPid=pid, tid=tid, rootTid=tid)


def refused_anchor(row, menu):
    root, primary, quit = row['root'], row['primary'], row['quit']
    require(menu.get('status') == 'incomplete' and menu.get('stage') == 'anchor-before'
            and menu.get('sourceSha256') == QUIT_SOURCE and menu.get('created') == primary['created']
            and menu.get('pid') == primary['pid'] == root['pid'] and menu.get('root') == root['hwnd']
            and menu.get('receiver') == quit['receiver'] and menu.get('tid') == root['tid'] == quit['tid'],
            'The original Quit helper did not stop at the first physical anchor for this WPF lifetime')
    anchor, diag = menu.get('anchor') or {}, menu.get('diagnostic') or {}
    require(anchor.get('dpiContext') == 'per-monitor-v2' and all(anchor.get(k) is None for k in
            ('after', 'cursor', 'physicalCursor')) and diag.get('root') == identity(**root),
            'The helper did not retain a physical refusal before cursor movement on the original WPF root')
    target = diag.get('foreground') or {}
    require(all(type(target.get(k)) is int and target[k] > 0 for k in ('hwnd', 'pid', 'tid'))
            and target == identity(target['hwnd'], target['pid'], target['tid']) and target['pid'] != root['pid']
            and anchor.get('before') == target and anchor.get('probes') == [target] * 16,
            'The sixteen physical hits did not all match one foreign foreground root and thread')
    rect, point = anchor['clientRect'], anchor['point']
    width, height = rect['right'] - rect['left'], rect['bottom'] - rect['top']
    require(min(width, height) >= 4 and point == dict(x=rect['left'] + width // 4, y=rect['top'] + height // 4),
            'The final physical point differs from the original client grid')
    return target, rect, point


def screen_client(desk, hwnd):
    rect = w.RECT()
    require(desk.client_rect(hwnd, c.byref(rect)), 'GetClientRect failed on the held WPF root')
    a, b = w.POINT(rect.left, rect.top), w.POINT(rect.right, rect.bottom)
    require(desk.to_screen(hwnd, c.byref(a)) and desk.to_screen(hwnd, c.byref(b)),
            'ClientToScreen failed on the held WPF root')
    return dict(left=a.x, top=a.y, right=b.x, bottom=b.y)


def witness(samples, target, rect, point):
    desk, root = samples.desk, samples.row['root']
    reason = samples.original_failure()
    if reason:
        raise ValueError(reason)
    require(desk.visible(root['hwnd']) and not desk.iconic(root['hwnd']), 'The original WPF root is hidden or minimized')
    for owner, label in ((root, 'WPF'), (target, 'foreground')):
        hwnd, pid = owner['hwnd'], w.DWORD()
        require(desk.owner(hwnd, c.byref(pid)) == owner['tid'] and pid.value == owner['pid'],
                f'The {label} process or thread no longer owns its recorded HWND')
        require(desk.ancestor(hwnd, 2) == hwnd, f'GetAncestor did not confirm the {label} HWND as its own root')
        session = desk.pid_session(pid.value)
        require(session == samples.session, f'The {label} process session {session} differs from WPF session {samples.session}')
    require(screen_client(desk, root['hwnd']) == rect, 'The WPF client moved since the physical refusal')
    at_point = desk.point_window(w.POINT(point['x'], point['y']))
    require(at_point == target['hwnd'], 'WindowFromPoint no longer returns the original covering HWND')
    foreground = desk.foreground()
    require(foreground == target['hwnd'], 'GetForegroundWindow no longer returns the original covering HWND')
    return dict(atPoint=at_point, foreground=foreground, session=samples.session)


def record(samples, path):
    result = samples.row['quitHit'] = dict(beginQpc=samples.api.clock(), status='unavailable')
    stage = 'original Quit receipt'
    try:
        target, rect, point = refused_anchor(samples.row, read(path))
        stage = 'DPI context'
        previous = samples.desk.awareness(-4)  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        require(previous, 'Could not select physical coordinates on the observer thread')
        try:
            stage = 'before the metadata read'
            result['before'] = witness(samples, target, rect, point)
            stage = 'metadata read'
            raw = samples.desk.window(target['hwnd'])
            require(raw and (raw['pid'], raw['tid']) == (target['pid'], target['tid']),
                    'The metadata read returned a different process or thread')
            stage = 'after the metadata read'
            result['after'] = witness(samples, target, rect, point)
            view = {'class': raw['class'], 'basename': raw['executable'], 'bounds': raw['rect'],
                    'desktop': 'Default', 'session': samples.session}
            verify_view(view, samples.session)
            if quit_app_identity.qualified(view):
                stage = 'held app host identity'
                try:
                    result['appIdentity'] = quit_app_identity.observe(samples, target, lambda: witness(samples, target, rect, point))
                except OSError as exc:
                    result['appIdentity'] = {'unavailable': 'Win32 query failed', 'win32Error': exc.winerror}
                except ValueError:
                    result['appIdentity'] = {'unavailable': 'Original process or physical witness changed'}
        finally:
            require(samples.desk.awareness(previous), 'Could not restore the observer thread DPI context')
        result.update(status='observed', foreground=view)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result.pop('appIdentity', None)
        result['reason'] = f'{stage}: {exc}'
    finally:
        result['endQpc'] = samples.api.clock()


def replay(row, menu):
    result = row['quitHit']
    require(row['quit']['issuedQpc'] <= result['beginQpc'] <= result['endQpc'] and
            result['status'] in ('observed', 'unavailable'), 'Unexpected post-refusal interval or status')
    if result['status'] == 'unavailable':
        require('foreground' not in result and 'appIdentity' not in result and isinstance(result.get('reason'), str) and result['reason'],
                'An unavailable physical foreground needs its failed prerequisite')
    else:
        target, _, _ = refused_anchor(row, menu)
        expected = dict(atPoint=target['hwnd'], foreground=target['hwnd'], session=row['defaultSession'])
        require(set(result) - {'appIdentity'} == {'status', 'beginQpc', 'endQpc', 'before', 'after', 'foreground'}
                and result['before'] == result['after'] == expected, 'The physical covering foreground changed')
        verify_view(result['foreground'], row['defaultSession'])
        if 'appIdentity' in result:
            app = result['appIdentity']
            require(quit_app_identity.qualified(result['foreground']), 'AppModel evidence belongs to another foreground')
            if 'unavailable' in app:
                require(app == {'unavailable': 'Original process or physical witness changed'}
                        or set(app) == {'unavailable', 'win32Error'} and app['unavailable'] == 'Win32 query failed'
                        and type(app['win32Error']) is int and app['win32Error'] > 0,
                        'Unverified app identity includes unexpected data')
            else:
                quit_app_identity.verify(app, target, expected)
    return result
