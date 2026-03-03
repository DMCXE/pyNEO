from simsopt.mhd import Boozer,Vmec
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from time import time
import neo
from neo import NeoContext,neo_surfaces_from_simsopt_boozer


ROOT = Path(__file__).resolve().parents[1]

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

vmec_path = ROOT / "tests" / "wout_ncsx_c09r00_free.nc"
vmec = Vmec(str(vmec_path))
boozer = Boozer(vmec)
boozer.mpol = 72
boozer.ntor = 24
# ns_list =  np.array([2, 3, 4, 5, 6, 7, 8, 9, 10])
# boozer.register(ns_list/100)
boozer.register(np.linspace(0.1, 1.0, 10))
boozer.bx.verbose =True
boozer.run()
start = time()
neoclass = neo.from_simsopt_boozer(boozer)
# neoclass = neo.from_boozmn_netcdf("/Users/dmcxe/Downloads/pyNEO/tests/boozmn_ncsx_c09r00_free.nc")
ctx = NeoContext()
ctx.set_boozer(neoclass)
# ctx.set_flux_surfaces([2, 3, 4, 5, 6, 7, 8, 9, 10])
surfaces = neo_surfaces_from_simsopt_boozer(boozer)
print('Surfaces from simsopt Boozer:', surfaces)
ctx.set_flux_surfaces(surfaces.tolist())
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
print(f"Total runtime: {time() - start:.2f} seconds")
got_surfaces = ctx.surface_map()
got_epstot = ctx.epstot_profile()

ref_surfaces, ref_epstot = _parse_neo_out(ROOT / "tests" / "neo_out.ext")

print('Surfaces:', got_surfaces)
print('EPSTOT:', got_epstot)
print('Reference Surfaces:', ref_surfaces)
print('Reference EPSTOT:', ref_epstot)

plt.figure()
plt.plot(ref_surfaces, ref_epstot, label="Reference")
plt.plot(got_surfaces, got_epstot, label="Got")
plt.xlabel("Surface Index")
plt.ylabel("Epsilon Total")
plt.legend()
plt.show()