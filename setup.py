#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import pathlib
import shlex
import sys

if sys.platform == "darwin":
    from distutils import sysconfig

    vars = sysconfig.get_config_vars()
    vars["LDSHARED"] = vars["LDSHARED"].replace("-bundle", "-dynamiclib")

from skbuild import setup


def _strip_rpath_flags(flags: str) -> str:
    if not flags:
        return flags
    parts = shlex.split(flags)
    cleaned: list[str] = []
    skip_next = False
    for part in parts:
        if skip_next:
            skip_next = False
            continue
        if part == "-Wl,-rpath":
            skip_next = True
            continue
        if part.startswith("-Wl,-rpath,"):
            continue
        cleaned.append(part)
    return " ".join(cleaned)


class EmptyListWithLength(list):
    def __len__(self):
        return 1


root_path = pathlib.Path(__file__).parent.absolute()
config_path = root_path / "cmake_config_file.json"

cmake_args: list[str] = []
if config_path.exists():
    with config_path.open() as fp:
        data = json.load(fp)
        cmake_args = data.get("cmake_args", [])

rpath_args = [
    "-DCMAKE_SKIP_RPATH=ON",
    "-DCMAKE_INSTALL_RPATH=",
    "-DCMAKE_BUILD_RPATH=",
    "-DCMAKE_INSTALL_RPATH_USE_LINK_PATH=FALSE",
    "-DCMAKE_MACOSX_RPATH=OFF",
    "-DCMAKE_SKIP_INSTALL_RPATH=ON",
    "-DCMAKE_SKIP_BUILD_RPATH=ON",
]
for arg in rpath_args:
    if arg not in cmake_args:
        cmake_args.append(arg)

for env_var in ["LDFLAGS", "LDSHARED", "CFLAGS", "FFLAGS", "FCFLAGS"]:
    flags = os.environ.get(env_var, "")
    cleaned = _strip_rpath_flags(flags)
    if cleaned != flags:
        os.environ[env_var] = cleaned

setup(
    name="pyneo",
    version="0.1.0",
    packages=["neo"],
    package_dir={"": "python"},
    install_requires=["f90wrap", "numpy>=1.23"],
    python_requires=">=3.9",
    ext_modules=EmptyListWithLength(),
    description="Python wrapper for NEO using CMake + f90wrap",
    cmake_args=cmake_args,
    cmake_source_dir=".",
)
