// Application and observation hooks for the retained stock Socket.IO peer.
let attempts = 0;
io.engine.on("connection", (engine) => {
  engine.on("close", (reason) => record("engine-closed", { sid: engine.id, reason }));
});
io.of(namespace).use((socket, next) => {
  assert.equal(socket.handshake.headers["x-api-key"], "synthetic");
  const attempt = ++attempts;
  record("admission", { attempt, namespace, sid: socket.conn.id });
  next(attempt === refuseAttempt ? new Error("synthetic admission temporarily refused") : undefined);
});
io.of(namespace).on("connection", (socket) => {
  record("accepted", { namespace: socket.nsp.name, sid: socket.conn.id });
  socket.emit("on_album_update", { asset: "synthetic" });
  if (refuseAttempt === 2 && attempts === 1) {
    setTimeout(() => {
      record("owned-abrupt-loss", { sid: socket.conn.id });
      if (socket.conn.transport.name === "polling") socket.conn.close(true);
      else socket.conn.transport.socket.terminate();
    }, 800);
  }
});

// Snapshot active long polls when the namespace disconnect POST arrives.
// The HTTP request and its ordered response are also read back from raw TCP.
const activePolls = new Map();
let pollNumber = 0;
server.prependListener("request", (req, res) => {
  const parameters = new URL(req.url, "http://127.0.0.1").searchParams;
  const sid = parameters.get("sid");
  if (!sid || parameters.get("transport") !== "polling") return;
  if (req.method === "GET") {
    const id = ++pollNumber;
    activePolls.set(id, sid);
    res.on("close", () => activePolls.delete(id));
  } else if (req.method === "POST") {
    const live = [...activePolls].filter(([, owner]) => owner === sid).map(([id]) => id);
    const parts = [];
    req.on("data", (data) => parts.push(Buffer.from(data)));
    req.on("end", () => {
      const packet = Buffer.concat(parts).toString();
      if (packet.startsWith("41")) record("disconnect-post", { sid, packet, activePolls: live });
    });
  }
});

// Keep the stock HTTP and WebSocket implementations intact. The client enters
// through this loopback TCP relay so the receipt has the actual encoded frames.
const net = require("node:net");
let connections = 0;
const ingress = net.createServer((client) => {
  const id = ++connections;
  const origin = net.connect(server.address().port, "127.0.0.1");
  for (const [from, to, direction] of [[client, origin, "in"], [origin, client, "out"]]) {
    from.on("data", (data) => record("tcp", { id, direction, base64: data.toString("base64") }));
    from.on("error", (error) => {
      record("tcp-error", { id, direction, code: error.code });
      to.destroy();
    });
    from.on("close", () => {
      record("tcp-close", { id, direction });
      to.destroy();
    });
    from.pipe(to);
  }
});
