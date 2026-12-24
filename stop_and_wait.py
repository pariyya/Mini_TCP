import socket
import time
from packet import Packet, ACK
from rto import RTOEstimator

MAX_RETRIES = 3
def stop_and_wait(
    sender_socket,
    receiver_address,
    packets,
    stats=None,
    isn=None
):

    rto_estimator = RTOEstimator()

    if stats is not None:
        stats["estimator"] = rto_estimator

    for packet_data in packets:

        packet = Packet.parse_packet(packet_data)

        if packet is None:
            print("Invalid packet.")
            return False

        acknowledged = False

        for attempt in range(MAX_RETRIES):

            sender_socket.settimeout(rto_estimator.rto)

            send_time = time.monotonic()

            sender_socket.sendto(packet_data, receiver_address)

            print("Packet sent:", packet.seq_num)

            try:

                while True:

                    ack_data, address = sender_socket.recvfrom(65535)

                    if address != receiver_address:
                        continue

                    if not Packet.verify_checksum(ack_data):
                        print("Invalid ACK checksum.")
                        continue

                    ack_packet = Packet.parse_packet(ack_data)

                    if ack_packet is None:
                        continue

                    if not (ack_packet.flags & ACK):
                        continue

                    if ack_packet.ack_num != packet.seq_num + 1:
                        continue

                    print("ACK received:", ack_packet.ack_num)

                    acknowledged = True

                   
                    if attempt == 0:

                        sample_rtt = time.monotonic() - send_time

                        new_rto = rto_estimator.update(sample_rtt)

                        print(f"New RTO: {new_rto:.3f} seconds")

                    break

            except socket.timeout:

                print("Timeout! Resending packet.")

                if stats is not None:
                    stats["timeouts"] += 1

            if acknowledged:
                break

        if not acknowledged:

            print("Packet delivery failed.")
            return False

    print("All packets sent successfully.")

    return True
