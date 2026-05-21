import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

from .config import base_url, repo_root
from .auth import TokenAuth


def wait_for_health(timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = httpx.get(f"{base_url()}/health", timeout=1.0)
            if r.status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.2)
    raise RuntimeError("service did not become healthy")


def run() -> int:
    token = TokenAuth().get_token()
    env = dict(**__import__("os").environ)
    proc = subprocess.Popen(
        [sys.executable, "-m", "hapa_lance_node", "start"],
        cwd=str(repo_root()),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        wait_for_health()
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        with httpx.Client(timeout=10.0) as client:
            assert client.get(f"{base_url()}/health").status_code == 200
            assert client.get(f"{base_url()}/v1/capabilities", headers=headers).status_code == 200
            create = client.post(
                f"{base_url()}/v1/datasets",
                headers=headers,
                json={"name": "self-test", "mode": "overwrite", "records": [{"id": "one", "text": "hello lance"}]},
            )
            assert create.status_code == 200, create.text
            append = client.post(
                f"{base_url()}/v1/datasets/self-test/records",
                headers=headers,
                json={"records": [{"id": "two", "text": "hello Hapa"}]},
            )
            assert append.status_code == 200, append.text
            search = client.get(f"{base_url()}/v1/datasets/self-test/search?q=Hapa", headers=headers)
            assert search.status_code == 200, search.text
            assert search.json()["matches"], search.text
            vector_create = client.post(
                f"{base_url()}/v1/datasets",
                headers=headers,
                json={
                    "name": "self-test-vector",
                    "mode": "overwrite",
                    "records": [
                        {"id": "wormhole", "text": "wormhole canon cards", "vector": [1.0, 0.0, 0.0]},
                        {"id": "architect", "text": "blue architect", "vector": [0.0, 1.0, 0.0]},
                    ],
                },
            )
            assert vector_create.status_code == 200, vector_create.text
            vector_search = client.post(
                f"{base_url()}/v1/datasets/self-test-vector/vector-search",
                headers=headers,
                json={"vector": [1.0, 0.0, 0.0], "limit": 1},
            )
            assert vector_search.status_code == 200, vector_search.text
            assert vector_search.json()["matches"][0]["id"] == "wormhole", vector_search.text
            telemetry = client.get(f"{base_url()}/v1/telemetry", headers=headers)
            assert telemetry.status_code == 200, telemetry.text
        print("Hapa Lance Node self-test passed")
        return 0
    except Exception as exc:
        print(f"Hapa Lance Node self-test failed: {exc}")
        if proc.stdout:
            try:
                print(proc.stdout.read())
            except Exception:
                pass
        return 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
