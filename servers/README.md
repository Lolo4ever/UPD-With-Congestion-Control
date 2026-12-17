# Servers

Three variants of the same server. They share the connection setup and the
segmentation code. They differ in how they decide **how much to send and when
to retransmit**, because each was tuned for a different client or network.

All three take one argument, the public UDP port: `./<server> <port>`

## Common behaviour

1. **Connection setup.** The server listens on the public port for `SYN`,
   opens a new data socket on another port, and replies `SYN-ACK<port>`. The
   client confirms with `ACK`. Keeping the public port free lets it accept
   new connections.
2. **File request.** The client sends the file name on the data port.
3. **Segmentation.** The file is split into 1494-byte chunks. Each chunk gets
   a 6-digit sequence number as a header, so a segment is at most 1500 bytes.
4. **Sliding-window sending (Go-Back-N style).** The server tracks `send_base`
   (oldest unacknowledged segment) and `nextseqnum` (next to send). It may
   have `min(N, cwnd)` segments in flight.
5. **Cumulative ACKs.** The client answers `ACK<seq>`, meaning everything up
   to `seq` arrived.
6. **Loss recovery.** A timeout or duplicate ACKs trigger retransmission.
   The timeout is adaptive: `EstimatedRTT + 4 * DevRTT`.
7. **Termination.** After the last data segment is acknowledged, the server
   sends `FIN`.

## The variants

### `fixed_window_server.py`
**Scenario:** a high-delay link. Slowing down after a loss would waste the
available bandwidth, so the sender stays aggressive.
- Constant congestion window (`cwnd = 72`), receiver window `N = 1000`.
- Slow RTT smoothing (`A = 0.02`, `B = 0.01`) to ignore delay spikes.
- A single timer: on expiry, every in-flight segment is resent.
- Fast retransmit after **2** duplicate ACKs, without shrinking the window.
- Vegas-style delay-based control is kept as a commented-out experiment.

### `adaptive_window_server.py`
**Scenario:** a receiver that drops packets when more than 30 are in flight.
The window has to adapt without overrunning that limit.
- Receiver window capped at `N = 30`; `cwnd` starts at 1.
- **Slow start**, then **congestion avoidance** (additive increase), as in TCP Reno.
- Fast retransmit after **4** duplicate ACKs. It halves the window
  (`ssthresh = min(cwnd, N) / 2`).
- **Per-segment timers**, so only the segment that timed out is resent.
- Aggressive RTT smoothing (`A = B = 0.8`) so the timeout follows the network closely.

### `multi_client_server.py`
**Scenario:** several clients downloading at the same time.
- The sender logic is the same as `fixed_window_server.py`.
- After each handshake the server hands the data socket to a new
  `multiprocessing.Process`. Each client gets its own port
  (public port + 2, + 3, ...) and the main process keeps accepting connections.

## Building

`make` at the repo root prepends a `#!/usr/bin/python3` line and writes
executables to `build/`.