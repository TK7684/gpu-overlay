import tkinter as tk
import subprocess
import ctypes
from ctypes import wintypes
import psutil

NVIDIA_SMI = r"C:\Windows\System32\nvidia-smi.exe"
POLL_MS = 1000
TRANSPARENT_KEY = "#010203"

user32 = ctypes.windll.user32

HWND_TOPMOST = -1
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080


def get_work_area():
    # SPI_GETWORKAREA = 0x0030 — desktop area excluding taskbar
    rect = wintypes.RECT()
    user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)
    return rect.left, rect.top, rect.right, rect.bottom


def get_root_hwnd(tk_root):
    # Tk's winfo_id() returns the inner HWND; the Windows top-level is its parent.
    return user32.GetParent(tk_root.winfo_id())

class Overlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=TRANSPARENT_KEY)
        self.root.wm_attributes("-transparentcolor", TRANSPARENT_KEY)

        self.label = tk.Label(
            self.root,
            text="loading...",
            font=("Consolas", 10, "bold"),
            fg="#00ff88",
            bg=TRANSPARENT_KEY,
            padx=6,
            pady=0,
        )
        self.label.pack()

        self.root.update_idletasks()
        wa_left, wa_top, wa_right, wa_bottom = get_work_area()
        w = self.label.winfo_reqwidth()
        h = self.label.winfo_reqheight()
        x = wa_right - w - 500
        y = wa_bottom - h - 4
        self.root.geometry(f"+{x}+{y}")

        self._drag_offset = (0, 0)
        self.label.bind("<Button-1>", self._start_drag)
        self.label.bind("<B1-Motion>", self._drag)
        self.label.bind("<Button-3>", lambda e: self.root.destroy())

        self.root.update_idletasks()
        self.hwnd = get_root_hwnd(self.root)
        ex_style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(
            self.hwnd, GWL_EXSTYLE,
            ex_style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
        )
        self._reassert_topmost()

        psutil.cpu_percent(interval=None)
        self.update()

    def _reassert_topmost(self):
        user32.SetWindowPos(
            self.hwnd, HWND_TOPMOST, 0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )

    def _start_drag(self, event):
        self._drag_offset = (event.x_root - self.root.winfo_x(),
                             event.y_root - self.root.winfo_y())

    def _drag(self, event):
        x = event.x_root - self._drag_offset[0]
        y = event.y_root - self._drag_offset[1]
        self.root.geometry(f"+{x}+{y}")

    def query_gpu(self):
        try:
            out = subprocess.check_output(
                [NVIDIA_SMI,
                 "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total",
                 "--format=csv,noheader,nounits"],
                creationflags=0x08000000,
                timeout=2,
            ).decode().strip().splitlines()[0]
            util, temp, used, total = [int(x.strip()) for x in out.split(",")]
            return util, temp, used, total
        except Exception:
            return None

    def update(self):
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        ram_used = (mem.total - mem.available) / (1024 ** 3)
        ram_total = mem.total / (1024 ** 3)

        gpu = self.query_gpu()
        if gpu:
            gutil, gtemp, vused, vtotal = gpu
            vused_gb = vused / 1024
            vtotal_gb = vtotal / 1024
            text = (
                f"CPU {cpu:4.1f}% \u2502 "
                f"GPU {gutil:3d}% \u2502 "
                f"{gtemp:3d}\u00b0C \u2502 "
                f"RAM {ram_used:4.1f}/{ram_total:4.1f}G \u2502 "
                f"VRAM {vused_gb:4.1f}/{vtotal_gb:4.1f}G"
            )
        else:
            text = (
                f"CPU {cpu:4.1f}% \u2502 "
                f"RAM {ram_used:4.1f}/{ram_total:4.1f}G \u2502 "
                f"GPU n/a"
            )

        self.label.config(text=text)
        self._reassert_topmost()
        self.root.after(POLL_MS, self.update)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Overlay().run()
