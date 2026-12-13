"""Driver del banco de pruebas neutral de PRDU NTT.

Genera las entradas, verifica que cada adaptador produce exactamente el mismo
vector que el oráculo congelado N05 y mide la operación completa.
"""
import argparse
import ctypes
import hashlib
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"


def transform_size(length):
    n = 1
    while n < 2 * length - 1:
        n <<= 1
    return n


BATCH_BY_LENGTH = {4096: 50, 100000: 20, 500000: 5, 4194304: 5}


def batch_for(length):
    """Lote por muestra de la enmienda de muestreo aprobada el 2026-12-12."""
    if length in BATCH_BY_LENGTH:
        return BATCH_BY_LENGTH[length]
    return 8 if length > 100000 else 20


def balanced(length, seed):
    rng = random.Random(seed)
    bits = bytearray([0] * (length // 2) + [1] * (length // 2))
    rng.shuffle(bits)
    return bytes(bits)


class Oracle:
    def __init__(self, path):
        self.lib = ctypes.CDLL(str(path))
        self.lib.n05_plan_create.argtypes = [ctypes.c_int]
        self.lib.n05_plan_create.restype = ctypes.c_void_p
        self.lib.n05_plan_destroy.argtypes = [ctypes.c_void_p]
        self.lib.n05_execute.argtypes = [ctypes.c_void_p, ctypes.c_char_p,
                                         ctypes.c_int, ctypes.c_void_p]
        self.lib.n05_execute.restype = ctypes.c_int

    def run(self, bits):
        out = np.empty(2 * len(bits) - 1, dtype=np.uint32)
        plan = self.lib.n05_plan_create(len(bits))
        if not plan:
            raise RuntimeError("el oráculo rechazó el plan")
        try:
            status = self.lib.n05_execute(plan, bits, len(bits), out.ctypes.data)
        finally:
            self.lib.n05_plan_destroy(plan)
        if status:
            raise RuntimeError(f"oráculo status {status}")
        return out


def environment(extra=None):
    data = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "python": sys.version.split()[0],
        "numpy": np.__version__,
    }
    try:
        with open("/proc/cpuinfo", encoding="ascii", errors="replace") as handle:
            for line in handle:
                if line.startswith("model name"):
                    data["cpu"] = line.split(":", 1)[1].strip()
                    break
                if line.startswith("Processor"):
                    data["cpu"] = line.split(":", 1)[1].strip()
                    break
    except OSError:
        pass
    data["logical_cpus"] = os.cpu_count()
    if extra:
        data.update(extra)
    return data


def tool_version(command):
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=20)
        return (result.stdout or result.stderr).strip().splitlines()[0]
    except Exception:
        return "desconocido"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--oracle", default="",
                        help="libn05.so congelado; si falta, la referencia es el acuerdo entre adaptadores")
    parser.add_argument("--prdu", action="append", default=[],
                        help="librería PRDU y directorio nativo, como 'lib.so,dir' (puede repetirse)")
    parser.add_argument("--fftw", action="store_true")
    parser.add_argument("--acl", action="store_true")
    parser.add_argument("--hexl", action="store_true",
                        help="comparador Intel HEXL; rechaza las longitudes que su módulo no cubre")
    parser.add_argument("--lengths", default="4096,100000")
    parser.add_argument("--threads", default="1,4")
    parser.add_argument("--rounds", type=int, default=7)
    parser.add_argument("--warmup", type=int, default=3,
                        help="llamadas de calentamiento antes de cronometrar")
    parser.add_argument("--repeats", type=int, default=0,
                        help="llamadas por ronda; 0 usa el lote de la enmienda: 50, 20, 5 y 5")
    parser.add_argument("--recreate-plan", action="store_true")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    oracle = Oracle(args.oracle) if args.oracle else None
    if oracle is None:
        print("sin oráculo: la referencia será el acuerdo entre adaptadores")
    os.makedirs(args.out, exist_ok=True)
    work = Path(args.out) / "inputs"
    work.mkdir(parents=True, exist_ok=True)

    adapters = []
    for index, item in enumerate(args.prdu):
        lib, _, native = item.partition(",")
        if not native:
            raise SystemExit("--prdu necesita 'librería,directorio_nativo'")
        adapters.append((f"prdu[{index}]", [str(BUILD / "prdu_adapter"), lib, native]))
    if args.fftw:
        adapters.append(("fftw", [str(BUILD / "fftw_adapter")]))
    if args.acl:
        adapters.append(("acl", [str(BUILD / "acl_adapter")]))
    if args.hexl:
        adapters.append(("hexl", [str(BUILD / "hexl_adapter")]))
    if not adapters:
        raise SystemExit("no hay adaptadores que comparar")

    rows = []
    failures = []
    references = {}
    for length in [int(item) for item in args.lengths.split(",")]:
        bits = balanced(length, 480031)
        path = work / f"input-{length}.bin"
        path.write_bytes(bits)
        expected = oracle.run(bits) if oracle is not None else None
        digest = hashlib.sha256(bits).hexdigest()
        repeats = args.repeats or batch_for(length)
        for threads in [int(item) for item in args.threads.split(",")]:
            for name, command in adapters:
                samples = []
                last_output = None
                for _ in range(args.rounds):
                    out_file = Path(args.out) / f"out-{name.replace('[', '-').replace(']', '')}-{length}-{threads}.bin"
                    tail = [str(path), str(out_file), str(length), str(threads), str(repeats)]
                    if name.startswith("prdu"):
                        # la ABI del producto fija el modo y el presupuesto: sin extras
                        full = command + tail
                    elif name == "fftw":
                        # El plan de PRDU está preparado de antemano; en tamaños donde
                        # FFTW_MEASURE tarda minutos se usa ESTIMATE y se declara.
                        measure = "1" if length <= 100000 else "0"
                        full = command + tail + ["1" if args.recreate_plan else "0", measure]
                    else:
                        full = command + tail + ["1" if args.recreate_plan else "0"]
                    completed = subprocess.run(full, capture_output=True, text=True, timeout=3600)
                    if completed.returncode != 0:
                        failures.append({"adapter": name, "length": length, "threads": threads,
                                         "error": completed.stderr.strip()[:400]})
                        samples = []
                        break
                    samples.append(float(completed.stdout.strip()))
                    last_output = np.fromfile(out_file, dtype=np.uint32)
                if not samples:
                    continue
                if expected is None:
                    key = (length, threads)
                    if key not in references:
                        references[key] = last_output.copy()
                    elif not np.array_equal(last_output, references[key]):
                        failures.append({"adapter": name, "length": length, "threads": threads,
                                         "error": "la salida no coincide con la referencia por acuerdo"})
                        continue
                elif last_output is None or not np.array_equal(last_output, expected):
                    failures.append({"adapter": name, "length": length, "threads": threads,
                                     "error": "la salida no coincide con el oráculo"})
                    continue
                rows.append({
                    "adapter": name,
                    "length": length,
                    "threads": threads,
                    "median_ns": statistics.median(samples),
                    "min_ns": min(samples),
                    "rounds": len(samples),
                    "repeats_per_round": repeats,
                    "input_sha256": digest,
                    "exact": True,
                })
                print(f"{name:<10} len={length:<8} hilos={threads} "
                      f"mediana={statistics.median(samples)/1000:10.2f} us "
                      f"min={min(samples)/1000:10.2f} us")

    report = {
        "schema": "prdu-ntt-neutral-bench-v1",
        "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "protocol": "PROTOCOL.md",
        "exactness_basis": "frozen N05 oracle" if oracle is not None else "cross-agreement between adapters",
        "environment": environment({
            "compiler": tool_version(["g++", "--version"]),
            "fftw": "sistema" if args.fftw else "no usado",
        }),
        "recreate_plan_per_call": bool(args.recreate_plan),
        "fftw_plan": "MEASURE up to 100000 and ESTIMATE above, because MEASURE needs minutes at large sizes",
        "rows": rows,
        "failures": failures,
        "status": "PASS" if rows and not failures else "FAIL",
    }
    (Path(args.out) / "results.json").write_text(json.dumps(report, indent=2) + "\n",
                                                 encoding="utf-8")

    lines = ["# Resultados del banco de pruebas", "",
             f"Entorno: {report['environment'].get('cpu', '?')} · "
             f"{report['environment']['logical_cpus']} CPUs · "
             f"{report['environment'].get('compiler', '')}", "",
             "| Adaptador | Longitud | Hilos | Mediana µs | Mínimo µs | Exacto |",
             "|---|---:|---:|---:|---:|:-:|"]
    for row in sorted(rows, key=lambda item: (item["length"], item["threads"], item["adapter"])):
        lines.append(f"| {row['adapter']} | {row['length']} | {row['threads']} | "
                     f"{row['median_ns']/1000:.2f} | {row['min_ns']/1000:.2f} | "
                     f"{'sí' if row['exact'] else 'no'} |")
    if failures:
        lines += ["", "## Fallos", ""]
        for failure in failures:
            lines.append(f"- {failure['adapter']} len={failure['length']} hilos={failure['threads']}: "
                         f"{failure['error']}")
    (Path(args.out) / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\ninforme: {Path(args.out) / 'results.md'}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
