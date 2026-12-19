
import struct

HEADER_FORMAT = "!IIBBIH"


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

    def create_packet(self):
        payload_len = len(self.payload)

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

        if len(packet_data) < cls.HEADER_SIZE:
            return None

        header = packet_data[:cls.HEADER_SIZE]

        fields = struct.unpack(cls.HEADER_FORMAT, header)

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

        if len(packet_data) < cls.HEADER_SIZE:
            return False

        header = packet_data[:cls.HEADER_SIZE]

        fields = list(struct.unpack(cls.HEADER_FORMAT, header))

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
