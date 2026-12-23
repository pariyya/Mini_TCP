import socket
import time
from packet import Packet, ACK, DATA, ZWP

def receive_data(receiver_socket, sender_address, buffer, expected_seq):

    print("Receiver is ready to receive DATA.")

    receiver_socket.settimeout(0.1)

    consume_interval = 0.5
    last_consume_time = time.monotonic()

    while True:

        try:
            received_data, address = receiver_socket.recvfrom(65535)

            if address != sender_address:
                continue

            if not Packet.verify_checksum(received_data):
                print("Invalid checksum!")
                continue

            packet = Packet.parse_packet(received_data)

            if packet is None:
                continue
            if packet.flags & ZWP:
                print("Zero Window Probe received.")

                ack_packet = Packet(
                    seq_num=0,
                    ack_num=expected_seq,
                    flags=ACK,
                    window=buffer.get_rwnd()
                )

                receiver_socket.sendto(
                    ack_packet.create_packet(),
                    sender_address
                )

                print("Window advertised:", buffer.get_rwnd())
                continue

            if packet.flags & DATA:

                if packet.seq_num == expected_seq:

                    accepted = buffer.add_packet(
                        packet.seq_num,
                        packet.payload
                    )

                    if accepted:
                        expected_seq += 1
                        print("Packet accepted:", packet.seq_num)

                    else:
                        print("Receiver buffer is full!")

                else:
                    print("Unexpected sequence:", packet.seq_num)
                ack_packet = Packet(
                    seq_num=0,
                    ack_num=expected_seq,
                    flags=ACK,
                    window=buffer.get_rwnd()
                )

                receiver_socket.sendto(
                    ack_packet.create_packet(),
                    sender_address
                )

                print("ACK sent. RWND:", buffer.get_rwnd())

        except socket.timeout:
            pass
        current_time = time.monotonic()

        if current_time - last_consume_time >= consume_interval:

            processed = buffer.remove_packet()

            if processed is not None:

                seq_num, payload = processed

                print("Packet processed:", seq_num)
                print("Processed bytes:", len(payload))
                print("Updated RWND:", buffer.get_rwnd())

                
                window_update = Packet(
                    seq_num=0,
                    ack_num=expected_seq,
                    flags=ACK,
                    window=buffer.get_rwnd()
                )

                receiver_socket.sendto(
                    window_update.create_packet(),
                    sender_address
                )

            last_consume_time = current_time