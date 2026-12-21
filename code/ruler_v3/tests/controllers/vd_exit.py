"""Controller that exits at once without reading stdin (fork D): every run it takes part in is invalid
(`controller_exited`) after almost no work; used where only the bookkeeping of a scoring is under test."""
import sys

sys.exit(0)
