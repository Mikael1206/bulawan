"""Bulawan command-line interface.

    bulawan show       debug view: webcam + hand skeleton + live gesture readout
    bulawan run        headless: gestures control the system
    bulawan gestures   print the configured gesture -> action mapping
"""

from __future__ import annotations

import argparse
import logging
import sys

from . import __version__
from .app import Bulawan
from .config import load_config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bulawan",
        description="Control your Linux desktop with hand gestures (fully local).",
    )
    parser.add_argument("--version", action="version", version=f"bulawan {__version__}")
    parser.add_argument("-c", "--config", help="path to config.yaml")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("run", help="run Bulawan and act on gestures")
    sub.add_parser("show", help="debug view with hand skeleton overlay")
    sub.add_parser("gestures", help="print the gesture -> action mapping")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.command == "gestures":
        _print_gestures(load_config(args.config))
        return 0

    if args.command not in ("run", "show"):
        parser.print_help()
        return 1

    cfg = load_config(args.config)
    bulawan = Bulawan(cfg, show=(args.command == "show"))
    try:
        bulawan.run()
    except KeyboardInterrupt:
        pass
    return 0


def _print_gestures(cfg: dict) -> None:
    print(f"{'gesture':<14} {'kind':<8} target")
    print("-" * 46)
    for name, mapping in cfg["gestures"].items():
        kind, target = next(iter(mapping.items()))
        print(f"{name:<14} {kind:<8} {target}")


if __name__ == "__main__":
    sys.exit(main())
