
import socket
import time
from rto import RTOEstimator
from packet import Packet, ACK

def stop_and_wait(sender_socket, receiver_address, packets):
    rto_estimator = RTOEstimator()
    MAX_RETRIES = 3
    packets_sent = 0
    retransmissions = 0
    timeouts = 0

    sender_socket.settimeout(rto_estimator.rto)

    
    for packet_data in packets:

        packet = Packet.parse_packet(packet_data)

        if packet is None:
           print("Invalid packet.")
           return False

        acknowledged = False

        for attempt in range(MAX_RETRIES):

            send_time = time.monotonic()
            sender_socket.sendto(packet_data, receiver_address)
            packets_sent += 1

            if attempt > 0:
                retransmissions += 1
            print("Packet sent.")

            try:
              while True:
                ack, receiver_address_received = sender_socket.recvfrom(1024)

                if receiver_address_received != receiver_address:
                    print("Unexpected ACK source.")
                    continue

                if not Packet.verify_checksum(ack):
                    print("Invalid ACK checksum.")
                    continue

                ack_packet = Packet.parse_packet(ack)

                if ack_packet is None:
                    print("Invalid ACK packet.")
                    continue

                if not (ack_packet.flags & ACK):
                    print("Received packet is not an ACK.")
                    continue

                if ack_packet.ack_num != packet.seq_num + 1:
                   print("Incorrect ACK number.")
                   continue

                print("ACK received.")
                acknowledged = True

                if attempt == 0:
                    sample_rtt = time.monotonic() - send_time
                    new_rto = rto_estimator.update(sample_rtt)
                    sender_socket.settimeout(new_rto)
                    print(f"New RTO: {new_rto:.3f} seconds")

                break

            except socket.timeout:
                timeouts += 1
                print("Timeout! Resending packet.")
                sender_socket.settimeout(rto_estimator.rto)

        if not acknowledged:
            print("Packet delivery failed.")
            return False

    print("All packets sent successfully.")
    print("Packets sent:", packets_sent)
    print("Retransmissions:", retransmissions)
    print("Timeouts:", timeouts)
    return True
