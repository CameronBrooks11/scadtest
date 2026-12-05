"""Running the openscad binary (docs/spec.md §7).

Every run gets a fresh temporary directory, a pinned environment and a deadline that kills
the process group. The test file is never run directly: a wrapper includes it by absolute
path and prints the end record, so a run cut short by an error has no end record.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import signal
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent


class SetupError(Exception):
    """The run could not be started as asked (bad binary, unusable path)."""


@dataclass(frozen=True)
class Binary:
    path: str
    version: str  # first line of `openscad --version`


@dataclass(frozen=True)
class RunResult:
    returncode: int | None  # None when killed at the deadline
    stdout: str
    stderr: str
    timed_out: bool
    workdir: str = ""  # the run's directory; OpenSCAD prints file paths relative to it
    exported: str | None = None  # the exported file, for an STL or AST run that wrote one

    def resolve(self, path: str) -> Path:
        """A path from an OpenSCAD message, made absolute."""
        return Path(os.path.normpath(os.path.join(self.workdir, path)))


def find_binary(requested: str | None) -> Binary:
    name = requested or os.environ.get("OPENSCAD") or "openscad"
    path = shutil.which(name)
    if not path:
        raise SetupError(f"OpenSCAD binary not found: {name!r} (use --openscad or OPENSCAD)")
    try:
        p = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SetupError(f"{path} --version failed: {e}") from e
    lines = (p.stdout + p.stderr).strip().splitlines()
    if p.returncode != 0 or not lines or "OpenSCAD" not in lines[0]:
        raise SetupError(
            f"{path} does not look like OpenSCAD: {(p.stdout + p.stderr).strip()[:200]!r}"
        )
    return Binary(path, lines[0].strip())


def scad_string(s: str) -> str:
    """s as an OpenSCAD string literal."""
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def run(
    binary: Binary,
    test_file: Path,
    defines: dict[str, str],
    *,
    library_paths: tuple[Path, ...] = (),
    backend: str | None = None,
    timeout: float = 120.0,
    export: str = "echo",
) -> RunResult:
    """Evaluate test_file. defines maps names to OpenSCAD source text.

    export is "echo" (messages on stdout, no geometry), or "stl" (ASCII STL) or "ast" (the parsed
    source) written into the run's own fresh directory, so a failed export can never leave an
    older file behind.
    """
    if export not in ("echo", "stl", "ast"):
        raise ValueError(f"unknown export {export!r}")
    test = test_file.resolve()
    if ">" in str(test) or "\n" in str(test):
        raise SetupError(f"cannot include a path containing '>' or a newline: {test}")
    with tempfile.TemporaryDirectory(prefix="scadtest-") as tmp:
        wrapper = Path(tmp) / "wrapper.scad"
        wrapper.write_text(
            f'use <scadtest.scad>\ninclude <{test.as_posix()}>\nst__emit("end", []);\n',
            encoding="utf-8",
        )
        home = Path(tmp) / "home"
        home.mkdir()
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "LC_ALL": "C",
            "OPENSCADPATH": os.pathsep.join(str(p) for p in (LIB_DIR, *library_paths)),
        }
        cmd = [binary.path]
        if backend:
            cmd += ["--backend", backend]
        for name, source in defines.items():
            cmd += ["-D", f"{name}={source}"]
        out = Path(tmp) / f"out.{export}"
        if export == "echo":
            cmd += ["--export-format", "echo", "-o", "-", str(wrapper)]
        else:
            fmt = "asciistl" if export == "stl" else "ast"
            cmd += ["--export-format", fmt, "-o", str(out), str(wrapper)]
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=tmp,
            env=env,
            start_new_session=True,
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
            exported = out.read_text(encoding="utf-8") if out.exists() else None
            return RunResult(proc.returncode, stdout, stderr, False, tmp, exported)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate()
            return RunResult(None, stdout, stderr, True, tmp)
