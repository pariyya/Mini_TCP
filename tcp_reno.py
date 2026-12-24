MSS = 1000
INITIAL_CWND = MSS
INITIAL_SSTHRESH = 16 * MSS

class TCPReno:
    def __init__(self):
        self.cwnd = INITIAL_CWND
        self.ssthresh = INITIAL_SSTHRESH
        self.duplicate_ack_count = 0
        self.state = "SLOW_START"
        self.cwnd_history = [self.cwnd / MSS]
        self.ssthresh_history = [self.ssthresh / MSS]

    def save_history(self):
        self.cwnd_history.append(self.cwnd / MSS)
        self.ssthresh_history.append(self.ssthresh / MSS)

    def on_new_ack(self):
        self.duplicate_ack_count = 0
        if self.state == "FAST_RECOVERY":
            self.cwnd = self.ssthresh
            self.state = "CONGESTION_AVOIDANCE"

        elif self.cwnd < self.ssthresh:
            self.cwnd += MSS
            self.state = "SLOW_START"

        else:
            self.cwnd += max(1, (MSS * MSS) // self.cwnd)
            self.state = "CONGESTION_AVOIDANCE"

        self.save_history()

    def on_duplicate_ack(self):
        self.duplicate_ack_count += 1
        if self.duplicate_ack_count == 3:
            self.ssthresh = max(self.cwnd // 2, MSS)
            self.cwnd = self.ssthresh + 3 * MSS
            self.state = "FAST_RECOVERY"

            self.save_history()
            return "FAST_RETRANSMIT"

        elif self.duplicate_ack_count > 3 and self.state == "FAST_RECOVERY":
            self.cwnd += MSS

        self.save_history()
        return None

    def on_timeout(self):
        self.ssthresh = max(self.cwnd // 2, MSS)
        self.cwnd = MSS
        self.duplicate_ack_count = 0
        self.state = "SLOW_START"
        self.save_history()

    
class TCPTahoe(TCPReno):
    def on_duplicate_ack(self):
        self.duplicate_ack_count += 1

        if self.duplicate_ack_count == 3:
            self.ssthresh = max(self.cwnd // 2, MSS)
            self.cwnd = MSS
            self.state = "SLOW_START"

            self.save_history()
            return "FAST_RETRANSMIT"

        self.save_history()
        return None