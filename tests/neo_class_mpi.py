from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Union

import numpy as np
from mpi4py import MPI
from simsopt._core import Optimizable
from simsopt._core.types import RealArray
from simsopt.mhd import Boozer, Vmec
from simsopt.util import MpiPartition

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

import neo
from neo import NeoContext, neo_surfaces_from_simsopt_boozer
logger = logging.getLogger(__name__)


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


class EffectiveRipple(Optimizable):
    """
    MPI-enabled drop-in replacement for tests/neo_class.py EffectiveRipple.

    Usage is intentionally the same:
        eff = EffectiveRipple(boozer, surfaces=...)
        values = eff.J()

    When MPI groups contain multiple ranks, this class can split requested NEO
    flux surfaces across ranks in the same comm_groups communicator, run NEO on
    each rank for its subset, and gather/merge results on the group leader.
    """

    def __init__(
        self,
        boozer: Boozer,
        surfaces: Union[float, RealArray],
        theta_n: int = 200,
        phi_n: int = 200,
        max_m_mode: int = 0,
        max_n_mode: int = 0,
        npart: int = 50,
        multra: int = 1,
        acc_req: float = 0.01,
        no_bins: int = 100,
        nstep_per: int = 50,
        nstep_min: int = 500,
        nstep_max: int = 5000,
        calc_nstep_max: int = 0,
        ref_swi: int = 2,
        eout_swi: int = 2,
        calc_cur: int = 0,
        write_progress: int = 0,
        write_output_files: int = 0,
        verbose: bool = False,
        split_within_group: bool = True,
        broadcast_group_result: bool = True,
        validate_merge: bool = False,
        validate_rtol: float = 1e-10,
        validate_atol: float = 1e-12,
    ) -> None:
        self.boozer = boozer
        self.theta_n = theta_n
        self.phi_n = phi_n
        self.max_m_mode = max_m_mode
        self.max_n_mode = max_n_mode
        self.npart = npart
        self.multra = multra
        self.acc_req = acc_req
        self.no_bins = no_bins
        self.nstep_per = nstep_per
        self.nstep_min = nstep_min
        self.nstep_max = nstep_max
        self.calc_nstep_max = calc_nstep_max
        self.ref_swi = ref_swi
        self.eout_swi = eout_swi
        self.calc_cur = calc_cur
        self.write_progress = write_progress
        self.write_output_files = write_output_files
        self.verbose = verbose
        self.split_within_group = split_within_group
        self.broadcast_group_result = broadcast_group_result
        self.validate_merge = validate_merge
        self.validate_rtol = validate_rtol
        self.validate_atol = validate_atol

        try:
            iter(surfaces)
        except TypeError:
            surfaces = [surfaces]
        self.surfaces = surfaces

        boozer.register(surfaces)
        super().__init__(depends_on=[boozer])

        self.ns_surfaces = np.asarray([], dtype=np.int32)
        self.surface_map = np.asarray([], dtype=np.int32)
        self.local_surface_map = np.asarray([], dtype=np.int32)
        self.local_epstot = np.asarray([], dtype=np.float64)
        self.eff_ripple_profile = np.asarray([], dtype=np.float64)

    def recompute_bell(self, parent=None):  # noqa: ANN001
        self.need_to_run_code = True

    def _configure_context(self, ctx: NeoContext, data: neo.BoozerData, surfaces: np.ndarray) -> None:
        ctx.set_boozer(data)
        ctx.set_flux_surfaces(surfaces.tolist())
        ctx.set_resolution(theta_n=self.theta_n, phi_n=self.phi_n)
        ctx.set_mode_limits(max_m_mode=self.max_m_mode, max_n_mode=self.max_n_mode)
        ctx.set_transport_options(
            npart=self.npart,
            multra=self.multra,
            acc_req=self.acc_req,
            no_bins=self.no_bins,
            nstep_per=self.nstep_per,
            nstep_min=self.nstep_min,
            nstep_max=self.nstep_max,
            calc_nstep_max=self.calc_nstep_max,
        )
        ctx.set_switches(ref_swi=self.ref_swi, eout_swi=self.eout_swi, calc_cur=self.calc_cur)
        ctx.set_output_options(
            write_progress=self.write_progress,
            write_output_files=self.write_output_files,
            write_integrate=0,
            write_diagnostic=0,
            suppress_file_io=True,
        )

    def _run_subset(self, data: neo.BoozerData, surfaces: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if surfaces.size == 0:
            return np.asarray([], dtype=np.int32), np.asarray([], dtype=np.float64)

        ctx = NeoContext()
        try:
            self._configure_context(ctx, data, surfaces)
            ctx.setup_grids()
            ctx.run_all()
            return (
                np.asarray(ctx.surface_map(), dtype=np.int32),
                np.asarray(ctx.epstot_profile(), dtype=np.float64),
            )
        finally:
            ctx.close()

    @staticmethod
    def _merge_group_results(parts: list[tuple[np.ndarray, np.ndarray]]) -> tuple[np.ndarray, np.ndarray]:
        merged: dict[int, float] = {}
        for surface_map, epstot in parts:
            if surface_map.size != epstot.size:
                raise RuntimeError(
                    f"Mismatched payload from worker: len(surface_map)={surface_map.size}, "
                    f"len(epstot)={epstot.size}."
                )
            for s, e in zip(surface_map.tolist(), epstot.tolist()):
                si = int(s)
                if si in merged:
                    raise RuntimeError(f"Duplicate surface index {si} while merging group results.")
                merged[si] = float(e)

        merged_surfaces = np.asarray(sorted(merged.keys()), dtype=np.int32)
        merged_epstot = np.asarray([merged[int(s)] for s in merged_surfaces], dtype=np.float64)
        return merged_surfaces, merged_epstot

    @staticmethod
    def _reorder_like(target_order: np.ndarray, surface_map: np.ndarray, values: np.ndarray) -> np.ndarray:
        lookup = {int(s): float(v) for s, v in zip(surface_map.tolist(), values.tolist())}
        return np.asarray([lookup[int(s)] for s in target_order], dtype=np.float64)

    def _validate_merge_against_single_rank(self, data: neo.BoozerData, requested_surfaces: np.ndarray) -> None:
        baseline_map, baseline_epstot = self._run_subset(data, requested_surfaces)
        if not np.array_equal(self.surface_map, baseline_map):
            raise RuntimeError(
                f"Merged surfaces {self.surface_map.tolist()} do not match single-rank baseline "
                f"{baseline_map.tolist()}."
            )
        np.testing.assert_allclose(
            self.eff_ripple_profile,
            baseline_epstot,
            rtol=self.validate_rtol,
            atol=self.validate_atol,
        )

    def J(self) -> RealArray:
        self.boozer.run()
        mpi = getattr(self.boozer, "mpi", None)

        # Build canonical Boozer payload on group leader only, then broadcast.
        if mpi is not None and int(getattr(mpi, "nprocs_groups", 1)) > 1:
            if mpi.proc0_groups:
                requested_surfaces_local = np.asarray(
                    neo_surfaces_from_simsopt_boozer(self.boozer), dtype=np.int32
                )
                data_local = neo.from_simsopt_boozer(self.boozer)
            else:
                requested_surfaces_local = None
                data_local = None

            requested_surfaces = np.asarray(
                mpi.comm_groups.bcast(requested_surfaces_local, root=0),
                dtype=np.int32,
            )
            data = mpi.comm_groups.bcast(data_local, root=0)
        else:
            requested_surfaces = np.asarray(neo_surfaces_from_simsopt_boozer(self.boozer), dtype=np.int32)
            data = neo.from_simsopt_boozer(self.boozer)

        self.ns_surfaces = requested_surfaces

        # Serial path (or disabled splitting): identical behavior to the original class.
        if mpi is None or (not self.split_within_group) or int(getattr(mpi, "nprocs_groups", 1)) <= 1:
            surface_map, eff_ripple = self._run_subset(data, requested_surfaces)
            self.surface_map = surface_map
            self.local_surface_map = surface_map
            self.local_epstot = eff_ripple
            self.eff_ripple_profile = eff_ripple
            return eff_ripple

        # Intra-group split: each rank computes every nprocs_groups-th surface.
        local_surfaces = requested_surfaces[mpi.rank_groups :: mpi.nprocs_groups]
        local_surface_map, local_epstot = self._run_subset(data, local_surfaces)
        self.local_surface_map = local_surface_map
        self.local_epstot = local_epstot

        gathered = mpi.comm_groups.gather((local_surface_map, local_epstot), root=0)

        merged_map = None
        merged_epstot = None
        if mpi.proc0_groups:
            if gathered is None:
                raise RuntimeError("Expected gathered group data on group leader, got None.")
            merged_map, merged_epstot = self._merge_group_results(gathered)
            merged_epstot = self._reorder_like(requested_surfaces, merged_map, merged_epstot)
            merged_map = requested_surfaces
            self.surface_map = merged_map
            self.eff_ripple_profile = merged_epstot
            if self.validate_merge:
                self._validate_merge_against_single_rank(data, requested_surfaces)

        if self.broadcast_group_result:
            merged_map = mpi.comm_groups.bcast(merged_map, root=0)
            merged_epstot = mpi.comm_groups.bcast(merged_epstot, root=0)
            self.surface_map = np.asarray(merged_map, dtype=np.int32)
            self.eff_ripple_profile = np.asarray(merged_epstot, dtype=np.float64)
            return self.eff_ripple_profile

        if mpi.proc0_groups:
            return self.eff_ripple_profile

        logger.info("Skipping EffectiveRipple.J return on non-leader rank (broadcast_group_result=False).")
        return np.array([])


EffectiveRippleMPI = EffectiveRipple


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Class-based MPI split/merge validation for NEO EffectiveRipple.")
    p.add_argument("--ngroups", type=int, default=1)
    p.add_argument("--wout", type=Path, default=ROOT / "tests" / "wout_ncsx_c09r00_free.nc")
    p.add_argument("--mpol", type=int, default=72)
    p.add_argument("--ntor", type=int, default=24)
    p.add_argument("--n-surfaces", type=int, default=10)
    p.add_argument("--s-min", type=float, default=0.1)
    p.add_argument("--s-max", type=float, default=1.0)
    p.add_argument("--validate-merge", action="store_true")
    p.add_argument("--check-neo-out", action="store_true")
    p.add_argument("--rtol-neo-out", type=float, default=2e-2)
    p.add_argument("--atol-neo-out", type=float, default=1e-8)
    return p



def _main() -> None:
    args = _build_parser().parse_args()
    mpi = MpiPartition(ngroups=args.ngroups)

    vmec = Vmec(str(args.wout), mpi=mpi)
    boozer = Boozer(vmec)
    boozer.mpol = int(args.mpol)
    boozer.ntor = int(args.ntor)
    boozer.register(np.linspace(float(args.s_min), float(args.s_max), int(args.n_surfaces)))
    boozer.bx.verbose = False

    objective = EffectiveRipple(
        boozer,
        surfaces=np.linspace(float(args.s_min), float(args.s_max), int(args.n_surfaces)),
        split_within_group=True,
        broadcast_group_result=True,
        validate_merge=args.validate_merge,
    )
    
    epstot = np.asarray(objective.J(), dtype=np.float64)
    

    group_ok = True
    msg = "merged profile computed"
    if mpi.proc0_groups and args.check_neo_out:
        ref_surfaces, ref_epstot = _parse_neo_out(ROOT / "tests" / "neo_out.ext")
        try:
            if np.array_equal(objective.surface_map, ref_surfaces):
                np.testing.assert_allclose(epstot, ref_epstot, rtol=args.rtol_neo_out, atol=args.atol_neo_out)
                msg = "merged profile matches neo_out.ext tolerance"
            else:
                msg = "neo_out.ext check skipped (surface set differs)"
        except Exception as exc:  # pragma: no cover - runtime check path
            group_ok = False
            msg = f"neo_out.ext comparison failed: {exc}"

    if mpi.proc0_groups:
        print(
            f"[group {mpi.group}] nprocs_groups={mpi.nprocs_groups} "
            f"surfaces={objective.surface_map.tolist()} status={msg}"
        )
        print("epstot:", epstot)

    if mpi.comm_world.allreduce(1 if group_ok else 0, op=MPI.MIN) != 1:
        raise SystemExit(1)


if __name__ == "__main__":
    # _main()
    from time import perf_counter
    from mpi4py import MPI
    t0 = perf_counter()
    code = 0
    try:
        _main()
    except SystemExit as e:
        code = int(e.code) if isinstance(e.code, int) else 1
    finally:
        comm = MPI.COMM_WORLD
        comm.Barrier()  # ensure all ranks reached end
        dt_local = perf_counter() - t0
        dt_world = comm.allreduce(dt_local, op=MPI.MAX)  # slowest rank = job wall time
        if comm.rank == 0:
            print(f"Total runtime (world wall time): {dt_world:.6f} s")
    raise SystemExit(code)
    
