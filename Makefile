DEVKITPRO ?= $(CURDIR)/.toolchain/opt/devkitpro
export DEVKITPRO
DK := $(DEVKITPRO)/devkitA64/bin/aarch64-none-elf-
ARCH := -march=armv8-a+crc+crypto -mtune=cortex-a57 -mtp=soft -fPIE
CFLAGS := $(ARCH) -O2 -g -Wall -Wextra -ffunction-sections -fdata-sections -D__SWITCH__ -isystem $(DEVKITPRO)/libnx/include -Isrc -Iinclude -Ibuild
LDFLAGS := $(ARCH) -specs=$(DEVKITPRO)/libnx/switch.specs -L$(DEVKITPRO)/libnx/lib -Wl,--gc-sections
.PHONY: all host-test host-test-fast clean FORCE
all: dist/ffi-test.nro build/sdk/libjavaswitch.a build/java25-tests.jar build/java25-hello.jar
build dist:
	mkdir -p $@
build/build-info.h: FORCE scripts/build-info.py | build
	python3 scripts/build-info.py
build/platform.o: src/platform.c src/platform.h src/runtime_diagnostics.h build/build-info.h | build
	$(DK)gcc $(CFLAGS) -c $< -o $@
build/libffi-horizon.a: scripts/build-libffi.py | build
	python3 scripts/build-libffi.py
build/ffi-test.elf: src/ffi_test.c src/ffi_horizon.c src/vmem_horizon.c src/horizon_alias.c include/javaswitch/vmem.h include/javaswitch/detail/horizon_alias.h build/platform.o build/libffi-horizon.a
	$(DK)gcc $(CFLAGS) -Ibuild/libffi/include $(LDFLAGS) $(filter-out %.h,$^) -lnx -lm -o $@
dist/ffi-test.nro: build/ffi-test.elf | dist
	$(DEVKITPRO)/tools/bin/nacptool --create ffi-test JavaSwitch 0.2.0 build/ffi-test.nacp
	$(DEVKITPRO)/tools/bin/elf2nro $< $@ --nacp=build/ffi-test.nacp --icon=$(DEVKITPRO)/libnx/default_icon.jpg
build/sdk/libjavaswitch.a build/jni25-host &: scripts/build-sdk.py src/runtime.c src/runtime_openjdk.c src/runtime_diagnostics.h src/runtime_services.c src/native_resolver.c src/ffi_horizon.c src/vmem_horizon.c src/horizon_alias.c include/javaswitch/vmem.h include/javaswitch/detail/horizon_alias.h include/javaswitch/runtime.h include/javaswitch/native_resolver.h tests/runtime_gate.c build/libffi-horizon.a
	python3 scripts/build-sdk.py
build/java25-tests.jar build/java25-hello.jar &: scripts/build-java25-tests.py tests/java25/Java25Smoke.java tests/java25/HelloHorizon25.java | build
	python3 scripts/build-java25-tests.py
build/java25-agent-smoke-agent.jar build/java25-agent-smoke-app.jar build/openjdk25-agent-host.json &: scripts/test-openjdk25-agent-host.py tests/java25/AgentSmokeAgent.java tests/java25/AgentSmoke.java dependencies.lock.json | build
	python3 scripts/test-openjdk25-agent-host.py
host-test: build/jni25-host build/java25-tests.jar
	# Host FFM controls require the pinned OpenJDK source even before VM configure.
	python3 scripts/openjdk25.py prepare
	python3 scripts/run-host-tests.py --full
host-test-fast: build/jni25-host build/java25-tests.jar
	python3 scripts/openjdk25.py prepare
	python3 scripts/run-host-tests.py --fast
clean:
	rm -rf build dist
