BUILD_DIR ?= build
CMAKE_ARGS ?=
PYTHON ?= python

.PHONY: cmake-configure cmake-build cmake-install pip-install clean

cmake-configure:
	cmake -S . -B $(BUILD_DIR) -DBUILD_PYTHON=ON $(CMAKE_ARGS)

cmake-build:
	cmake --build $(BUILD_DIR) -j

cmake-install:
	cmake --install $(BUILD_DIR)

pip-install:
	$(PYTHON) -m pip install . --no-build-isolation

clean:
	rm -rf $(BUILD_DIR)
