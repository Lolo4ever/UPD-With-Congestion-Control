# Congestion control notes

## Concepts

- **Flow control (`N`).** The receiver's buffer limits how many segments can
  be in flight.
- **Congestion window (`cwnd`).** The sender's estimate of what the network can
  carry. The effective window is `min(N, cwnd)`.
- **Adaptive timeout.** The timeout comes from smoothed RTT samples:
  `EstimatedRTT = (1-A)*EstimatedRTT + A*SampleRTT`,
  `DevRTT = (1-B)*DevRTT + B*|SampleRTT - EstimatedRTT|`,
  `timeout = EstimatedRTT + 4*DevRTT`.
- **Fast retransmit.** Several duplicate ACKs for the same number mean a
  segment was lost while later ones arrived. Resend it without waiting for the timeout.
- **Slow start / congestion avoidance.** `cwnd` grows by 1 per ACK until
  `ssthresh`, then by `1/cwnd` per ACK (about 1 per RTT).

## Which server uses what

| Technique | fixed_window | adaptive_window | multi_client |
|---|---|---|---|
| Sliding window | yes | yes | yes |
| Adaptive timeout | yes (slow smoothing) | yes (fast smoothing) | yes (slow smoothing) |
| Fast retransmit | after 2 dup ACKs | after 4 dup ACKs | after 2 dup ACKs |
| Slow start + congestion avoidance | no (fixed `cwnd`) | yes | no (fixed `cwnd`) |
| Window reduction on loss | no | yes (halved) | no |
| Per-segment timers | no | yes | no |

## Experiments that did not make it in

- **TCP Vegas:** adjusting `cwnd` from the gap between expected and observed
  throughput.
- **NewReno-style fast recovery:** noted in the comments, not implemented.

## Tuning notes

On the high-delay link the timeout matters more than the window size. Slowing
down after a loss only made the transfer slower, so `fixed_window_server`
keeps a large constant window and relies on retransmission.