# ruff: noqa
"""Records elapsed and CPU time of decodes with 1, 2 and 4 threads, on an idle and on a busy machine."""

import json
import os
import platform
import random
import subprocess
import sys
import time
from time import perf_counter, process_time

import pillow_heif
from pillow_heif import options, read_heif

IMAGE = "tests/images/heif_other/arrow.heic"
# 1 and 4 are measured twice in a row: this is what a test sees when the option has no effect
SEQUENCE = (1, 2, 1, 1, 4, 4)
BUSY = "while True: pass"
BURSTS = """
import random, time
while True:
    end = time.perf_counter() + random.uniform(0.02, 0.6)
    while time.perf_counter() < end: pass
    time.sleep(random.uniform(0.02, 0.6))
"""


def sample(threads):
    options.DECODE_THREADS = threads
    wall, cpu = perf_counter(), process_time()
    read_heif(IMAGE, convert_hdr_to_8bit=False)
    return round(perf_counter() - wall, 6), round(process_time() - cpu, 6)


def main():
    seconds, out = float(sys.argv[1]), sys.argv[2]
    cores = os.cpu_count()
    loads = {"idle": (BUSY, 0), "bursts": (BURSTS, cores), "busy": (BUSY, cores), "very busy": (BUSY, 2 * cores)}
    result = {
        "python": f"{platform.python_implementation()} {platform.python_version()}",
        "platform": f"{sys.platform} {platform.machine()}",
        "cores": cores,
        "cpu_clock": time.get_clock_info("process_time").resolution,
        "loads": {},
    }
    sample(1)
    for name, (code, count) in loads.items():
        burners = [subprocess.Popen([sys.executable, "-c", code]) for _ in range(count)]
        try:
            time.sleep(2 if count else 0)
            cycles, end = [], perf_counter() + seconds
            while perf_counter() < end:
                cycles.append([sample(n) for n in SEQUENCE])
        finally:
            for burner in burners:
                burner.kill()
            for burner in burners:
                burner.wait()
        result["loads"][name] = cycles
        print(name, len(cycles), "cycles", flush=True)
    with open(out, "w") as f:
        json.dump(result, f)


if __name__ == "__main__":
    main()
