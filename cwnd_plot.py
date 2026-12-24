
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


def plot_comparison(reno_history, tahoe_history):
    if not reno_history or not tahoe_history:
        print("No CWND data to compare.")
        return

    plt.figure()
    plt.plot(range(len(reno_history)), reno_history, label="TCP Reno")
    plt.plot(range(len(tahoe_history)), tahoe_history, label="TCP Tahoe")
    plt.legend()

    plt.title("TCP Tahoe vs TCP Reno")
    plt.xlabel("Transmission Events")
    plt.ylabel("CWND (MSS)")

    plt.grid(True)
    plt.tight_layout()
    plt.savefig("tahoe_vs_reno.png")
    plt.close()
    print("Comparison chart saved to tahoe_vs_reno.png")
