# angr

angr is a binary analysis framework. The experiments here use it for
symbolic execution: make packet bytes symbolic, run a parser, and ask the
solver which input reaches a crash.

Each subdirectory is a complete experiment, with its own README, build
steps, and `solution.py`. Start with `simple/`, then move on to the
ESP32-C3 firmware image and the host loops example.

## Architecture support

| Target | Backend | Used by |
| --- | --- | --- |
| ARM (`arm-none-eabi`) | VEX / pyvex | `simple/` |
| x86_64 / AMD64 | VEX / `UberEngine` | `x86_64-symbolic-loops/` |
| RISC-V 64 | VEX / `ArchRISCV64` | native support, no demo here |
| RISC-V 32 | pypcode / `UberEnginePcode` | `esp32c3-riscv32-symex/` (experimental) |

angr has no native `ArchRISCV32`. CLE loads RV32 ELFs through pypcode.
That engine is slower than VEX, and some loops whose bound is symbolic
can fail. Xtensa chips (ESP32, ESP32-S2, ESP32-S3) are not covered.

## Install

```console
$ pip install angr
```

`simple/` also needs an ARM cross-compiler:

```console
$ apt install gcc-arm-none-eabi
```

The ESP32-C3 experiment needs ESP-IDF and the `riscv32-esp-elf` toolchain.
The x86_64 experiment needs a host C compiler.

## Experiments

### `simple/` — ARM packet parser

A bare-metal ARM parser for a 4-byte header `[SOF][LEN-L][LEN-H][CHECKSUM]`.
The header lives in the global `s_header`. angr makes those 32 bits
symbolic and looks for the path that calls `_abort()`.

The crash condition is a length greater than `0xFFF` after SOF and checksum
have already been accepted. angr recovers a matching header, for example
`b'@\x00\x11\xed'`.

```console
$ cd simple
$ arm-none-eabi-gcc packet_parser.c
$ python solution.py
```

See `simple/README.md` for the sample angr warnings and solver output.

### `esp32c3-riscv32-symex/` — ESP32-C3 firmware

A real ESP-IDF image for the ESP32-C3 (RV32IMC). Eight independent symbolic
bytes go through a small protocol: SOF `0xA5`, little-endian length, XOR
checksum, and a command dispatcher. A `WRITE` with length greater than 16
reaches `crash()`.

Analysis starts at `app_main`, skipping the ESP-IDF startup path. The
script forces the standard `RISCV:LE:32:default` pypcode language, then
decodes and sanity-checks the recovered packet.

```console
$ cd esp32c3-riscv32-symex
$ ./build.sh
$ python solution.py
```

A typical recovered packet looks like `a5 14 00 f3 42 00 00 00`.
`check_support.py` prints the RISC-V backends available in the local
angr install. Full notes, including p-code caveats, are in that
directory's README.

### `x86_64-symbolic-loops/` — host loops with a symbolic bound

A Linux x86_64 parser. After the protocol checks, two loops run for a
symbolic length: a rolling checksum, then a copy into an 8-byte buffer.
A payload of 12 to 20 bytes overflows the buffer, corrupts a guard, and
reaches `crash()`. angr has to unroll both loops.

The packet must start with `0xA5`, use command `0x42`, carry a matching
rolling checksum, and begin the payload with `"PWN!"`. `--length N`
fixes the payload size before exploration.

```console
$ cd x86_64-symbolic-loops
$ ./build.sh
$ python solution.py
$ python solution.py --length 16
```

This runs on the host with the mature VEX engine, which is a better fit
for symbolic-bound loops than the experimental RV32 p-code path. See
that directory's README for decoded packet output.

## How the experiments relate

The three demos share one pattern: a packet lives in a global, angr
stores a symbolic value there, and `SimulationManager.explore()` looks
for a crash symbol.

They then add constraints one layer at a time:

1. `simple/` — one 32-bit header, ARM, abort on oversized length.
2. `esp32c3-riscv32-symex/` — eight packet bytes, firmware ELF, RV32
   through pypcode, command dispatcher plus checksum.
3. `x86_64-symbolic-loops/` — 24 packet bytes, host x86_64, two loops
   whose iteration count comes from the symbolic length, plus a buffer
   overflow that corrupts a guard.

## Layout

```text
angr/
├── README.md
├── simple/
│   ├── packet_parser.c
│   └── solution.py
├── esp32c3-riscv32-symex/
│   ├── main/main.c
│   ├── main/crash.c
│   ├── build.sh
│   ├── check_support.py
│   └── solution.py
└── x86_64-symbolic-loops/
    ├── main.c
    ├── crash.c
    ├── build.sh
    └── solution.py
```
