# java-switch

Native Java runtime engineering for Nintendo Switch 1 (Horizon OS / libnx).
Initially extracted from [Switchcraft](https://github.com/a1c7e0/switchcraft/tree/legacy/1.12.2)
at `feb2f4dd076d453d4f2db2be45096aecd4f2c2e7`.

## Runtime status

| Target / Artifact | Purpose | Cross-build & Host | Physical Switch Status |
| --- | --- | --- | --- |
| `ffi-test.nro` | AAPCS64 downcalls, libnx W^X closures, public `vmem` probe | PASS | **B7 FFI/thread PASS**; public `vmem` unsupported in Applet/0-sysres mode (`0xfa01`) |
| `zero-services-test.nro` | Standalone HotSpot time, sync, TLS, thread, SafeFetch & Alias memory probes (no VM) | PASS | **R4 launch + `L` private-memory probe PASS** |
| `java25-test.nro` | Genuine OpenJDK 25 Zero VM (`--with-instrument` / `--with-minecraft` 10-module image) | PASS | **R3/R4 reached `JNI_CreateJavaVM` + `vm-ready`**, then failed class lookup on `sdmc:/` |
| `javaswitch-horizon-sdk.tar.gz` | Public ABI 1 (`include/javaswitch/runtime.h`) VM-free SDK + `vmem` + native resolver | PASS | Consumed by Switchcraft |

Recent fixes (pending fresh physical Switch verification; **never** claim Horizon execution from host tests):
- Purged the legacy Java 8 `minijvm` interpreter stack and `host_jdk8` build dependency; focused 100% on OpenJDK 25 Zero + ABI-1 SDK.
- Restored Horizon `sdmc:/` & `romfs:/` device roots in `ParseUtil.decodeFileURLPath`, `FileURLMapper`, `URLClassPath`, `URLJarFile`, `sun.net.www.protocol.file.Handler`, `java.io.UnixFileSystem.fromURIPath`, `UnixUriUtils.fromUri` (decoding `%3A` before checking device roots to prevent `sdmc:/sdmc:/...` corruption), and `libinstrument` (`FileSystemSupport_md.c`).
- Added Horizon `EEXIST`-safe regular file replacement (`horizon_rename_replace`) for `java.io.File.renameTo` and `java.nio.file.Files.move(..., REPLACE_EXISTING)`.
- Guarded `os::wait_for_keypress_at_exit()` with `if (!PauseAtExit) return;` to eliminate unintended blocking `getchar()` / stderr output on normal VM teardown.
- Added lock-free post-seal lookup fast path in `src/native_resolver.c` and cooperative `sched_yield()` in `horizon_file_cursor.c`.

## Building

Requires Linux x86_64, Python 3.12+, GCC/G++, Make, `patch`, `git`, and HTTPS access. Set `DEVKITPRO=/path/to/devkitpro` to reuse an existing toolchain.

```sh
# Baseline VM-free ABI-1 SDK, FFI NRO, parallel host tests, and packages:
bash scripts/build-all.sh

# Fast parallel host regression subset (after initial prepare):
make host-test-fast

# Complete experimental OpenJDK 25 Zero VM + JVMTI/instrument + 10-module Minecraft profile:
bash scripts/build-openjdk25-runtime.sh --with-instrument --with-minecraft
```

Generated outputs are placed in `build/` and `dist/`. `java25-test.nro` expects the matching `runtimes/openjdk25/` image under `sdmc:/switch/mc-runtime/`.

## Device testing

1. Copy `dist/COPY_TO_SD/` contents to the Switch SD card root.
2. Launch via **application-mode hbmenu** under Atmosphère on Switch 1.
3. For `java25-test.nro`: press **A** (`HelloHorizon25`), **X** (`Java25Smoke` JNI/NIO/FFM suite), or **Y** (`AgentSmoke` startup `-javaagent` / Class-File API transform).
4. **One VM per process**: relaunch the application from hbmenu before selecting another mode. Logs and unique tick-named VM stdout/stderr captures are saved to `sdmc:/switch/mc-runtime/logs/`.

See [port status](docs/JAVA25_PORT.md), [Switchcraft handoff](docs/SWITCHCRAFT_HANDOFF.md), [hardware checklist](docs/HARDWARE_TEST_MATRIX.md), and device logs under `docs/evidence/`.

## Licensing

Original SDK and diagnostic code is MIT (`LICENSE`); the shared Alias coordinator (`src/horizon_alias.c`) retains GPL-2.0-only. OpenJDK 25 Horizon port overlays and component tests retain GPL-2.0-only (with Classpath exception where noted). Complete source archives and third-party notices under `licenses/` accompany every distribution.
