import struct
SYN = 0x01
ACK = 0x02
FIN = 0x04
DATA = 0x08
ZWP = 0x10

HEADER_FORMAT = "!IIBIHH"


class Packet:

    HEADER_FORMAT = HEADER_FORMAT
    HEADER_SIZE = struct.calcsize(HEADER_FORMAT)

    def __init__(self, seq_num, ack_num, flags, window, payload=b""):
        self.seq_num = seq_num
        self.ack_num = ack_num
        self.flags = flags
        self.window = window
        self.payload = payload
        self.checksum = 0

    @staticmethod
    def _validate_uint(value, bits, field_name):
        if isinstance(value, bool) or not isinstance(value, int):
           raise ValueError(f"{field_name} must be an integer")

        if not 0 <= value < (1 << bits):
           raise ValueError(f"{field_name} must fit in uint{bits}")

    def create_packet(self):

       
        if not isinstance(self.payload, bytes):
           raise ValueError("payload must be bytes")

        self._validate_uint(self.seq_num, 32, "seq_num")
        self._validate_uint(self.ack_num, 32, "ack_num")
        self._validate_uint(self.flags, 8, "flags")
        self._validate_uint(self.window, 32, "window")

        payload_len = len(self.payload)
        self._validate_uint(payload_len, 16, "payload_len")


        header = struct.pack(
            HEADER_FORMAT,
            self.seq_num,
            self.ack_num,
            self.flags,
            self.window,
            payload_len,
            0
        )

        packet_data = header + self.payload

        self.checksum = self.calculate_checksum(packet_data)

        header = struct.pack(
            HEADER_FORMAT,
            self.seq_num,
            self.ack_num,
            self.flags,
            self.window,
            payload_len,
            self.checksum
        )

        return header + self.payload

    @classmethod
    def parse_packet(cls, packet_data):

        if not isinstance(packet_data, bytes):
           return None

        if len(packet_data) < cls.HEADER_SIZE:
           return None

        header = packet_data[:cls.HEADER_SIZE]

        try:
            fields = struct.unpack(cls.HEADER_FORMAT, header)
        except struct.error:
            return None

        seq_num = fields[0]
        ack_num = fields[1]
        flags = fields[2]
        window = fields[3]
        payload_len = fields[4]
        checksum = fields[5]

        payload = packet_data[cls.HEADER_SIZE:]

        if len(payload) != payload_len:
            return None

        packet = cls(seq_num, ack_num, flags, window, payload)
        packet.checksum = checksum

        return packet

    @staticmethod
    def calculate_checksum(data):

        if len(data) % 2 == 1:
            data += b'\x00'

        total = 0

        for i in range(0, len(data), 2):

            word = (data[i] << 8) | data[i + 1]

            total += word
            total = (total & 0xFFFF) + (total >> 16)

        checksum = (~total) & 0xFFFF

        return checksum

    @classmethod
    def verify_checksum(cls, packet_data):

        if not isinstance(packet_data, bytes):
            return False

        if len(packet_data) < cls.HEADER_SIZE:
            return False

        header = packet_data[:cls.HEADER_SIZE]

        try:
           fields = list(struct.unpack(cls.HEADER_FORMAT, header))
        except struct.error:
            return False
        received_checksum = fields[5]
        payload_len = fields[4]

        payload = packet_data[cls.HEADER_SIZE:]

        if len(payload) != payload_len:
            return False

        fields[5] = 0

        zero_header = struct.pack(cls.HEADER_FORMAT, *fields)

        data = zero_header + payload

        calculated_checksum = cls.calculate_checksum(data)

        return calculated_checksum == received_checksum
