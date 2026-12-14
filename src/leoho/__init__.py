"""leoho: LEO satellite handover with RL (learning project)."""

import os as _os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):   # one thread per worker process
    _os.environ.setdefault(_v, "1")
