# Symbolically executing x86_64 loops with angr

This example builds a small host-native x86_64 packet parser and uses angr to
recover a 24-byte packet that overflows an 8-byte frame, corrupts a guard, and
reaches `crash()`. It assumes a Linux x86_64 host and an ordinary C compiler.

Unlike the ESP32-C3 example in `../esp32c3-riscv32-symex/`, the interesting
constraints here come from **loops whose bounds are symbolic**. The parser only
knows how many payload bytes to process after the solver chooses the packet
length, so angr has to unroll and reason about:

1. a rolling-checksum loop over `length` payload bytes;
2. a copy loop over the same `length`, which overflows a fixed-size buffer.

## Why the host architecture?

The host is x86_64, which angr supports through the native VEX lifter and the
mature `UberEngine`:

| Target | Backend | Symbolic-bound loops |
| --- | --- | --- |
| AMD64 (host) | VEX / `UberEngine` | Supported; used by this example |
| RISC-V 32 | pypcode / `UberEnginePcode` | Experimental; can be slow or fail on some loop shapes |

The RV32 p-code engine does not use Unicorn and is still labelled experimental.
Some symbolic loops can hit
`AssertionError: FIXME: Test statement_offset behavior`. On this checkout the
host run below completes in about four seconds; the same source cross-compiled
to RV32 and analyzed with `archinfo.ArchPcode("RISCV:LE:32:default")` did not
finish within 120 seconds in testing. This host example deliberately avoids that
path, needs no cross-compiler, and lets the example focus on the symbolic loops
themselves.

## Setup

From the repository root:

```console
$ python3 -m venv .venv
$ . .venv/bin/activate
$ pip install -r examples/x86_64-symbolic-loops/requirements.txt
```

## Build

```console
$ cd examples/x86_64-symbolic-loops
$ ./build.sh
```

`build.sh` uses `${CC:-cc}` and builds `build/loop_parser` with:

- `-O0`, so the loops stay easy to read in the disassembly;
- `-fno-inline`, so `handle_packet`, `rolling_checksum`, and `crash` keep their
  own symbols;
- `-no-pie`, so the symbol-based addresses in `solution.py` are simple and
  stable.

## Run symbolic execution

```console
$ python solution.py
```

Example output:

```text
Binary   : /home/david/temp/angr/examples/x86_64-symbolic-loops/build/loop_parser
Arch     : AMD64 (64-bit)
Engine   : UberEngine
main     : 0x0040127d
crash    : 0x0040128e

Exploring for a packet that reaches crash() ...

Found 1 solution state(s); 67 active, 0 deadended, 0 errored.
Packet (hex): a5 42 0c 10 50 57 4e 21 00 00 00 00 41 ba fe ca 00 00 00 00 00 00 00 00

Decoded packet
  SOF      : 0xa5  (expected 0xa5)
  command  : 0x42  (WRITE)
  length   : 0x0c (12)  (buffer is 8)
  checksum : 0x10  (computed 0x10)
  payload  : 50 57 4e 21 00 00 00 00 41 ba fe ca
  prefix   : PWN!
  guard    : 0xcafebabe -> 0xcafeba41  (corrupted)

The remaining active states are non-crashing packets; main() loops forever,
so those paths stay active instead of dead-ending.

The packet passes the protocol checks, overflows data[8], corrupts the guard, and reaches crash() at 0x0040128e.
```

The run shown above finds a 12-byte payload. You can constrain the length before
exploration to watch angr unroll the loops a different number of times:

```console
$ python solution.py --length 16
```

A typical result for `--length 16`:

```text
Packet (hex): a5 42 10 01 50 57 4e 21 00 00 00 00 41 ba fe ca 00 00 00 00 00 00 00 00
...
  length   : 0x10 (16)  (buffer is 8)
  checksum : 0x01  (computed 0x01)
  payload  : 50 57 4e 21 00 00 00 00 41 ba fe ca 00 00 00 00
```

## Packet format

```text
byte 0     SOF, always 0xA5
byte 1     command (0x01 ping, 0x42 write, 0x99 reset)
byte 2     payload length (12..20 for this example)
byte 3     rolling checksum over the payload
byte 4..   payload (must start with "PWN!")
```

The checksum is intentionally simple but still loop-based:

```c
uint8_t checksum = 0x5A;
for (uint8_t i = 0; i < length; i++) {
    checksum = (uint8_t)((checksum << 1) | (checksum >> 7));
    checksum ^= payload[i];
}
```

The parser accepts a `WRITE` packet only when the SOF, length, checksum,
command, and `"PWN!"` prefix all match. It then contains the deliberate bug:

```c
for (uint8_t i = 0; i < length; i++) {
    g_frame.data[i] = payload[i];       /* data is only 8 bytes */
}

if (g_frame.guard != GUARD_VALUE) {
    crash();
}
```

`g_frame.data` is 8 bytes and `g_frame.guard` sits immediately after it. A
payload length of 12 or more overwrites the guard, so the crashing packet has to
satisfy all of the following at once:

1. start with `0xA5`;
2. use command `0x42` (WRITE);
3. declare a length between 12 and 20;
4. have a checksum that matches the rolling loop over exactly that many bytes;
5. start the payload with `"PWN!"`;
6. be longer than the 8-byte destination buffer.

That makes every recovered packet field meaningful, and forces the solver
through both symbolic-bound loops.

## How `solution.py` works

1. **Load the host ELF.**
   CLE detects `AMD64` and angr selects the native VEX `UberEngine`.
2. **Create 24 symbolic bytes.**
   `rx_packet` is a normal global, so the script finds its address with
   `loader.find_symbol()` and stores one `claripy.BVS` per byte. Bytes rather
   than a wide bitvector keep the result in memory order.
3. **Start at `main`, not the ELF entry point.**
   This skips libc startup and avoids unrelated code. The script enables
   `ZERO_FILL_UNCONSTRAINED_{REGISTERS,MEMORY}` so untouched state is
   deterministic.
4. **Optionally constrain the length before exploring.**
   `--length` adds `packet[2] == N` to the initial state, so the two
   symbolic-bound loops unroll for exactly `N` iterations.
5. **Explore until `crash` is reached.**
   `simgr.explore(find=crash)` follows the parser's branches and collects the
   path constraints.
6. **Evaluate and verify.**
   The script asks the solver for each byte, decodes the packet, recomputes the
   checksum in Python, and checks the prefix, length, and corrupted guard before
   printing success.

`main()` loops forever after `handle_packet()`. Non-crashing packets therefore
stay in the `active` stash instead of dead-ending on an unmodelled return
address.

## Files

| File | Purpose |
| --- | --- |
| `main.c` | Packet parser, symbolic-bound loops, and the overflow bug |
| `crash.c` | Out-of-line `crash()` target for symbolic execution |
| `build.sh` | Builds `build/loop_parser` with the host compiler |
| `solution.py` | Symbolic execution and packet recovery |
| `requirements.txt` | Python dependency (`angr>=10.0.8`) |

## Extending the example

- Add `simgr.explore(find=..., avoid=...)` to separate rejected packets from the
  vulnerable path.
- Replace the rolling checksum with CRC-16 or a nested loop to increase the
  number of symbolic operations.
- Hook `read`/`recv` with `project.hook()` and feed symbolic bytes from a real
  I/O API instead of a global buffer.
- Try `--length 12`, `--length 16`, and `--length 20` to see how loop unrolling
  affects the number of active states and solving time.
