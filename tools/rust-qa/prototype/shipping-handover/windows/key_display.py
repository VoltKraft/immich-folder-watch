"""Check key presentation using three generated values on the disposable NTFS console."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import secrets
import subprocess

HERE = Path(__file__).resolve().parent


def observe_editor(app, gui, profile, case, phase, run_ps, expected='', replacement=''):
    script = (runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_INPUT']
              + (HERE / 'launch_controls.ps1').read_text('ascii')
              + (HERE / 'key_display.ps1').read_text('ascii'))
    env = dict(os.environ, IFW_KEY_PHASE=phase, IFW_KEY_CASE=case, IFW_TEST_GUI=str(gui),
               IFW_TEST_PROFILE=str(profile), IFW_TEST_PID=str(app.pid), IFW_EXPECTED_TEST_KEY=expected,
               IFW_DRAFT_TEST_KEY=replacement)
    try:
        result = run_ps(script, env=env, timeout=160)
    except RuntimeError as error:
        if any(value and value in str(error) for value in (expected, replacement)):
            raise RuntimeError('The UI observer returned an unsafe diagnostic') from None
        raise
    assert result and all(value is True for value in result.values()), phase
    return result


def guest_trial(work, profile, url, case, run_ps, describe):
    gui = work / 'immich-folder-watch.exe'
    worker = work / 'immich-folder-watch-worker.exe'
    keys = [secrets.token_hex(16) for _ in range(3)]
    assert len(set(keys)) == len(keys)
    details = {}
    config = profile / 'active/config.yaml'

    def check_redaction(data):
        if any(value.encode() in data for value in keys):
            raise AssertionError('The ordinary status or activity included a synthetic key')

    def private_description():
        state = describe()
        check_redaction(json.dumps(state).encode())
        return state

    def save(key):
        draft = private_description()
        draft.update(serverUrl=url, allowInsecureHttp=True, apiKey=key)
        result = subprocess.run([worker, '--profile', profile, 'save'], input=json.dumps(draft), capture_output=True,
                                encoding='utf-8', check=True, timeout=20)
        check_redaction((result.stdout + result.stderr).encode())
        return json.loads(result.stdout)['revision']

    def open_editor():
        return subprocess.Popen([gui, '--profile', profile], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def step(phase, expected='', replacement=''):
        details[phase] = observe_editor(app, gui, profile, case, phase, run_ps, expected, replacement)

    def close_editor():
        assert app.wait(timeout=12) == 0

    initial = save(keys[0])
    app = open_editor()
    try:
        if case == 'control':
            step('control', keys[0], keys[1])
            close_editor()
        else:
            step('saved', keys[0])
            step('navigation', keys[0])
            step('discard', keys[0], keys[1])
            close_editor()
            assert hashlib.sha256(config.read_bytes()).hexdigest() == initial
            app = open_editor()
            step('persist', keys[0], keys[1])
            close_editor()
            updated = private_description()
            assert initial != updated['revision'] and updated['hasApiKey']
            app = open_editor()
            step('reopened', keys[1])
            external = save(keys[2])
            assert external != updated['revision']
            step('stale', keys[2])
            close_editor()
            assert hashlib.sha256(config.read_bytes()).hexdigest() == external
    finally:
        if app.poll() is None:
            app.kill()
            app.wait(timeout=10)
    final = private_description()
    for activity in (profile / 'active/activity').glob('*.log'):
        check_redaction(activity.read_bytes())
    return dict(keyDisplay=case, checks=details, ordinaryOutputRedacted=True,
                initialConfigSha256=initial, finalConfigSha256=final['revision'])
