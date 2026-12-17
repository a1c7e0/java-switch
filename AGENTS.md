# java-switch engineering guide

This repository owns Horizon OS Java runtime engineering extracted from
[Switchcraft](https://github.com/a1c7e0/switchcraft) at `feb2f4dd076d453d4f2db2be45096aecd4f2c2e7`.
Minecraft launcher, LWJGL, SDL3, and Vulkan integration live in `a1c7e0/switchcraft`.

## Repository Scope & Ownership

- **Direct commits**: The maintainer authorizes direct edits, validation, commits, and pushes on `main` for both `java-switch` and `switchcraft`.
- **Issues policy**: Do not create new `java-switch` GitHub issues unless explicitly requested. Keep open device-execution issues (`#4`–`#7`) open until physical Switch logs confirm resolution. Preserve reproduction steps, immutable commit SHAs, and validation boundaries in commit messages and `docs/`.
- **Hardware honesty**: Never claim Horizon/Switch execution from host tests, ARM64 instruction emulation, or cross-links. Newly built artifacts always report `"NOT TESTED"` for hardware execution; preserve all historical device logs under `docs/evidence/` byte-for-byte.
- **No shortcuts**: No fake `mmap`/`dlopen`/process/JIT stubs, game binaries, credentials, kernel patches, overclocking, or proprietary Nintendo libraries.

## Build & Verification Commands

- **Toolchain**: Defaults to `.toolchain/opt/devkitpro` (override with `DEVKITPRO=...`).
- **Baseline SDK & Java 8**:
  ```sh
  bash scripts/build-all.sh
  ```
- **Complete OpenJDK 25 Zero Runtime (recommended profile)**:
  ```sh
  bash scripts/build-openjdk25-runtime.sh --with-instrument --with-minecraft
  ```
- **Class-library host suite** (after `openjdk25.py prepare` & `configure`/`java-base`):
  ```sh
  python3 scripts/test-openjdk25-classlib-host.py
  ```
- **Fault emulation suite** (optional ARM64 SafeFetch instruction checks via Unicorn):
  ```sh
  python3 scripts/bootstrap-openjdk-emulator.py
  python3 scripts/test-openjdk25-faults.py
  ```

## Architecture & Invariants

1. **Public SDK ABI v1 (`include/javaswitch/runtime.h`)**:
   - Must stay **ABI-1 compatible and VM-free** (`built_backends.openjdk25 == false` in the baseline SDK archive; one VM launch per process).
   - Private Mbed TLS globals in `libjavaswitch.a` are isolated at build time via `scripts/isolate-private-crypto.py` (`docs/SDK_PRIVATE_CRYPTO.md`). Never use duplicate-definition linker suppression.
2. **Pristine upstream sources & zero-fuzz patches**:
   - Never edit `.deps/openjdk25-source` directly. Put all upstream modifications in `patches/openjdk25/*.patch` (must apply with `patch -p1 --batch --fuzz=0`) and tracked overlay files in `ports/openjdk25/src/**`.
   - `scripts/package.py` verifies every file under `patches/openjdk25/` and `ports/openjdk25/src/` is tracked in Git (`git ls-files`) before packaging.
   - `patches/minijvm-horizon.patch` and `patches/minijvm-java8-fs.patch` own miniJVM changes (rejects classfile versions > 52.0, recognizes Horizon device roots, atomic `O_CREAT | O_EXCL` file creation).
3. **HotSpot C++ / libnx isolation**:
   - Never include `<switch.h>` directly in HotSpot C++ (`u8`/`s8`/`Handle`/`Mutex` collide); keep libnx headers isolated to C bridge `.c` files (`horizon_*_bridge.c`).
   - C bridges are excluded from the HotSpot C++ PCH by patch `0007`.
   - `os::wait_for_keypress_at_exit()` must guard on `if (!PauseAtExit) return;`.
4. **Horizon Memory & Fault Handling (`docs/OPENJDK25_MEMORY.md`, `docs/OPENJDK25_FAULTS.md`)**:
   - `javaswitch/vmem.h` uses real `svcMapPhysicalMemory` / `svcUnmapPhysicalMemory` / `svcSetMemoryPermission` (`NONE`/`R`/`RW`; `RX` fails as unsupported; `0xfa01` maps to `JS_VMEM_UNSUPPORTED` when `SystemResourceSizeTotal == 0`).
   - Private HotSpot data memory (`horizon_memory_bridge.c`) eagerly uses protected C-heap backing when `SystemResourceSizeTotal == 0`, honors `os::protect_memory(..., MEM_PROT_NONE, false)` guard pages, and skips heap/GC printers during fatal reporting until `Universe` is initialized. Both public `vmem` and private HotSpot share `src/horizon_alias.c`.
   - `safefetch_horizon.S` recovers only exact SafeFetch load PCs; unmatched faults retain libnx normal termination and bounded register/PC capture.
5. **Horizon Paths, Classpaths & File Semantics (`docs/OPENJDK25_CLASSPATH.md`, `docs/JAVA8_FILESYSTEM.md`)**:
   - Path separator is `';'` (`os::path_separator()`, `java_props_md.c`, `FileSystemSupport_md.h`) because `':'` belongs to devoptab roots (`sdmc:/`, `romfs:/`).
   - `ParseUtil.decodeFileURLPath`, `FileURLMapper`, `URLClassPath`, `URLJarFile`, `Handler`, `java.io.UnixFileSystem.fromURIPath`, `UnixUriUtils.fromUri`, `UnixPath`, `FileSystemSupport_md.c`, `canonicalize_md.c`, and `horizon_realpath.h` preserve Horizon device roots and decode `%3A` before checking `/sdmc:/` or `/romfs:/`.
   - `UnixFileSystem_md.c` and `UnixNativeDispatcher.c` use `horizon_rename_replace` so `rename0` handles Horizon `fsdev_rename` `EEXIST` atomically with rollback protection.
   - `user.name` defaults to `'?'`, `user.home` to `sdmc:/switch/mc-runtime`, Unix UID/GID getters return `-1`, IPv6 transport remains disabled, and `os::exit` / `os::_exit` invoke `svcExitProcess` through the system bridge.
6. **Runtime Image & Licensing**:
   - Base profile compiles `java.base`; `--with-instrument` adds `jvmti`, `services`, `libinstrument.a`, and `parse_manifest.o`-only `libjli_manifest.a`; `--with-minecraft` adds `management` JMM and the 10-module classfile-69 image (`docs/OPENJDK25_MINECRAFT_PROFILE.md`).
   - Host JDKs are build/test tools only—never package host binaries. Ship GPL notices and full source archives with every distribution.

## Physical Hardware Validation History

- **B7 (2026-11-08, `docs/DEVICE_FEEDBACK_2026_11_08.md`)**: Native FFI/thread/SafeFetch probes passed; Java 8 I/O and Horizon virtual memory probes failed (0xfa01); Java 25 crashed before Java output.
- **R2 (2026-11-09, `docs/DEVICE_FEEDBACK_2026_11_09.md`)**: Java 8 `java-test` and `zero-services-test` `L` private-memory probe passed on Switch firmware 21.2.0. Java 25 `A`/`X`/`Y` aborted at `memoryReserver.cpp:521` (rejected uncommitted `MEM_PROT_NONE`).
- **R3 (2026-11-12, `docs/DEVICE_FEEDBACK_2026_11_12.md`)**: Runtime `4d362d4` passed `JNI_CreateJavaVM` and reached `vm-ready` on hardware; `HelloHorizon25`, `Java25Smoke`, and `AgentSmokeAgent` threw `ClassNotFoundException` because `horizon_realpath` lacked device-root support.
- **R4 (2026-11-13, `switchcraft/docs/DEVICE_FEEDBACK_2026_11_13.md`)**: `zero-services-test` launched and passed `L`; Java 25 `A`/`X`/`Y` and combined `switchcraft-java25` again reached `vm-ready` and verified native ZIP preflight on `sdmc:/...`, then threw `ClassNotFoundException` because `URLClassPath` / `FileURLMapper` / `JarLoader` / `FileLoader` passed `/sdmc:/...` instead of `sdmc:/...`.
- **R5 / Current**: Fixed `ParseUtil`, `FileURLMapper`, `URLClassPath`, `URLJarFile`, `Handler`, percent-encoded `%3A` URI handling in `UnixUriUtils`/`java.io.UnixFileSystem`/`libinstrument`, `PauseAtExit` stdin wait, and Horizon `EEXIST` file replacement. Awaiting fresh physical Switch validation starting with standalone `java25-test` `A`.
