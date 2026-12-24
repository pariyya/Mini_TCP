
import socket
import time

from packet import Packet, ACK, ZWP
from tcp_reno import TCPReno
from cwnd_plot import plot_cwnd
from rto import RTOEstimator


MAX_RETRIES = 5
PROBE_INTERVAL = 1


def gbn(sender_socket, receiver_address, packets,
        initial_rwnd=5000, stats=None, isn=None):

    if not packets:
        return True

    # آماده‌سازی بسته‌ها
    packet_by_seq = {}
    packet_sizes = {}

    for data in packets:
        packet = Packet.parse_packet(data)

        if packet is None:
            print("Invalid packet!")
            return False

        packet_by_seq[packet.seq_num] = data
        packet_sizes[packet.seq_num] = len(packet.payload)

    sequences = sorted(packet_by_seq)
    for i in range(1, len(sequences)):
        if sequences[i] != sequences[i - 1] + 1:
            print("Invalid sequence numbers: packets must be consecutive.")
            return False

    send_base = sequences[0]
    next_seq_num = send_base
    last_seq = sequences[-1]

    retries = 0
    timer_start = None
    last_probe_time = 0

    rwnd = initial_rwnd

    reno = TCPReno()
    estimator = RTOEstimator()

    send_times = {}
    retransmitted = set()

    if stats is not None:
        stats["reno"] = reno
        stats["estimator"] = estimator

    sender_socket.settimeout(0.1)

    print("Initial RWND:", rwnd)

    while send_base <= last_seq:

      
        inflight_bytes = sum(
            packet_sizes[seq]
            for seq in range(send_base, next_seq_num)
        )

       
        window_size = min(reno.cwnd, rwnd)

        while next_seq_num <= last_seq:

            packet_size = packet_sizes[next_seq_num]

            if inflight_bytes + packet_size > window_size:
                break

            data = packet_by_seq[next_seq_num]

            sender_socket.sendto(data, receiver_address)

            print("Sending packet:", next_seq_num)

            send_times[next_seq_num] = time.monotonic()

            if timer_start is None:
                timer_start = time.monotonic()

            inflight_bytes += packet_size
            next_seq_num += 1

        
        should_probe = (
            rwnd == 0
            or (
                send_base == next_seq_num
                and next_seq_num <= last_seq
                and packet_sizes[next_seq_num] > rwnd
            )
        )

        current_time = time.monotonic()

        if should_probe and current_time - last_probe_time >= PROBE_INTERVAL:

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
            ack_data, address = sender_socket.recvfrom(65535)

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

                
                acknowledged_seq = ack_num - 1

                if acknowledged_seq in send_times:
                    if acknowledged_seq not in retransmitted:
                        sample_rtt = (
                            time.monotonic() - send_times[acknowledged_seq]
                        )
                        estimator.update(sample_rtt)

                    send_times.pop(acknowledged_seq, None)

                
                for seq in range(send_base, ack_num):
                    send_times.pop(seq, None)
                    retransmitted.discard(seq)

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

                if (
                    rwnd == old_rwnd
                    and rwnd > 0
                    and send_base < next_seq_num
                ):

                    result = reno.on_duplicate_ack()

                    print("Duplicate ACK:", ack_num)

                    if result == "FAST_RETRANSMIT":

                        print("Fast Retransmit!")

                        if stats is not None:
                            stats["fast"] = stats.get("fast", 0) + 1

                        
                        sender_socket.sendto(
                            packet_by_seq[send_base],
                            receiver_address
                        )

                        retransmitted.add(send_base)
                        send_times[send_base] = time.monotonic()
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

            if stats is not None:
                stats["timeouts"] = stats.get("timeouts", 0) + 1

            if retries > MAX_RETRIES:
                print("Maximum retries reached!")
                return False

            reno.on_timeout()

            print("CWND after timeout:", reno.cwnd)

            # در Timeout تمام بسته‌های تأییدنشده دوباره ارسال می‌شوند
            for seq in range(send_base, next_seq_num):

                sender_socket.sendto(
                    packet_by_seq[seq],
                    receiver_address
                )

                print("Retransmitting packet:", seq)

                retransmitted.add(seq)
                send_times[seq] = time.monotonic()

            timer_start = time.monotonic()

    print("All packets acknowledged successfully!")

    plot_cwnd(
        reno.cwnd_history,
        reno.ssthresh_history
    )

    return True
