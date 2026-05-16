import json
from pathlib import Path

CONFIG_DIR = Path.home() / ".lynq"
CONFIG_FILENAME = "config.json"
REQUIRED_KEYS = {"github_token", "github_repo", "local_repo_path", "profiles", "debounce_seconds"}


def config_path() -> Path:
    return CONFIG_DIR / CONFIG_FILENAME


def default_config() -> dict:
    return {
        "github_token": "",
        "github_repo": "",
        "local_repo_path": "~/.lynq/repo",
        "profiles": [],
        "debounce_seconds": 3,
    }


def load_config() -> dict:
    path = config_path()

    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    raw = json.loads(path.read_text(encoding="utf-8"))

    missing = REQUIRED_KEYS - raw.keys()
    if missing:
        raise ValueError(f"Config is missing required keys: {sorted(missing)}")

    return raw


def save_config(config: dict) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    tmp_path.rename(path)
