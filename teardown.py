import socket
import time

from packet import Packet, ACK, FIN

MAX_RETRIES = 5
TIMEOUT = 0.5


def _send(sock, address, seq, ack, flags):
    sock.sendto(Packet(seq, ack, flags, 0).create_packet(), address)


def _receive(sock, address, timeout=TIMEOUT):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        sock.settimeout(max(0.01, deadline - time.monotonic()))
        try:
            data, source = sock.recvfrom(65535)
        except (socket.timeout, ConnectionResetError):
            break
        if source == address and Packet.verify_checksum(data):
            return Packet.parse_packet(data)
    return None


def close_sender(sock, address, seq, rto=TIMEOUT):
    for _ in range(MAX_RETRIES):
        _send(sock, address, seq, 0, FIN)
        while True:
            packet = _receive(sock, address)
            if packet is None:
                break
            if packet.flags & FIN:
                _send(sock, address, seq + 1, packet.seq_num + 1, ACK)
                end = time.monotonic() + 2 * rto
                while time.monotonic() < end:
                    again = _receive(sock, address, max(0.01, end - time.monotonic()))
                    if again is not None and again.flags & FIN:
                        _send(sock, address, seq + 1, again.seq_num + 1, ACK)
                print("[CONN] FIN -> ACK -> FIN -> ACK (TIME_WAIT -> CLOSED)")
                return True
    return False


def close_receiver(sock, address, fin_packet, seq):
    ack = fin_packet.seq_num + 1
    for _ in range(MAX_RETRIES):
        _send(sock, address, seq, ack, ACK)
        _send(sock, address, seq, ack, FIN)
        packet = _receive(sock, address)
        if packet is not None and packet.flags == ACK and packet.ack_num == seq + 1:
            return True
    return False
