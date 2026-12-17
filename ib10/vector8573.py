"""Run the reduced G6f matrix with the public AVX-512 prototype added."""
from hashlib import sha256
from pathlib import Path
import os
import re
import subprocess
import sys

from duo import extend as extend_duo
from g6f import change

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
FUSED_SHA = "fe61f5750395cad60d544a6a4709b4fb62366f8b31cb59845d46ec83788b7042"
ARMS = ("13", "15", "vector13", "vector15")


def extend(work):
    extend_duo(work)
    protocol = work / "g6d_native.py"
    src = protocol.read_text()
    src = change(src, "    for v in ('13','15'):\n        m.extend(",
                 f"    for v in {ARMS!r}:\n        m.extend(")
    src = change(src, "    for v in ('13','15'):\n        policy={}",
                 f"    for v in {ARMS!r}:\n        policy={{}}")
    src = change(src, "                rng.shuffle(left);j=rng.randrange(len(left)+1)\n"
                      "                order.extend(left[:j]+pair+left[j:])",
                 """                groups = [pair]
                for version in ('13', '15'):
                    matched = [k for k in left if k[3] in (
                        'prdu_auto_fused'+version, 'prdu_auto_fusedvector'+version)]
                    assert len(matched) == 2
                    for k in matched:
                        left.remove(k)
                    if rep % 2:
                        matched.reverse()
                    groups.append(matched)
                groups.extend([k] for k in left)
                rng.shuffle(groups)
                order.extend(k for g in groups for k in g)""")
    protocol.write_text(src)

    script = work / "run_g6d.sh"
    baseline = 'bash "$repo/ib10/tuned.sh" "$build" "$repo"\n'
    script.write_text(change(script.read_text(), baseline,
                             baseline + '"$py" "$repo/ib10/vector8573.py" --build "$build"\n'))


def build(work):
    original = (work / "fused.cpp").read_bytes()
    if sha256(original).hexdigest() != FUSED_SHA:
        raise ValueError("unexpected fused control")
    workflow = (REPO / ".github/workflows/ib10-vector16c.yml").read_text()
    match = re.search(r"cat > native/build/vector\.inc <<'END'\n(.*?)^          END$",
                      workflow, re.DOTALL | re.MULTILINE)
    if match is None:
        raise ValueError("missing published vector kernel")
    from textwrap import dedent
    (work / "vector.inc").write_text(dedent(match[1]))
    src = change(original.decode(), 'extern "C" int g6f_product32',
                 '#include "vector.inc"\nextern "C" int g6f_product32')
    src = change(src, "  dif_rest(z,x);dif_rest(z,y);\n",
                 "  dif_rest(z,x);dif_rest(z,y);\n"
                 '  if(!force_avx2 && __builtin_cpu_supports("avx512f"))'
                 'point16(x.data(),y.data(),z.n);else\n')
    candidate = work / "candidate.cpp"
    candidate.write_text(src)

    compiler = (HERE / "tuned.sh").read_text().replace("fused.cpp", "candidate.cpp")
    compiler = change(compiler, FUSED_SHA, sha256(candidate.read_bytes()).hexdigest())
    compiler = change(compiler, "libd_prdu_auto_fused$v.so", "libd_prdu_auto_fusedvector$v.so")
    compiler = compiler.replace("tuned.txt", "vector-tools.txt")
    subprocess.run(["bash", "-s", "--", str(work), str(REPO)], input=compiler, text=True, check=True)
    subprocess.run(["sha256sum", "fused.cpp", "candidate.cpp", "vector.inc"], cwd=work, check=True)


def run_campaign():
    # The slot is part of the seed so different runner jobs use distinct inputs.
    identity = "/".join(os.environ[k] for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "SLOT"))
    seed = sha256(("PRDU G6f vector 8573C " + identity).encode()).hexdigest()
    salt = int(seed[:16], 16)
    code = (HERE / "g6f_safe.py").read_text()
    replacements = (
        ("0xa6e84d198b723015", hex(salt)),
        ("381501", str(int(seed[16:24], 16))),
        ("381601", str(int(seed[24:32], 16))),
        ("381701", str(int(seed[32:40], 16))),
    )
    for before, after in replacements:
        code = change(code, before, after)
    code = change(code, "    target.write_text(src)",
                  """    src=src.replace("subprocess.run(['bash',str(work/",
                    "from vector8573 import extend; extend(work)\\nsubprocess.run(['bash',str(work/")
    target.write_text(src)""")
    path = HERE / "g6f_safe.py"
    exec(compile(code, str(path), "exec"), {"__name__": "__main__", "__file__": str(path)})


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--build":
        build(Path(sys.argv[2]).resolve())
    else:
        run_campaign()
