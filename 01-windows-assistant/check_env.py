"""Report the active Python environment without reading keys or calling APIs."""

from importlib.metadata import PackageNotFoundError, version
import platform
import sys

PACKAGES = ("PySide6", "openai", "python-dotenv", "keyboard")


def report():
    print("Python", platform.python_version())
    print("Virtual environment:", sys.prefix != sys.base_prefix)
    found = 0
    for name in PACKAGES:
        try:
            installed = version(name)
        except PackageNotFoundError:
            installed = "not installed"
        else:
            found += 1
        print(f"{name}: {installed}")
    print(f"Installed: {found}/{len(PACKAGES)}")


if __name__ == "__main__":
    report()
