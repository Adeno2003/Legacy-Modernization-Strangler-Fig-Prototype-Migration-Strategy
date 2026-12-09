"""Exercise the gateway against Compose services or local Python processes."""

import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:8080"


def get(path):
    try:
        response = urlopen(ORIGIN + path, timeout=4)
    except HTTPError as error:
        response = error
    with response:
        return response.status, response.headers, json.load(response)


def wait_for(path):
    for _ in range(60):
        try:
            if get(path)[0] == 200:
                return
        except (URLError, TimeoutError):
            pass
        time.sleep(0.2)
    raise RuntimeError(f"Timed out waiting for {path}")


def switch(route_file, backend):
    temporary = route_file.with_suffix(".next")
    temporary.write_text(backend + "\n")
    temporary.replace(route_file)


def check(route_file, stop_legacy):
    wait_for("/healthz")
    wait_for("/api/users")
    wait_for("/api/inventory")
    for route, key in (("users", "legacy_users"), ("orders", "legacy_orders")):
        status, headers, payload = get("/api/" + route)
        assert status == 200 and headers["X-Served-By"] == "Legacy Monolith" and payload[key]
    assert get("/unmapped")[0] == 404

    switch(route_file, "legacy")
    status, headers, before = get("/api/inventory")
    assert status == 200 and headers["X-Served-By"] == "Legacy Monolith"
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        samples = [pool.submit(get, "/api/inventory?store=demo") for _ in range(12)]
        switch(route_file, "modern")
        samples.extend(pool.submit(get, "/api/inventory") for _ in range(12))
        for sample in samples:
            status, headers, payload = sample.result()
            assert status == 200 and payload == before
            assert headers["X-Served-By"] in ("Legacy Monolith", "Modernized Microservice")
    status, headers, after = get("/api/inventory")
    assert status == 200 and before == after
    assert headers["X-Served-By"] == "Modernized Microservice"
    assert headers["X-Inventory-Version"] == "2"
    print("PASS: legacy routes and 24 inventory requests across cutover preserved the contract")

    switch(route_file, "legacy")
    status, headers, rolled_back = get("/api/inventory")
    assert status == 200 and headers["X-Served-By"] == "Legacy Monolith" and rolled_back == after
    switch(route_file, "modern")
    print("PASS: explicit rollback and recutover on the same URL")

    stop_legacy()
    start = time.monotonic()
    status, _, payload = get("/api/users")
    assert status == 502 and payload == {"error": "Upstream service unavailable"}
    assert time.monotonic() - start < 4
    for _ in range(10):
        status, headers, payload = get("/api/inventory")
        assert status == 200 and headers["X-Served-By"] == "Modernized Microservice" and payload == after
    assert get("/healthz")[0] == 200
    print("PASS: bounded JSON 502 for stopped legacy, 10/10 inventory responses stayed healthy")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true", help="Start equivalent Python processes without Docker")
    args = parser.parse_args()
    if not args.local:
        route_file = ROOT / "routing/inventory"
        original_route = route_file.read_text().strip()
        try:
            subprocess.run(["docker", "compose", "up", "-d", "--build"], cwd=ROOT, check=True)
            check(route_file, lambda: subprocess.run(["docker", "compose", "stop", "legacy"], cwd=ROOT, check=True))
        finally:
            switch(route_file, original_route)
            subprocess.run(["docker", "compose", "start", "legacy"], cwd=ROOT, check=False)
        return

    with tempfile.TemporaryDirectory() as directory:
        route_file = Path(directory) / "inventory"
        switch(route_file, "modern")
        env = dict(os.environ, ROUTING_FILE=str(route_file), LEGACY_HOST="127.0.0.1", INVENTORY_HOST="127.0.0.1")
        processes = []
        try:
            for script in ("legacy.py", "inventory.py", "gateway.py"):
                processes.append(subprocess.Popen([sys.executable, script], cwd=ROOT, env=env, stderr=subprocess.DEVNULL))

            def stop_legacy():
                processes[0].terminate()
                processes[0].wait(timeout=5)

            check(route_file, stop_legacy)
        finally:
            for process in processes:
                process.terminate()
            for process in processes:
                process.wait(timeout=5)


if __name__ == "__main__":
    main()
