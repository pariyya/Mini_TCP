import os
import queue
import random
import threading
import time

from packet import Packet, DATA

HOLD_LIMIT = 0.05


class ChannelSocket:
    def __init__(self, sock, loss=0.0, corrupt=0.0, delay_ms=0.0, reorder=0.0, isn=0, raw=False):
        self.sock, self.loss, self.corrupt, self.reorder = sock, loss, corrupt, reorder
        self.delay = delay_ms / 1000
        self.isn = isn
        self.raw = raw
        self.held = None
        self.lock = threading.RLock()
        self.timers = []
        self.data_attempts = 0
        self.data_bytes = 0
        self.drop_once = {int(n) for n in os.environ.get("MINITCP_DROP", "").split(",") if n}
        self.outbox = queue.Queue()
        if self.delay > 0:
            threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        while True:
            due, data, address = self.outbox.get()
            time.sleep(max(0, due - time.monotonic()))
            try:
                self.sock.sendto(data, address)
            except OSError:
                pass
            self.outbox.task_done()

    def settimeout(self, value):
        self.sock.settimeout(value)

    def recvfrom(self, size):
        return self.sock.recvfrom(size)

    def sendto(self, data, address):
        packet = Packet.parse_packet(data)
        if packet is None or not packet.flags & DATA:
            self._deliver(data, address)
            return len(data)

        self.data_attempts += 1
        self.data_bytes += len(packet.payload)
        number = packet.seq_num - self.isn

        forced = number in self.drop_once
        self.drop_once.discard(number)
        if forced or random.random() < self.loss:
            print(f"[LOSS] Seq #{number} dropped by channel"
                  + (" (raw UDP: no retransmission)" if self.raw else ""))
            return len(data)

        if random.random() < self.corrupt:
            damaged = bytearray(data)
            damaged[random.randrange(len(damaged))] ^= 1 << random.randrange(8)
            data = bytes(damaged)
            print(f"[CORRUPT] Seq #{number} bit flipped by channel")

        with self.lock:
            if self.held is None and random.random() < self.reorder:
                print(f"[REORDER] Seq #{number} delayed behind Seq #{number + 1}")
                self.held = (data, address)
                self._later(HOLD_LIMIT, self._release)
                return len(data)

        self._deliver(data, address)
        self._release()
        return len(data)

    def _release(self):
        with self.lock:
            held, self.held = self.held, None
        if held:
            self._deliver(*held)

    def _deliver(self, data, address):
        if self.delay > 0:
            self.outbox.put((time.monotonic() + self.delay, data, address))
        else:
            self.sock.sendto(data, address)

    def _later(self, seconds, function, *args):
        timer = threading.Timer(seconds, function, args)
        with self.lock:
            self.timers.append(timer)
        timer.start()

    def flush(self):
        i = 0
        while i < len(self.timers):
            self.timers[i].join()
            i += 1
        self.timers.clear()
        self.outbox.join()
