import os
import random
import subprocess

from run_config import SIZES, REPS

with open("raw.csv", "w") as raw, open("oracle.csv", "w") as checks:
    raw.write("n,replicate,batch,warmup,position,mode,total_ms,kernel_ms\n")
    checks.write("n,replicate,coefficients,status\n")
    order = list(SIZES)
    random.Random(2026121716).shuffle(order)
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    for rep in range(REPS):
        for n in order[::1 if rep % 2 == 0 else -1]:
            completed = subprocess.run(
                ["./compare", str(n), str(rep)], text=True, capture_output=True, check=True,
            )
            lines = completed.stdout.splitlines()
            assert len(lines) == 90 and completed.stderr.strip() == f"oracle,{n},PASS"
            raw.writelines(f"{n},{rep},{line}\n" for line in lines)
            checks.write(f"{n},{rep},{n},PASS\n")
            raw.flush()
            checks.flush()
        print(f"Réplica {rep + 1}/{REPS}, CPU {cpu}", flush=True)
