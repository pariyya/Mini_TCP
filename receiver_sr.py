import socket
import time
from packet import Packet, ACK, DATA, ZWP

MSS = 1000
CONSUME_INTERVAL = 0.5


def receive_sr(receiver_socket, sender_address, buffer, expected_seq):

    print("Receiver is ready to receive DATA (SR).")
    receiver_socket.settimeout(0.1)

    reorder = {}  
    last_consume_time = time.monotonic()

    def send_ack(ack_num):
        ack = Packet(0, ack_num, ACK, buffer.get_rwnd())
        receiver_socket.sendto(ack.create_packet(), sender_address)

    while True:

        try:
            data, address = receiver_socket.recvfrom(65535)

            if address != sender_address or not Packet.verify_checksum(data):
                continue

            packet = Packet.parse_packet(data)
            if packet is None:
                continue

            if packet.flags & ZWP:
                send_ack(0)  

            elif packet.flags & DATA:
                seq = packet.seq_num

                if seq < expected_seq or seq in reorder:
                    send_ack(seq)  

                elif seq == expected_seq:
                    if buffer.add_packet(seq, packet.payload):
                        expected_seq += 1
                        print("Packet accepted:", seq)

                        
                        while expected_seq in reorder:
                            buffer.add_packet(expected_seq, reorder.pop(expected_seq))
                            print("Delivered from reorder buffer:", expected_seq)
                            expected_seq += 1

                        send_ack(seq)

                else:
                    stored = sum(len(p) for p in reorder.values())

                    
                    if stored + len(packet.payload) + MSS <= buffer.get_rwnd():
                        reorder[seq] = packet.payload
                        print("Buffered out-of-order packet:", seq)
                        send_ack(seq)

        except socket.timeout:
            pass

        if time.monotonic() - last_consume_time >= CONSUME_INTERVAL:
            if buffer.remove_packet() is not None:
                send_ack(0) 
            last_consume_time = time.monotonic()