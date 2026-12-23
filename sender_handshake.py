import socket
import sys
from packet import Packet, SYN, ACK, DATA
from send_file import Chunk
from GBN import gbn
RECEIVER_IP = "127.0.0.1"
RECEIVER_PORT = 9000
FILE_PATH = sys.argv[1] if len(sys.argv) > 1 else "sample.bin"

SENDER_SEQ_NUM = 100
MAX_RETRIES = 3

receiver_address = (RECEIVER_IP, RECEIVER_PORT)

sender_socket = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)

sender_socket.settimeout(2)

connected = False

print("Sender is ready.")

try:
    for attempt in range(MAX_RETRIES):

        print(f"Sending SYN - Attempt {attempt + 1}")

        syn_packet = Packet(
            seq_num=SENDER_SEQ_NUM,
            ack_num=0,
            flags=SYN,
            window=65535
        )

        sender_socket.sendto(
            syn_packet.create_packet(),
            receiver_address
        )

        try:
            received_data, sender_address = sender_socket.recvfrom(1024)

            if sender_address != receiver_address:
                continue

            if not Packet.verify_checksum(received_data):
                print("Invalid checksum received.")
                continue

            syn_ack_packet = Packet.parse_packet(received_data)

            if syn_ack_packet is None:
                continue

            if (
                syn_ack_packet.flags & SYN
                and syn_ack_packet.flags & ACK
                and syn_ack_packet.ack_num == SENDER_SEQ_NUM + 1
            ):

                print("Valid SYN-ACK received")

                ack_packet = Packet(
                    seq_num=SENDER_SEQ_NUM + 1,
                    ack_num=syn_ack_packet.seq_num + 1,
                    flags=ACK,
                    window=65535
                )

                sender_socket.sendto(
                    ack_packet.create_packet(),
                    receiver_address
                )

                print("ACK sent successfully.")

                connected = True
                break

        except socket.timeout:
            print("Timeout! No response from Receiver.")

    if not connected:
        print("Connection failed.")

    else:
        print("Handshake completed successfully.")

        packets = [
            Packet(seq, 0, DATA, 65535, chunk).create_packet()
            for seq, chunk in Chunk(FILE_PATH)
        ]

        success = gbn(
            sender_socket,
            receiver_address,
            packets,
            initial_rwnd=syn_ack_packet.window
        )

        if success:
            print("File transmission completed successfully.")
        else:
            print("File transmission failed.")

finally:
    sender_socket.close()
    print("Sender socket closed.")