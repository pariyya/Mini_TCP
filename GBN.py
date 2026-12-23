import socket
import time
from packet import Packet, ACK, ZWP
from tcp_reno import TCPReno
from cwnd_plot import plot_cwnd
from rto import RTOEstimator


MAX_RETRIES = 5
PROBE_INTERVAL = 1


def gbn(sender_socket, receiver_address, packets, initial_rwnd=5000):

    if not packets:
        return True

    packet_by_seq = {}

    for data in packets:
        packet = Packet.parse_packet(data)

        if packet is None:
            print("Invalid packet!")
            return False

        packet_by_seq[packet.seq_num] = data

    send_base = min(packet_by_seq)
    next_seq_num = send_base
    last_seq = max(packet_by_seq)

    retries = 0
    timer_start = None
    last_probe_time = 0

    rwnd = initial_rwnd
    reno = TCPReno()
    estimator = RTOEstimator()
    send_times = {}  

    sender_socket.settimeout(0.1)

    print("Initial RWND:", rwnd)

    while send_base <= last_seq:

        inflight_bytes = sum(
            len(Packet.parse_packet(packet_by_seq[seq]).payload)
            for seq in range(send_base, next_seq_num)
        )
        window_size = min(reno.cwnd, rwnd)

        while next_seq_num <= last_seq:

            packet = Packet.parse_packet(packet_by_seq[next_seq_num])
            packet_size = len(packet.payload)

            if inflight_bytes + packet_size > window_size:
                break

            if timer_start is None:
                timer_start = time.monotonic()

            sender_socket.sendto(
                packet_by_seq[next_seq_num],
                receiver_address
            )

            print("Sending packet:", next_seq_num)
            send_times[next_seq_num] = time.monotonic()

            inflight_bytes += packet_size
            next_seq_num += 1

        if rwnd == 0 or (
            send_base == next_seq_num
            and next_seq_num <= last_seq
            and len(Packet.parse_packet(packet_by_seq[next_seq_num]).payload) > rwnd
        ):

            current_time = time.monotonic()

            if current_time - last_probe_time >= PROBE_INTERVAL:

                probe_packet = Packet(
                    seq_num=next_seq_num,
                    ack_num=0,
                    flags=ZWP,
                    window=0,
                    payload=b""
                )

                sender_socket.sendto(
                    probe_packet.create_packet(),
                    receiver_address
                )

                print("Zero Window Probe sent.")

                last_probe_time = current_time

        try:
            ack_data, address = sender_socket.recvfrom(1024)

            if address != receiver_address:
                continue

            if not Packet.verify_checksum(ack_data):
                print("Invalid ACK checksum!")
                continue

            ack_packet = Packet.parse_packet(ack_data)

            if ack_packet is None:
                continue

            if not (ack_packet.flags & ACK):
                continue

            ack_num = ack_packet.ack_num

            if ack_num < send_base or ack_num > next_seq_num:
                continue

            old_rwnd = rwnd
            rwnd = ack_packet.window

            print("Advertised RWND:", rwnd)

            if ack_num > send_base:

                sent_at = send_times.get(ack_num - 1)
                if sent_at is not None:
                    estimator.update(time.monotonic() - sent_at)

                for seq in range(send_base, ack_num):
                    send_times.pop(seq, None)

                send_base = ack_num
                retries = 0

                reno.on_new_ack()

                print("New ACK:", ack_num)
                print("CWND:", reno.cwnd)

                if send_base < next_seq_num:
                    timer_start = time.monotonic()
                else:
                    timer_start = None

            elif ack_num == send_base:

                if rwnd == old_rwnd and rwnd > 0 and send_base < next_seq_num:

                    result = reno.on_duplicate_ack()

                    print("Duplicate ACK:", ack_num)

                    if result == "FAST_RETRANSMIT":

                        print("Fast Retransmit!")

                        if send_base < next_seq_num:
                            send_times.clear()  # Karn: no ambiguous samples
                            sender_socket.sendto(
                                packet_by_seq[send_base],
                                receiver_address
                            )

                            timer_start = time.monotonic()
                if old_rwnd == 0 and rwnd > 0:

                    print("Receiver window reopened!")

                    if send_base < next_seq_num:
                        timer_start = time.monotonic()

        except socket.timeout:
            pass

        if (
            rwnd > 0
            and timer_start is not None
            and time.monotonic() - timer_start >= estimator.rto
        ):

            print("Timeout!")

            retries += 1

            if retries > MAX_RETRIES:
                print("Maximum retries reached!")
                return False

            reno.on_timeout()
            send_times.clear()

            print("CWND after timeout:", reno.cwnd)

            for seq in range(send_base, next_seq_num):

                sender_socket.sendto(
                    packet_by_seq[seq],
                    receiver_address
                )

                print("Retransmitting packet:", seq)

            timer_start = time.monotonic()

    print("All packets acknowledged successfully!")

    plot_cwnd(reno.cwnd_history, reno.ssthresh_history)

    return True