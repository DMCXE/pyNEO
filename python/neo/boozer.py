"""Helpers for mapping Boozer outputs into the NEO in-memory input schema."""

from __future__ import annotations

from dataclasses import dataclass
from math import pi
from pathlib import Path
from typing import Any, Mapping

import numpy as np

_TWOPI = 2.0 * pi


@dataclass(frozen=True)
class BoozerData:
    nfp: int
    ixm: np.ndarray
    ixn: np.ndarray
    es: np.ndarray
    iota: np.ndarray
    curr_pol: np.ndarray
    curr_tor: np.ndarray
    pprime: np.ndarray
    sqrtg00: np.ndarray
    rmnc: np.ndarray
    zmns: np.ndarray
    lmns: np.ndarray
    bmnc: np.ndarray

    def as_lowlevel_kwargs(self) -> dict[str, Any]:
        return {
            "nfp": int(self.nfp),
            "ixm": self.ixm,
            "ixn": self.ixn,
            "es": self.es,
            "iota": self.iota,
            "curr_pol": self.curr_pol,
            "curr_tor": self.curr_tor,
            "pprime": self.pprime,
            "sqrtg00": self.sqrtg00,
            "rmnc": self.rmnc,
            "zmns": self.zmns,
            "lmns": self.lmns,
            "bmnc": self.bmnc,
        }


def _to_numpy(value: Any) -> np.ndarray:
    return np.asarray(value)


def _pull(mapping: Mapping[str, Any], *names: str, required: bool = True) -> Any:
    for name in names:
        if name in mapping:
            return mapping[name]
    if required:
        joined = ", ".join(names)
        raise KeyError(f"Missing required Boozer variable: one of [{joined}]")
    return None


def _surface_mode_array(
    arr: np.ndarray,
    *,
    ns: int,
    mnmax: int,
    name: str,
    jlist: np.ndarray | None,
) -> np.ndarray:
    a = np.asarray(arr, dtype=np.float64)
    if a.ndim != 2:
        raise ValueError(f"{name} must be rank-2, got shape {a.shape}")

    if a.shape == (ns, mnmax):
        return np.asfortranarray(a)
    if a.shape == (mnmax, ns):
        return np.asfortranarray(a.T)

    # Packed surface data (commonly ns-1 surfaces) with optional jlist mapping.
    if a.shape[1] == mnmax:
        surf_major = a
    elif a.shape[0] == mnmax:
        surf_major = a.T
    else:
        raise ValueError(f"{name} shape {a.shape} cannot be interpreted as surface x mode")

    if surf_major.shape[0] == ns:
        return np.asfortranarray(surf_major)

    # Packed full profile (2..ns), irrespective of whether a shorter jlist is available.
    if surf_major.shape[0] == ns - 1 and (jlist is None or np.asarray(jlist).size != ns - 1):
        full = np.zeros((ns, mnmax), dtype=np.float64, order="F")
        full[1:, :] = surf_major
        full[0, :] = surf_major[0, :]
        return full

    if jlist is None:
        raise ValueError(f"{name} has packed surface count {surf_major.shape[0]} but jlist was not provided")

    full = np.zeros((ns, mnmax), dtype=np.float64, order="F")
    filled = np.zeros(ns, dtype=bool)
    for i, s in enumerate(np.asarray(jlist).ravel()):
        s_idx = int(s) - 1
        if 0 <= s_idx < ns and i < surf_major.shape[0]:
            full[s_idx, :] = surf_major[i, :]
            filled[s_idx] = True

    if not np.any(filled):
        raise ValueError(f"{name}: jlist did not map any surfaces into [1, {ns}]")

    # Fill missing surfaces using linear interpolation in surface index.
    filled_idx = np.where(filled)[0]
    first = int(filled_idx[0])
    last = int(filled_idx[-1])
    for i in range(ns):
        if filled[i]:
            continue
        if i < first:
            full[i, :] = full[first, :]
            continue
        if i > last:
            full[i, :] = full[last, :]
            continue

        lo = filled_idx[filled_idx < i][-1]
        hi = filled_idx[filled_idx > i][0]
        if hi == lo:
            full[i, :] = full[lo, :]
        else:
            w = float(i - lo) / float(hi - lo)
            full[i, :] = (1.0 - w) * full[lo, :] + w * full[hi, :]
    return full


def _surface_profile_array(
    arr: np.ndarray,
    *,
    ns: int,
    name: str,
    jlist: np.ndarray | None,
) -> np.ndarray:
    """Map packed profile data onto the full radial grid."""

    a = np.asarray(arr, dtype=np.float64).ravel()
    if a.size == ns:
        return np.asfortranarray(a)

    # Packed full profile (2..ns), irrespective of whether a shorter jlist is available.
    if a.size == ns - 1 and (jlist is None or np.asarray(jlist).size != ns - 1):
        full = np.zeros(ns, dtype=np.float64, order="F")
        full[1:] = a
        full[0] = a[0]
        return full

    if jlist is None:
        raise ValueError(f"{name} has length {a.size}, expected ns={ns} (or packed with jlist)")

    full = np.zeros(ns, dtype=np.float64, order="F")
    filled = np.zeros(ns, dtype=bool)
    for i, s in enumerate(np.asarray(jlist).ravel()):
        s_idx = int(s) - 1
        if 0 <= s_idx < ns and i < a.size:
            full[s_idx] = a[i]
            filled[s_idx] = True

    if not np.any(filled):
        raise ValueError(f"{name}: jlist did not map any surfaces into [1, {ns}]")

    filled_idx = np.where(filled)[0]
    first = int(filled_idx[0])
    last = int(filled_idx[-1])
    for i in range(ns):
        if filled[i]:
            continue
        if i < first:
            full[i] = full[first]
            continue
        if i > last:
            full[i] = full[last]
            continue

        lo = filled_idx[filled_idx < i][-1]
        hi = filled_idx[filled_idx > i][0]
        if hi == lo:
            full[i] = full[lo]
        else:
            w = float(i - lo) / float(hi - lo)
            full[i] = (1.0 - w) * full[lo] + w * full[hi]
    return full


def _from_mapping(mapping: Mapping[str, Any]) -> BoozerData:
    nfp = int(np.asarray(_pull(mapping, "nfp_b", "nfp")).item())
    ns = int(np.asarray(_pull(mapping, "ns_b", "ns")).item())

    ixm = np.asarray(_pull(mapping, "ixm_b", "xm_b"), dtype=np.int32).ravel()
    ixn = np.asarray(_pull(mapping, "ixn_b", "xn_b"), dtype=np.int32).ravel()
    mnmax = int(ixm.size)

    jlist = _pull(mapping, "jlist", required=False)
    if jlist is not None:
        jlist = np.asarray(jlist, dtype=np.int32).ravel()

    bmnc = _surface_mode_array(_pull(mapping, "bmnc_b"), ns=ns, mnmax=mnmax, name="bmnc_b", jlist=jlist)
    rmnc = _surface_mode_array(_pull(mapping, "rmnc_b"), ns=ns, mnmax=mnmax, name="rmnc_b", jlist=jlist)
    zmns = _surface_mode_array(_pull(mapping, "zmns_b"), ns=ns, mnmax=mnmax, name="zmns_b", jlist=jlist)

    pmns = _surface_mode_array(_pull(mapping, "pmns_b"), ns=ns, mnmax=mnmax, name="pmns_b", jlist=jlist)
    lmns = -pmns * float(nfp) / _TWOPI

    gmnc_raw = _pull(mapping, "gmnc_b", "gmn_b")
    gmnc = _surface_mode_array(gmnc_raw, ns=ns, mnmax=mnmax, name="gmnc_b", jlist=jlist)

    iota = _surface_profile_array(_pull(mapping, "iota_b", "iota"), ns=ns, name="iota_b", jlist=jlist)
    pres = _surface_profile_array(_pull(mapping, "pres_b", "pres"), ns=ns, name="pres_b", jlist=jlist)
    bvco = _surface_profile_array(_pull(mapping, "bvco_b", "bvco"), ns=ns, name="bvco_b", jlist=jlist)
    buco = _surface_profile_array(_pull(mapping, "buco_b", "buco"), ns=ns, name="buco_b", jlist=jlist)

    hs = 1.0 / float(ns - 1)
    s_b = _pull(mapping, "s_b", required=False)
    if s_b is None:
        es = (np.arange(1, ns + 1, dtype=np.float64) - 1.5) * hs
    else:
        es = _surface_profile_array(s_b, ns=ns, name="s_b", jlist=jlist)
    pprime = np.zeros(ns, dtype=np.float64)
    pprime[:-1] = (pres[1:] - pres[:-1]) / hs

    mn00 = np.where((ixm == 0) & (ixn == 0))[0]
    if mn00.size == 0:
        raise ValueError("Boozer mode list does not include (m,n)=(0,0)")
    sqrtg00 = gmnc[:, int(mn00[0])]

    return BoozerData(
        nfp=nfp,
        ixm=np.asfortranarray(ixm),
        ixn=np.asfortranarray(ixn),
        es=np.asfortranarray(es),
        iota=np.asfortranarray(iota),
        curr_pol=np.asfortranarray(bvco),
        curr_tor=np.asfortranarray(buco),
        pprime=np.asfortranarray(pprime),
        sqrtg00=np.asfortranarray(sqrtg00),
        rmnc=np.asfortranarray(rmnc),
        zmns=np.asfortranarray(zmns),
        lmns=np.asfortranarray(lmns),
        bmnc=np.asfortranarray(bmnc),
    )


def from_simsopt_boozer(boozer: Any) -> BoozerData:
    """Build canonical NEO Boozer arrays from a SIMSOPT Boozer object.

    Accepts either a `Boozer` object (with `.bx`) or a booz_xform-like object
    exposing attributes such as `bmnc_b`, `ixm_b`, `ixn_b`, etc.
    """

    bx = getattr(boozer, "bx", boozer)

    mapping: dict[str, Any] = {}
    for key in (
        "nfp_b",
        "nfp",
        "ns_b",
        "ns",
        "ixm_b",
        "ixn_b",
        "xm_b",
        "xn_b",
        "jlist",
        "s_b",
        "bmnc_b",
        "rmnc_b",
        "zmns_b",
        "pmns_b",
        "numns_b",
        "gmnc_b",
        "gmn_b",
        "iota_b",
        "iota",
        "pres_b",
        "pres",
        "bvco_b",
        "bvco",
        "buco_b",
        "buco",
    ):
        if hasattr(bx, key):
            mapping[key] = _to_numpy(getattr(bx, key))

    if "iota_b" not in mapping and "iota" in mapping:
        mapping["iota_b"] = mapping["iota"]

    # SIMSOPT Boozer exposes profiles on the originating VMEC equilibrium.
    equil = getattr(boozer, "equil", None)
    wout = getattr(equil, "wout", None) if equil is not None else None
    if wout is not None:
        if "nfp_b" not in mapping and hasattr(wout, "nfp"):
            mapping["nfp_b"] = _to_numpy(getattr(wout, "nfp"))
        if hasattr(wout, "ns"):
            mapping["ns_b"] = _to_numpy(getattr(wout, "ns"))
        if "iota_b" not in mapping:
            if hasattr(wout, "iotas"):
                mapping["iota_b"] = _to_numpy(getattr(wout, "iotas"))
            elif hasattr(wout, "iotaf"):
                mapping["iota_b"] = _to_numpy(getattr(wout, "iotaf"))
        if "pres_b" not in mapping and hasattr(wout, "pres"):
            mapping["pres_b"] = _to_numpy(getattr(wout, "pres"))
        if "bvco_b" not in mapping and hasattr(wout, "bvco"):
            mapping["bvco_b"] = _to_numpy(getattr(wout, "bvco"))
        if "buco_b" not in mapping and hasattr(wout, "buco"):
            mapping["buco_b"] = _to_numpy(getattr(wout, "buco"))

    # SIMSOPT booz_xform exposes numns_b, which has opposite sign to boozmn pmns_b.
    if "pmns_b" not in mapping and "numns_b" in mapping:
        mapping["pmns_b"] = -np.asarray(mapping["numns_b"], dtype=np.float64)

    # SIMSOPT omits jlist; reconstruct from the booz_xform radial coordinate if possible.
    if "jlist" not in mapping and "s_b" in mapping and "ns_b" in mapping:
        ns_full = int(np.asarray(mapping["ns_b"]).item())
        if ns_full > 1:
            hs = 1.0 / float(ns_full - 1)
            s_vals = np.asarray(mapping["s_b"], dtype=np.float64).ravel()
            jlist = np.rint(s_vals / hs + 1.5).astype(np.int32)
            jlist = np.clip(jlist, 1, ns_full)
            mapping["jlist"] = jlist

    return _from_mapping(mapping)


def neo_surfaces_from_simsopt_boozer(boozer: Any) -> np.ndarray:
    """Return NEO 1-based flux-surface indices matching SIMSOPT Boozer selection.

    Preferred path:
    - use `boozer.bx.compute_surfs` (SIMSOPT internal 0-based surface indices).
      NEO surfaces are then `compute_surfs + 2`.

    Fallback path (if `compute_surfs` is unavailable/empty):
    - emulate SIMSOPT snapping of registered `s` values onto VMEC/NEO radial indices.
    """

    bx = getattr(boozer, "bx", boozer)

    compute_surfs = getattr(bx, "compute_surfs", None)
    if compute_surfs is not None:
        cs = np.asarray(compute_surfs, dtype=np.int32).ravel()
        if cs.size > 0:
            return np.asfortranarray(np.sort(np.unique(cs + 2)).astype(np.int32))

    equil = getattr(boozer, "equil", None)
    wout = getattr(equil, "wout", None) if equil is not None else None
    if wout is None or not hasattr(wout, "ns"):
        raise ValueError("Cannot infer ns for fallback surface mapping. Expected boozer.equil.wout.ns.")

    ns = int(np.asarray(getattr(wout, "ns")).item())
    if ns < 2:
        raise ValueError(f"Invalid VMEC ns={ns}.")

    s_reg = getattr(boozer, "s", None)
    if s_reg is None:
        raise ValueError("No registered surfaces found on Boozer object (missing boozer.s).")

    s_vals = np.asarray(sorted(float(x) for x in s_reg), dtype=np.float64)
    if s_vals.size == 0:
        raise ValueError("No registered surfaces found on Boozer object (boozer.s is empty).")

    # Emulate SIMSOPT snapping onto booz_xform half-grid: k in [0, ns-2], then NEO index = k+2.
    k = np.rint(s_vals * float(ns - 1) - 0.5).astype(np.int32)
    k = np.clip(k, 0, ns - 2)
    return np.asfortranarray(np.sort(np.unique(k + 2)).astype(np.int32))


def from_boozmn_netcdf(path: str | Path) -> BoozerData:
    """Load Boozer arrays from a boozmn netCDF file.

    Requires `netCDF4`. This path is optional convenience; the primary workflow
    is in-memory arrays.
    """

    try:
        from netCDF4 import Dataset
    except Exception as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("netCDF4 is required for boozmn file loading") from exc

    p = Path(path)
    with Dataset(p) as ds:
        vars_ = ds.variables
        mapping: dict[str, Any] = {
            "nfp_b": vars_["nfp_b"][:],
            "ns_b": vars_["ns_b"][:],
            "ixm_b": vars_["ixm_b"][:],
            "ixn_b": vars_["ixn_b"][:],
            "bmnc_b": vars_["bmnc_b"][:],
            "rmnc_b": vars_["rmnc_b"][:],
            "zmns_b": vars_["zmns_b"][:],
            "pmns_b": vars_["pmns_b"][:],
            "iota_b": vars_["iota_b"][:],
            "pres_b": vars_["pres_b"][:],
            "bvco_b": vars_["bvco_b"][:],
            "buco_b": vars_["buco_b"][:],
        }

        if "jlist" in vars_:
            mapping["jlist"] = vars_["jlist"][:]

        if "gmnc_b" in vars_:
            mapping["gmnc_b"] = vars_["gmnc_b"][:]
        elif "gmn_b" in vars_:
            mapping["gmn_b"] = vars_["gmn_b"][:]

    return _from_mapping(mapping)


__all__ = [
    "BoozerData",
    "from_simsopt_boozer",
    "neo_surfaces_from_simsopt_boozer",
    "from_boozmn_netcdf",
]
