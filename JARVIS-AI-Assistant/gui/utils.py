"""Small GUI helpers."""
from datetime import datetime


def every(widget, ms, fn):
    """Run fn every `ms` milliseconds until the widget is destroyed."""
    def tick():
        try:
            if not widget.winfo_exists():
                return
            fn()
            widget.after(ms, tick)
        except Exception:
            pass
    widget.after(ms, tick)


def blend(c1: str, c2: str, t: float) -> str:
    """Mix two #RRGGBB colours (t=0 -> c1, t=1 -> c2). Tk has no transparency, so we fake it."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def greeting() -> str:
    h = datetime.now().hour
    return "Good morning" if h < 12 else "Good afternoon" if h < 17 else "Good evening"
