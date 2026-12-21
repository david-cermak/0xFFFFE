#!/usr/bin/env python3
"""Recover a packet that corrupts a guard and reaches crash() in the host example."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# Unicorn is not needed by the VEX engine.  Silence its import-time load
# failure before angr imports the plugin.
logging.getLogger("angr.state_plugins.unicorn_engine").setLevel(logging.CRITICAL)

import angr

try:
    import claripy
except ImportError:
    # angr >= 10 vendors Claripy as angr.claripy.
    from angr import claripy

HERE = Path(__file__).resolve().parent
DEFAULT_ELF = HERE / "build" / "loop_parser"

PKT_SOF = 0xA5
CMD_WRITE = 0x42
MIN_PAYLOAD = 12
MAX_PAYLOAD = 20
BUF_SIZE = 8
GUARD_VALUE = 0xCAFEBABE
NUM_BYTES = 24


def rolling_checksum(payload: bytes) -> int:
    """Mirror of rolling_checksum() in main.c."""
    checksum = 0x5A
    for byte in payload:
        checksum = ((checksum << 1) | (checksum >> 7)) & 0xFF
        checksum ^= byte
    return checksum


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "elf",
        nargs="?",
        type=Path,
        default=DEFAULT_ELF,
        help=f"host ELF to analyze (default: {DEFAULT_ELF})",
    )
    parser.add_argument(
        "--length",
        type=lambda value: int(value, 0),
        metavar="N",
        help="constrain the payload length before exploring (e.g. 16)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="show angr's informational logging")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.verbose:
        logging.getLogger("angr").setLevel(logging.ERROR)

    if not args.elf.is_file():
        print(f"error: binary not found: {args.elf}", file=sys.stderr)
        print("Build it first with ./build.sh", file=sys.stderr)
        return 1

    if args.length is not None and not (MIN_PAYLOAD <= args.length <= MAX_PAYLOAD):
        print(
            f"error: --length must be between {MIN_PAYLOAD} and {MAX_PAYLOAD}",
            file=sys.stderr,
        )
        return 1

    project = angr.Project(args.elf, auto_load_libs=False)

    def address(name: str) -> int:
        symbol = project.loader.find_symbol(name)
        if symbol is None:
            raise SystemExit(f"error: symbol {name!r} not found in {args.elf}")
        return symbol.rebased_addr

    main_addr = address("main")
    crash = address("crash")
    rx_packet = address("rx_packet")

    print(f"Binary   : {args.elf}")
    print(f"Arch     : {project.arch.name} ({project.arch.bits}-bit)")
    print(f"Engine   : {project.factory.default_engine_factory.__name__}")
    print(f"main     : {main_addr:#010x}")
    print(f"crash    : {crash:#010x}")
    print()

    # Twenty-four independent symbolic bytes, in memory order.
    packet_bytes = [claripy.BVS(f"rx_{i}", 8) for i in range(NUM_BYTES)]

    state = project.factory.entry_state(addr=main_addr)
    state.options.add(angr.options.ZERO_FILL_UNCONSTRAINED_REGISTERS)
    state.options.add(angr.options.ZERO_FILL_UNCONSTRAINED_MEMORY)

    if args.length is not None:
        # Constrain the length before exploring so the two symbolic-bound loops
        # unroll for exactly the requested number of iterations.
        state.solver.add(packet_bytes[2] == args.length)

    for offset, byte in enumerate(packet_bytes):
        state.memory.store(rx_packet + offset, byte)

    simgr = project.factory.simulation_manager(state)
    print("Exploring for a packet that reaches crash() ...")
    simgr.explore(find=crash)

    if not simgr.found:
        print("No crashing packet found.", file=sys.stderr)
        if simgr.errored:
            print(f"First error: {simgr.errored[0].error}", file=sys.stderr)
        return 1

    found = simgr.found[0]
    solution = bytes(found.solver.eval(byte) for byte in packet_bytes)

    length = solution[2]
    payload = solution[4 : 4 + length]
    expected_checksum = rolling_checksum(payload)
    guard_after = int.from_bytes(payload[BUF_SIZE : BUF_SIZE + 4], "little")

    print()
    print(
        f"Found {len(simgr.found)} solution state(s); "
        f"{len(simgr.active)} active, {len(simgr.deadended)} deadended, "
        f"{len(simgr.errored)} errored."
    )
    print(f"Packet (hex): {solution.hex(' ')}")
    print()
    print("Decoded packet")
    print(f"  SOF      : 0x{solution[0]:02x}  (expected 0x{PKT_SOF:02x})")
    print(f"  command  : 0x{solution[1]:02x}  (WRITE)")
    print(f"  length   : 0x{length:02x} ({length})  (buffer is {BUF_SIZE})")
    print(f"  checksum : 0x{solution[3]:02x}  (computed 0x{expected_checksum:02x})")
    print(f"  payload  : {payload.hex(' ')}")
    print(f"  prefix   : {payload[:4].decode('ascii', errors='replace')}")
    print(f"  guard    : 0x{GUARD_VALUE:08x} -> 0x{guard_after:08x}  (corrupted)")
    print()
    print("The remaining active states are non-crashing packets; main() loops forever,")
    print("so those paths stay active instead of dead-ending.")
    print()

    # Cheap sanity check: the bytes must satisfy every protocol check and still
    # trigger the overflow.  This makes failures obvious if the model changes.
    if not (
        solution[0] == PKT_SOF
        and solution[1] == CMD_WRITE
        and MIN_PAYLOAD <= length <= MAX_PAYLOAD
        and solution[3] == expected_checksum
        and payload[:4] == b"PWN!"
        and length > BUF_SIZE
        and guard_after != GUARD_VALUE
    ):
        print("internal error: recovered packet does not satisfy the expected checks", file=sys.stderr)
        return 1

    print(f"The packet passes the protocol checks, overflows data[{BUF_SIZE}], "
          f"corrupts the guard, and reaches crash() at {crash:#010x}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
