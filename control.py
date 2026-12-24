import json
import socket
import time

from packet import Packet, ACK

META = 0x20
END = 0x40
TRIES = 8


def message(flags, info, seq=0):
    return Packet(seq, 0, flags, 65535, json.dumps(info).encode()).create_packet()


def request(sock, address, flags, info):
    for _ in range(TRIES):
        sock.sendto(message(flags, info), address)
        deadline = time.monotonic() + 0.5
        while time.monotonic() < deadline:
            sock.settimeout(max(0.01, deadline - time.monotonic()))
            try:
                data, source = sock.recvfrom(65535)
            except (socket.timeout, ConnectionResetError):
                break
            if source == address and Packet.verify_checksum(data):
                packet = Packet.parse_packet(data)
                if packet.flags == flags | ACK:
                    return json.loads(packet.payload)
    return None
