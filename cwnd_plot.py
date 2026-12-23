
import matplotlib.pyplot as plt


def plot_cwnd(cwnd_history):

    if not cwnd_history:
        print("No CWND data to plot.")
        return

    x = range(len(cwnd_history))

    plt.plot(x, cwnd_history, marker="o")

    plt.title("TCP Reno Congestion Window")
    plt.xlabel("Transmission Events")
    plt.ylabel("CWND (MSS)")

    plt.grid(True)
    plt.tight_layout()
    plt.show()
