import os
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def data_root() -> Path:
    path = Path(os.environ.get("HAPA_LANCE_DATA_ROOT", repo_root() / "data")).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path


def dataset_root() -> Path:
    path = Path(os.environ.get("HAPA_LANCE_DATASET_ROOT", data_root() / "datasets")).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path


def host() -> str:
    return os.environ.get("HAPA_LANCE_HOST", "127.0.0.1")


def port() -> int:
    return int(os.environ.get("HAPA_LANCE_PORT", "8741"))


def base_url() -> str:
    return f"http://{host()}:{port()}"


def token_file() -> Path:
    return Path(os.environ.get("HAPA_LANCE_TOKEN_FILE", repo_root() / ".node_token")).expanduser()

