"""Track split, hard-coded (SDD_v2 s4.1.4, T.5.2).  Changing it changes the ruler (new hash,
new leaderboard).  P0 writes only this file of harness_v3/; the rest is P1."""

TRAIN = frozenset({
    "austin", "brandshatch", "catalunya", "hockenheim", "melbourne", "mexicocity",
    "montreal", "nuerburgring", "oschersleben", "sakhir", "saopaulo", "sepang",
    "shanghai", "sochi", "spielberg", "yasmarina", "zandvoort"})
VAL = frozenset({"ims", "norisring", "silverstone", "moscowraceway"})
TEST = frozenset({"suzuka", "monza", "budapest", "spa"})

# D1 (a): public = already tuned on by v1 methods; fresh = new (V2-M8(f), V2-R11)
TEST_PUBLIC = frozenset({"suzuka", "monza"})
TEST_FRESH = frozenset({"budapest", "spa"})

ALL = TRAIN | VAL | TEST
GROUP_OF = {**{t: "train" for t in TRAIN}, **{t: "val" for t in VAL}, **{t: "test" for t in TEST}}

assert len(TRAIN) == 17 and len(VAL) == 4 and len(TEST) == 4 and len(ALL) == 25
assert not (TRAIN & VAL) and not (TRAIN & TEST) and not (VAL & TEST)
assert TEST_PUBLIC | TEST_FRESH == TEST and not (TEST_PUBLIC & TEST_FRESH)
