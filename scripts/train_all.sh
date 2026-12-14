#!/usr/bin/env bash
# All RL training runs, P at a time (each run = 8 env processes + 1 learner). Checkpoints chosen on validation hours.
set -uo pipefail
cd "$(dirname "$0")/.."
P=${P:-4}
export PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
jobs() {
  for s in 0 1 2 3 4; do for l in on off; do echo "--tag main --seed $s --load $l"; done; done      # main: 5 seeds x load on/off
  for w in 0.1 2.0; do for s in 0 1; do echo "--tag who --seed $s --load on --w_ho $w"; done; done  # trade-off points
  for w in 0.1 2.0; do echo "--tag who --seed 0 --load off --w_ho $w"; done
  for s in 0 1; do                                                                                  # ablations (with load)
    echo "--tag abl --seed $s --load on --k 3"; echo "--tag abl --seed $s --load on --k 8"
    echo "--tag abl --seed $s --load on --no_orbit"
    echo "--tag abl --seed $s --load on --noise 0"; echo "--tag abl --seed $s --load on --noise 3"
  done
}
mkdir -p "${LEOHO_RESULTS:-results}/logs"
jobs | xargs -P "$P" -I{} bash -c 'a="{}"; n=$(echo "$a" | tr " " "_" | tr -d "-"); .venv/bin/python -m leoho.train $a > ${LEOHO_RESULTS:-results}/logs/train_$n.log 2>&1; echo "done: $a (exit $?)"'
