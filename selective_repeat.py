import socket
import time

from packet import Packet, ACK, ZWP
from rto import RTOEstimator
from tcp_reno import TCPReno

MAX_RETRIES = 8
PROBE_INTERVAL = 1


def sr(sock, address, packets, initial_rwnd=65535, stats=None, isn=0):
    reno = TCPReno()
    estimator = RTOEstimator()
    stats.update(reno=reno, estimator=estimator)
    if not packets:
        return True

    by_seq, size = {}, {}
    for data in packets:
        packet = Packet.parse_packet(data)
        by_seq[packet.seq_num] = data
        size[packet.seq_num] = len(packet.payload)

    base = next_seq = min(by_seq)
    last = max(by_seq)
    acked, retransmitted = set(), set()
    timers, retries = {}, {}
    rwnd = initial_rwnd
    last_probe = 0

    while base <= last:
        in_window = sum(size[s] for s in range(base, next_seq))
        limit = min(reno.cwnd, rwnd)

        while next_seq <= last and in_window + size[next_seq] <= limit:
            sock.sendto(by_seq[next_seq], address)
            timers[next_seq] = time.monotonic()
            in_window += size[next_seq]
            next_seq += 1

        if (not timers and next_seq <= last and size[next_seq] > rwnd
                and time.monotonic() - last_probe >= PROBE_INTERVAL):
            sock.sendto(Packet(next_seq, 0, ZWP, 0).create_packet(), address)
            print("[FLOW] Sending Zero Window Probe...")
            last_probe = time.monotonic()

        sock.settimeout(0.01)
        try:
            data, source = sock.recvfrom(65535)
            if source == address and Packet.verify_checksum(data):
                ack = Packet.parse_packet(data)
                if ack.flags == ACK:
                    if ack.window == 0 and rwnd > 0:
                        print("[FLOW] Receiver advertised rwnd = 0 -> pausing data transmission")
                    elif ack.window > 0 and rwnd == 0:
                        print(f"[FLOW] Receiver advertised rwnd = {ack.window} -> resuming transmission")
                        timers = {s: time.monotonic() for s in timers}
                    rwnd = ack.window

                    if ack.ack_num in timers:
                        sent_at = timers.pop(ack.ack_num)
                        acked.add(ack.ack_num)
                        if ack.ack_num not in retransmitted:
                            estimator.update(time.monotonic() - sent_at)
                        reno.on_new_ack()
                        while base in acked:
                            base += 1
        except (socket.timeout, ConnectionResetError):
            pass

        for seq, sent_at in list(timers.items()):
            if rwnd == 0 or time.monotonic() - sent_at < estimator.rto:
                continue
            retries[seq] = retries.get(seq, 0) + 1
            if retries[seq] > MAX_RETRIES:
                return False
            stats["timeouts"] += 1
            reno.on_timeout()
            estimator.backoff()
            print(f"[TIMEOUT] Seq #{seq - isn} -> [RETRANSMIT] Only Seq #{seq - isn}")
            sock.sendto(by_seq[seq], address)
            timers[seq] = time.monotonic()
            retransmitted.add(seq)

    return True