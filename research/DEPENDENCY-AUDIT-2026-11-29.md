# Dependency audit — 2026-11-29

## Outcome and scope

No invented or misspelled package names were found in the checked project environments. This is a provenance and known-advisory review, not a guarantee that all code is harmless. No packages were installed, upgraded, or imported to perform this review.

Reviewed root requirements, Python imports, installed distribution metadata in `.venv` and `.venv-stepper`, browser/Node imports, firmware includes, Arduino library metadata and official release records. All 27 Python distribution entries exist at the exact recorded versions on PyPI. Upstream sources were also retrieved. Local RECORD hash checks passed for 5495 files. RECORD is a local manifest: passing it does not independently prove that installed files match the published wheel.

## Findings requiring follow-up

- `.venv`: pip 23.2.1 and setuptools 65.5.0 have published security advisories.
- `.venv-stepper`: pip 26.0.1 also has published advisories.
- Before the next package installation, verify and update affected installation tooling to versions that address all applicable advisories. Review platform and execution-path applicability; some findings concern legacy install paths or Windows.
- Direct requirements are pinned, but the complete transitive Python environment is not locked with verified artifact hashes. Add a reproducible hash lock after reviewing the intended dependency set.

Advisory details and aliases are preserved in the JSON inventory. Aliases must not be counted as independent vulnerabilities. Empty advisory arrays mean no advisory was returned by this source, not proof of no vulnerabilities.

Examples: [setuptools legacy downloader path traversal](https://github.com/pypa/setuptools/security/advisories/GHSA-5rjg-fvgr-3xxf), [setuptools Windows legacy wheel path traversal](https://github.com/pypa/setuptools/security/advisories/GHSA-xmj3-9gf7-h52w).

## Python identity sources

| Environment | Distribution | Version | Registry | Upstream | Advisory entries |
|---|---|---|---|---|---|
| .venv | reportlab | 5.1.0 | [PyPI](https://pypi.org/pypi/reportlab/5.1.0/json) | [Source](https://docs.reportlab.com/install/open_source_installation/) | 0 |
| .venv | kiwisolver | 1.5.1 | [PyPI](https://pypi.org/pypi/kiwisolver/1.5.1/json) | [Source](https://github.com/nucleic/kiwi) | 0 |
| .venv | packaging | 26.3 | [PyPI](https://pypi.org/pypi/packaging/26.3/json) | [Source](https://github.com/pypa/packaging) | 0 |
| .venv | manifold3d | 3.5.4 | [PyPI](https://pypi.org/pypi/manifold3d/3.5.4/json) | [Source](https://github.com/elalish/manifold) | 0 |
| .venv | bleak | 3.0.2 | [PyPI](https://pypi.org/pypi/bleak/3.0.2/json) | [Source](https://github.com/hbldh/bleak) | 0 |
| .venv | contourpy | 1.3.3 | [PyPI](https://pypi.org/pypi/contourpy/1.3.3/json) | [Source](https://github.com/contourpy/contourpy) | 0 |
| .venv | trimesh | 5.2.0 | [PyPI](https://pypi.org/pypi/trimesh/5.2.0/json) | [Source](https://github.com/mikedh/trimesh) | 0 |
| .venv | numpy | 2.4.6 | [PyPI](https://pypi.org/pypi/numpy/2.4.6/json) | [Source](https://github.com/numpy/numpy) | 0 |
| .venv | opencv-contrib-python-headless | 5.0.0.93 | [PyPI](https://pypi.org/pypi/opencv-contrib-python-headless/5.0.0.93/json) | [Source](https://github.com/opencv/opencv-python) | 0 |
| .venv | pyobjc-framework-Cocoa | 12.2.2 | [PyPI](https://pypi.org/pypi/pyobjc-framework-Cocoa/12.2.2/json) | [Source](https://github.com/ronaldoussoren/pyobjc) | 0 |
| .venv | setuptools | 65.5.0 | [PyPI](https://pypi.org/pypi/setuptools/65.5.0/json) | [Source](https://github.com/pypa/setuptools) | 9 |
| .venv | tzdata | 2026.5 | [PyPI](https://pypi.org/pypi/tzdata/2026.5/json) | [Source](https://github.com/python/tzdata) | 0 |
| .venv | pillow | 13.0.0 | [PyPI](https://pypi.org/pypi/pillow/13.0.0/json) | [Source](https://github.com/python-pillow/Pillow) | 0 |
| .venv | pip | 23.2.1 | [PyPI](https://pypi.org/pypi/pip/23.2.1/json) | [Source](https://github.com/pypa/pip) | 14 |
| .venv | pyobjc-core | 12.2.2 | [PyPI](https://pypi.org/pypi/pyobjc-core/12.2.2/json) | [Source](https://github.com/ronaldoussoren/pyobjc) | 0 |
| .venv | matplotlib | 3.11.2 | [PyPI](https://pypi.org/pypi/matplotlib/3.11.2/json) | [Source](https://github.com/matplotlib/matplotlib) | 0 |
| .venv | pyobjc-framework-CoreBluetooth | 12.2.2 | [PyPI](https://pypi.org/pypi/pyobjc-framework-CoreBluetooth/12.2.2/json) | [Source](https://github.com/ronaldoussoren/pyobjc) | 0 |
| .venv | cycler | 0.12.1 | [PyPI](https://pypi.org/pypi/cycler/0.12.1/json) | [Source](https://github.com/matplotlib/cycler) | 0 |
| .venv | typing_extensions | 4.16.0 | [PyPI](https://pypi.org/pypi/typing_extensions/4.16.0/json) | [Source](https://github.com/python/typing_extensions) | 0 |
| .venv | pyserial | 3.5 | [PyPI](https://pypi.org/pypi/pyserial/3.5/json) | [Source](https://github.com/pyserial/pyserial) | 0 |
| .venv | fonttools | 4.67.0 | [PyPI](https://pypi.org/pypi/fonttools/4.67.0/json) | [Source](https://github.com/fonttools/fonttools) | 0 |
| .venv | python-dateutil | 3.0.0 | [PyPI](https://pypi.org/pypi/python-dateutil/3.0.0/json) | [Source](https://github.com/dateutil/dateutil) | 0 |
| .venv | charset-normalizer | 3.5.2 | [PyPI](https://pypi.org/pypi/charset-normalizer/3.5.2/json) | [Source](https://github.com/jawah/charset_normalizer) | 0 |
| .venv | pyparsing | 3.3.3 | [PyPI](https://pypi.org/pypi/pyparsing/3.3.3/json) | [Source](https://github.com/pyparsing/pyparsing) | 0 |
| .venv | six | 1.17.0 | [PyPI](https://pypi.org/pypi/six/1.17.0/json) | [Source](https://github.com/benjaminp/six) | 0 |
| .venv | pyobjc-framework-libdispatch | 12.2.2 | [PyPI](https://pypi.org/pypi/pyobjc-framework-libdispatch/12.2.2/json) | [Source](https://github.com/ronaldoussoren/pyobjc) | 0 |
| .venv-stepper | pip | 26.0.1 | [PyPI](https://pypi.org/pypi/pip/26.0.1/json) | [Source](https://github.com/pypa/pip) | 8 |

These links establish package identity against the registry and upstream project. HTTP success alone is not a trust verdict. Historical maintainer/ownership transfers and every version-specific build script have not been exhaustively audited. This report is not blanket approval for new versions or source builds.

## Arduino

| Library | Version | Independent release comparison |
|---|---|---|
| Adafruit SSD1306 | 2.5.17 | 18 files matched |
| Adafruit GFX Library | 1.13.0 | 75 files matched |
| Adafruit BusIO | 1.17.4 | 24 files matched |

For these three libraries, downloaded official Arduino registry archives matched the registry SHA-256 and installed corresponding files matched archive contents. Sources, archive URLs, hashes and comparison results are in `ARDUINO-DEPENDENCY-AUDIT-2026-11-29.json`. The upstream repositories are owned by Adafruit. Archives were inspected as data, not executed.

ESP32 core 3.3.12 is listed by the [official Espressif package index](https://espressif.github.io/arduino-esp32/package_esp32_index.json), with a release hosted in the [Espressif upstream repository](https://github.com/espressif/arduino-esp32). The [official installation documentation](https://docs.espressif.com/projects/arduino-esp32/en/latest/installing.html) identifies that distribution channel. Its compiler/SDK tool dependencies are recorded in the JSON report. Installed core/compiler/SDK binary contents have not been independently compared against all upstream archives, and a complete SDK security-advisory assessment remains outstanding. Built-in Wire, WiFi, BLE, Preferences and LittleFS dependencies are supplied by that core, not separately guessed library names.

## JavaScript

No npm package manifest, npm lockfile or node_modules dependency tree was found for the active project app. Checked browser and Node code uses local modules and Node built-ins; no external executable CDN imports were found. Local fonts/icons are assets rather than npm dependencies. This does not certify unrelated globally installed Node tools.

## Remaining limits and future use

- This is not a whole-machine security audit. Runtime executables, Arduino IDE/compiler binaries, unused globally installed Arduino libraries, vendored reverse-engineering tools and extracted third-party application/native binaries were not fully audited.
- Python published wheel hashes were collected, but installed Python files were checked against local RECORD, not re-downloaded wheel contents.
- Full historical ownership review, every transitive build hook, and exhaustive source-code security review remain outside the completed checks. These gaps must be resolved for the relevant artifact before a new dependency action that requires them.
- Keep using the global dependency-verification instruction in `/Users/alex/.codex/AGENTS.md`. Reuse only applicable evidence for unchanged artifacts, and recheck security advisories and materially aged provenance before installation.

Evidence: `DEPENDENCY-INVENTORY-2026-11-29.json` and `ARDUINO-DEPENDENCY-AUDIT-2026-11-29.json`.

## NimBLE-Arduino 2.5.2, combined base/gimbal firmware

Reviewed before first use on November 29. Exact Arduino registry name
`NimBLE-Arduino`, version `2.5.2`, maintainer Ryan Powell / h2zero, upstream
https://github.com/h2zero/NimBLE-Arduino . Sources checked:
- Official Arduino Library Manager index, https://downloads.arduino.cc/libraries/library_index.json , local signed index dated November 5, matching exact version, maintainer, repository and archive checksum.
- Upstream versioned release https://github.com/h2zero/NimBLE-Arduino/releases/tag/2.5.2 and CHANGELOG.md, tag 11876a7. Releases retain h2zero ownership; no transfer was evident from these records.
- Upstream security page https://github.com/h2zero/NimBLE-Arduino/security has no published advisories. This is not proof of safety.

Cached registry archive SHA-256 verified as
`4f4f733034b24ad573fcd3603ade90fd0c874415b1bf19cad1a04233e5db21c8`.
617 archive entries; no shell/Python/install scripts or package-manager hooks.
No separately resolved package dependencies. Bundled NimBLE host/NPL and tinycrypt
sources are covered by the same archive checksum; licenses and version changelog
reviewed. Version 2.5.2 fixes remote attribute buffer corruption and a NULL/use-after-free
issue; earlier fixes include whitelist bounds/use-after-free and allocation handling.
No claim of a full line-by-line cryptography or Bluetooth protocol security audit.
Pairing/re-pairing research may affect underlying NimBLE deployments; this gimbal
uses the existing unauthenticated peripheral protocol, not a new bonded security
claim. Physical proximity remains part of that existing control boundary.

Use the checksum-verified archive extracted into
`/tmp/open-rig-verified-libraries/NimBLE_Arduino-2.5.2` via explicit `--library`.
No global library install/upgrade. Comparing every installed Documents file was
slow, so the build uses the verified archive directly rather than assuming local
files are unchanged. Compile-time version assertion pins 2.5.2. Future version
changes require another review. Verification evidence is in
NIMBLE-DEPENDENCY-VERIFICATION-2026-11-29.json.

## December 4, 2026 · Existing Firebase CLI on macOS

Scope limited to Firebase Hosting inspection and static preview and live controller releases with
firebase-tools 15.32.1. No package install, upgrade, lifecycle scripts, build
hooks, emulators, functions or third-party plugins. Reassess before broader use.

- [npm release](https://registry.npmjs.org/firebase-tools/15.32.1),
  [prior release](https://registry.npmjs.org/firebase-tools/15.32.0),
  [upstream tag](https://github.com/firebase/firebase-tools/releases/tag/v15.32.1)
  and [CLI reference](https://firebase.google.com/docs/cli).
- Registry maintainers firebase-ops, feiyang.chen, google-wombot and chholland
  match the previous release. The 70 direct dependencies match the tagged
  source. Only tar changed from ^7.5.11 to ^7.5.21. The tagged publish build
  invokes the TypeScript compiler and copies files. The published package
  contains no scripts.
- Verified both npm registry signatures against the
  [public keys](https://registry.npmjs.org/-/npm/v1/keys). All 983 installed
  package files matched the cached release archive with no extras outside
  node_modules. The archive SHA-512 in base64 is
  `Ppi8CWeACtJjx10LtaKQGf81+Zc5MYDQNqpE2ioY11KViaqa5OOPW9huqqwd5+Zmc/nayjyGiOrJ1YF7NGXHBQ==`.
- [Installed versions and npm bulk advisories](firebase-cli-review-2026-12-04.json)
  cover 595 name/version pairs. No advisory for the top-level package. Findings
  remain for 16 dependencies. The critical cross-spawn finding affects Windows.
  Archive extraction, HTTP servers, WebSockets and untrusted globs are outside
  this scope. Undici is used by the CLI. Its [custom TLS callback advisory](https://github.com/nodejs/undici/security/advisories/GHSA-2m5v-pch6-74hx)
  leaves default hostname and chain checks in place. No custom callback or proxy
  is configured here. Denial-of-service risks remain. Restrict requests to
  official services. Transitive package contents were not individually verified.
  These checks establish provenance for the CLI package only.

The field notes release also uses the same reviewed CLI for official Firebase
web app registration, Authentication and Realtime Database configuration.
The auth deploy target calls Firebase provisioning directly. The client uses
the official REST endpoints through native fetch. No SDK, plugin, npm install,
emulator, function or build hook is needed. The advisory limitations above
still apply.

## 2026-12-05 Firebase control transport

No new packages or fetched executable modules. Browser code uses the built-in Fetch, Web Crypto, Web Serial and URL APIs. The developer simulator and access checks use the existing Node and Python standard libraries. The firmware uses TLS, HTTP and the JSON parser already shipped in the pinned Espressif Arduino core. The core supplies its root certificate bundle. No Firebase SDK, additional Arduino library, CLI plugin or third-party authentication helper was installed. Protocol references are [Firebase Auth REST](https://firebase.google.com/docs/reference/rest/auth), [Realtime Database REST authentication](https://firebase.google.com/docs/database/rest/auth), and [Espressif HTTP client](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/protocols/esp_http_client.html). This records reuse of the audited build toolchain and does not constitute a new security assessment of all bundled components.

## December 5, 2026 — v42 TLS build on the USB test rig

The supplier and version stay Espressif Arduino ESP32 3.3.12, ESP-IDF v5.5.5 at b774170ff46, with Espressif’s Mbed TLS 3.6.6 fork. The [official package registry](https://espressif.github.io/arduino-esp32/package_esp32_index.json) and [Espressif release](https://github.com/espressif/arduino-esp32/releases/tag/3.3.12) identify esp32-libs-3.3.12.zip. The cached archive matched SHA-256 4efd0f654c860b018e0ca2f858042ea6a78d8c2d57eef790b0d480d63bb56edc. Its versions.txt identifies the IDF revision. The [IDF submodule pin](https://github.com/espressif/esp-idf/tree/b774170ff46/components/mbedtls) points to [espressif/mbedtls commit 9d669ead](https://github.com/espressif/mbedtls/tree/9d669eadb1955d348986b9280156710aaaadf79f). Its library version agrees with the installed headers and the [upstream 3.6.6 release](https://github.com/Mbed-TLS/mbedtls/releases/tag/mbedtls-3.6.6). No maintainer or version change was introduced.

The build reads selected source blobs directly from the pinned Git tree and checks shared headers against it. No upstream installation or build scripts run. The existing Xtensa compiler builds only the TLS protocol objects. Crypto, certificate verification, roots, entropy and the rest of the SDK continue to come from the installed release. No transitive packages were added. The final link map must contain the replacement record and handshake objects. The wire protocol and CA verification remain unchanged.

This is a memory experiment on an existing installation, not an endorsement of 3.6.6 for a public release. Its [upstream advisories](https://mbed-tls.readthedocs.io/en/latest/security-advisories/) include fixes in later releases. DTLS-only issues do not describe the Firebase HTTPS path. The impact of other upstream advisories, including CVE-2026-73064, and downstream Espressif backports has not been fully established. Review the maintained SDK release and backports before promoting this build publicly.

On December 5 the v45 diagnostic build reused Espressif’s existing TCP/WebSocket transport in the same pinned SDK. The installed `libtcp_transport.a` archive and `esp_transport_ws.h` header matched the locally verified esp32-libs 3.3.12 distribution byte for byte. [Espressif’s source at the SDK revision](https://github.com/espressif/esp-idf/tree/b774170ff46/components/tcp_transport) and the package registry and release above identify the supplier. The RTDB protocol messages are based on the [Firebase SDK’s connection implementation](https://github.com/firebase/firebase-js-sdk/blob/main/packages/database/src/core/PersistentConnection.ts). No code from that SDK was installed or executed. Its wire protocol is internal and can change. No dependency versions, build hooks or transitive packages were added. The existing SDK-wide advisory review limitations still apply.

### Mac bridge distribution, 2026-12-05

The bridge ZIP includes the already reviewed, unmodified pyserial 3.5 universal wheel from the local cache. The packager and launcher verify SHA-256 `c4451db6ba391ca6ca299fb3ec7bae67a5c55dde170964c7a14ceefec02f2cf0`. [PyPI artifact and digest](https://pypi.org/project/pyserial/3.5/#files) and [Chris Liechti's upstream release](https://github.com/pyserial/pyserial/releases/tag/v3.5) identify the same package and version. No installer runs, no transitive packages were added, and the license is preserved in the wheel. The bridge uses the recipient’s Python runtime. The ZIP is not a signed or notarized macOS application.
