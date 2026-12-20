"""
JARVIS launcher.
    python main.py           -> start the app
    python main.py --check   -> environment health check
"""
import sys


def main():
    if "--check" in sys.argv:
        from healthcheck import run_all_checks
        sys.exit(0 if run_all_checks("--speak" in sys.argv) else 1)

    import customtkinter as ctk
    from assistant.services import build_services
    from gui.app import JarvisApp

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    JarvisApp(build_services()).mainloop()


if __name__ == "__main__":
    main()
