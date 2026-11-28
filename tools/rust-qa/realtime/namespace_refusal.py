"""Observe a regular Socket.IO namespace refusal while REST inventory continues."""
from collections import Counter
import json
import select
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlsplit

from verify import Handler, client_frame, peer, proxy_environment, send_frame


class AdmissionHandler(Handler):
    def routing(self):
        count_inventory = self.path == self.server.api + "/albums" and self.server.refusal_sent.is_set()
        route = super().routing()
        if count_inventory:
            self.server.mark("inventoryAfterRefusal")
        return route

    def namespace_reply(self, sid, namespace_id):
        if sid == self.server.refuse_sid and not self.server.refusal_packet:
            message = json.dumps({"message": "synthetic namespace unavailable"}, separators=(",", ":"))
            self.server.refusal_packet = ("44" + self.server.ns + message).encode()
            return self.server.refusal_packet
        return super().namespace_reply(sid, namespace_id)

    def poll(self, sid):
        first = self.server.polls[sid] == 0
        if self.server.scenario == "reconnect-polling" and sid == self.server.refuse_sid and not first:
            self.server.polls[sid] += 1
            self.server.mark("sidPollingGets")
            if self.server.polls[sid] == 2:
                self.body(b"2")
            else:
                self.server.rejoin_poll = self.connection
                self.server.stopping.wait(6)
                self.close_connection = True
            return
        super().poll(sid)
        if first and self.server.refusal_packet:
            self.server.refusal_sent.set()

    def polling_disconnect(self, sid, packet):
        if self.server.scenario == "reconnect-polling":
            assert sid == self.server.refuse_sid and self.server.rejoin_poll is not None
            # Engine.IO retires the SID when its outstanding polling GET is aborted.
            readable, _, _ = select.select([self.server.rejoin_poll], [], [], 0)
            assert not readable, "The client aborted its pending GET before posting the namespace disconnect"
            self.server.mark("disconnectWithLivePoll")
        super().polling_disconnect(sid, packet)

    def do_GET(self):
        # Permit a later direct join even if the first namespace was rejected.
        # A client that retries can actually reach the accepting server.
        if self.headers.get("Upgrade", "").lower() == "websocket" and "sid" not in parse_qs(urlsplit(self.path).query):
            assert self.routing() == ("websocket", None)
            self.upgrade(None)
            return
        super().do_GET()

    def websocket_session(self, direct):
        if self.server.refusal_packet and not self.server.refusal_sent.is_set():
            # The base handler just flushed the namespace response on this socket.
            self.server.refusal_sent.set()
            if direct and self.server.refuse_sid == "synthetic-direct":
                start = time.monotonic()
                send_frame(self.wfile, 1, b"2")
                assert client_frame(self.rfile) == (1, b"3")
                self.server.mark("refusedRejoinPongs")
                assert client_frame(self.rfile) == (1, ("41" + self.server.ns).encode())
                opcode, close = client_frame(self.rfile)
                assert (opcode, close) == (8, b"\x03\xe8io client disconnect")
                self.server.close_packets.extend([
                    {"websocketText": "41" + self.server.ns},
                    {"websocketCloseCode": 1000, "reason": "io client disconnect"},
                ])
                self.server.counts["refusedRejoinUntilQuitMs"] = round((time.monotonic() - start) * 1000)
                self.server.counts["inventoryBeforeQuit"] = self.server.counts["inventoryAfterRefusal"]
                send_frame(self.wfile, 8, close[:2])
                return
            try:
                first = self.rfile.read(1)
            except ConnectionResetError:
                first = b""
            assert first == b"", "Unexpected client frame after the rejected join"
            self.server.mark("rejectedSocketClosed")
            return
        super().websocket_session(direct)


def run_refusal(executable, name, directory):
    scenario, api, refuse_sid = {
        "namespace-refused-poll": ("namespace-refused-poll", "/api", "synthetic-1"),
        "namespace-refused-upgrade": ("namespace-refused-upgrade", "/collection/api", "synthetic-1"),
        "namespace-refused-rejoin": ("reconnect", "/collection/api", "synthetic-direct"),
        "namespace-refused-rejoin-poll": ("reconnect-polling", "/api", "synthetic-2"),
    }[name]
    polling_rejoin = scenario == "reconnect-polling"
    direct = scenario == "reconnect"
    rejoin = polling_rejoin or direct
    initial_upgrade = scenario == "namespace-refused-upgrade"
    with peer(scenario, api, handler=AdmissionHandler) as origin:
        origin.refuse_sid = refuse_sid
        origin.refusal_packet = b""
        origin.refusal_sent = threading.Event()
        origin.rejoin_poll = None
        url = f"http://127.0.0.1:{origin.server_port}{api}"
        proc = subprocess.run([str(executable), url, "allow-http", "-", "1900", "130", "100"],
                              cwd=directory, env=proxy_environment(directory), capture_output=True,
                              text=True, timeout=10)
        events = proc.stdout.splitlines()
        trace, stats = Counter(events), origin.counts.copy()
        assert proc.returncode == 0 and not proc.stderr and events[-1:] == ["Stopped"], (proc.stderr, events)
        assert not origin.errors and origin.refusal_sent.is_set(), (origin.errors, stats)
        assert stats["openingRequests"] == stats["namespacePosts"] == 1 + polling_rejoin, stats
        assert stats["directSessions"] == stats["abruptWebsocketCloses"] == direct, stats
        assert trace["Attempt"] == 1 + rejoin and trace["Connected"] == trace["Event"] == rejoin, (events, stats)
        assert trace["NamespaceRejected"] == 1 and trace["DirectWebSocket"] == direct, events
        expected_loss = {"reconnect-polling": ["Lost Status(400)"], "reconnect": ["Lost Disconnected"]}.get(scenario, [])
        assert [e for e in events if e.startswith("Lost ")] == expected_loss, events
        assert not any(e.startswith(("StopFailed", "RejectionCleanupFailed")) for e in events), events
        if rejoin:
            assert events.index("Event") < events.index(expected_loss[0]) < events.index("NamespaceRejected"), events
        assert stats["upgrades"] == int(initial_upgrade or direct), stats
        assert stats["rejectedSocketClosed"] == int(initial_upgrade), stats
        if direct:
            assert stats["refusedRejoinPongs"] == 1 and stats["inventoryBeforeQuit"] >= 3, stats
            assert len(origin.close_packets) == 2, origin.close_packets
        elif polling_rejoin:
            assert stats["pollingPongs"] == 1 and stats["retiredPollingSessions"] == 1, stats
            assert stats["disconnectWithLivePoll"] == 1, stats
            assert origin.close_packets == [{"httpPost": "41" + origin.ns}], origin.close_packets
        elif not initial_upgrade:
            assert not origin.polls and origin.close_packets == [{"httpPost": "1", "sid": refuse_sid}]
        else:
            assert not origin.close_packets, origin.close_packets
        tail = events[events.index("NamespaceRejected") + 1:]
        assert tail.count("Periodic") >= 3 and tail.count("Inventory") >= 3 and stats["inventoryAfterRefusal"] >= 3
        assert origin.namespace_posts == ["40" + origin.ns] * (1 + polling_rejoin)
        assert origin.direct_joins == ["40" + origin.ns] * direct
        return {"client": dict(trace), "events": events, "peer": dict(stats), "inventoryPathAtPeer": api + "/albums",
                "namespacePostsAtPeer": origin.namespace_posts, "directNamespaceJoinsAtPeer": origin.direct_joins,
                "refusalPacketAtPeer": origin.refusal_packet.decode(), "closePacketsAtPeer": origin.close_packets}
