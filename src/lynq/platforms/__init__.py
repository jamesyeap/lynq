import sys
from pathlib import Path


def get_chrome_profiles() -> list[tuple[str, Path]]:
    if sys.platform == "darwin":
        from lynq.platforms.macos import get_chrome_profiles as _get
        return _get()
    elif sys.platform == "win32":
        from lynq.platforms.windows import get_chrome_profiles as _get
        return _get()
    else:
        raise NotImplementedError(f"Platform not supported: {sys.platform}")
