import socket

sender_socket = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)

RECEIVER_IP = "127.0.0.1"
RECEIVER_PORT = 5000

max_retries = 3

SYN = "SYN"
ACK = "ACK"

connected = False

receiver_address = (RECEIVER_IP, RECEIVER_PORT)

sender_socket.settimeout(2)

print("Sender is ready.")

for i in range(max_retries):

    print(f"Sending SYN - Attempt {i + 1}")

    sender_socket.sendto(SYN.encode(), receiver_address)

    try:
        SYN_ACK, sender_address = sender_socket.recvfrom(1024)

        if sender_address != receiver_address:
            print("Response from unexpected address.")
            continue

        if SYN_ACK.decode() == "SYN-ACK":

            print("Valid SYN-ACK received")

            sender_socket.sendto(ACK.encode(), receiver_address)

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