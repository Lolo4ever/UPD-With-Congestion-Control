#!/usr/bin/env python3
"""Reliable file transfer over UDP, fixed-window variant.

Problem
-------
UDP gives no delivery guarantees, but we want to send a file completely and in
order over a link with a lot of delay.

Approach
--------
A Go-Back-N sender with a large, constant window. On a high-delay link,
shrinking the window after every loss made the transfer much slower, so this
variant keeps the window constant and relies on:

* a single retransmission timer with a slowly adapting timeout
  (low smoothing factors, so delay spikes do not move it much), and
* fast retransmit after 2 duplicate ACKs, which resends one segment and
  does not touch the window.

Usage: fixed_window_server.py <public_port>
"""

import select
import socket
import sys
import time

# --- Parameters -------------------------------------------------------------

CHUNK_SIZE = 1494        # payload bytes; with the 6-byte header a segment is 1500 bytes
                         # (the test clients only worked with this size)
HEADER_SIZE = 6          # sequence number, 6 ASCII digits

RECEIVER_WINDOW = 1000   # N: maximum segments in flight allowed by the receiver
CWND = 72                # fixed congestion window (segments)

ALPHA = 0.02             # RTT smoothing factor (TCP typically uses 0.125)
BETA = 0.01              # RTT deviation smoothing factor (TCP typically uses 0.25)
INITIAL_TIMEOUT = 0.2    # seconds, until the first RTT sample arrives

DUP_ACK_THRESHOLD = 2    # duplicate ACKs that trigger a fast retransmit


# --- Helpers ----------------------------------------------------------------

def parse_port():
    """Read the public port from the command line."""
    if len(sys.argv) != 2:
        sys.exit(f"Usage: {sys.argv[0]} <public_port>")
    try:
        return int(sys.argv[1])
    except ValueError:
        sys.exit("The port must be an integer.")


def open_udp_socket(ip, port):
    """Create a UDP socket bound to (ip, port)."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((ip, port))
    except OSError as e:
        sys.exit(f"Could not open a UDP socket on {ip}:{port}: {e}")
    return sock


def three_way_handshake(public_sock, client_addr, data_port):
    """Tell the client which port to use for the transfer, then wait for its ACK.

    The SYN-ACK carries the port of the dedicated data socket. It is re-sent
    until the client confirms with ACK, since UDP may lose it.
    """
    message = f"SYN-ACK{data_port}".encode()
    while True:
        print(f"Sending the data port to the client: {data_port}")
        public_sock.sendto(message, client_addr)
        data, _ = public_sock.recvfrom(1024)
        if data == b"ACK\x00":
            print("Connection confirmed")
            return


def segment_file(file_name):
    """Split a file into segments: 6-digit sequence number + up to CHUNK_SIZE bytes.

    Sequence numbers start at 1. The last segment has an empty payload (it is
    what the final read returns), so the real data ends at len(segments) - 1.
    """
    segments = []
    try:
        with open(file_name, "rb") as f:
            seq = 1
            chunk = f.read(CHUNK_SIZE)
            segments.append(f"{seq:06d}".encode() + chunk)
            while chunk != b"":
                seq += 1
                if seq > 999_999:
                    sys.exit("File too large: the sequence number only has 6 digits.")
                chunk = f.read(CHUNK_SIZE)
                segments.append(f"{seq:06d}".encode() + chunk)
    except OSError as e:
        sys.exit(f"Could not read the file: {e}")
    return segments


# --- Sender -----------------------------------------------------------------

def send_file(segments, sock, addr):
    """Send all segments with a Go-Back-N sliding window, then send FIN.

    Sequence numbers are 1-based, so segment n is segments[n - 1].
    """
    send_base = 1       # oldest segment not yet acknowledged
    next_seq = 1        # next segment to send for the first time

    # Timeout estimation (same idea as TCP's RTT estimator)
    estimated_rtt = 0.0
    dev_rtt = 0.0
    timeout = INITIAL_TIMEOUT
    last_sent_at = 0.0                      # RTT samples are measured from the last send
    timer_start = time.perf_counter()       # None when nothing is in flight

    dup_acks = []
    last_data_acked = False
    sending = True

    def update_timeout(sample_rtt):
        nonlocal estimated_rtt, dev_rtt, timeout
        estimated_rtt = (1 - ALPHA) * estimated_rtt + ALPHA * sample_rtt
        dev_rtt = (1 - BETA) * dev_rtt + BETA * abs(sample_rtt - estimated_rtt)
        timeout = estimated_rtt + 4 * dev_rtt

    def fast_retransmit(ack_num):
        """Resend the oldest unacked segment after DUP_ACK_THRESHOLD duplicate ACKs."""
        if ack_num == send_base - 1:
            dup_acks.append(ack_num)
        elif ack_num >= send_base:
            dup_acks.clear()
        if dup_acks.count(ack_num) == DUP_ACK_THRESHOLD:
            sock.sendto(segments[send_base - 1], addr)

    while sending:
        # Timeout: resend everything that is in flight and restart the timer
        now = time.perf_counter()
        if timer_start is not None and now - timer_start > timeout:
            timer_start = now
            for seq in range(send_base, next_seq):
                sock.sendto(segments[seq - 1], addr)

        # Non-blocking check of the socket
        readable, writable, _ = select.select([sock], [sock], [], 0)

        # Receiving ACKs
        if readable:
            ack, addr = sock.recvfrom(9)        # "ACK" + 6 digits
            ack_num = int(ack[3:])

            fast_retransmit(ack_num)

            if ack_num == len(segments) - 1:    # last real data segment acknowledged
                last_data_acked = True
            elif ack_num >= send_base:          # cumulative ACK: slide the window
                send_base = ack_num + 1
                update_timeout(time.perf_counter() - last_sent_at)
                if send_base == next_seq:       # nothing in flight any more
                    timer_start = None
                else:
                    timer_start = time.perf_counter()

        # Sending segments
        if writable:
            if last_data_acked:
                sock.sendto(b"FIN", addr)
                sending = False
                print("FIN sent, transfer complete")
            elif next_seq == len(segments) + 1:
                pass                            # everything sent, waiting for the last ACKs
            elif next_seq < send_base + min(RECEIVER_WINDOW, CWND):
                sock.sendto(segments[next_seq - 1], addr)
                last_sent_at = time.perf_counter()
                if send_base == next_seq:       # first segment in flight: start the timer
                    timer_start = last_sent_at
                next_seq += 1


# --- Entry point ------------------------------------------------------------

def main():
    public_port = parse_port()
    data_port = public_port + 1
    ip = socket.gethostbyname(socket.gethostname())

    public_sock = open_udp_socket(ip, public_port)
    print(f"Listening for connections on {ip}:{public_port}")

    data, client_addr = public_sock.recvfrom(1024)
    if data != b"SYN\x00":
        sys.exit("Unexpected first message (expected SYN).")
    print("Connection request received")

    data_sock = open_udp_socket(ip, data_port)
    three_way_handshake(public_sock, client_addr, data_port)

    data, client_addr = data_sock.recvfrom(1024)
    file_name = data.decode().strip("\x00")
    print(f"File requested: {file_name}")

    segments = segment_file(file_name)
    print(f"Sending {len(segments) - 1} segments")
    send_file(segments, data_sock, client_addr)

    data_sock.close()
    public_sock.close()


if __name__ == "__main__":
    main()