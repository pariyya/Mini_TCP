import socket
import time

from packet import Packet, ACK
from rto import RTOEstimator

MAX_RETRIES = 8


def stop_and_wait(sock, address, packets, stats, isn):
    estimator = stats["estimator"] = RTOEstimator()

    for data in packets:
        seq = Packet.parse_packet(data).seq_num

        for attempt in range(MAX_RETRIES):
            sent_at = time.monotonic()
            sock.sendto(data, address)
            deadline = sent_at + estimator.rto
            acked = False

            while not acked and time.monotonic() < deadline:
                sock.settimeout(max(0.001, deadline - time.monotonic()))
                try:
                    reply, source = sock.recvfrom(1024)
                except (socket.timeout, ConnectionResetError):
                    break
                if source == address and Packet.verify_checksum(reply):
                   ack = Packet.parse_packet(reply)

                   if ack is not None:
                        acked = (
                            ack.flags == ACK
                            and ack.ack_num == seq + 1
                        )
            if acked:
                if attempt == 0:
                    estimator.update(time.monotonic() - sent_at)
                if attempt:
                    print(f"[ACK] Seq #{seq - isn} confirmed")
                break

            stats["timeouts"] += 1
            print(f"[TIMEOUT] Seq #{seq - isn} (RTO = {estimator.rto * 1000:.1f} ms) "
                  f"-> [RETRANSMIT] Seq #{seq - isn}")
            estimator.backoff()
        else:
            return False
    return True
