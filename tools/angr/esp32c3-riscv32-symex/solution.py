#!/usr/bin/env python3
"""Recover a packet that drives the ESP32-C3 example firmware into crash()."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# The p-code engine never uses Unicorn. Silence its import-time load failure
# before angr imports the plugin.
logging.getLogger("angr.state_plugins.unicorn_engine").setLevel(logging.CRITICAL)

import archinfo

import angr

try:
    import claripy
except ImportError:
    # angr >= 10 vendors Claripy as angr.claripy.
    from angr import claripy

HERE = Path(__file__).resolve().parent
DEFAULT_ELF = HERE / "build" / "esp32c3_symex.elf"

PKT_SOF = 0xA5
PKT_CMD_WRITE = 0x42
PKT_MAX_PAYLOAD = 16
NUM_BYTES = 8


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "elf",
        nargs="?",
        type=Path,
        default=DEFAULT_ELF,
        help=f"firmware ELF to analyze (default: {DEFAULT_ELF})",
    )
    parser.add_argument(
        "--length",
        type=lambda value: int(value, 0),
        metavar="N",
        help="after finding a crashing path, constrain the packet length to N (e.g. 0x20)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="show angr's informational logging")
    return parser.parse_args()


def quiet_angr_logs() -> None:
    """Hide one-time backend warnings that are explained in README.md."""
    for name in (
        "angr.factory",
        "angr.engines.pcode.cc",
        "cle.backends.elf.elf",
    ):
        logging.getLogger(name).setLevel(logging.ERROR)


def main() -> int:
    args = parse_args()
    if not args.verbose:
        quiet_angr_logs()

    if not args.elf.is_file():
        print(f"error: firmware not found: {args.elf}", file=sys.stderr)
        print("Build it first with ./build.sh", file=sys.stderr)
        return 1

    # ESP32-C3 is RV32IMC. angr's VEX backend only knows RISCV64, but the
    # pypcode backend has a standard 32-bit RISC-V language. Passing ArchPcode
    # explicitly makes cle use RISCV:LE:32:default instead of its automatic
    # (Andes-specific) choice, and selects the experimental UberEnginePcode.
    arch = archinfo.ArchPcode("RISCV:LE:32:default")
    project = angr.Project(args.elf, arch=arch, auto_load_libs=False)

    def address(name: str) -> int:
        symbol = project.loader.find_symbol(name)
        if symbol is None:
            raise SystemExit(f"error: symbol {name!r} not found in {args.elf}")
        return symbol.rebased_addr

    app_main = address("app_main")
    crash = address("crash")
    rx_packet = address("rx_packet")

    print(f"Firmware : {args.elf}")
    print(f"Arch     : {project.arch.name} ({project.arch.bits}-bit)")
    print(f"Engine   : {project.factory.default_engine_factory.__name__}")
    print(f"app_main : {app_main:#010x}")
    print(f"crash    : {crash:#010x}")
    print()

    # Eight independent symbolic bytes, as if the UART/radio driver had just
    # filled rx_packet[0..7]. Solving for individual bytes (rather than one
    # 32-bit word) keeps the recovered buffer in memory order.
    packet_bytes = [claripy.BVS(f"rx_{i}", 8) for i in range(NUM_BYTES)]

    state = project.factory.entry_state(addr=app_main)

    # The real firmware reaches app_main after ESP-IDF has initialized the CPU
    # and RTOS. Starting here skips that code, so give untouched registers and
    # memory deterministic values instead of letting angr invent variables.
    state.options.add(angr.options.ZERO_FILL_UNCONSTRAINED_REGISTERS)
    state.options.add(angr.options.ZERO_FILL_UNCONSTRAINED_MEMORY)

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

    if args.length is not None:
        # The path constraints already prove length > MAX_PAYLOAD. Narrowing the
        # length just makes the printed packet deterministic and easier to read.
        length_expr = claripy.Concat(packet_bytes[2], packet_bytes[1])
        found.solver.add(length_expr == args.length)
        if not found.solver.satisfiable():
            print(f"No crashing packet exists with length {args.length:#x}.", file=sys.stderr)
            return 1

    solution = bytes(found.solver.eval(byte) for byte in packet_bytes)
    length = solution[1] | (solution[2] << 8)
    expected_checksum = PKT_SOF ^ solution[1] ^ solution[2] ^ solution[4]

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
    print(f"  length   : 0x{length:04x} ({length})  (maximum is {PKT_MAX_PAYLOAD})")
    print(f"  checksum : 0x{solution[3]:02x}  (expected 0x{expected_checksum:02x})")
    print(f"  command  : 0x{solution[4]:02x}  (WRITE)")
    print(f"  payload  : {solution[5:].hex(' ')}")
    print()

    # Cheap sanity check: the bytes must satisfy every protocol check and still
    # trigger the bug. This also makes failures obvious if angr's model changes.
    if not (
        solution[0] == PKT_SOF
        and solution[4] == PKT_CMD_WRITE
        and solution[3] == expected_checksum
        and length > PKT_MAX_PAYLOAD
    ):
        print("internal error: recovered packet does not satisfy the expected checks", file=sys.stderr)
        return 1

    print(f"The packet passes the protocol checks and reaches crash() at {crash:#010x}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
