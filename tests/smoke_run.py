from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from neo import NeoContext  # noqa: E402


def synthetic_boozer() -> dict[str, np.ndarray | int]:
    ns = 3
    mnmax = 2

    return {
        "nfp": 1,
        "ixm": np.array([0, 1], dtype=np.int32),
        "ixn": np.array([0, 0], dtype=np.int32),
        "es": np.array([0.05, 0.35, 0.75], dtype=np.float64),
        "iota": np.array([0.42, 0.47, 0.53], dtype=np.float64),
        "curr_pol": np.array([1.00, 1.02, 1.04], dtype=np.float64),
        "curr_tor": np.array([0.25, 0.26, 0.27], dtype=np.float64),
        "pprime": np.array([-0.06, -0.05, 0.0], dtype=np.float64),
        "sqrtg00": np.array([1.0, 1.0, 1.0], dtype=np.float64),
        "rmnc": np.array([[10.0, 0.35], [10.0, 0.40], [10.0, 0.45]], dtype=np.float64),
        "zmns": np.array([[0.0, 1.2], [0.0, 1.25], [0.0, 1.3]], dtype=np.float64),
        "lmns": np.array([[0.0, 0.04], [0.0, 0.05], [0.0, 0.06]], dtype=np.float64),
        "bmnc": np.array([[1.4, 0.10], [1.45, 0.12], [1.5, 0.14]], dtype=np.float64),
    }


def main() -> int:
    ctx = NeoContext()
    try:
        ctx.set_boozer_from_arrays(**synthetic_boozer())
        ctx.set_resolution(theta_n=41, phi_n=41)
        ctx.set_transport_options(
            npart=16,
            multra=1,
            acc_req=0.1,
            no_bins=16,
            nstep_per=8,
            nstep_min=20,
            nstep_max=80,
            calc_nstep_max=0,
        )
        ctx.set_switches(ref_swi=2, eout_swi=1, calc_cur=0)
        ctx.set_output_options(suppress_file_io=True)

        ctx.setup_grids()
        ctx.select_surface(1)
        ctx.build_geometry()
        ctx.assemble()
        ctx.solve()
        ctx.compute_fluxes()
        ctx.diagnostics()

        sqrg11 = ctx.get_sqrg11()
        epstot = ctx.epstot_profile()
        if sqrg11.shape != (41, 41):
            raise RuntimeError(f"Unexpected sqrg11 shape: {sqrg11.shape}")
        if not np.any(np.isfinite(epstot)):
            raise RuntimeError("epstot profile did not contain any finite values")

        print("pyNEO smoke run passed")
        print("sqrg11 shape:", sqrg11.shape)
        print("epstot profile:", epstot)
        return 0
    finally:
        ctx.close()


if __name__ == "__main__":
    raise SystemExit(main())
