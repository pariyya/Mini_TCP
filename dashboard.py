
import tkinter as tk
from tkinter import ttk
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


class Dashboard:

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Mini-TCP Live Dashboard")
        self.root.geometry("1000x700")

        self.data = {
            "mode": "Waiting",
            "status": "IDLE",
            "sent": 0,
            "retransmissions": 0,
            "timeouts": 0,
            "cwnd": 0,
            "rtt": 0,
            "rto": 0,
            "progress": 0
        }

        self.cwnd_values = []
        self.rtt_values = []

        self.create_widgets()

    def create_widgets(self):

        title = ttk.Label(
            self.root,
            text="Mini-TCP Live Dashboard",
            font=("Arial", 20, "bold")
        )
        title.pack(pady=15)

        self.info = ttk.Label(
            self.root,
            text="Waiting for transfer...",
            font=("Arial", 12)
        )
        self.info.pack(pady=10)

        self.stats = ttk.Label(
            self.root,
            text="",
            font=("Arial", 12),
            justify="left"
        )
        self.stats.pack(pady=10)

        self.progress = ttk.Progressbar(
            self.root,
            maximum=100,
            length=700
        )
        self.progress.pack(pady=15)

        self.figure = Figure(figsize=(8, 3), dpi=100)
        self.ax = self.figure.add_subplot(111)

        self.ax.set_title("CWND History")
        self.ax.set_xlabel("Update")
        self.ax.set_ylabel("CWND (bytes)")

        self.canvas = FigureCanvasTkAgg(
            self.figure,
            master=self.root
        )
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def update(self, **kwargs):

        self.data.update(kwargs)

        if "cwnd" in kwargs:
            self.cwnd_values.append(kwargs["cwnd"])

        if "rtt" in kwargs:
            self.rtt_values.append(kwargs["rtt"])

        self.refresh()

    def refresh(self):

        d = self.data

        self.info.config(
            text=f"Mode: {d['mode']}     Status: {d['status']}"
        )

        self.stats.config(
            text=(
                f"Packets Sent: {d['sent']}\n"
                f"Retransmissions: {d['retransmissions']}\n"
                f"Timeouts: {d['timeouts']}\n"
                f"CWND: {d['cwnd']}\n"
                f"RTT: {d['rtt']} ms\n"
                f"RTO: {d['rto']} ms"
            )
        )

        self.progress["value"] = d["progress"]

        self.ax.clear()
        self.ax.set_title("CWND History")
        self.ax.set_xlabel("Update")
        self.ax.set_ylabel("CWND (bytes)")

        if self.cwnd_values:
            self.ax.plot(self.cwnd_values)

        self.canvas.draw_idle()

    def run(self):
        self.root.mainloop()
