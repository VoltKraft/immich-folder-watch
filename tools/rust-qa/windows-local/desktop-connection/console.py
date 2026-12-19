"""Inspect a disposable standard-user console and send a normal click or navigation key."""
import argparse
import json
import os
from pathlib import Path
import socket
import stat

from install import serial_records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch',type=Path)
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('snapshot')
    click = commands.add_parser('click')
    click.add_argument('x',type=int)
    click.add_argument('y',type=int)
    key = commands.add_parser('key')
    key.add_argument('keys',choices=('ctrl-alt-delete','alt-tab','esc','tab','shift-tab','ret','spc','left','right','up','down'))
    args = parser.parse_args()
    root = args.scratch.resolve(strict=True)
    state = root.stat()
    if (root.parent != Path('/tmp') or not root.name.startswith('ifw-de-') or state.st_uid != os.getuid()
            or stat.S_IMODE(state.st_mode) != 0o700):
        parser.error('Expected an owned disposable desktop directory.')
    ready = [json.loads(data) for phase,data in serial_records(root) if phase==b'READY']
    if (len(ready)!=1 or ready[0]['user'].lower()!='ifw-ui' or ready[0]['administrator']
            or not ready[0]['preparationMediumAbsent'] or not ready[0]['logonCleanup']):
        parser.error('The verified standard-account session has not started yet.')
    with socket.socket(socket.AF_UNIX) as channel:
        channel.settimeout(4)
        channel.connect(str(root/'console.sock'))
        with channel.makefile('rwb',buffering=0) as stream:
            def call(name, arguments=None):
                stream.write((json.dumps(dict(execute=name,arguments=arguments or {}))+'\n').encode())
                while line := stream.readline():
                    data = json.loads(line)
                    if 'error' in data:
                        raise RuntimeError(data['error'])
                    if 'return' in data:
                        return data['return']
                raise EOFError('QEMU closed its console socket.')
            assert 'QMP' in json.loads(stream.readline())
            call('qmp_capabilities')
            assert call('query-name') == {'name':'ifw-desktop-connection'}
            if args.action=='key':
                call('send-key',{'keys':[{'type':'qcode','data':k} for k in args.keys.split('-')]})
                return
            screenshot = root/'standard-console.ppm'
            call('screendump',{'filename':str(screenshot)})
            if args.action=='snapshot':
                print(screenshot)
                return
            with screenshot.open('rb') as ppm:
                if ppm.readline().strip()!=b'P6':
                    raise ValueError('Unexpected console screenshot format.')
                width,height = map(int,ppm.readline().split())
            if not (0 <= args.x < width and 0 <= args.y < height):
                parser.error('Click coordinates must be within the current captured desktop.')
            call('input-send-event',{'events':[{'type':'abs','data':{'axis':axis,'value':value*32767//max(1,size-1)}}
                                                for axis,value,size in [('x',args.x,width),('y',args.y,height)]]})
            for down in (True,False):
                call('input-send-event',{'events':[{'type':'btn','data':{'down':down,'button':'left'}}]})


if __name__ == '__main__':
    main()
