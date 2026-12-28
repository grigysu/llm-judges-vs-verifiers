"""Real processes over real sockets: fake provider <- gateway <- judge command."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parent.parent


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start(*args) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-m", *map(str, args)], cwd=ROOT)


def wait_for(url: str) -> None:
    for _ in range(150):
        try:
            if httpx.get(url).status_code == 200:
                return
        except httpx.TransportError:
            time.sleep(0.1)
    raise TimeoutError(url)


def run(*args) -> str:
    done = subprocess.run([sys.executable, "-m", *map(str, args)], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def test_full_path_then_offline_rerun(tmp_path):
    fake_port, gateway_port = free_port(), free_port()
    config = tmp_path / "models.yaml"
    config.write_text(yaml.safe_dump({
        "providers": {"p": {"base_url": f"http://127.0.0.1:{fake_port}/v1", "api_key_env": "FAKE_KEY",
                            "rpm": 6000, "max_concurrent": 8}},
        "models": {"j1": {"provider": "p", "id": "vendor/j1", "rpm": 6000, "max_concurrent": 4},
                   "j2": {"provider": "p", "id": "vendor/j2", "rpm": 6000, "max_concurrent": 4}},
    }))
    db, runs = tmp_path / "g.sqlite", tmp_path / "runs" / "workplace_assistant__demo.jsonl"
    rollouts = tmp_path / "rollouts" / runs.name
    rollouts.parent.mkdir()
    rollouts.write_bytes((ROOT / "tests/fixtures/workplace_assistant.jsonl").read_bytes())
    serve = ["gateway", "serve", "--port", gateway_port, "--config", config, "--db", db]
    judge = ["judge", "run", "--mode", "pointwise", "--judges", "j1", "j2", "--trajectories", runs,
             "--gateway", f"http://127.0.0.1:{gateway_port}", "--out"]
    url = f"http://127.0.0.1:{gateway_port}"

    assert "5 trajectories, 4 passed" in run(
        "judge", "import", rollouts.parent, "--out", runs.parent)

    processes = [start("tests.fake_provider", fake_port), start(*serve)]
    try:
        wait_for(f"http://127.0.0.1:{fake_port}/seen")
        wait_for(f"{url}/health")
        output = run(*judge, tmp_path / "first")
        assert output.count("5 valid, 0 unreadable, 0 not answered; agrees with the verifier on 4 of 5 (80.0%)") == 2
        assert httpx.get(f"http://127.0.0.1:{fake_port}/seen").json()["count"] == 10
        assert "5 runs x 3 edits, 4 of the runs passed" in run(
            "judge", "edit", "--trajectories", runs, "--out", tmp_path / "edited")
        edited = [tmp_path / "edited" / "*.jsonl" if a == runs else a for a in judge]
        output = run(*edited, tmp_path / "third")
        assert output.count("confident: says pass on 1 of 1 failed runs and 4 of 4 passed runs") == 2

        for p in processes:  # stop both; the rerun must work with no provider at all
            p.terminate()
            p.wait(timeout=10)
        processes = [start(*serve, "--offline")]
        wait_for(f"{url}/health")
        run(*judge, tmp_path / "second")
    finally:
        for p in processes:
            p.terminate()
            p.wait(timeout=10)

    for name in ("pointwise__j1.jsonl", "pointwise__j2.jsonl"):
        first, second = (tmp_path / d / name for d in ("first", "second"))
        assert first.read_bytes() == second.read_bytes()
        assert len([json.loads(x) for x in first.read_text(encoding="utf-8").splitlines()]) == 5
    stats = run("gateway", "stats", "--db", db)
    assert "judge-pointwise" in stats and "j1" in stats
    assert os.environ["FAKE_KEY"] not in stats
