import hashlib
import json
import random
import socket
import sys
import time

from channel import ChannelSocket
from control import META, END, message
from flow_control import ReceiveBuffer
from packet import Packet, SYN, ACK, FIN, DATA, ZWP
from teardown import close_receiver

PORT = 9000
WINDOW = 65535
MSS = 1000
FLOW_BUFFER = 4000
READ_INTERVAL = 0.02


def serve(flow=False):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
    sock.bind(("127.0.0.1", PORT))
    print(f"Mini-TCP Receiver ready on port {PORT}.", flush=True)

    client = meta = buffer = None
    isn = 0
    last_read = time.monotonic()

    def window():
        return buffer.get_rwnd() if flow else WINDOW

    def send_ack(number):
        reply.sendto(Packet(my_isn + 1, number, ACK, window()).create_packet(), client)

    def current_ack():
        return 0 if meta["mode"] == "sr" else expected

    def deliver(payload):
        return not flow or buffer.add_packet(expected, payload)

    while True:
        if flow and client and meta and time.monotonic() - last_read >= READ_INTERVAL:
            last_read = time.monotonic()
            free = buffer.get_rwnd()
            if buffer.remove_packet() is not None and free < MSS:
                send_ack(current_ack())

        sock.settimeout(READ_INTERVAL if flow and client else 1)
        try:
            data, address = sock.recvfrom(65535)
        except (socket.timeout, ConnectionResetError):
            continue

        packet = Packet.parse_packet(data)
        if not Packet.verify_checksum(data):
            if address == client and packet is not None:
                print(f"[CKSUM_ERR] Seq #{packet.seq_num - isn} corrupted -> packet discarded.")
            else:
                print("[CKSUM_ERR] Corrupted packet discarded.")
            continue

        if packet.flags == SYN:
            if address == client and packet.seq_num == isn:
                sock.sendto(Packet(my_isn, isn + 1, SYN | ACK, window()).create_packet(), address)
                continue
            client, isn = address, packet.seq_num
            my_isn = random.randrange(1, 100000)
            buffer = ReceiveBuffer(FLOW_BUFFER)
            meta, chunks, expected, report = None, {}, isn + 1, None
            sock.sendto(Packet(my_isn, isn + 1, SYN | ACK, window()).create_packet(), address)
            continue

        if address != client:
            continue

        if packet.flags == META:
            meta = json.loads(packet.payload.decode())
            reply = ChannelSocket(sock, delay_ms=meta["delay_ms"])
            sock.sendto(message(META | ACK, {}), address)

        elif meta is None:
            continue

        elif packet.flags == ZWP:
            send_ack(current_ack())

        elif packet.flags == DATA:
            seq = packet.seq_num
            mode = meta["mode"]

            if mode == "raw":
                chunks[seq] = packet.payload

            elif mode == "sr":
                if seq < expected or seq in chunks:
                    send_ack(seq)
                elif seq == expected:
                    if deliver(packet.payload):
                        chunks[seq] = packet.payload
                        expected += 1
                        while expected in chunks and deliver(chunks[expected]):
                            expected += 1
                        send_ack(seq)
                else:
                    waiting = sum(len(chunks[s]) for s in chunks if s > expected)
                    if not flow or waiting + len(packet.payload) + MSS <= buffer.get_rwnd():
                        chunks[seq] = packet.payload
                        print(f"[BUFFERED] Seq #{seq - isn} out of order (SR).")
                        send_ack(seq)

            else:
                if seq == expected:
                    if deliver(packet.payload):
                        chunks[seq] = packet.payload
                        expected += 1
                elif seq > expected:
                    print(f"[OUT_OF_ORDER] Expected Seq #{expected - isn}, got #{seq - isn} "
                          f"-> discarded, resent ACK #{expected - isn}.")
                send_ack(expected)

        elif packet.flags == END:
            if report is None:
                content = b"".join(chunks[s] for s in sorted(chunks))
                name = "recv_" + meta["name"]
                try:
                    with open(name, "wb") as file:
                        file.write(content)
                except OSError as error:
                    print("Cannot save file:", error)
                    continue
                missing = max(0, meta["packets"] - len(chunks))
                extra = f" - missing {missing} packets" if missing else ""
                print(f"Saved {name} ({len(content)} bytes{extra}).")
                report = {"size": len(content), "sha256": hashlib.sha256(content).hexdigest()}
            sock.sendto(message(END | ACK, report), address)

        elif packet.flags == FIN:
            reply.flush()
            close_receiver(sock, address, packet, my_isn + 1)
            client = meta = None


def run(flow=False):
    try:
        serve(flow)
    except KeyboardInterrupt:
        print("\nReceiver stopped.")


if __name__ == "__main__":
    run(flow="flow" in sys.argv)