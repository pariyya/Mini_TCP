class RTOEstimator:
    def __init__(self):
        self.alpha = 0.125
        self.beta = 0.25

        self.estimated_rtt = None
        self.dev_rtt = None

        self.rto = 0.5

    def update(self, sample_rtt):
        if self.estimated_rtt is None:
            self.estimated_rtt = sample_rtt
            self.dev_rtt = sample_rtt / 2

        else:
            old_estimated_rtt = self.estimated_rtt

            self.dev_rtt = (
                (1 - self.beta) * self.dev_rtt
                + self.beta * abs(sample_rtt - old_estimated_rtt)
            )

            self.estimated_rtt = (
                (1 - self.alpha) * old_estimated_rtt
                + self.alpha * sample_rtt
            )

        self.rto = max(0.03, self.estimated_rtt + 4 * self.dev_rtt)

        return self.rto

    def backoff(self):
        self.rto = min(self.rto * 2, 4.0)
