
import hashlib
import json
import random
import socket

from channel import ChannelSocket
from control import META, END, message
from packet import Packet, SYN, ACK, FIN, DATA, ZWP
from teardown import close_receiver


PORT = 9000
RECEIVE_WINDOW = 65535


def serve():

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(
        socket.SOL_SOCKET,
        socket.SO_RCVBUF,
        4 * 1024 * 1024
    )

    sock.bind(("127.0.0.1", PORT))

    print(
        f"Mini-TCP Receiver ready on port {PORT}.",
        flush=True
    )

    client = None
    isn = None
    my_isn = None

    meta = None
    chunks = {}
    expected = None
    report = None
    reply = None

    while True:

        sock.settimeout(1)

        try:
            data, address = sock.recvfrom(65535)

        except socket.timeout:
            continue

        except ConnectionResetError:
            continue

        
        if not Packet.verify_checksum(data):

            packet = Packet.parse_packet(data)

            if client == address and packet is not None:
                print(
                    f"[CKSUM_ERR] Seq #{packet.seq_num - isn} "
                    "corrupted -> packet discarded."
                )
            else:
                print("[CKSUM_ERR] Corrupted packet discarded.")

            continue

        
        packet = Packet.parse_packet(data)

        if packet is None:
            print("[ERROR] Invalid packet received.")
            continue

        

        if packet.flags == SYN:

            client = address
            isn = packet.seq_num

            my_isn = random.randrange(1, 100000)

            meta = None
            chunks = {}
            expected = isn + 1
            report = None
            reply = None

            syn_ack = Packet(
                my_isn,
                isn + 1,
                SYN | ACK,
                RECEIVE_WINDOW
            )

            sock.sendto(
                syn_ack.create_packet(),
                address
            )

            print("[CONN] SYN received -> SYN-ACK sent.")

            continue

        
        if address != client:
            continue

      

        if packet.flags == META:

            try:
                new_meta = json.loads(packet.payload.decode())

                required = {
                    "mode",
                    "name",
                    "packets",
                    "delay_ms"
                }

                if not required.issubset(new_meta):
                    print("[ERROR] Invalid META information.")
                    continue

                if new_meta["mode"] not in (
                    "raw",
                    "stop_and_wait",
                    "gbn"
                ):
                    print("[ERROR] Unsupported transfer mode.")
                    continue

                meta = new_meta

                reply = ChannelSocket(
                    sock,
                    delay_ms=float(meta["delay_ms"])
                )

                print(
                    f"[META] File: {meta['name']} | "
                    f"Mode: {meta['mode']} | "
                    f"Packets: {meta['packets']}"
                )

                sock.sendto(
                    message(META | ACK, {}),
                    address
                )

            except (ValueError, TypeError, KeyError):
                print("[ERROR] Invalid META packet.")

     

        elif packet.flags == ZWP and meta is not None:

            ack = Packet(
                my_isn + 1,
                expected,
                ACK,
                RECEIVE_WINDOW
            )

            sock.sendto(
                ack.create_packet(),
                address
            )

            print("[ZWP] Probe received -> Window update sent.")

     

        elif packet.flags == DATA and meta is not None:

            seq = packet.seq_num

            # حالت RAW: دریافت بدون ACK و بدون کنترل ترتیب
            if meta["mode"] == "raw":

                chunks[seq] = packet.payload
                continue

          
            if seq == expected:

                chunks[seq] = packet.payload
                expected += 1

                print(
                    f"[DATA] Packet #{seq - isn} accepted."
                )

           
            elif seq > expected:

                print(
                    f"[OUT_OF_ORDER] Expected Seq #{expected - isn}, "
                    f"got #{seq - isn} -> discarded."
                )

          
            else:

                print(
                    f"[DUPLICATE] Packet #{seq - isn} received again."
                )

           
            ack = Packet(
                my_isn + 1,
                expected,
                ACK,
                RECEIVE_WINDOW
            )

            reply.sendto(
                ack.create_packet(),
                address
            )

          
            reply.flush()

      

        elif packet.flags == END and meta is not None:

            if report is None:

              
                content = b"".join(
                    chunks[seq]
                    for seq in sorted(chunks)
                )

                name = "recv_" + meta["name"]

                try:
                    with open(name, "wb") as file:
                        file.write(content)

                except OSError as error:
                    print("[ERROR] Cannot save file:", error)
                    continue

                missing = max(
                    0,
                    meta["packets"] - len(chunks)
                )

                extra = (
                    f" - missing {missing} packets"
                    if missing else ""
                )

                print(
                    f"[FILE] Saved {name} "
                    f"({len(content)} bytes{extra})."
                )

                report = {
                    "size": len(content),
                    "sha256": hashlib.sha256(content).hexdigest()
                }

           
            sock.sendto(
                message(END | ACK, report),
                address
            )

       

        elif packet.flags == FIN:

            print("[CONN] FIN received.")

            close_receiver(
                sock,
                address,
                packet,
                my_isn + 1
            )

            print("[CONN] Connection closed.")

            client = None
            isn = None
            my_isn = None
            meta = None
            chunks = {}
            expected = None
            report = None
            reply = None


if __name__ == "__main__":

    try:
        serve()

    except KeyboardInterrupt:
        print("\nReceiver stopped.")
