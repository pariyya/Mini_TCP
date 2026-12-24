
import hashlib
import os
import random
import shlex
import socket
import time
from channel import ChannelSocket
from control import META, END, request
from cwnd_plot import plot_cwnd, plot_comparison
from GBN import gbn
from selective_repeat import sr
from packet import Packet, SYN, ACK, DATA
from send_file import Chunk
from stop_and_wait import stop_and_wait
from teardown import close_sender
from dashboard import Dashboard

RECEIVER = ("127.0.0.1", 9000)
MODES = {"raw": "raw", "wait_and_stop": "stop_and_wait",
         "stop_and_wait": "stop_and_wait", "gbn": "gbn", "sr": "sr"}
SYN_TRIES = 5

last_reno = None
dashboard = Dashboard()

def handshake(sock, isn):
    sock.settimeout(0.5)
    for attempt in range(1, SYN_TRIES + 1):
        sock.sendto(Packet(isn, 0, SYN, 65535).create_packet(), RECEIVER)
        try:
            data, source = sock.recvfrom(1024)
        except (socket.timeout, ConnectionResetError):
            print(f"[CONN] Sending SYN (attempt {attempt}/{SYN_TRIES})... TIMEOUT")
            continue
        reply = Packet.parse_packet(data)
        if (source == RECEIVER and Packet.verify_checksum(data)
                and reply.flags == SYN | ACK and reply.ack_num == isn + 1):
            sock.sendto(Packet(isn + 1, reply.seq_num + 1, ACK, 65535).create_packet(), RECEIVER)
            print("[CONN] SYN -> SYN-ACK -> ACK (ESTABLISHED)")
            return True
    return False


def show(mode, status, file, packets="-", seconds="-", speed="- | Goodput: -",
         rtt="- | Final RTO: -", integrity="-"):
    print(f"Mode : {mode}\nStatus : {status}\nFile : {file}\nPackets Sent : {packets}\n"
          f"Completion Time : {seconds}\nThroughput : {speed}\n"
          f"Final EstRTT : {rtt}\nIntegrity : {integrity}")


def send(path, mode, loss, corrupt, delay, reorder, algorithm="reno"):
    global last_reno

    size = os.path.getsize(path)
    with open(path, "rb") as file:
        digest = hashlib.sha256(file.read()).hexdigest()

    isn = random.randrange(1, 100000)
    packets = [Packet(seq, 0, DATA, 65535, chunk).create_packet()
               for seq, chunk in Chunk(path, isn)]
    name = os.path.basename(path)
    label = f"{name} ({size} bytes)"
    dashboard.update_dashboard(
        mode=mode,
        filename=name,
        sent=0,
        ack=0,
        retries=0,
        progress=0,
        status="Starting transmission..."
    )
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    channel = ChannelSocket(sock, loss, corrupt, delay, reorder, isn)
    stats = {"timeouts": 0, "fast": 0, "reno": None, "estimator": None}

    def counts():
        rtx = 0 if mode == "raw" else max(0, channel.data_attempts - len(packets))
        return (f"{channel.data_attempts} (Retransmissions: {rtx}, "
                f"FastRtx: {stats['fast']}, Timeouts: {stats['timeouts']})")

    try:
        start = time.monotonic()
        if not handshake(sock, isn):
            stats["timeouts"] = SYN_TRIES
            show(mode, "CONNECTION_ERROR", label, counts(), f"{time.monotonic() - start:.2f} s")
            return

        info = {"mode": mode, "name": name, "packets": len(packets), "delay_ms": delay}
        ok = request(sock, RECEIVER, META, info) is not None

        start = time.monotonic()
        report = None
        if ok:
            if mode == "raw":
                for data in packets:
                    channel.sendto(data, RECEIVER)
                    time.sleep(0.0002)
            elif mode == "gbn":
                ok = gbn(channel, RECEIVER, packets, stats=stats, isn=isn, algorithm=algorithm)
                last_reno = stats["reno"]
            elif mode == "sr":
                ok = sr(channel, RECEIVER, packets, stats=stats, isn=isn)
                last_reno = stats["reno"]
            else:
                ok = stop_and_wait(channel, RECEIVER, packets, stats, isn)

        channel.flush()
        if ok:
            report = request(sock, RECEIVER, END, {})
        seconds = time.monotonic() - start

        if report is None:
            show(mode, "CONNECTION_ERROR", label, counts(), f"{seconds:.2f} s")
            return

        estimator = stats["estimator"]
        close_sender(sock, RECEIVER, isn + len(packets) + 1,
                     estimator.rto if estimator else 0.5)

        rtt = "- | Final RTO: -"
        if estimator and estimator.estimated_rtt is not None:
            rtt = (f"{estimator.estimated_rtt * 1000:.1f} ms | "
                   f"Final RTO: {estimator.rto * 1000:.1f} ms")
        speed = (f"{channel.data_bytes / 1024 / seconds:.2f} KiB/s | "
                 f"Goodput: {report['size'] / 1024 / seconds:.2f} KiB/s")
        show(mode, "OK", label, counts(), f"{seconds:.2f} s", speed, rtt,
             "MATCH" if report["sha256"] == digest else "MISMATCH")

        if report["sha256"] != digest:
            return

        return {
            "seconds": seconds,
            "goodput": report["size"] / 1024 / seconds,
            "reno": stats["reno"]
        }

    finally:
        channel.flush()
        sock.close()


def compare_cc(path, loss, delay):
    global last_reno

    previous_reno = last_reno

    try:
        print("\n[CC] Running TCP Reno...")
        reno_result = send(path, "gbn", loss, 0, delay, 0, "reno")

        if reno_result is None:
            print("Reno transmission failed!")
            return

        print("\n[CC] Running TCP Tahoe...")
        tahoe_result = send(path, "gbn", loss, 0, delay, 0, "tahoe")

        if tahoe_result is None:
            print("Tahoe transmission failed!")
            return

        print("\nCongestion Control Comparison")
        print(f"{'Algorithm':<12}{'Time (s)':<15}{'Goodput (KiB/s)'}")
        print(f"{'Reno':<12}{reno_result['seconds']:<15.2f}{reno_result['goodput']:.2f}")
        print(f"{'Tahoe':<12}{tahoe_result['seconds']:<15.2f}{tahoe_result['goodput']:.2f}")

        plot_comparison(
            reno_result["reno"].cwnd_history,
            tahoe_result["reno"].cwnd_history
        )
    finally:
        last_reno = previous_reno


def main():
    print("Mini-TCP Sender ready.")
    while True:
        try:
            words = shlex.split(input("Enter command: "), posix=False)
        except (EOFError, KeyboardInterrupt):
            words = ["exit"]
        except ValueError:
            words = ["?"]

        if words == ["exit"]:
            print("Bye.")
            return

        if words == ["plot"]:
            if last_reno is None:
                print("No gbn or sr transfer to plot.")
            else:
                plot_cwnd(last_reno.cwnd_history, last_reno.ssthresh_history)
            continue

        if words and words[0] == "compare_cc":
            path = words[1].strip("\"'") if len(words) > 1 else "-"
            try:
                _, _, loss, delay = words
                loss, delay = map(float, (loss, delay))

                if not (0 <= loss <= 1 and 0 <= delay < float("inf")):
                    raise ValueError

                with open(path, "rb"):
                    pass

            except (ValueError, OSError):
                show("-", "INVALID_INPUT", path)
                continue

            try:
                compare_cc(path, loss, delay)
            except OSError as error:
                print("Network error:", error)
                show("gbn", "CONNECTION_ERROR", path)

            continue

        path = words[1].strip("\"'") if len(words) > 1 else "-"
        try:
            command, _, mode, loss, corrupt, delay, reorder = words
            loss, corrupt, delay, reorder = map(float, (loss, corrupt, delay, reorder))
            valid = (command == "send" and mode in MODES and 0 <= loss <= 1
                     and 0 <= corrupt <= 1 and 0 <= reorder <= 1
                     and 0 <= delay < float("inf"))
            with open(path, "rb"):
                pass
        except (ValueError, OSError):
            valid = False

        if not valid:
            show("-", "INVALID_INPUT", path)
            continue

        try:
            send(path, MODES[mode], loss, corrupt, delay, reorder)
        except OSError as error:
            print("Network error:", error)
            show(MODES[mode], "CONNECTION_ERROR", path)


if __name__ == "__main__":
    main()

import hashlib
import os
import random
import shlex
import socket
import time
from channel import ChannelSocket
from control import META, END, request
from cwnd_plot import plot_cwnd
from GBN import gbn
from selective_repeat import sr
from packet import Packet, SYN, ACK, DATA
from send_file import Chunk
from stop_and_wait import stop_and_wait
from teardown import close_sender

RECEIVER = ("127.0.0.1", 9000)
MODES = {"raw": "raw", "wait_and_stop": "stop_and_wait",
         "stop_and_wait": "stop_and_wait", "gbn": "gbn", "sr": "sr"}
SYN_TRIES = 5

last_reno = None


def handshake(sock, isn):
    sock.settimeout(0.5)
    for attempt in range(1, SYN_TRIES + 1):
        sock.sendto(Packet(isn, 0, SYN, 65535).create_packet(), RECEIVER)
        try:
            data, source = sock.recvfrom(1024)
        except (socket.timeout, ConnectionResetError):
            print(f"[CONN] Sending SYN (attempt {attempt}/{SYN_TRIES})... TIMEOUT")
            continue
        reply = Packet.parse_packet(data)
        if (source == RECEIVER and Packet.verify_checksum(data)
                and reply.flags == SYN | ACK and reply.ack_num == isn + 1):
            sock.sendto(Packet(isn + 1, reply.seq_num + 1, ACK, 65535).create_packet(), RECEIVER)
            print("[CONN] SYN -> SYN-ACK -> ACK (ESTABLISHED)")
            return True
    return False


def show(mode, status, file, packets="-", seconds="-", speed="- | Goodput: -",
         rtt="- | Final RTO: -", integrity="-"):
    print(f"Mode : {mode}\nStatus : {status}\nFile : {file}\nPackets Sent : {packets}\n"
          f"Completion Time : {seconds}\nThroughput : {speed}\n"
          f"Final EstRTT : {rtt}\nIntegrity : {integrity}")


def send(path, mode, loss, corrupt, delay, reorder):
    global last_reno

    size = os.path.getsize(path)
    with open(path, "rb") as file:
        digest = hashlib.sha256(file.read()).hexdigest()

    isn = random.randrange(1, 100000)
    packets = [Packet(seq, 0, DATA, 65535, chunk).create_packet()
               for seq, chunk in Chunk(path, isn)]
    name = os.path.basename(path)
    label = f"{name} ({size} bytes)"
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    channel = ChannelSocket(sock, loss, corrupt, delay, reorder, isn)
    stats = {"timeouts": 0, "fast": 0, "reno": None, "estimator": None}

    def counts():
        rtx = 0 if mode == "raw" else max(0, channel.data_attempts - len(packets))
        return (f"{channel.data_attempts} (Retransmissions: {rtx}, "
                f"FastRtx: {stats['fast']}, Timeouts: {stats['timeouts']})")

    try:
        start = time.monotonic()
        if not handshake(sock, isn):
            stats["timeouts"] = SYN_TRIES
            show(mode, "CONNECTION_ERROR", label, counts(), f"{time.monotonic() - start:.2f} s")
            return

        info = {"mode": mode, "name": name, "packets": len(packets), "delay_ms": delay}
        ok = request(sock, RECEIVER, META, info) is not None

        start = time.monotonic()
        report = None
        if ok:
            if mode == "raw":
                for data in packets:
                    channel.sendto(data, RECEIVER)
                    time.sleep(0.0002)
            elif mode in ("gbn", "sr"):
                ok = (gbn if mode == "gbn" else sr)(channel, RECEIVER, packets, stats=stats, isn=isn)
                last_reno = stats["reno"]
            else:
                ok = stop_and_wait(channel, RECEIVER, packets, stats, isn)

        channel.flush()
        if ok:
            report = request(sock, RECEIVER, END, {})
        seconds = time.monotonic() - start

        if report is None:
            show(mode, "CONNECTION_ERROR", label, counts(), f"{seconds:.2f} s")
            return

        estimator = stats["estimator"]
        close_sender(sock, RECEIVER, isn + len(packets) + 1,
                     estimator.rto if estimator else 0.5)

        rtt = "- | Final RTO: -"
        if estimator and estimator.estimated_rtt is not None:
            rtt = (f"{estimator.estimated_rtt * 1000:.1f} ms | "
                   f"Final RTO: {estimator.rto * 1000:.1f} ms")
        safe_seconds = max(seconds, 0.001)

        speed = (f"{channel.data_bytes / 1024 / safe_seconds:.2f} KiB/s | "
                 f"Goodput: {report['size'] / 1024 / safe_seconds:.2f} KiB/s")
        show(mode, "OK", label, counts(), f"{seconds:.2f} s", speed, rtt,
             "MATCH" if report["sha256"] == digest else "MISMATCH")
    finally:
        channel.flush()
        sock.close()


def main():
    print("Mini-TCP Sender ready.")
    while True:
        try:
            words = shlex.split(input("Enter command: "), posix=False)
        except (EOFError, KeyboardInterrupt):
            words = ["exit"]
        except ValueError:
            words = ["?"]

        if words == ["exit"]:
            print("Bye.")
            return

        if words == ["plot"]:
            if last_reno is None:
                print("No gbn or sr transfer to plot.")
            else:
                plot_cwnd(last_reno.cwnd_history, last_reno.ssthresh_history)
            continue

        path = words[1].strip("\"'") if len(words) > 1 else "-"
        try:
            command, _, mode, loss, corrupt, delay, reorder = words
            loss, corrupt, delay, reorder = map(float, (loss, corrupt, delay, reorder))
            valid = (command == "send" and mode in MODES and 0 <= loss <= 1
                     and 0 <= corrupt <= 1 and 0 <= reorder <= 1
                     and 0 <= delay < float("inf"))
            with open(path, "rb"):
                pass
        except (ValueError, OSError):
            valid = False

        if not valid:
            show("-", "INVALID_INPUT", path)
            continue

        try:
            send(path, MODES[mode], loss, corrupt, delay, reorder)
        except OSError as error:
            print("Network error:", error)
            show(MODES[mode], "CONNECTION_ERROR", path)


if __name__ == "__main__":
    main()

