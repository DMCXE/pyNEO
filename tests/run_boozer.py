# import booz_xform as bx
# b = bx.Booz_xform()
# b.read_wout('./wout_ncsx_c09r00_free.nc')
# b.mboz=72
# b.nboz=24
# b.run()

from simsopt.mhd import Boozer,Vmec
import numpy as np
vmec = Vmec('./wout_ncsx_c09r00_free.nc')
boozer = Boozer(vmec)
boozer.mpol=72
boozer.ntor=24
s = np.linspace(0,1,99)
boozer.register(s)
boozer.bx.verbose = True
boozer.run()
#quantities
bmncb = boozer.bx.bmnc_b
print(bmncb)
