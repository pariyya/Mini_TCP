import socket
import time
from packet import Packet, ACK, ZWP
from tcp_reno import TCPReno
from cwnd_plot import plot_cwnd
from rto import RTOEstimator

MAX_RETRIES = 5
PROBE_INTERVAL = 1


def sr(sender_socket, receiver_address, packets, initial_rwnd=5000):

    if not packets:
        return True

    packet_by_seq = {}
    size_by_seq = {}
    for data in packets:
        packet = Packet.parse_packet(data)
        if packet is None:
            print("Invalid packet!")
            return False
        packet_by_seq[packet.seq_num] = data
        size_by_seq[packet.seq_num] = len(packet.payload)

    send_base = min(packet_by_seq)
    next_seq_num = send_base
    last_seq = max(packet_by_seq)

    acked = set()
    timers = {}             
    retries = {}            
    retransmitted = set()   
    last_probe_time = 0
    rwnd = initial_rwnd

    reno = TCPReno()
    estimator = RTOEstimator()
    sender_socket.settimeout(0.01)

    while send_base <= last_seq:

        
        window_bytes = sum(size_by_seq[s] for s in range(send_base, next_seq_num))
        window_size = min(reno.cwnd, rwnd)

        while next_seq_num <= last_seq:
            if window_bytes + size_by_seq[next_seq_num] > window_size:
                break

            sender_socket.sendto(packet_by_seq[next_seq_num], receiver_address)
            print("Sending packet:", next_seq_num)

            timers[next_seq_num] = time.monotonic()
            window_bytes += size_by_seq[next_seq_num]
            next_seq_num += 1

        if (not timers and next_seq_num <= last_seq
                and time.monotonic() - last_probe_time >= PROBE_INTERVAL):
            probe = Packet(next_seq_num, 0, ZWP, 0)
            sender_socket.sendto(probe.create_packet(), receiver_address)
            print("Zero Window Probe sent.")
            last_probe_time = time.monotonic()

        try:
            ack_data, address = sender_socket.recvfrom(1024)

            if address == receiver_address and Packet.verify_checksum(ack_data):
                ack_packet = Packet.parse_packet(ack_data)

                if ack_packet is not None and ack_packet.flags & ACK:
                    rwnd = ack_packet.window
                    ack_num = ack_packet.ack_num  # SR: the packet that arrived

                    if ack_num in timers:
                        sent_at = timers.pop(ack_num)
                        acked.add(ack_num)

                        if ack_num not in retransmitted:
                            estimator.update(time.monotonic() - sent_at)

                        reno.on_new_ack()
                        print("ACK:", ack_num)

                        while send_base in acked:
                            send_base += 1

        except socket.timeout:
            pass

        for seq, sent_at in list(timers.items()):
            if rwnd == 0 or time.monotonic() - sent_at < estimator.rto:
                continue

            retries[seq] = retries.get(seq, 0) + 1
            if retries[seq] > MAX_RETRIES:
                print("Maximum retries reached!")
                return False

            print("Timeout! Retransmitting only:", seq)
            reno.on_timeout()
            sender_socket.sendto(packet_by_seq[seq], receiver_address)
            timers[seq] = time.monotonic()
            retransmitted.add(seq)

    print("All packets acknowledged successfully!")
    plot_cwnd(reno.cwnd_history, reno.ssthresh_history)
    return True