import hashlib
import json
import random
import socket
from channel import ChannelSocket
from control import META, END, message
from packet import Packet, SYN, ACK, FIN, DATA
from teardown import close_receiver

PORT = 9000


def serve():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
    sock.bind(("127.0.0.1", PORT))
    print(f"Mini-TCP Receiver ready on port {PORT}.", flush=True)

    client = None

    while True:
        sock.settimeout(1)
        try:
            data, address = sock.recvfrom(65535)
        except socket.timeout:
            continue
        except ConnectionResetError:  
            continue

        packet = Packet.parse_packet(data)
        if not Packet.verify_checksum(data):
            if client == address and packet is not None:
                print(f"[CKSUM_ERR] Seq #{packet.seq_num - isn} corrupted -> packet discarded.")
            elif client == address:
                print("[CKSUM_ERR] corrupted packet discarded.")
            continue

        if packet.flags == SYN:  # new connection
            client, isn = address, packet.seq_num
            my_isn = random.randrange(1, 100000)
            meta, chunks, expected, report = None, {}, isn + 1, None
            sock.sendto(Packet(my_isn, isn + 1, SYN | ACK, 65535).create_packet(), address)
            continue

        if address != client:
            continue

        if packet.flags == META:
            meta = json.loads(packet.payload)
            reply = ChannelSocket(sock, delay_ms=meta["delay_ms"])  
            sock.sendto(message(META | ACK, {}), address)

        elif packet.flags == DATA and meta:
            seq = packet.seq_num
            if meta["mode"] == "raw":
                chunks[seq] = packet.payload
                continue
            if seq == expected:
                chunks[seq] = packet.payload
                expected += 1
            elif seq > expected:
                print(f"[OUT_OF_ORDER] Expected Seq #{expected - isn}, got #{seq - isn} "
                      f"-> discarded, resent ACK #{expected - isn}.")
            reply.sendto(Packet(my_isn + 1, expected, ACK, 65535).create_packet(), address)

        elif packet.flags == END and meta:
            if report is None:
                content = b"".join(chunks[s] for s in sorted(chunks))
                name = "recv_" + meta["name"]
                with open(name, "wb") as file:
                    file.write(content)
                missing = meta["packets"] - len(chunks)
                extra = f" - missing {missing} packets" if missing else ""
                print(f"Saved {name} ({len(content)} bytes{extra}).")
                report = {"size": len(content), "sha256": hashlib.sha256(content).hexdigest()}
            sock.sendto(message(END | ACK, report), address)

        elif packet.flags == FIN:
            close_receiver(sock, address, packet, my_isn + 1)
            client = None


if __name__ == "__main__":
    try:
        serve()
    except KeyboardInterrupt:
        print("Receiver stopped.")