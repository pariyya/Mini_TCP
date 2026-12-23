import random
import socket
import time
import heapq
from packet import Packet

HOLD_LIMIT = 0.05
POLL_INTERVAL = 0.01

class ChannelSocket:

    def __init__(
        self,
        sock,
        loss=0.0,
        corrupt=0.0,
        delay_ms=0.0,
        reorder=0.0
    ):
        self.sock = sock
        self.loss = loss
        self.corrupt = corrupt
        self.delay = delay_ms / 1000
        self.reorder = reorder
        self.timeout = None
        self.pending = []
        self.counter = 0
        self.held = None
        self.held_deadline = None
        self._validate_parameters()

    def _validate_parameters(self):
        if not 0 <= self.loss <= 1:
            raise ValueError("Loss must be between 0 and 1")

        if not 0 <= self.corrupt <= 1:
            raise ValueError("Corruption must be between 0 and 1")

        if self.delay < 0:
            raise ValueError("Delay cannot be negative")

        if not 0 <= self.reorder <= 1:
            raise ValueError("Reordering must be between 0 and 1")

    def settimeout(self, value):
        self.timeout = value

    def sendto(self, data, address):

        packet = Packet.parse_packet(data)

        if packet is None:
            return len(data)

        seq = packet.seq_num

        if random.random() < self.loss:
            print(f"[LOSS] Seq #{seq} dropped")
            return len(data)

        if random.random() < self.corrupt:
            damaged = bytearray(data)

            index = random.randrange(len(damaged))
            bit = random.randrange(8)

            damaged[index] ^= 1 << bit
            data = bytes(damaged)

            print(f"[CORRUPT] Seq #{seq} bit flipped")

        now = time.monotonic()

        
        self._release_held_if_due(now)

        if self.held is None and random.random() < self.reorder:
            self.held = (data, address)
            self.held_deadline = now + HOLD_LIMIT

            print(f"[REORDER] Seq #{seq} held temporarily")
            return len(data)

        if self.held is not None:
           
            self._schedule(data, address, now + self.delay)

            old_data, old_address = self.held
            self._schedule(
                old_data,
                old_address,
                now + self.delay + HOLD_LIMIT
            )

            print(f"[REORDER] Releasing packets in changed order")

            self.held = None
            self.held_deadline = None

        else:
            self._schedule(data, address, now + self.delay)

        self._deliver_ready()

        return len(data)

    def _schedule(self, data, address, delivery_time):
        self.counter += 1

        heapq.heappush(
            self.pending,
            (delivery_time, self.counter, data, address)
        )

    def _release_held_if_due(self, now):
        if self.held is not None and now >= self.held_deadline:
            data, address = self.held

            self._schedule(
                data,
                address,
                now + self.delay
            )

            self.held = None
            self.held_deadline = None

    def _deliver_ready(self):
        now = time.monotonic()

        self._release_held_if_due(now)

        while self.pending and self.pending[0][0] <= now:
            _, _, data, address = heapq.heappop(self.pending)

            self.sock.sendto(data, address)

    def recvfrom(self, size):

        start = time.monotonic()

        while True:

            self._deliver_ready()

            now = time.monotonic()

            if self.timeout is not None:
                remaining = self.timeout - (now - start)

                if remaining <= 0:
                    raise socket.timeout()

            else:
                remaining = POLL_INTERVAL

            wait_time = min(POLL_INTERVAL, remaining)

            if self.pending:
                until_delivery = max(
                    0,
                    self.pending[0][0] - now
                )
                wait_time = min(wait_time, until_delivery)

            if self.held is not None:
                until_release = max(
                    0,
                    self.held_deadline - now
                )
                wait_time = min(wait_time, until_release)

            self.sock.settimeout(wait_time)

            try:
                return self.sock.recvfrom(size)

            except socket.timeout:
                continue
