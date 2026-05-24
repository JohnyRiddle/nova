"""Desktop app entry point."""

from apps.desktop.app import NovaDesktopApp


def main() -> int:
    return NovaDesktopApp().run()


if __name__ == "__main__":
    raise SystemExit(main())
