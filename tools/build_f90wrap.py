#!/usr/bin/env python3
"""Build the f90wrap-generated NEO extension in-place."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_DIR = ROOT / "build" / "f90wrap"
PKG_GEN_DIR = ROOT / "python" / "neo" / "_generated"

FORTRAN_SOURCES = [
    ROOT / "fortran" / "safe_open_mod.f90",
    ROOT / "NEO" / "Sources" / "nrtype.f90",
    ROOT / "NEO" / "Sources" / "neo_precision.f90",
    ROOT / "NEO" / "Sources" / "neo_units.f90",
    ROOT / "NEO" / "Sources" / "neo_control.f90",
    ROOT / "NEO" / "Sources" / "neo_input.f90",
    ROOT / "NEO" / "Sources" / "neo_work.f90",
    ROOT / "NEO" / "Sources" / "neo_exchange.f90",
    ROOT / "NEO" / "Sources" / "neo_output.f90",
    ROOT / "NEO" / "Sources" / "neo_parameters.f90",
    ROOT / "NEO" / "Sources" / "neo_spline.f90",
    ROOT / "NEO" / "Sources" / "sizey_bo.f90",
    ROOT / "NEO" / "Sources" / "sizey_cur.f90",
    ROOT / "NEO" / "Sources" / "partpa_bo.f90",
    ROOT / "NEO" / "Sources" / "partpa_cur.f90",
    ROOT / "NEO" / "Sources" / "neo_rhsbo.f90",
    ROOT / "NEO" / "Sources" / "neo_rk4dbo.f90",
    ROOT / "NEO" / "Sources" / "neo_rhscur.f90",
    ROOT / "NEO" / "Sources" / "neo_rk4dcur.f90",
    ROOT / "NEO" / "Sources" / "spfper.f90",
    ROOT / "NEO" / "Sources" / "splper.f90",
    ROOT / "NEO" / "Sources" / "splreg.f90",
    ROOT / "NEO" / "Sources" / "spl2d.f90",
    ROOT / "NEO" / "Sources" / "poi2d.f90",
    ROOT / "NEO" / "Sources" / "eva2d.f90",
    ROOT / "NEO" / "Sources" / "eva2d_fd.f90",
    ROOT / "NEO" / "Sources" / "eva2d_sd.f90",
    ROOT / "NEO" / "Sources" / "neo_bderiv.f90",
    ROOT / "NEO" / "Sources" / "neo_eval.f90",
    ROOT / "NEO" / "Sources" / "neo_zeros2d.f90",
    ROOT / "NEO" / "Sources" / "neo_fourier.f90",
    ROOT / "NEO" / "Sources" / "neo_spline2d.f90",
    ROOT / "NEO" / "Sources" / "neo_prep.f90",
    ROOT / "NEO" / "Sources" / "rhs_bo1.f90",
    ROOT / "NEO" / "Sources" / "rk4d_bo1.f90",
    ROOT / "NEO" / "Sources" / "flint_bo.f90",
    ROOT / "NEO" / "Sources" / "rhs_cur1.f90",
    ROOT / "NEO" / "Sources" / "rk4d_cur1.f90",
    ROOT / "NEO" / "Sources" / "calccur.f90",
    ROOT / "NEO" / "Sources" / "flint_cur.f90",
    ROOT / "fortran" / "neo_pywrap_mod.f90",
]


def run(cmd: list[str], cwd: Path | None = None) -> None:
    text = " ".join(cmd)
    print(f"+ {text}")
    subprocess.check_call(cmd, cwd=str(cwd) if cwd else None)


def ensure_tools() -> None:
    if shutil.which("f90wrap") is None:
        raise RuntimeError("f90wrap is required but was not found on PATH")


def _has_numpy_f2py(pyexe: str) -> bool:
    check_cmd = [pyexe, "-c", "import numpy, numpy.f2py"]
    return subprocess.call(check_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0


def pick_python_for_f2py() -> str:
    if _has_numpy_f2py(sys.executable):
        return sys.executable

    f90wrap_exe = shutil.which("f90wrap")
    if f90wrap_exe:
        try:
            first = Path(f90wrap_exe).read_text().splitlines()[0]
            if first.startswith("#!"):
                candidate = first[2:].strip()
                if candidate and Path(candidate).exists() and _has_numpy_f2py(candidate):
                    return candidate
        except Exception:
            pass

    raise RuntimeError(
        "No Python interpreter with numpy.f2py was found. "
        "Install numpy in the current environment or run with an environment where f2py is available."
    )


def build(clean: bool) -> None:
    ensure_tools()
    pyexe = pick_python_for_f2py()

    if clean and BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    PKG_GEN_DIR.mkdir(parents=True, exist_ok=True)

    wrapper_src = ROOT / "fortran" / "neo_pywrap_mod.f90"

    run(["f90wrap", "-m", "neo_f90wrap", str(wrapper_src)], cwd=BUILD_DIR)

    generated_fortran = sorted(BUILD_DIR.glob("f90wrap*.f90"))
    if not generated_fortran:
        raise RuntimeError("f90wrap did not generate any Fortran wrapper files")

    f2py_cmd = [
        pyexe,
        "-m",
        "numpy.f2py",
        "-c",
        "-m",
        "_neo_f90wrap",
        "--f90flags=-O3 -fPIC",
        "--opt=-O3",
    ]
    f2py_cmd.extend(str(p) for p in generated_fortran)
    f2py_cmd.extend(str(p) for p in FORTRAN_SOURCES)

    run(f2py_cmd, cwd=BUILD_DIR)

    generated_py = BUILD_DIR / "neo_f90wrap.py"
    if generated_py.exists():
        shutil.copy2(generated_py, PKG_GEN_DIR / generated_py.name)

    ext_candidates = list(BUILD_DIR.glob("_neo_f90wrap*.so"))
    ext_candidates += list(BUILD_DIR.glob("_neo_f90wrap*.pyd"))
    ext_candidates += list(BUILD_DIR.glob("_neo_f90wrap*.dylib"))
    if not ext_candidates:
        raise RuntimeError("Could not find compiled _neo_f90wrap extension artifact")

    for ext in ext_candidates:
        shutil.copy2(ext, PKG_GEN_DIR / ext.name)

    print("Build complete. Artifacts written to:")
    print(f"  {PKG_GEN_DIR}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--clean", action="store_true", help="remove build/f90wrap before building")
    args = parser.parse_args()

    build(clean=args.clean)


if __name__ == "__main__":
    main()
