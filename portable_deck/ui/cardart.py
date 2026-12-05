"""Render optional local or embedded card art with a text fallback."""
import tkinter as tk


def set_card_art(button, source):
    if not source:
        return
    try:
        if source.startswith("data:"):
            image = tk.PhotoImage(master=button, data=source.partition(",")[2])
        else:
            image = tk.PhotoImage(master=button, file=source)
    except tk.TclError:
        return
    scale = max(1, (max(image.width(), image.height()) + 95) // 96)
    button.card_image = image.subsample(scale, scale) if scale > 1 else image
    button.configure(image=button.card_image, compound="center", text="", width=112, height=100)
