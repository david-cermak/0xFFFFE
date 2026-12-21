# Symbolically executing ESP32-C3 (RISC-V 32-bit) firmware with angr

This example builds a small ESP-IDF application for the **ESP32-C3** and uses
angr to recover an 8-byte packet that drives the firmware into its deliberately
vulnerable `crash()` handler.

It is a more complete version of the ARM packet-parser demo in
`0xFFFFE/tools/angr/`:

- input is eight independent symbolic bytes, not a single 32-bit word;
- the protocol has a command dispatcher, a little-endian length field, and a
  checksum, so the solver has to satisfy several constraints at once;
- analysis starts at `app_main` in a real ESP-IDF firmware image;
- the recovered bytes are decoded and sanity-checked, not just printed.

## Does angr support RISC-V?

Yes, with one important qualification:

| Target | Backend | Status |
| --- | --- | --- |
| RISC-V 64 | VEX / pyvex (`ArchRISCV64`) | Native and mature |
| RISC-V 32 | pypcode (`ArchPcode`) | Works, experimental engine |
| RISC-V 32 | VEX / pyvex | Not available |

`archinfo` still has no `ArchRISCV32` class, so angr's normal VEX lifter cannot
decode 32-bit RISC-V. However, **pypcode** ships a standard `RISCV:LE:32:default`
(`RV32G`) language, and CLE can use any pypcode language through
`archinfo.ArchPcode`. When CLE loads an RV32 ELF it automatically falls back to
pypcode and selects angr's experimental `UberEnginePcode` engine.

CLE's automatic choice for an ESP32-C3 image is currently
`RISCV:LE:32:AndeStar_v5` (an Andes-specific superset). This example explicitly
requests the standard RV32 language instead:

```python
arch = archinfo.ArchPcode("RISCV:LE:32:default")
project = angr.Project("build/esp32c3_symex.elf", arch=arch, auto_load_libs=False)
```

Run `python check_support.py` to see what your installation supports. It prints
something like:

```text
angr     : 10.0.8
archinfo : 10.0.8
archinfo native RISC-V architectures: RISCV64
pypcode RISC-V languages: RISCV:LE:32:AndeStar_v5, RISCV:LE:32:default, RISCV:LE:64:default

CLE auto-detect : RISCV:LE:32:AndeStar_v5 (32-bit), engine UberEnginePcode
Explicit RV32   : RISCV:LE:32:default (32-bit), engine UberEnginePcode
```

Notes:

- The ESP32-C3 core is RV32IMC. RV32G is a superset, so the extra floating-point
  instructions simply never appear in this binary.
- ESP32, ESP32-S2, and ESP32-S3 are Xtensa-based and are not covered here.
- The p-code engine does not use Unicorn and is still labelled experimental.
  It is slower than VEX and some constructs are not implemented yet. In
  particular, a loop whose bound depends on a symbolic value can currently hit
  `AssertionError: FIXME: Test statement_offset behavior`; keep the crashing
  path loop-free, as this example does.
- No default calling convention is registered for generic RV32 yet, so the
  example enters at `app_main` with no arguments. If you need to model function
  calls with arguments, register a 32-bit RISC-V `SimCC` first.

## Setup

From the repository root:

```console
$ python3 -m venv .venv
$ . .venv/bin/activate
$ pip install -r examples/esp32c3-riscv32-symex/requirements.txt
```

You also need ESP-IDF with the `riscv32-esp-elf` toolchain. This checkout has an
`idf` symlink at the repository root, but any ESP-IDF v5/v6 installation works:

```console
$ export IDF_PATH=/path/to/esp-idf
$ . "$IDF_PATH/export.sh"
```

## Build the firmware

```console
$ cd examples/esp32c3-riscv32-symex
$ ./build.sh
```

`build.sh` sources `$IDF_PATH/export.sh`, runs `idf.py set-target esp32c3`, and
builds `build/esp32c3_symex.elf`. If `IDF_PATH` is not set, it looks for
`<repo>/idf`.

## Run symbolic execution

```console
$ python solution.py
```

Example output (addresses vary with the ESP-IDF version):

```text
Firmware : /home/david/temp/angr/examples/esp32c3-riscv32-symex/build/esp32c3_symex.elf
Arch     : RISCV:LE:32:default (32-bit)
Engine   : UberEnginePcode
app_main : 0x42008f7a
crash    : 0x42008fce

Exploring for a packet that reaches crash() ...

Found 1 solution state(s); 3 active, 0 deadended, 0 errored.
Packet (hex): a5 14 00 f3 42 00 00 00

Decoded packet
  SOF      : 0xa5  (expected 0xa5)
  length   : 0x0014 (20)  (maximum is 16)
  checksum : 0xf3  (expected 0xf3)
  command  : 0x42  (WRITE)
  payload  : 00 00 00

The packet passes the protocol checks and reaches crash() at 0x42008fce.
```

Any length greater than 16 is a valid answer. Use `--length` to ask for a
specific one after the crashing path has been found:

```console
$ python solution.py --length 0x20
```

## Packet format

```text
byte 0     SOF, always 0xA5
byte 1..2  payload length, little endian
byte 3     checksum = SOF ^ length_low ^ length_high ^ command
byte 4     command (0x01 ping, 0x42 write, 0x99 reset)
byte 5..7  payload
```

`handle_packet()` accepts a `WRITE` command only when the checksum matches. It
then contains the deliberate bug:

```c
case PKT_CMD_WRITE:
    /* Deliberate bug: an oversized write request must be rejected. */
    if (length > PKT_MAX_PAYLOAD) {
        crash();
    }
    return;
```

The symbolic execution has to discover a packet that simultaneously:

1. starts with `0xA5`;
2. has a matching XOR checksum;
3. uses command `0x42`;
4. declares a length greater than 16.

That is enough to make every byte in the recovered packet meaningful.

## How `solution.py` works

1. **Load the ELF with the RV32 p-code architecture.**
   `ArchPcode("RISCV:LE:32:default")` makes CLE use pypcode and angr select the
   `UberEnginePcode` engine.
2. **Create eight 8-bit symbolic variables.**
   `rx_packet` is a normal global, so the script finds its address with
   `loader.find_symbol()` and stores one `claripy.BVS` per byte. Using bytes
   rather than a 32-bit word keeps the result in memory order.
3. **Start at `app_main`, not the ELF entry point.**
   Running the full ESP-IDF startup and RTOS scheduler would add a lot of
   unrelated code and hardware state. `entry_state(addr=app_main)` skips it.
   `ZERO_FILL_UNCONSTRAINED_{REGISTERS,MEMORY}` gives the skipped initialization
   deterministic values.
4. **Explore until `crash` is reached.**
   The address of `crash()` comes from the ELF symbol table, so there are no
   hard-coded addresses. `simgr.explore(find=crash)` follows the parser's
   branches and collects the path constraints.
5. **Ask the solver for the bytes.**
   `found.solver.eval(byte)` concretizes each symbolic byte. The script then
   decodes the packet and verifies the SOF, checksum, command, and oversized
   length before printing the result.

## Files

| File | Purpose |
| --- | --- |
| `CMakeLists.txt` | ESP-IDF project definition |
| `sdkconfig.defaults` | ESP32-C3 target and size optimization |
| `main/main.c` | Packet parser and `app_main` |
| `main/crash.c` | Out-of-line `crash()` target for symbolic execution |
| `build.sh` | Sources ESP-IDF and builds the firmware |
| `solution.py` | Symbolic execution and packet recovery |
| `check_support.py` | Prints the RISC-V support available in angr/archinfo/pypcode |

## Extending the example

- Replace `rx_packet` with a hook for the real UART driver to model how bytes
  arrive on hardware.
- Add symbolic values only for the fields an attacker controls and concretize
  the rest.
- Hook peripheral register reads with `project.hook()` or `SimProcedure` if the
  parser starts touching memory-mapped I/O.
- Use `simgr.explore(find=..., avoid=...)` to distinguish "rejected packet"
  paths from the vulnerable one, or use `SimulationManager.stashes` to inspect
  several solutions.
