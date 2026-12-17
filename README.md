# UDP Reliable File Transfer with Congestion Control

A file-transfer server written in Python that provides **reliable delivery on
top of UDP**. UDP itself offers no guarantees: packets can be lost, duplicated
or reordered. This project rebuilds the key ideas of TCP (sequence numbers,
acknowledgements, sliding windows, retransmission and congestion control) in
user space to see how they work and how they behave on different networks.

## The problem

A client asks a server for a file. The network between them may be slow,
lossy, or have a small receive buffer. A naive sender either floods the
receiver (packets get dropped) or is too cautious (the transfer is slow). The
goal is to transfer the file **completely and in order, as fast as the
network allows**.

## What is in here

| Folder | Purpose |
|---|---|
| [`servers/`](servers/README.md) | Three server variants, each tuned for a different network scenario |
| [`clients/`](clients/README.md) | The two test clients the servers were developed against |
| [`docs/`](docs/README.md) | Protocol description, congestion-control notes and the original assignment |
| `Makefile` | Builds executable versions of the servers into `build/` |

## Quick start

    make
    ./build/fixed_window_server 5000          # listens on UDP port 5000
    ./clients/client1 <server-ip> 5000 <file> # from another terminal/machine

## Origin
From Master's program projects and knowledge

## Known limitations

- Sequence numbers are 6 ASCII digits, so a file is limited to 999,999
  segments (about 1.4 GB).
- The send loop polls with a zero timeout, so it uses a full CPU core.
- The three servers duplicate a lot of code. A shared module would be the
  natural next refactor.