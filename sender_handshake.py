import socket
from packet import Packet, SYN, ACK
sender_socket = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)

RECEIVER_IP = "127.0.0.1"
RECEIVER_PORT = 5000

max_retries = 3

connected = False

receiver_address = (RECEIVER_IP, RECEIVER_PORT)

sender_socket.settimeout(2)

print("Sender is ready.")

for i in range(max_retries):

    print(f"Sending SYN - Attempt {i + 1}")

    syn_packet = Packet(
        seq_num=100,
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
        if not Packet.verify_checksum(received_data):
           print("Invalid checksum received.")
           continue

        syn_ack_packet = Packet.parse_packet(received_data)

        if syn_ack_packet is None:
           print("Invalid packet received.")
           continue

        if sender_address != receiver_address:
            print("Response from unexpected address.")
            continue

        if (
            syn_ack_packet.flags & SYN
            and syn_ack_packet.flags & ACK
            and syn_ack_packet.ack_num == 101
        ):

            print("Valid SYN-ACK received")

            ack_packet = Packet(
                seq_num=101,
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

        else:
            print("Invalid response received.")

    except socket.timeout:
        print("Timeout! No response from Receiver.")

if connected:
    print("Handshake completed successfully.")
else:
    print("Connection failed.")

sender_socket.close()