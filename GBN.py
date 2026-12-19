import socket
import time
from packet import Packet
from tcp_reno import TCPReno
from cwnd_plot import plot_cwnd
MSS = 1000
TIMEOUT = 2
MAX_RETRIES = 3


def gbn(sender_socket, receiver_address, packets):

    if not packets:
        return True

    packet_by_seq = {}

    for data in packets:
        packet = Packet.parse_packet(data)

        if packet is None:
            return False

        packet_by_seq[packet.seq_num] = data

    send_base = min(packet_by_seq)
    next_seq_num = send_base

    last_seq = max(packet_by_seq)

    retries = 0
    timer_start = None
    reno = TCPReno()

    sender_socket.settimeout(TIMEOUT)

    while send_base <= last_seq:

        window_size = reno.get_window_size()

        while (
            next_seq_num <= last_seq
            and next_seq_num < send_base + window_size
        ):

            if send_base == next_seq_num:
                timer_start = time.time()

            sender_socket.sendto(
                packet_by_seq[next_seq_num],
                receiver_address
            )

            print("Sending packet:", next_seq_num)

            next_seq_num += 1

        try:

            if timer_start is not None:

                remaining_time = TIMEOUT - (time.time() - timer_start)

                if remaining_time <= 0:
                    raise socket.timeout

                sender_socket.settimeout(remaining_time)

            ack_data, address = sender_socket.recvfrom(1024)

            if address != receiver_address:
                continue

            if not Packet.verify_checksum(ack_data):
                print("Invalid ACK checksum!")
                continue

            ack_packet = Packet.parse_packet(ack_data)

            if ack_packet is None:
                continue

            if not (ack_packet.flags & 0x02):
                continue

            ack_num = ack_packet.ack_num

            if ack_num < send_base or ack_num > next_seq_num:
                continue

            if ack_num > send_base:

                send_base = ack_num
                retries = 0

                reno.on_new_ack()

                print("New ACK:", ack_num)

                if send_base < next_seq_num:
                    timer_start = time.time()
                else:
                    timer_start = None

            elif ack_num == send_base:

                result = reno.on_duplicate_ack()

                print("Duplicate ACK:", ack_num)

                if result == "FAST_RETRANSMIT":

                    print("Fast Retransmit!")

                    sender_socket.sendto(
                        packet_by_seq[send_base],
                        receiver_address
                    )

                    timer_start = time.time()

        except socket.timeout:

            print("Timeout!")

            retries += 1

            if retries > MAX_RETRIES:
                print("Maximum retries reached!")
                return False

            reno.on_timeout()

            print("CWND after timeout:", reno.cwnd)

            for seq in range(send_base, next_seq_num):

                sender_socket.sendto(
                    packet_by_seq[seq],
                    receiver_address
                )

                print("Retransmitting packet:", seq)

            timer_start = time.time()

    print("All packets acknowledged successfully!")
    plot_cwnd(reno.cwnd_history)
    return True
