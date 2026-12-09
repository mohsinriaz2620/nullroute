"""CLI entry point for `python -m nullroute`."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging
from pathlib import Path

from nullroute.app import run_app
from nullroute.config import load_config


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="nullroute", description="NullRoute sinkhole daemon")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("configs/nullroute.yaml"),
        help="Path to YAML configuration file",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    cfg = load_config(args.config)
    if cfg.runtime.use_uvloop:
        try:
            import uvloop

            uvloop.install()
        except ImportError:
            pass

    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run_app(args.config))


if __name__ == "__main__":
    main()
