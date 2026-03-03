"""Thin, stable API on top of the f90wrap-generated NEO module."""

from __future__ import annotations

from functools import lru_cache
from importlib import import_module
from typing import Any, Sequence

import numpy as np


def _is_int_like(value: Any) -> bool:
    return isinstance(value, (int, np.integer))


@lru_cache(maxsize=1)
def _backend() -> Any:
    candidates = (
        "neo.neo_f90wrap",
        "neo._neo_f90wrap",
        "neo._generated.neo_f90wrap",
        "neo._generated._neo_f90wrap",
    )
    last_error: Exception | None = None
    for name in candidates:
        try:
            return import_module(name)
        except Exception as exc:  # pragma: no cover - depends on build layout
            last_error = exc
    raise ImportError(f"Could not import f90wrap backend module from candidates: {candidates}") from last_error


def _callable(name: str) -> Any:
    mod = _backend()
    candidates = [mod]

    for attr in ("neo_pywrap_mod", "neo_pywrap_mod_mod"):
        obj = getattr(mod, attr, None)
        if obj is not None:
            candidates.append(obj)

    names = (
        name,
        f"f90wrap_{name}",
        f"f90wrap_neo_pywrap_mod__{name}",
    )
    for obj in candidates:
        for trial in names:
            fn = getattr(obj, trial, None)
            if callable(fn):
                return fn

    available = sorted({k for obj in candidates for k in dir(obj)})
    raise AttributeError(f"Cannot resolve callable '{name}'. Available symbols: {available[:40]}...")


def _split_outputs(result: Any, n_outputs: int) -> tuple[tuple[Any, ...], int]:
    if isinstance(result, tuple):
        if len(result) == n_outputs + 1 and _is_int_like(result[-1]):
            return tuple(result[:-1]), int(result[-1])
        if len(result) == n_outputs:
            return tuple(result), 0
    else:
        if n_outputs == 0:
            if _is_int_like(result):
                return tuple(), int(result)
            return tuple(), 0
        if n_outputs == 1:
            return (result,), 0

    # Unknown return convention: best effort fallback.
    return (result,) if n_outputs == 1 else tuple(), 0


def _status_only(result: Any) -> int:
    if _is_int_like(result):
        return int(result)
    if isinstance(result, tuple) and result and _is_int_like(result[-1]):
        return int(result[-1])
    return 0


def get_last_error(handle: int) -> str:
    fn = _callable("neo_get_last_error")
    try:
        result = fn(handle)
    except TypeError:
        result = fn(handle, "")

    outputs, status = _split_outputs(result, 1)
    if status != 0 or not outputs:
        return ""
    msg = outputs[0]
    if isinstance(msg, bytes):
        msg = msg.decode("utf-8", errors="ignore")
    return str(msg).strip()


def _check_status(status: int, handle: int | None, op: str) -> None:
    if status == 0:
        return
    if handle is None:
        raise RuntimeError(f"{op} failed (status={status}).")
    msg = get_last_error(handle)
    detail = f" {msg}" if msg else ""
    raise RuntimeError(f"{op} failed (status={status}).{detail}")


def _as_f64_fortran(a: Sequence[float], *, name: str, ndim: int) -> np.ndarray:
    arr = np.asarray(a, dtype=np.float64, order="F")
    if arr.ndim != ndim:
        raise ValueError(f"{name} must have ndim={ndim}, got {arr.ndim}")
    return np.asfortranarray(arr)


def _as_i32_fortran(a: Sequence[int], *, name: str, ndim: int) -> np.ndarray:
    arr = np.asarray(a, dtype=np.int32, order="F")
    if arr.ndim != ndim:
        raise ValueError(f"{name} must have ndim={ndim}, got {arr.ndim}")
    return np.asfortranarray(arr)


def create_context() -> int:
    fn = _callable("neo_create")
    outputs, status = _split_outputs(fn(), 1)
    _check_status(status, None, "neo_create")
    return int(outputs[0])


def destroy_context(handle: int) -> None:
    fn = _callable("neo_destroy")
    status = _status_only(fn(handle))
    _check_status(status, handle, "neo_destroy")


def reset_context(handle: int, keep_boozer: bool = True) -> None:
    fn = _callable("neo_reset")
    status = _status_only(fn(handle, keep_boozer))
    _check_status(status, handle, "neo_reset")


def set_resolution(handle: int, theta_n: int, phi_n: int) -> None:
    fn = _callable("neo_set_resolution")
    status = _status_only(fn(handle, int(theta_n), int(phi_n)))
    _check_status(status, handle, "neo_set_resolution")


def set_mode_limits(handle: int, max_m_mode: int, max_n_mode: int) -> None:
    fn = _callable("neo_set_mode_limits")
    status = _status_only(fn(handle, int(max_m_mode), int(max_n_mode)))
    _check_status(status, handle, "neo_set_mode_limits")


def set_transport_options(
    handle: int,
    npart: int,
    multra: int,
    acc_req: float,
    no_bins: int,
    nstep_per: int,
    nstep_min: int,
    nstep_max: int,
    calc_nstep_max: int,
) -> None:
    fn = _callable("neo_set_transport_options")
    status = _status_only(
        fn(
            handle,
            int(npart),
            int(multra),
            float(acc_req),
            int(no_bins),
            int(nstep_per),
            int(nstep_min),
            int(nstep_max),
            int(calc_nstep_max),
        )
    )
    _check_status(status, handle, "neo_set_transport_options")


def set_switches(handle: int, ref_swi: int, eout_swi: int, calc_cur: int) -> None:
    fn = _callable("neo_set_switches")
    status = _status_only(fn(handle, int(ref_swi), int(eout_swi), int(calc_cur)))
    _check_status(status, handle, "neo_set_switches")


def set_output_options(
    handle: int,
    write_progress: int,
    write_output_files: int,
    write_integrate: int,
    write_diagnostic: int,
    suppress_file_io: bool,
) -> None:
    fn = _callable("neo_set_output_options")
    status = _status_only(
        fn(
            handle,
            int(write_progress),
            int(write_output_files),
            int(write_integrate),
            int(write_diagnostic),
            bool(suppress_file_io),
        )
    )
    _check_status(status, handle, "neo_set_output_options")


def set_current_options(handle: int, npart_cur: int, alpha_cur: int, write_cur_inte: int) -> None:
    fn = _callable("neo_set_current_options")
    status = _status_only(fn(handle, int(npart_cur), int(alpha_cur), int(write_cur_inte)))
    _check_status(status, handle, "neo_set_current_options")


def set_file_names(handle: int, extension: str, out_file: str, cur_file: str) -> None:
    fn = _callable("neo_set_file_names")
    status = _status_only(fn(handle, extension, out_file, cur_file))
    _check_status(status, handle, "neo_set_file_names")


def set_flux_surfaces(handle: int, surfaces: Sequence[int]) -> None:
    arr = _as_i32_fortran(surfaces, name="surfaces", ndim=1)
    fn = _callable("neo_set_flux_surfaces")
    status = _status_only(fn(handle, arr))
    _check_status(status, handle, "neo_set_flux_surfaces")


def use_all_surfaces(handle: int) -> None:
    fn = _callable("neo_use_all_surfaces")
    status = _status_only(fn(handle))
    _check_status(status, handle, "neo_use_all_surfaces")


def set_boozer_from_arrays(
    handle: int,
    *,
    nfp: int,
    ixm: Sequence[int],
    ixn: Sequence[int],
    es: Sequence[float],
    iota: Sequence[float],
    curr_pol: Sequence[float],
    curr_tor: Sequence[float],
    pprime: Sequence[float],
    sqrtg00: Sequence[float],
    rmnc: Sequence[Sequence[float]],
    zmns: Sequence[Sequence[float]],
    lmns: Sequence[Sequence[float]],
    bmnc: Sequence[Sequence[float]],
) -> None:
    ixm_f = _as_i32_fortran(ixm, name="ixm", ndim=1)
    ixn_f = _as_i32_fortran(ixn, name="ixn", ndim=1)
    if ixm_f.shape != ixn_f.shape:
        raise ValueError("ixm and ixn must have the same shape")

    es_f = _as_f64_fortran(es, name="es", ndim=1)
    iota_f = _as_f64_fortran(iota, name="iota", ndim=1)
    curr_pol_f = _as_f64_fortran(curr_pol, name="curr_pol", ndim=1)
    curr_tor_f = _as_f64_fortran(curr_tor, name="curr_tor", ndim=1)
    pprime_f = _as_f64_fortran(pprime, name="pprime", ndim=1)
    sqrtg00_f = _as_f64_fortran(sqrtg00, name="sqrtg00", ndim=1)

    ns = int(es_f.size)
    mnmax = int(ixm_f.size)

    for name, arr in (
        ("iota", iota_f),
        ("curr_pol", curr_pol_f),
        ("curr_tor", curr_tor_f),
        ("pprime", pprime_f),
        ("sqrtg00", sqrtg00_f),
    ):
        if arr.size != ns:
            raise ValueError(f"{name} must have length {ns}")

    rmnc_f = _as_f64_fortran(rmnc, name="rmnc", ndim=2)
    zmns_f = _as_f64_fortran(zmns, name="zmns", ndim=2)
    lmns_f = _as_f64_fortran(lmns, name="lmns", ndim=2)
    bmnc_f = _as_f64_fortran(bmnc, name="bmnc", ndim=2)

    expected_shape = (ns, mnmax)
    for name, arr in (("rmnc", rmnc_f), ("zmns", zmns_f), ("lmns", lmns_f), ("bmnc", bmnc_f)):
        if arr.shape != expected_shape:
            raise ValueError(f"{name} must have shape {expected_shape}, got {arr.shape}")

    fn = _callable("neo_set_boozer_from_arrays")
    status = _status_only(
        fn(
            handle,
            ns,
            mnmax,
            int(nfp),
            ixm_f,
            ixn_f,
            es_f,
            iota_f,
            curr_pol_f,
            curr_tor_f,
            pprime_f,
            sqrtg00_f,
            rmnc_f,
            zmns_f,
            lmns_f,
            bmnc_f,
        )
    )
    _check_status(status, handle, "neo_set_boozer_from_arrays")


def load_boozer_file(handle: int, filename: str) -> None:
    fn = _callable("neo_load_boozer_file")
    status = _status_only(fn(handle, filename))
    _check_status(status, handle, "neo_load_boozer_file")


def setup(handle: int) -> None:
    fn = _callable("neo_setup")
    status = _status_only(fn(handle))
    _check_status(status, handle, "neo_setup")


def select_surface(handle: int, surface: int) -> None:
    fn = _callable("neo_select_surface")
    status = _status_only(fn(handle, int(surface)))
    _check_status(status, handle, "neo_select_surface")


def build_geometry(handle: int) -> None:
    fn = _callable("neo_build_geometry")
    status = _status_only(fn(handle))
    _check_status(status, handle, "neo_build_geometry")


def assemble(handle: int) -> None:
    fn = _callable("neo_assemble")
    status = _status_only(fn(handle))
    _check_status(status, handle, "neo_assemble")


def solve(handle: int) -> None:
    fn = _callable("neo_solve")
    status = _status_only(fn(handle))
    _check_status(status, handle, "neo_solve")


def compute_fluxes(handle: int) -> None:
    fn = _callable("neo_compute_fluxes")
    status = _status_only(fn(handle))
    _check_status(status, handle, "neo_compute_fluxes")


def compute_diagnostics(handle: int) -> None:
    fn = _callable("neo_compute_diagnostics")
    status = _status_only(fn(handle))
    _check_status(status, handle, "neo_compute_diagnostics")


def run_all(handle: int) -> None:
    fn = _callable("neo_run_all")
    status = _status_only(fn(handle))
    _check_status(status, handle, "neo_run_all")


def get_context_sizes(handle: int) -> tuple[int, int, int, int]:
    fn = _callable("neo_get_context_sizes")
    outputs, status = _split_outputs(fn(handle), 4)
    _check_status(status, handle, "neo_get_context_sizes")
    return tuple(int(v) for v in outputs)  # nsurf, multra, theta_n, phi_n


def get_surface_map(handle: int) -> np.ndarray:
    nsurf, _, _, _ = get_context_sizes(handle)
    out = np.empty(nsurf, dtype=np.int32, order="F")
    fn = _callable("neo_get_surface_map")
    status = _status_only(fn(handle, out))
    _check_status(status, handle, "neo_get_surface_map")
    return out


def get_geometry_shape(handle: int) -> tuple[int, int]:
    fn = _callable("neo_get_geometry_shape")
    outputs, status = _split_outputs(fn(handle), 2)
    _check_status(status, handle, "neo_get_geometry_shape")
    return int(outputs[0]), int(outputs[1])


def _get_2d_field(handle: int, name: str) -> np.ndarray:
    ntheta, nphi = get_geometry_shape(handle)
    out = np.empty((ntheta, nphi), dtype=np.float64, order="F")
    fn = _callable(name)
    status = _status_only(fn(handle, out))
    _check_status(status, handle, name)
    return out


def get_b(handle: int) -> np.ndarray:
    return _get_2d_field(handle, "neo_get_b")


def get_sqrg11(handle: int) -> np.ndarray:
    return _get_2d_field(handle, "neo_get_sqrg11")


def get_kg(handle: int) -> np.ndarray:
    return _get_2d_field(handle, "neo_get_kg")


def get_pard(handle: int) -> np.ndarray:
    return _get_2d_field(handle, "neo_get_pard")


def get_epstot_profile(handle: int) -> np.ndarray:
    nsurf, _, _, _ = get_context_sizes(handle)
    out = np.empty(nsurf, dtype=np.float64, order="F")
    fn = _callable("neo_get_epstot_profile")
    status = _status_only(fn(handle, out))
    _check_status(status, handle, "neo_get_epstot_profile")
    return out


def get_reff_profile(handle: int) -> np.ndarray:
    nsurf, _, _, _ = get_context_sizes(handle)
    out = np.empty(nsurf, dtype=np.float64, order="F")
    fn = _callable("neo_get_reff_profile")
    status = _status_only(fn(handle, out))
    _check_status(status, handle, "neo_get_reff_profile")
    return out


def get_iota_profile(handle: int) -> np.ndarray:
    nsurf, _, _, _ = get_context_sizes(handle)
    out = np.empty(nsurf, dtype=np.float64, order="F")
    fn = _callable("neo_get_iota_profile")
    status = _status_only(fn(handle, out))
    _check_status(status, handle, "neo_get_iota_profile")
    return out


def get_nintfp_profile(handle: int) -> np.ndarray:
    nsurf, _, _, _ = get_context_sizes(handle)
    out = np.empty(nsurf, dtype=np.int32, order="F")
    fn = _callable("neo_get_nintfp_profile")
    status = _status_only(fn(handle, out))
    _check_status(status, handle, "neo_get_nintfp_profile")
    return out


def get_epspar_last(handle: int) -> np.ndarray:
    _, multra, _, _ = get_context_sizes(handle)
    out = np.empty(multra, dtype=np.float64, order="F")
    fn = _callable("neo_get_epspar_last")
    status = _status_only(fn(handle, out))
    _check_status(status, handle, "neo_get_epspar_last")
    return out


def get_epspar_profile(handle: int) -> np.ndarray:
    nsurf, multra, _, _ = get_context_sizes(handle)
    out = np.empty((nsurf, multra), dtype=np.float64, order="F")
    fn = _callable("neo_get_epspar_profile")
    status = _status_only(fn(handle, out))
    _check_status(status, handle, "neo_get_epspar_profile")
    return out


def get_last_surface_scalars(handle: int) -> dict[str, float | int]:
    fn = _callable("neo_get_last_surface_scalars")
    outputs, status = _split_outputs(fn(handle), 12)
    _check_status(status, handle, "neo_get_last_surface_scalars")
    keys = (
        "epstot",
        "reff",
        "iota",
        "b_ref",
        "r_ref",
        "yps",
        "drdpsi",
        "ctrone",
        "ctrtot",
        "bareph",
        "barept",
        "nintfp",
    )
    result: dict[str, float | int] = {}
    for k, v in zip(keys, outputs):
        result[k] = int(v) if k == "nintfp" else float(v)
    return result


__all__ = [
    "create_context",
    "destroy_context",
    "reset_context",
    "set_resolution",
    "set_mode_limits",
    "set_transport_options",
    "set_switches",
    "set_output_options",
    "set_current_options",
    "set_file_names",
    "set_flux_surfaces",
    "use_all_surfaces",
    "set_boozer_from_arrays",
    "load_boozer_file",
    "setup",
    "select_surface",
    "build_geometry",
    "assemble",
    "solve",
    "compute_fluxes",
    "compute_diagnostics",
    "run_all",
    "get_context_sizes",
    "get_surface_map",
    "get_geometry_shape",
    "get_b",
    "get_sqrg11",
    "get_kg",
    "get_pard",
    "get_epstot_profile",
    "get_reff_profile",
    "get_iota_profile",
    "get_nintfp_profile",
    "get_epspar_last",
    "get_epspar_profile",
    "get_last_surface_scalars",
    "get_last_error",
]
