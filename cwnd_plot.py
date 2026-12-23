import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_cwnd(cwnd_history, ssthresh_history):

    if not cwnd_history:
        print("No CWND data to plot.")
        return

    x = range(len(cwnd_history))

    plt.figure()
    plt.plot(x, cwnd_history, marker="o", label="cwnd")
    plt.step(x, ssthresh_history, where="post", linestyle="--", label="ssthresh")
    plt.legend()

    plt.title("TCP Reno Congestion Window")
    plt.xlabel("Transmission Events")
    plt.ylabel("CWND (MSS)")

    plt.grid(True)
    plt.tight_layout()
    plt.savefig("cwnd_plot.png")
    plt.close()
    print("Congestion control chart saved to cwnd_plot.png")