# pyNEO (CMake + f90wrap)

Python bindings for NEO using a CMake-based build pipeline modeled on `pyCOBRAVMEC`.

The wrapper preserves NEO algorithms and adds a Fortran context/adapter layer for in-memory Boozer workflows.

## Directory layout

- `CMakeLists.txt`: top-level CMake entry.
- `cmake/FindF90Wrap.cmake`: f90wrap discovery module.
- `cmake_config_file.json`: user/site CMake args (compilers, flags, paths).
- `NEO/CMakeLists.txt`: builds `neo_core` static library from NEO + adapter sources.
- `python/CMakeLists.txt`: runs f90wrap/f2py and links final Python extension.
- `fortran/neo_pywrap_mod.f90`: Fortran context type and step-level API.
- `python/neo/`: Python package (`NeoContext`, low-level wrappers, Boozer mappers).
- `tests/test_smoke.py`: smoke tests (synthetic in-memory + optional SIMSOPT baseline).

## Build requirements

- Fortran compiler (`FC`, e.g. `gfortran`)
- C compiler (`CC`, e.g. `gcc`)
- CMake >= 3.15
- Ninja (recommended)
- Python with: `numpy`, `f90wrap`, `scikit-build`
- Optional for baseline test: `simsopt`
- Optional for boozmn convenience loader: `netCDF4`

## cmake_config_file.json

`cmake_config_file.json` is read by `setup.py` and passed into CMake.

Example:

```json
{
  "cmake_args": [
    "-DCMAKE_C_COMPILER=gcc",
    "-DCMAKE_CXX_COMPILER=g++",
    "-DCMAKE_Fortran_COMPILER=gfortran",
    "-DCMAKE_BUILD_TYPE=Release",
    "-DCMAKE_Fortran_FLAGS=-O3 -fPIC",
    "-DBUILD_PYTHON=ON",
    "-DUSER_INC_DIR=/path/to/include",
    "-DUSER_LIB_DIR=/path/to/lib"
  ]
}
```

## CMake build (explicit)

```bash
cmake -S . -B build -DBUILD_PYTHON=ON
cmake --build build -j
cmake --install build
```

### What this builds

1. `NEO/CMakeLists.txt` compiles NEO sources + adapter into `neo_core`.
2. `python/CMakeLists.txt` runs f90wrap on `fortran/neo_pywrap_mod.f90`.
3. f2py C API glue is generated and compiled.
4. Final extension module `_neo_f90wrap` is linked against `neo_core`.

Generated f90wrap files are placed in the Python CMake binary dir, typically:

- `build/python/f90wrap_neo_pywrap_mod.f90`
- `build/python/neo_f90wrap.py`
- `build/python/_neo_f90wrap*.(so|dylib|pyd)`

Post-build, the extension and `neo_f90wrap.py` are copied into `python/neo/` for editable usage.

## pip install

```bash
python -m pip install . --no-build-isolation
```

This uses `scikit-build` (`setup.py`) and runs the same CMake pipeline.

## In-memory Boozer workflow (unchanged)

Primary path:

- pass Boozer arrays from Python directly to `NeoContext.set_boozer_from_arrays(...)`
- run stepwise: `setup_grids() -> build_geometry() -> assemble() -> solve() -> compute_fluxes() -> diagnostics()`

Optional convenience path:

- `NeoContext.load_boozer_file("...boozmn...nc")` (Python-side NetCDF parser)

### Align SIMSOPT registered surfaces with NEO

When using `simsopt.mhd.Boozer.register(...)`, map the same internal Boozer surface
selection into NEO with:

```python
from neo import NeoContext, from_simsopt_boozer, neo_surfaces_from_simsopt_boozer

# after boozer.run()
data = from_simsopt_boozer(boozer)
surfaces = neo_surfaces_from_simsopt_boozer(boozer)  # NEO 1-based indices

ctx = NeoContext()
ctx.set_boozer(data)
ctx.set_flux_surfaces(surfaces.tolist())
```

Equivalent convenience method:

```python
ctx.set_flux_surfaces_from_simsopt(boozer)
```

## Tests

```bash
python -m pytest -q tests/test_smoke.py
```

- `test_smoke_minimal_step_sequence`: imports built module and runs minimal in-memory step sequence.
- `test_simsopt_boozer_baseline_against_neo_out`: optional, compares against `tests/neo_out.ext` when `simsopt` is available.

If `pytest` is unavailable, run the standalone smoke script:

```bash
python tests/smoke_run.py
```
