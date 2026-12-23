
import socket
import time
from rto import RTOEstimator
from packet import Packet, ACK

def stop_and_wait(sender_socket, receiver_address, packets):
    rto_estimator = RTOEstimator()
    MAX_RETRIES = 3

    sender_socket.settimeout(rto_estimator.rto)

    sender_socket.settimeout(TIMEOUT)

    for packet in packets:

        acknowledged = False

        for attempt in range(MAX_RETRIES):

            sender_socket.sendto(packet, receiver_address)
            print("Packet sent.")

            try:
                ack, receiver_address_received = sender_socket.recvfrom(1024)

                if ack.decode() == "ACK":
                    print("ACK received.")
                    acknowledged = True
                    break

                else:
                    print("Invalid ACK received.")

            except socket.timeout:
                print("Timeout! Resending packet.")

        if not acknowledged:
            print("Packet delivery failed.")
            return False

    print("All packets sent successfully.")
    return True
