"""Supply two isolated TAP file descriptors and distinct IPv6 Immich test peers."""
import argparse
from contextlib import ExitStack, contextmanager
import fcntl
import json
import os
from pathlib import Path
import runpy
import socket
import struct
import subprocess
import sys
import threading
from http.client import HTTPResponse
from http.server import ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
FLOW = runpy.run_path(str(HERE.parents[1] / 'prototype/worker_flow.py'))
ADDRESS, PORT = 'fe80::a', 28473
MACS = ('52:54:00:98:76:01', '52:54:00:98:76:02')


def run_peer(control_fd, number, parent_namespace):
    namespace = os.readlink('/proc/self/ns/net')
    if namespace == parent_namespace or socket.if_nameindex() != [(1, 'lo')]:
        raise RuntimeError('Each test peer requires a new empty network namespace.')
    with socket.socket(fileno=control_fd) as control, open('/dev/net/tun', 'r+b', buffering=0) as tap:
        interface = 'ifwpeer' + str(number)
        fcntl.ioctl(tap, 0x400454ca, struct.pack('16sH22x', interface.encode(), 0x1002))
        subprocess.run(['ip', 'link', 'set', 'lo', 'up'], check=True)
        subprocess.run(['ip', 'link', 'set', interface, 'up'], check=True)
        subprocess.run(['ip', '-6', 'addr', 'add', ADDRESS+'/64', 'dev', interface, 'nodad'], check=True)
        assert [n for _, n in socket.if_nameindex()] == ['lo', interface]
        for family in ('-4', '-6'):
            assert json.loads(subprocess.check_output(['ip', '-j', family, 'route', 'list', 'default'])) == []

        class Server(ThreadingHTTPServer):
            address_family = socket.AF_INET6

        class Peer(FLOW['Peer']):
            def do_GET(self):
                if self.path == '/ifw-qa/count':
                    return super().respond(200, dict(peer=number, **self.server.counts))
                return super().do_GET()

            def respond(self, code, body):
                with self.server.lock:
                    self.server.counts['apiRequests'] += 1
                    if self.headers.get('x-api-key') == FLOW['KEY']:
                        self.server.counts['authenticatedRequests'] += 1
                return super().respond(code, body)

        with Server((ADDRESS, PORT, 0, socket.if_nametoindex(interface)), Peer) as server:
            server.counts = dict(apiRequests=0, authenticatedRequests=0)
            server.lock = threading.Lock()
            server.uploads, server.rejected_key_requests = [], 0
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as local:
                    local.settimeout(3)
                    local.connect(server.server_address)
                    local.sendall(b'GET /ifw-qa/count HTTP/1.0\r\n\r\n')
                    with HTTPResponse(local) as response:
                        response.begin()
                        check = json.loads(response.read())
                        assert response.status == 200 and check == dict(peer=number, **server.counts)
                binding = dict(peer=number, namespace=namespace, interfaces=['lo', interface],
                               address=ADDRESS, port=PORT, defaultRoutes=[], initialHttp=check)
                socket.send_fds(control, [json.dumps(binding).encode()], [tap.fileno()])
                control.recv(1)
            finally:
                server.shutdown()
                thread.join()


@contextmanager
def isolated_links():
    """Keep these descriptors open in QEMU using pass_fds, then release the peers."""
    parent = os.readlink('/proc/self/ns/net')
    links = []
    with ExitStack() as stack:
        for number, mac in enumerate(MACS, 1):
            control, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            with child:
                process = subprocess.Popen(['unshare', '--user', '--map-root-user', '--net', '--',
                                            sys.executable, '-B', __file__, '--peer', str(child.fileno()),
                                            str(number), parent], pass_fds=(child.fileno(),))
            def finish(proc=process, sock=control):
                sock.close()
                if proc.wait(timeout=10):
                    raise RuntimeError('The isolated IPv6 peer failed.')
            stack.callback(finish)
            control.settimeout(12)
            metadata, descriptors, _, _ = socket.recv_fds(control, 1024, 1)
            if len(descriptors) != 1:
                raise RuntimeError('The isolated namespace did not supply its TAP descriptor.')
            fd, = descriptors
            stack.callback(os.close, fd)
            binding = json.loads(metadata)
            assert binding['peer'] == number and binding['namespace'] != parent
            links.append(dict(fd=fd, mac=mac, **binding))
        assert len({link['namespace'] for link in links}) == 2
        yield links


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--peer', nargs=3, metavar=('FD','NUMBER','PARENT'))
    parser.add_argument('--check-host', action='store_true')
    args = parser.parse_args()
    if args.peer:
        run_peer(int(args.peer[0]), int(args.peer[1]), args.peer[2])
    elif args.check_host:
        with isolated_links() as links:
            print(json.dumps([{k:v for k,v in link.items() if k != 'fd'} for link in links], indent=2))
    else:
        parser.error('Use --check-host to verify both isolated endpoints.')
