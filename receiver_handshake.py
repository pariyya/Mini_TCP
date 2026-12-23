from flow_control import ReceiveBuffer
from receiver_data import receive_data
import socket
from packet import Packet, SYN, ACK

RECEIVER_IP = "127.0.0.1"
RECEIVER_PORT = 9000
RECEIVER_SEQ_NUM = 200
MAX_RETRIES = 3
BUFFER_SIZE = 2000

receive_buffer = ReceiveBuffer(BUFFER_SIZE)

receiver_socket = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)

receiver_socket.bind((RECEIVER_IP, RECEIVER_PORT))

connected = False

print("Receiver is ready. Waiting for SYN...")

try:
    while True:
        received_data, sender_address = receiver_socket.recvfrom(65535)

        if not Packet.verify_checksum(received_data):
            print("Invalid checksum received.")
            continue

        syn_packet = Packet.parse_packet(received_data)

        if syn_packet is None:
            continue

        if syn_packet.flags != SYN:
            continue

        print("SYN received successfully.")
        break

    syn_ack_packet = Packet(
        seq_num=RECEIVER_SEQ_NUM,
        ack_num=syn_packet.seq_num + 1,
        flags=SYN | ACK,
        window=receive_buffer.get_rwnd()
    )

    syn_ack_data = syn_ack_packet.create_packet()

    receiver_socket.sendto(syn_ack_data, sender_address)

    print("SYN-ACK sent successfully.")

    receiver_socket.settimeout(2)

    for attempt in range(MAX_RETRIES):
        try:
            received_data, address = receiver_socket.recvfrom(65535)

            if address != sender_address:
                continue

            if not Packet.verify_checksum(received_data):
                continue

            ack_packet = Packet.parse_packet(received_data)

            if ack_packet is None:
                continue

            if (
                ack_packet.flags == ACK
                and ack_packet.seq_num == syn_packet.seq_num + 1
                and ack_packet.ack_num == RECEIVER_SEQ_NUM + 1
            ):
                print("Final ACK received successfully.")
                connected = True
                break

        except socket.timeout:
            print("Timeout! Waiting for final ACK.")

            receiver_socket.sendto(
                syn_ack_data,
                sender_address
            )

            print("SYN-ACK retransmitted.")

    receiver_socket.settimeout(None)

    if connected:
        print("Three-way handshake completed successfully.")

        receive_data(
            receiver_socket,
            sender_address,
            receive_buffer,
            syn_packet.seq_num + 1
        )
    else:
        print("Handshake failed.")

except KeyboardInterrupt:
    print("Receiver stopped.")

finally:
    receiver_socket.close()
    print("Receiver socket closed.")