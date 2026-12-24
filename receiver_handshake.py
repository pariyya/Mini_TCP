
import socket
from packet import Packet, SYN, ACK

RECEIVER_IP = "127.0.0.1"
RECEIVER_PORT = 5000

RECEIVER_SEQ_NUM = 200
max_retries = 3

receiver_socket = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)

receiver_socket.bind(
    (RECEIVER_IP, RECEIVER_PORT)
)



connected = False

print("Receiver is ready. Waiting for SYN...")

try:

    
    while True:

        received_data, sender_address = receiver_socket.recvfrom(1024)

        if not Packet.verify_checksum(received_data):
            print("Invalid checksum received.")
            continue

        syn_packet = Packet.parse_packet(received_data)

        if syn_packet is None:
            print("Invalid packet received.")
            continue

        if syn_packet.flags != SYN:
            print("Expected SYN packet.")
            continue

        print("SYN received successfully.")
        break

    
    syn_ack_packet = Packet(
        seq_num=RECEIVER_SEQ_NUM,
        ack_num=syn_packet.seq_num + 1,
        flags=SYN | ACK,
        window=65535
    )

    syn_ack_data = syn_ack_packet.create_packet()

    receiver_socket.sendto(
        syn_ack_data,
        sender_address
    )

    print("SYN-ACK sent successfully.")

    receiver_socket.settimeout(2)

    
    for attempt in range(max_retries):

        try:

            received_data, address = receiver_socket.recvfrom(1024)

            if address != sender_address:
                print("Unexpected sender address.")
                continue

            if not Packet.verify_checksum(received_data):
                print("Invalid checksum received.")
                continue

            ack_packet = Packet.parse_packet(received_data)

            if ack_packet is None:
                print("Invalid packet received.")
                continue

            if (
                ack_packet.flags == ACK
                and ack_packet.seq_num == syn_packet.seq_num + 1
                and ack_packet.ack_num == RECEIVER_SEQ_NUM + 1
            ):

                print("Final ACK received successfully.")
                connected = True
                break

            else:
                print("Invalid ACK received.")

        except socket.timeout:

            print("Timeout! Waiting for final ACK.")

            receiver_socket.sendto(
                syn_ack_data,
                sender_address
            )

            print("SYN-ACK retransmitted.")

    if connected:
        print("Three-way handshake completed successfully.")
    else:
        print("Handshake failed.")

except socket.timeout:
    print("Timeout! No SYN received.")

except KeyboardInterrupt:
    print("Receiver stopped.")

finally:
    receiver_socket.close()
    print("Receiver socket closed.")
