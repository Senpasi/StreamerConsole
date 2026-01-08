import tkinter as tk
from tkinter import ttk


class Tooltip:
    def __init__(self, widget):
        self.text = None
        self.widget = widget
        self.tip_window = None
        self.id = None

    def showtip(self, text, x, y):
        """Показывает подсказку с текстом"""
        self.text = text
        if self.tip_window or not self.text:
            return
        x = x + self.widget.winfo_rootx() + 10
        y = y + self.widget.winfo_rooty() + 15
        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        # ttk.Style().configure("Tooltip.TLabel", background="#2A2A2A", foreground="white")
        # print(ttk.Style().lookup("TButton", "background"))
        # for element_name in ttk.Style().element_names():
        #     print(element_name, ttk.Style().element_options(element_name))
        label = ttk.Label(
            tw, text=text, justify=tk.LEFT, wraplength=250, padding=(10, 8), borderwidth=1, relief="solid",
            # background=ttk.Style().lookup("Button", "background", "active")
        )
        label.pack()

    def hidetip(self):
        """Скрывает подсказку"""
        tw = self.tip_window
        self.tip_window = None
        if tw:
            tw.destroy()