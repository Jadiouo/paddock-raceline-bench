"""Test controller that never reads stdin and never answers (hangs the pipe)."""
import time

while True:
    time.sleep(1)
