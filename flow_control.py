class ReceiveBuffer:
    def __init__(self, capacity=5000):
        self.capacity = capacity
        self.buffer = []
        self.used = 0

    def add_packet(self, seq_num, payload):
        payload_size = len(payload)

        if self.used + payload_size > self.capacity:
            return False

        self.buffer.append((seq_num, payload))
        self.used += payload_size
        return True

    def remove_packet(self):
        if not self.buffer:
            return None

        seq_num, payload = self.buffer.pop(0)
        self.used -= len(payload)

        return seq_num, payload

    def get_rwnd(self):
        return self.capacity - self.used