"""SkyGemini Windows Desktop Agent Entry Point."""

from skygemini.screen import enable_windows_dpi_awareness
from skygemini.ui import SkyGeminiApp


def main() -> None:
    enable_windows_dpi_awareness()
    app = SkyGeminiApp()
    app.run()


if __name__ == "__main__":
    main()
