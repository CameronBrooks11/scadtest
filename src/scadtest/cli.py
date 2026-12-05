"""The scadtest command line (docs/spec.md §10)."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from . import __version__, openscad, report, runner

EXIT_PASS, EXIT_FAIL, EXIT_UNPROVEN, EXIT_NOTHING, EXIT_USAGE = 0, 1, 2, 5, 64


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # argparse would exit 2, which means "unproven" here
        self.print_usage(sys.stderr)
        print(f"scadtest: {message}", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)


def _parser() -> argparse.ArgumentParser:
    p = _Parser(prog="scadtest", description="Run OpenSCAD tests written with scadtest.scad.")
    p.add_argument(
        "paths", nargs="*", type=Path, help="test files or directories (default: tests/)"
    )
    p.add_argument("-k", metavar="SUBSTR", help="run only cases whose file::case contains SUBSTR")
    p.add_argument(
        "--path",
        action="append",
        type=Path,
        default=[],
        metavar="DIR",
        help="add a library directory to OPENSCADPATH (repeatable)",
    )
    p.add_argument(
        "--openscad", metavar="BIN", help="the OpenSCAD binary (default: $OPENSCAD, then openscad)"
    )
    p.add_argument("--backend", metavar="NAME", help="passed to openscad --backend when given")
    p.add_argument("-j", type=int, default=1, metavar="N", help="parallel processes (default 1)")
    p.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        metavar="SEC",
        help="deadline per process; killed when it passes (default 120)",
    )
    p.add_argument(
        "--warnings",
        choices=("error", "allow"),
        default="error",
        help="whether an OpenSCAD warning fails a case (default: error)",
    )
    p.add_argument("--report", type=Path, metavar="FILE", help="write a JSON report")
    p.add_argument("--list", action="store_true", help="list the cases and exit")
    p.add_argument(
        "--lib", action="store_true", help="print the directory holding scadtest.scad and exit"
    )
    p.add_argument("--version", action="version", version=f"scadtest {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.lib:
        print(openscad.LIB_DIR)
        return EXIT_PASS
    if args.j < 1 or args.timeout <= 0:
        print("scadtest: -j and --timeout must be positive", file=sys.stderr)
        return EXIT_USAGE
    for d in args.path:
        if not d.is_dir():
            print(f"scadtest: --path {d}: not a directory", file=sys.stderr)
            return EXIT_USAGE
    paths = args.paths or [Path("tests")]
    missing = [p for p in paths if not p.exists()]
    if missing:
        print(
            f"scadtest: no such file or directory: {', '.join(map(str, missing))}", file=sys.stderr
        )
        return EXIT_USAGE
    try:
        binary = openscad.find_binary(args.openscad)
    except openscad.SetupError as e:
        print(f"scadtest: {e}", file=sys.stderr)
        return EXIT_USAGE

    files = runner.discover(paths)
    if not files:
        print("scadtest: no test files found (test_*.scad or *_test.scad)", file=sys.stderr)
        return EXIT_NOTHING

    def shown(f: Path) -> str:
        try:
            return os.path.relpath(f)
        except ValueError:
            return str(f)

    opts = runner.Options(
        binary=binary,
        library_paths=tuple(d.resolve() for d in args.path),
        backend=args.backend,
        timeout=args.timeout,
        strict_warnings=args.warnings == "error",
        jobs=args.j,
    )
    select = (lambda i: args.k in i) if args.k else (lambda i: True)

    if args.list:
        for f in files:
            listing = runner.list_file(opts, f, shown(f))
            if listing.error is not None:
                print(f"{shown(f)}  (cannot list: {listing.error.detail})")
            elif listing.implicit is not None and select(shown(f)):
                print(shown(f))
            for d in listing.cases:
                if select(f"{shown(f)}::{d.name}"):
                    print(f"{shown(f)}::{d.name}")
        return EXIT_PASS

    started = time.monotonic()
    results = runner.run_all(opts, files, shown, select)
    if not results:
        print(f"scadtest: -k {args.k!r} matched no cases", file=sys.stderr)
        return EXIT_NOTHING
    print(report.human(results, binary, time.monotonic() - started))
    if args.report:
        args.report.write_text(
            report.to_json(results, binary, args.backend) + "\n", encoding="utf-8"
        )

    verdicts = {r.verdict for r in results}
    if "fail" in verdicts:
        return EXIT_FAIL
    if verdicts - {"pass"}:
        return EXIT_UNPROVEN
    return EXIT_PASS


if __name__ == "__main__":
    sys.exit(main())
