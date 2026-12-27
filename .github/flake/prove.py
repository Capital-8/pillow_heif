# ruff: noqa
"""Runs the old and the new `test_decode_threads` with working and with broken threading, on an idle and on a busy machine."""

import gc
import json
import os
import platform
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = Path(os.environ.get("TESTS_DIR", HERE.parents[1] / "tests"))
sys.path[:0] = [str(HERE), str(TESTS)]

import _pillow_heif
import new_options_test
import old_options_test
import pytest

os.chdir(TESTS)
CORES = os.cpu_count()
BUSY = "while True: pass"
BURSTS = """
import random, time
while True:
    end = time.perf_counter() + random.uniform(0.02, 0.6)
    while time.perf_counter() < end: pass
    time.sleep(random.uniform(0.02, 0.6))
"""
LOADS = {
    "idle": (BUSY, 0),
    "bursts": (BURSTS, CORES),
    "one core free": (BUSY, CORES - 1),
    "all cores busy": (BUSY, CORES),
}
TESTED = {"old": old_options_test.test_decode_threads, "new": new_options_test.test_decode_threads}
THREADS = {"works": lambda n: n, "always 1 thread": lambda n: 1, "option ignored": lambda n: 4}
PLAN = [("old", "works")] * 5 + [("new", "works")] * 5
PLAN += [(name, broken) for broken in ("always 1 thread", "option ignored") for name in ("old", "old", "new")]
load_file = _pillow_heif.load_file


def main():
    load, seconds, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    code, count = LOADS[load]
    results, slowest = Counter(), Counter()
    burners = [subprocess.Popen([sys.executable, "-c", code]) for _ in range(count)]
    try:
        time.sleep(2 if count else 0)
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            for name, threading in PLAN:
                if time.monotonic() > end:
                    break
                gc.collect()
                change = THREADS[threading]
                _pillow_heif.load_file = lambda data, threads, *args: load_file(data, change(threads), *args)
                start = time.monotonic()
                try:
                    TESTED[name]()
                    result = "passed"
                except AssertionError:
                    result = "failed"
                except pytest.skip.Exception:
                    result = "skipped"
                results[f"{name}|{threading}|{result}"] += 1
                key = f"{name}|{threading}"
                slowest[key] = max(slowest[key], round(time.monotonic() - start, 1))
    finally:
        for burner in burners:
            burner.kill()
    info = {
        "load": load,
        "cores": CORES,
        "platform": f"{sys.platform} {platform.machine()}",
        "results": results,
        "slowest": slowest,
    }
    info["python"] = f"{platform.python_implementation()} {platform.python_version()}"
    Path(out).write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    out = Path(sys.argv[3]).resolve()
    sys.argv[3] = str(out)
    main()
