"""Test controller that never reads stdin and never answers (hangs the pipe)  (V2-T5d/T5e/T5f)."""
import time

while True:
    time.sleep(1)
