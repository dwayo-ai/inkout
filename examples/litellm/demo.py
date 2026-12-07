"""End to end: client -> LiteLLM proxy (with the inkout guardrail) -> fake provider.

    python demo.py

Starts a fake provider and the proxy, sends a request containing personal data (plain and
streamed), and prints what the provider actually received next to what the client got back.
"""

import json
import os
import secrets
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROXY = "http://127.0.0.1:4011"
MASTER_KEY = "sk-" + secrets.token_hex(16)  # the proxy refuses well-known keys


def post(payload):
    req = urllib.request.Request(
        f"{PROXY}/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"content-type": "application/json", "authorization": f"Bearer {MASTER_KEY}"},
    )
    return urllib.request.urlopen(req, timeout=60)


def wait_ready(timeout=90):
    end = time.time() + timeout
    while time.time() < end:
        try:
            urllib.request.urlopen(f"{PROXY}/health/liveliness", timeout=2)
            return
        except Exception:
            time.sleep(1)
    raise SystemExit("proxy did not start")


def main():
    log = HERE / "upstream_requests.jsonl"
    log.unlink(missing_ok=True)
    env = {**os.environ, "PYTHONPATH": str(HERE), "LITELLM_MASTER_KEY": MASTER_KEY, "LITELLM_LOG": "ERROR"}
    upstream = subprocess.Popen([sys.executable, str(HERE / "fake_upstream.py"), "4010"], cwd=HERE)
    proxy = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "litellm.proxy.proxy_cli",
            "--config",
            str(HERE / "config.yaml"),
            "--port",
            "4011",
        ],
        cwd=HERE,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        wait_ready()
        prompt = "My SSN is 123-45-6789 and my PAN is ABCPE1234F. Mail me at priya@example.com"
        body = json.loads(post({"model": "demo", "messages": [{"role": "user", "content": prompt}]}).read())
        print("client sent:      ", prompt)
        print("provider received:", json.loads(log.read_text().splitlines()[-1])[-1]["content"])
        print("client got back:  ", body["choices"][0]["message"]["content"])

        text = ""
        for line in post(
            {"model": "demo", "stream": True, "messages": [{"role": "user", "content": prompt}]}
        ):
            line = line.decode().strip()
            if line.startswith("data: ") and line != "data: [DONE]":
                text += json.loads(line[6:])["choices"][0]["delta"].get("content") or ""
        print("streamed back:    ", text)
        assert "123-45-6789" in body["choices"][0]["message"]["content"] and "123-45-6789" in text
        assert "123-45-6789" not in log.read_text() and "priya@example.com" not in log.read_text()
        print("OK: the provider never saw the personal data, and the client got it back.")
    finally:
        proxy.terminate()
        upstream.terminate()


if __name__ == "__main__":
    main()
