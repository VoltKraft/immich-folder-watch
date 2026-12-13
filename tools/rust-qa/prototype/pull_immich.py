"""Fetch the pinned disposable server images before hosted desktop tests."""
import subprocess
import sys
import time

from immich_server import DATABASE, REDIS, SERVER


def pull(image):
    # A shared runner may hit a registry rate limit. Retry only the download,
    # before creating any containers or running a product check.
    # The server registry has rejected all four attempts over 150 seconds.
    # Allow one longer cooldown there without extending the other two pulls.
    delays = (15, 45, 90, 180) if image == SERVER else (15, 45, 90)
    for delay in (*delays, None):
        result = subprocess.run(["docker", "pull", "--quiet", image], stderr=subprocess.PIPE, text=True)
        if result.returncode == 0:
            return
        print(result.stderr, file=sys.stderr, flush=True)
        message = result.stderr.lower()
        if delay is None or ("toomanyrequests" not in message and "too many requests" not in message):
            result.check_returncode()
        time.sleep(delay)


if __name__ == "__main__":
    for pinned_image in (REDIS, DATABASE, SERVER):
        pull(pinned_image)
