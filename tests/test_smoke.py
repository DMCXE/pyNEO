from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))


def _parse_neo_out(path: Path) -> tuple[np.ndarray, np.ndarray]:
    surfaces: list[int] = []
    epstot: list[float] = []

    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line:
            continue
        fields = line.split()
        if len(fields) < 2:
            continue
        surfaces.append(int(fields[0]))
        epstot.append(float(fields[1]))

    return np.asarray(surfaces, dtype=np.int32), np.asarray(epstot, dtype=np.float64)


def _build_context_or_skip():
    neo = pytest.importorskip("neo")
    try:
        return neo.NeoContext(), neo
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"NEO extension not built/available: {exc}")


def _synthetic_boozer() -> dict[str, np.ndarray | int]:
    ns = 3
    mnmax = 2

    ixm = np.array([0, 1], dtype=np.int32)
    ixn = np.array([0, 0], dtype=np.int32)

    es = np.array([0.05, 0.35, 0.75], dtype=np.float64)
    iota = np.array([0.42, 0.47, 0.53], dtype=np.float64)
    curr_pol = np.array([1.00, 1.02, 1.04], dtype=np.float64)
    curr_tor = np.array([0.25, 0.26, 0.27], dtype=np.float64)
    pprime = np.array([-0.06, -0.05, 0.0], dtype=np.float64)
    sqrtg00 = np.array([1.0, 1.0, 1.0], dtype=np.float64)

    rmnc = np.zeros((ns, mnmax), dtype=np.float64)
    zmns = np.zeros((ns, mnmax), dtype=np.float64)
    lmns = np.zeros((ns, mnmax), dtype=np.float64)
    bmnc = np.zeros((ns, mnmax), dtype=np.float64)

    # (m,n) = (0,0)
    rmnc[:, 0] = 10.0
    bmnc[:, 0] = np.array([1.4, 1.45, 1.5], dtype=np.float64)

    # (m,n) = (1,0)
    rmnc[:, 1] = np.array([0.35, 0.40, 0.45], dtype=np.float64)
    zmns[:, 1] = np.array([1.2, 1.25, 1.3], dtype=np.float64)
    lmns[:, 1] = np.array([0.04, 0.05, 0.06], dtype=np.float64)
    bmnc[:, 1] = np.array([0.10, 0.12, 0.14], dtype=np.float64)

    return {
        "nfp": 1,
        "ixm": np.asfortranarray(ixm),
        "ixn": np.asfortranarray(ixn),
        "es": np.asfortranarray(es),
        "iota": np.asfortranarray(iota),
        "curr_pol": np.asfortranarray(curr_pol),
        "curr_tor": np.asfortranarray(curr_tor),
        "pprime": np.asfortranarray(pprime),
        "sqrtg00": np.asfortranarray(sqrtg00),
        "rmnc": np.asfortranarray(rmnc),
        "zmns": np.asfortranarray(zmns),
        "lmns": np.asfortranarray(lmns),
        "bmnc": np.asfortranarray(bmnc),
    }


def test_smoke_minimal_step_sequence() -> None:
    ctx, _ = _build_context_or_skip()
    try:
        ctx.set_boozer_from_arrays(**_synthetic_boozer())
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

        sqrg11 = ctx.get_sqrg11()
        assert sqrg11.shape == (41, 41)
        assert np.isfinite(sqrg11).all()

        ctx.assemble()
        ctx.solve()
        ctx.compute_fluxes()
        ctx.diagnostics()

        epstot = ctx.epstot_profile()
        assert epstot.shape == (3,)
        assert np.any(np.isfinite(epstot))
    finally:
        ctx.close()


def _boozer_data_from_simsopt_or_skip(neo_mod):
    # simsopt = pytest.importorskip("simsopt")
    from simsopt.mhd import Boozer, Vmec

    vmec_path = ROOT / "tests" / "wout_ncsx_c09r00_free.nc"
    vmec = Vmec(str(vmec_path))
    boozer = Boozer(vmec)
    boozer.mpol = 72
    boozer.ntor = 24
    boozer.register(np.linspace(0.0, 1.0, 99))
    boozer.bx.verbose = False
    boozer.run()
    return neo_mod.from_simsopt_boozer(boozer)


def test_simsopt_boozer_baseline_against_neo_out() -> None:
    ctx, neo_mod = _build_context_or_skip()
    try:
        data = _boozer_data_from_simsopt_or_skip(neo_mod)
        ctx.set_boozer(data)

        # Match tests/neo_in.ncsx_c09r00_free.
        ctx.set_flux_surfaces([2, 3, 4, 5, 6, 7, 8, 9, 10])
        ctx.set_resolution(theta_n=200, phi_n=200)
        ctx.set_mode_limits(max_m_mode=0, max_n_mode=0)
        ctx.set_transport_options(
            npart=50,
            multra=1,
            acc_req=0.01,
            no_bins=100,
            nstep_per=50,
            nstep_min=500,
            nstep_max=5000,
            calc_nstep_max=0,
        )
        ctx.set_switches(ref_swi=2, eout_swi=2, calc_cur=0)
        ctx.set_output_options(
            write_progress=0,
            write_output_files=0,
            write_integrate=0,
            write_diagnostic=0,
            suppress_file_io=True,
        )

        ctx.setup_grids()
        ctx.run_all()

        got_surfaces = ctx.surface_map()
        got_epstot = ctx.epstot_profile()
        print('EPSTOT:', got_epstot)

        ref_surfaces, ref_epstot = _parse_neo_out(ROOT / "tests" / "neo_out.ext")

        assert np.array_equal(got_surfaces, ref_surfaces)
        # SIMSOPT in-memory Boozer harmonics can differ slightly from the reference boozmn file
        # used to generate neo_out.ext (surface subset/interpolation effects). Keep a conservative
        # but meaningful transport-level tolerance here.
        np.testing.assert_allclose(got_epstot, ref_epstot, rtol=2e-2, atol=1e-8)

    finally:
        ctx.close()


def test_surface_mapping_helper_compute_surfs_path() -> None:
    import neo

    class DummyBX:
        def __init__(self) -> None:
            self.compute_surfs = np.array([24, 42, 61, 79, 97], dtype=np.int32)

    class DummyWout:
        ns = 99

    class DummyEquil:
        wout = DummyWout()

    class DummyBoozer:
        def __init__(self) -> None:
            self.bx = DummyBX()
            self.equil = DummyEquil()
            self.s = {0.25, 0.4375, 0.625, 0.8125, 1.0}

    surfaces = neo.neo_surfaces_from_simsopt_boozer(DummyBoozer())
    np.testing.assert_array_equal(surfaces, np.array([26, 44, 63, 81, 99], dtype=np.int32))


def test_surface_mapping_helper_register_fallback() -> None:
    import neo

    class DummyWout:
        ns = 99

    class DummyEquil:
        wout = DummyWout()

    class DummyBX:
        compute_surfs = np.array([], dtype=np.int32)

    class DummyBoozer:
        def __init__(self) -> None:
            self.bx = DummyBX()
            self.equil = DummyEquil()
            self.s = {0.25, 0.4375, 0.625, 0.8125, 1.0}

    surfaces = neo.neo_surfaces_from_simsopt_boozer(DummyBoozer())
    np.testing.assert_array_equal(surfaces, np.array([26, 44, 63, 81, 99], dtype=np.int32))
