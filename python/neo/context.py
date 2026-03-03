"""High-level Python API for stepwise in-memory NEO execution."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from . import lowlevel
from .boozer import BoozerData, from_boozmn_netcdf, from_simsopt_boozer, neo_surfaces_from_simsopt_boozer


@dataclass(frozen=True)
class SurfaceScalars:
    epstot: float
    reff: float
    iota: float
    b_ref: float
    r_ref: float
    yps: float
    drdpsi: float
    ctrone: float
    ctrtot: float
    bareph: float
    barept: float
    nintfp: int


class NeoContext:
    """Stateful NEO wrapper matching the VMEC/REGCOIL-style Python ergonomics."""

    def __init__(self) -> None:
        self._handle = lowlevel.create_context()

    def __enter__(self) -> "NeoContext":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:  # noqa: ANN001
        self.close()

    def close(self) -> None:
        if getattr(self, "_handle", None) is not None:
            lowlevel.destroy_context(self._handle)
            self._handle = None

    @property
    def handle(self) -> int:
        if self._handle is None:
            raise RuntimeError("NeoContext is closed")
        return int(self._handle)

    def reset(self, *, keep_boozer: bool = True) -> None:
        lowlevel.reset_context(self.handle, keep_boozer=keep_boozer)

    def set_resolution(self, *, theta_n: int, phi_n: int) -> None:
        """Set angular grid resolution used by NEO geometry/spline evaluation.

        Parameter mapping to `neo_in`:
        - `theta_n` -> `theta_n`: number of points in poloidal angle (`theta`).
        - `phi_n` -> `phi_n`: number of points in toroidal angle (`zeta`/`phi`).

        Semantics from `neo_in.ncsx_c09r00_free`:
        - Both are grid-point counts (dimensionless).
        - Typical production default is `200, 200`.
        - Input comments recommend values `> 100`.

        Wrapper constraints:
        - Both values must be >= 5 (validated in Fortran wrapper).
        """
        lowlevel.set_resolution(self.handle, theta_n, phi_n)

    def set_mode_limits(self, *, max_m_mode: int, max_n_mode: int) -> None:
        """Set harmonic truncation limits for Boozer Fourier modes.

        Parameter mapping to `neo_in`:
        - `max_m_mode` -> `max_m_mode`: maximum poloidal mode number.
        - `max_n_mode` -> `max_n_mode`: maximum toroidal mode number.

        Semantics from `neo_in.ncsx_c09r00_free`:
        - Both are integer mode cutoffs (dimensionless).
        - The example uses `0, 0`.

        Wrapper behavior:
        - Values must be non-negative.
        - `0` means "auto/full" and is expanded internally to limits inferred
          from Boozer input (`m0b`, `n0b*nfp`), matching standard NEO usage.
        """
        lowlevel.set_mode_limits(self.handle, max_m_mode, max_n_mode)

    def set_transport_options(
        self,
        *,
        npart: int,
        multra: int,
        acc_req: float,
        no_bins: int,
        nstep_per: int,
        nstep_min: int,
        nstep_max: int,
        calc_nstep_max: int = 0,
    ) -> None:
        """Configure integration/transport controls for effective ripple solve.

        Parameter mapping to `neo_in`:
        - `npart` -> `NPART`: number of test particles for `J_perp` integration.
        - `multra` -> `MULTRA`: trapped-particle class depth (1=singly trapped).
        - `acc_req` -> `ACC_REQ`: required per-field-line integration accuracy.
        - `no_bins` -> `NO_BINS`: number of poloidal bins on toroidal cut.
        - `nstep_per` -> `NSTEP_PER`: integration steps per field period.
        - `nstep_min` -> `NSTEP_MIN`: minimum field periods to traverse.
        - `nstep_max` -> `NSTEP_MAX`: maximum field periods to traverse.
        - `calc_nstep_max` -> `CALC_NSTEP_MAX`: adaptive max-step switch.

        Semantics from `neo_in.ncsx_c09r00_free` comments:
        - `npart`: recommended > 50 (example: 50).
        - `multra`: 1, 2, ... for singly, doubly, ... trapped classes.
        - `acc_req`: dimensionless tolerance; ~0.01 is typical.
        - `no_bins`: ~100 is typical.
        - `nstep_per`: recommended > 50 (example: 50).
        - `nstep_min`: recommended >= 500.
        - `nstep_max`: recommended >= 2000.
        - `calc_nstep_max`: integer switch (commonly 0 in examples).

        Wrapper constraints:
        - `npart >= 3`, `multra >= 1`, `acc_req > 0`.
        - `no_bins >= 2`, `nstep_per >= 1`, `nstep_min >= 1`,
          `nstep_max >= nstep_min`.
        - `calc_nstep_max` must be 0 or 1.
        """
        lowlevel.set_transport_options(
            self.handle,
            npart,
            multra,
            acc_req,
            no_bins,
            nstep_per,
            nstep_min,
            nstep_max,
            calc_nstep_max,
        )

    def set_switches(self, *, ref_swi: int, eout_swi: int = 1, calc_cur: int = 0) -> None:
        """Set key runtime switches used by NEO.

        Parameter mapping to `neo_in`:
        - `ref_swi` -> `REF_SWI`: reference `|B|` choice for `eps_eff`.
        - `eout_swi` -> `EOUT_SWI`: output detail control.
        - `calc_cur` -> `CALC_CUR`: enable parallel-current calculation.

        Semantics from `neo_in.ncsx_c09r00_free`:
        - `ref_swi`: `1`=inner flux-surface reference, `2`=max on surface.
        - `eout_swi`: `1`=basic, `2`=detailed, `10`=simple.
        - `calc_cur`: `0` off, `1` on.
        - Typical run shown in tests uses `ref_swi=2`, `eout_swi=2`, `calc_cur=0`.

        Wrapper constraints:
        - `ref_swi` must be 1 or 2.
        - `calc_cur` must be 0 or 1.
        """
        lowlevel.set_switches(self.handle, ref_swi, eout_swi, calc_cur)

    def set_output_options(
        self,
        *,
        write_progress: int = 0,
        write_output_files: int = 0,
        write_integrate: int = 0,
        write_diagnostic: int = 0,
        suppress_file_io: bool = True,
    ) -> None:
        """Configure output/diagnostic write controls and in-memory I/O policy.

        Parameter mapping to `neo_in`:
        - `write_progress` -> `WRITE_PROGRESS`
        - `write_output_files` -> `WRITE_OUTPUT_FILES`
        - `write_integrate` -> `WRITE_INTEGRATE` (e.g. `conver.dat`)
        - `write_diagnostic` -> `WRITE_DIAGNOSTIC`
        - `suppress_file_io` -> wrapper-only in-memory override.

        Semantics from `neo_in.ncsx_c09r00_free`:
        - `write_progress`: progress printing/write switch.
        - `write_output_files`: additional output dump control.
        - `write_integrate`: write integration quantities.
        - `write_diagnostic`: write diagnostic quantities.
        - Each is typically used as integer 0/1 flags.

        Wrapper-specific behavior:
        - If `suppress_file_io=True` (default), file I/O is forcibly disabled to
          preserve fully in-memory workflows, regardless of the above write flags.
        - Set `suppress_file_io=False` only when explicit on-disk output is desired.
        """
        lowlevel.set_output_options(
            self.handle,
            write_progress,
            write_output_files,
            write_integrate,
            write_diagnostic,
            suppress_file_io,
        )

    def set_current_options(self, *, npart_cur: int, alpha_cur: int = 2, write_cur_inte: int = 0) -> None:
        lowlevel.set_current_options(self.handle, npart_cur, alpha_cur, write_cur_inte)

    def set_file_names(self, *, extension: str = "pyneo", out_file: str = "neo_out.mem", cur_file: str = "neo_cur.mem") -> None:
        lowlevel.set_file_names(self.handle, extension, out_file, cur_file)

    def set_flux_surfaces(self, surfaces: Sequence[int]) -> None:
        lowlevel.set_flux_surfaces(self.handle, surfaces)

    def set_flux_surfaces_from_simsopt(self, boozer: Any) -> np.ndarray:
        surfaces = neo_surfaces_from_simsopt_boozer(boozer)
        self.set_flux_surfaces(surfaces.tolist())
        return surfaces

    def use_all_surfaces(self) -> None:
        lowlevel.use_all_surfaces(self.handle)

    def set_boozer(self, data: BoozerData | dict[str, Any] | None = None, **kwargs: Any) -> None:
        if data is None:
            payload: dict[str, Any] = {}
        elif isinstance(data, BoozerData):
            payload = data.as_lowlevel_kwargs()
        else:
            payload = dict(data)
        payload.update(kwargs)
        lowlevel.set_boozer_from_arrays(self.handle, **payload)

    def set_boozer_from_arrays(self, **kwargs: Any) -> None:
        self.set_boozer(None, **kwargs)

    def set_boozer_from_simsopt(self, boozer: Any) -> BoozerData:
        data = from_simsopt_boozer(boozer)
        self.set_boozer(data)
        return data

    def load_boozer_file(self, path: str | Path) -> BoozerData:
        data = from_boozmn_netcdf(path)
        self.set_boozer(data)
        return data

    def setup_grids(self) -> None:
        lowlevel.setup(self.handle)

    def setup(self) -> None:
        self.setup_grids()

    def select_surface(self, surface: int) -> None:
        lowlevel.select_surface(self.handle, surface)

    def build_geometry(self, surface: int | None = None) -> None:
        if surface is not None:
            self.select_surface(surface)
        lowlevel.build_geometry(self.handle)

    def assemble(self) -> None:
        lowlevel.assemble(self.handle)

    def solve(self) -> None:
        lowlevel.solve(self.handle)

    def compute_fluxes(self) -> None:
        lowlevel.compute_fluxes(self.handle)

    def diagnostics(self) -> None:
        lowlevel.compute_diagnostics(self.handle)

    def run_surface(self, surface: int) -> SurfaceScalars:
        self.select_surface(surface)
        self.build_geometry()
        self.assemble()
        self.solve()
        self.compute_fluxes()
        self.diagnostics()
        return self.last_surface_scalars()

    def run_all(self) -> None:
        lowlevel.run_all(self.handle)

    def get_geometry_shape(self) -> tuple[int, int]:
        return lowlevel.get_geometry_shape(self.handle)

    def get_b(self) -> np.ndarray:
        return lowlevel.get_b(self.handle)

    def get_sqrg11(self) -> np.ndarray:
        return lowlevel.get_sqrg11(self.handle)

    def get_kg(self) -> np.ndarray:
        return lowlevel.get_kg(self.handle)

    def get_pard(self) -> np.ndarray:
        return lowlevel.get_pard(self.handle)

    def epstot_profile(self) -> np.ndarray:
        return lowlevel.get_epstot_profile(self.handle)

    def reff_profile(self) -> np.ndarray:
        return lowlevel.get_reff_profile(self.handle)

    def iota_profile(self) -> np.ndarray:
        return lowlevel.get_iota_profile(self.handle)

    def nintfp_profile(self) -> np.ndarray:
        return lowlevel.get_nintfp_profile(self.handle)

    def epspar_last(self) -> np.ndarray:
        return lowlevel.get_epspar_last(self.handle)

    def epspar_profile(self) -> np.ndarray:
        return lowlevel.get_epspar_profile(self.handle)

    def surface_map(self) -> np.ndarray:
        return lowlevel.get_surface_map(self.handle)

    def last_surface_scalars(self) -> SurfaceScalars:
        vals = lowlevel.get_last_surface_scalars(self.handle)
        return SurfaceScalars(**vals)

    def context_sizes(self) -> tuple[int, int, int, int]:
        return lowlevel.get_context_sizes(self.handle)


__all__ = ["NeoContext", "SurfaceScalars"]
