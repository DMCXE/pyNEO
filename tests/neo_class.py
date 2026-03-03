import logging
logger = logging.getLogger(__name__)

from simsopt.mhd import Boozer,Vmec
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from time import time
import neo
from neo import NeoContext,neo_surfaces_from_simsopt_boozer
from typing import Union
from pathlib import Path
import numpy as np
from simsopt.mhd import Vmec,QuasisymmetryRatioResidual
from simsopt._core import Optimizable
from simsopt._core.types import RealArray
from simsopt._core.util import  Struct, ObjectiveFailure


class EffectiveRipple(Optimizable):
    def __init__(self,boozer:Boozer,
                 surfaces:Union[float, RealArray],
                 theta_n: int=200, phi_n: int=200,
                 max_m_mode: int=0, max_n_mode: int=0,
                 npart=50, multra: int=1, acc_req: float=0.01, no_bins: int=100,
                 nstep_per: int=50, nstep_min: int=500, nstep_max: int=5000, calc_nstep_max: int=0,
                 ref_swi: int=2, eout_swi: int=2, calc_cur: int=0,
                 write_progress: int=0, write_output_files: int=0,
                 verbose: bool=False
                 ):
        '''
        This class computes the effective ripple using the NEO package. It takes a Boozer object and a list of surfaces (normalized flux values) to evaluate the effective ripple on. 
        The class also allows for various parameters to be set for the particle simulation and effective ripple calculation. 
        The compute method runs the NEO code and returns the effective ripple values for the specified surfaces.

        Args:
            boozer (Boozer): A Boozer object containing the magnetic field data.
            surfaces (Union[float, RealArray]): A single surface or an array of surfaces (normalized flux values) to evaluate the effective ripple on.
            theta_n (int, optional): Number of grid points in the poloidal angle. Defaults to 200.
            phi_n (int, optional): Number of grid points in the toroidal angle. Defaults to 200.
            max_m_mode (int, optional): Maximum poloidal mode number to consider. Defaults to 0 (no limit).
            max_n_mode (int, optional): Maximum toroidal mode number to consider. Defaults to 0 (no limit).
            npart (int, optional): Number of particles to simulate. Defaults to 50.
            multra (int, optional): Multiplier for the number of steps in the particle simulation. Defaults to 1.
            acc_req (float, optional): Accuracy requirement for the particle simulation. Defaults to 0.01.
            no_bins (int, optional): Number of bins for the effective ripple calculation. Defaults to 100.
            nstep_per (int, optional): Number of steps per particle. Defaults to 50.
            nstep_min (int, optional): Minimum number of steps for the particle simulation. Defaults to 500.
            nstep_max (int, optional): Maximum number of steps for the particle simulation. Defaults to 5000.
            calc_nstep_max (int, optional): Maximum number of steps to calculate for the effective ripple. Defaults to 0 (no limit).
            ref_swi (int, optional): Reference switch for the particle simulation. Defaults to 2.
            eout_swi (int, optional): Output switch for the particle simulation. Defaults to 2.
            calc_cur (int, optional): Current calculation switch for the particle simulation. Defaults to 0.
            write_progress (int, optional): Switch to write progress during the particle simulation. Defaults to 0 (do not write progress).
            write_output_files (int, optional): Switch to write output files during the particle simulation
        '''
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
        try:
            iter(surfaces)
        except:
            surfaces = [surfaces]
        self.surfaces = surfaces

        boozer.register(surfaces)
        super().__init__(depends_on=[boozer])

    def recompute_bell(self, parent=None):
        self.need_to_run_code = True
    
    def J(self) -> RealArray:
        self.boozer.run()

        # Group leaders calculate metric, workers participate in job:
        if (self.boozer.mpi is not None) and (not self.boozer.mpi.proc0_groups):
            logger.info("This proc is skipping Quasisymmetry.J since it is not a group leader.")
            return np.array([])
        
        ns = boozer.equil.wout.ns
        s_vals = np.asarray(sorted(float(x) for x in self.surfaces), dtype=np.float64)
        k = np.rint(s_vals * float(ns - 1) - 0.5).astype(np.int32)
        k = np.clip(k, 0, ns - 2)
        self.ns_surfaces = np.sort(np.unique(k+2))

        nc = neo.from_simsopt_boozer(self.boozer)
        ctx = NeoContext()
        ctx.set_boozer(nc)
        ctx.set_flux_surfaces(self.ns_surfaces)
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
        ctx.setup_grids()
        ctx.run_all()
        eff_ripple = ctx.epstot_profile()
        return eff_ripple
    

if __name__ == "__main__":
    from simsopt.util import MpiPartition
    mpi = MpiPartition(ngroups = 1)
    mpi.write()
    vmec = Vmec('/Users/dmcxe/Downloads/pyNEO/tests/input.nfp2_QA_372_mn2',
                verbose=True,
                mpi=mpi)
    boozer = Boozer(vmec)
    boozer.mpol=24
    boozer.ntor=24
    eff_ripple_calc = EffectiveRipple(boozer, surfaces=np.linspace(0.1, 1.0, 10), verbose=True)
    eff_ripple = eff_ripple_calc.J()
    print(eff_ripple)





