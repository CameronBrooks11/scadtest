"""Discovery, case runs and verdicts (docs/spec.md §7, §9)."""

from __future__ import annotations

import os
import re
import secrets
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from . import compare, geometry, openscad, overrides
from .messages import Message, assertion_message, classify
from .protocol import ProtocolError, Record, parse

VERDICTS = ("pass", "fail", "error", "incomplete", "timeout", "unsupported")


@dataclass
class CheckResult:
    name: str
    op: str
    passed: bool
    detail: str
    actual: object = None
    expected: object = None
    measured: dict[str, object] | None = None  # for a geometry check


@dataclass
class CaseResult:
    file: str
    case: str | None  # None for a file's implicit case
    verdict: str
    detail: str = ""
    checks: list[CheckResult] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)  # warnings, errors, traces, other
    output: list[str] = field(default_factory=list)  # the test's own echo output
    geometry: tuple[object, ...] | None = None  # the case's geometry check record, if any

    @property
    def id(self) -> str:
        return self.file if self.case is None else f"{self.file}::{self.case}"


@dataclass(frozen=True)
class Options:
    binary: openscad.Binary
    library_paths: tuple[Path, ...] = ()
    backend: str | None = None
    timeout: float = 120.0
    strict_warnings: bool = True
    jobs: int = 1


@dataclass(frozen=True)
class Declared:
    name: str
    fails: str | None
    defines: overrides.Defines = ()  # from set=
    error: str = ""  # a declaration error of this case alone, such as an unknown set name


@dataclass
class Listing:
    """The result of a file's list pass."""

    file: Path
    cases: list[Declared]
    implicit: CaseResult | None  # the implicit case, for a file without st_case
    error: CaseResult | None  # set when the file could not be listed


def discover(paths: Iterable[Path]) -> list[Path]:
    found: set[Path] = set()
    for p in paths:
        if p.is_dir():
            for f in p.rglob("*.scad"):
                if f.is_file() and (f.name.startswith("test_") or f.name.endswith("_test.scad")):
                    found.add(f)
        elif p.is_file():
            found.add(p)
    return sorted(found)


_FILE_REF = re.compile(r"(in file )(.+?)(, line \d+)")


def _shown_ref(result: openscad.RunResult, m: re.Match[str]) -> str:
    path = result.resolve(m.group(2))
    try:
        shown = os.path.relpath(path)
    except ValueError:
        shown = str(path)
    return f"{m.group(1)}{shown}{m.group(3)}"


def _nonce() -> str:
    return secrets.token_hex(16)


def _run(
    opts: Options, file: Path, nonce: str, extra: dict[str, str], export: str = "echo"
) -> openscad.RunResult:
    defines = {"$st_nonce": openscad.scad_string(nonce), **extra}
    return openscad.run(
        opts.binary,
        file,
        defines,
        library_paths=opts.library_paths,
        backend=opts.backend,
        timeout=opts.timeout,
        export=export,
    )


def _check(record: Record) -> CheckResult:
    f = record.fields
    if len(f) != 6 or not isinstance(f[0], str):
        raise compare.DeclarationError(f"malformed check record {f!r}")
    op: str = f[0]
    _, name, actual, expected, abs_tol, rel_tol = f
    if not isinstance(name, str) or not name:
        raise compare.DeclarationError(f"a check name must be a non-empty string, got {name!r}")
    if op == "eq":
        outcome = compare.eq(actual, expected)
    elif op == "approx":
        outcome = compare.approx(actual, expected, abs_tol, rel_tol)
    elif op == "true":
        outcome = compare.is_true(actual)
    else:
        raise compare.DeclarationError(f"unknown check {op!r}")
    return CheckResult(name, op, outcome.passed, outcome.detail, actual, expected)


def judge(
    result: openscad.RunResult,
    nonce: str,
    *,
    file: str,
    case: str | None,
    fails: str | None = None,
    strict_warnings: bool = True,
) -> CaseResult:
    """Decide one case's verdict from its run, in the order of docs/spec.md §9.

    case is the selected case's name, or None for an implicit case judged from its list pass.
    """
    res = CaseResult(file, case, "pass")

    def done(verdict: str, detail: str = "") -> CaseResult:
        res.verdict, res.detail = verdict, detail
        return res

    if result.timed_out:
        return done("timeout", "killed at the deadline")

    messages = classify(result.stdout)
    for m in messages:
        if m.kind != "echo":
            m.text = _FILE_REF.sub(lambda g: _shown_ref(result, g), m.text)
    records: list[tuple[int, Record]] = []  # (index into messages, record)
    protocol_error = ""
    for i, m in enumerate(messages):
        if m.kind != "echo":
            res.messages.append(m)
            continue
        try:
            rec = parse(m.text, nonce)
        except ProtocolError as e:
            protocol_error = protocol_error or str(e)
            continue
        if rec is None:
            res.output.append(m.text)
        else:
            records.append((i, rec))

    # Row 2: the exit status, judged on its own. Echo export allows only 0.
    if result.returncode != 0:
        return done("error", f"openscad exited with status {result.returncode}")
    if result.stderr.strip():
        res.messages.append(Message("other", "", result.stderr.strip()))
        return done("error", "unexpected output on stderr")

    # Row 3: malformed records and declaration errors.
    if protocol_error:
        return done("error", f"protocol error: {protocol_error}")
    seen: set[str] = set()
    check_at: list[int] = []
    for i, rec in records:
        if rec.kind == "decl":
            return done("error", f"declaration error: {rec.fields[0]}")
        if rec.kind == "check":
            try:
                c = _check(rec)
            except compare.DeclarationError as e:
                return done("error", f"declaration error: {e}")
            if c.name in seen:
                return done("error", f"declaration error: two checks named {c.name!r}")
            seen.add(c.name)
            res.checks.append(c)
            check_at.append(i)
        if rec.kind == "geom":
            try:
                geometry.validate(rec.fields)
            except compare.DeclarationError as e:
                return done("error", f"declaration error: {e}")
            if res.geometry is not None:
                return done("error", "declaration error: a case holds one geometry check")
            res.geometry = rec.fields
        if rec.kind == "case" and case is not None:
            return done("error", "protocol error: case record in a run pass")
    other = next((m for m in res.messages if m.kind == "other"), None)

    first_error = next(
        ((i, m) for i, m in enumerate(messages) if m.kind == "error" or m.kind == "other"), None
    )
    warning_at = [i for i, m in enumerate(messages) if m.kind == "warning"]

    # Row 4: expected failure.
    if fails is not None:
        if first_error is None:
            return done("fail", f"expected an assert containing {fails!r}; none failed")
        at, err = first_error
        msg = assertion_message(err.text) if err.kind == "error" else None
        if msg is None:
            return done(
                "fail", f"expected an assert containing {fails!r}; stopped on another error"
            )
        if fails not in msg:
            return done("fail", f"assert message {msg!r} does not contain {fails!r}")
        failed_before = [
            c.name for c, ci in zip(res.checks, check_at, strict=True) if not c.passed and ci < at
        ]
        if failed_before:
            return done(
                "fail", f"checks failed before the expected assert: {', '.join(failed_before)}"
            )
        if strict_warnings and any(w < at for w in warning_at):
            return done("fail", "a warning came before the expected assert")
        return done("pass")

    # Row 5: any error.
    if first_error is not None:
        return done("error", "OpenSCAD reported an error" if other is None else "unexpected output")

    kinds = [r.kind for _, r in records]
    # Row 6: the selected case must have run.
    if case is not None:
        entered = [r.fields for _, r in records if r.kind == "enter"]
        if entered != [(case,)]:
            return done(
                "error", f"case {case!r} did not run" if not entered else "case entered twice"
            )
    # Row 7: the run must have reached the end.
    if kinds.count("end") != 1 or kinds[-1] != "end":
        return done("incomplete", "the run stopped before the end of the file")
    # Row 8: zero checks.
    if not res.checks and res.geometry is None:
        return done("fail", "no checks ran")
    # Row 9: warnings.
    if strict_warnings and warning_at:
        return done("fail", "OpenSCAD reported a warning")
    # Row 11: failed checks.
    failed = [c for c in res.checks if not c.passed]
    if failed:
        return done("fail", f"{len(failed)} of {len(res.checks)} checks failed")
    return done("pass")


def list_file(opts: Options, file: Path, shown: str) -> Listing:
    nonce = _nonce()
    result = _run(opts, file, nonce, {"$st_mode": '"list"'})
    judged = judge(result, nonce, file=shown, case=None, strict_warnings=opts.strict_warnings)
    if judged.verdict in ("timeout", "error") and not judged.detail.startswith("declaration"):
        return Listing(file, [], None, judged)

    cases: list[Declared] = []
    sets: list[object] = []
    messages = classify(result.stdout)
    for m in messages:
        if m.kind != "echo":
            continue
        try:
            rec = parse(m.text, nonce)
        except ProtocolError:
            continue  # already reported by judge
        if rec is None or rec.kind != "case":
            continue
        name, fails, set_ = (rec.fields + (None, None, None))[:3]
        if not isinstance(name, str) or not name:
            return Listing(
                file,
                [],
                None,
                _decl(shown, f"a case name must be a non-empty string, got {name!r}"),
            )
        if fails is not None and not isinstance(fails, str):
            return Listing(file, [], None, _decl(shown, f"case {name!r}: fails must be a string"))
        if any(c.name == name for c in cases):
            return Listing(file, [], None, _decl(shown, f"two cases named {name!r}"))
        sets.append(set_)
        cases.append(Declared(name, fails))

    if not cases:
        return Listing(file, [], judged, None)
    if judged.verdict in ("error", "incomplete"):
        return Listing(file, [], None, judged)
    if judged.checks:
        names = ", ".join(c.name for c in judged.checks)
        return Listing(
            file, [], None, _decl(shown, f"checks outside st_case in a file with cases: {names}")
        )
    if any(set_ is not None for set_ in sets):
        assigned = _assigned(opts, file)
        for i, (d, set_) in enumerate(zip(cases, sets, strict=True)):
            if set_ is None:
                continue
            try:
                if isinstance(assigned, str):
                    raise compare.DeclarationError(assigned)
                cases[i] = Declared(d.name, d.fails, overrides.defines(set_, assigned))
            except compare.DeclarationError as e:
                cases[i] = Declared(d.name, d.fails, error=f"declaration error: {e}")
    return Listing(file, cases, None, None)


def _assigned(opts: Options, file: Path) -> frozenset[str] | str:
    """The file's top-level variable names, from its .ast export; a string says why not."""
    result = _run(opts, file, _nonce(), {"$st_mode": '"list"'}, export="ast")
    if result.timed_out or result.returncode != 0 or result.exported is None:
        why = "killed at the deadline" if result.timed_out else f"status {result.returncode}"
        return f"set: cannot read the file's variables (.ast export failed: {why})"
    return overrides.assigned_names(result.exported)


def _decl(file: str, detail: str) -> CaseResult:
    return CaseResult(file, None, "error", f"declaration error: {detail}")


def _case_defines(case: str, defines: overrides.Defines) -> dict[str, str]:
    return {"$st_mode": '"run"', "$st_case": openscad.scad_string(case), **dict(defines)}


def run_case(opts: Options, file: Path, shown: str, declared: Declared) -> CaseResult:
    if declared.error:
        return CaseResult(shown, declared.name, "error", declared.error)
    nonce = _nonce()
    result = _run(opts, file, nonce, _case_defines(declared.name, declared.defines))
    res = judge(
        result,
        nonce,
        file=shown,
        case=declared.name,
        fails=declared.fails,
        strict_warnings=opts.strict_warnings,
    )
    if res.geometry is not None and declared.fails is None and res.verdict in ("pass", "fail"):
        _run_geometry(opts, file, declared, res)
    return res


def _stage(opts: Options, file: Path, declared: Declared, stage: str) -> openscad.RunResult:
    defines = {**_case_defines(declared.name, declared.defines), "$st_stage": f'"{stage}"'}
    return _run(opts, file, _nonce(), defines, export="stl")


def _run_geometry(opts: Options, file: Path, declared: Declared, res: CaseResult) -> None:
    """Export the case's geometry stages, measure them, and fold the check into res."""
    reason = geometry.probe(opts.binary, opts.backend)
    if reason is not None:
        res.verdict, res.detail = "unsupported", f"geometry checks need exact STL export: {reason}"
        return
    fields = res.geometry
    assert fields is not None
    pred, name = str(fields[0]), str(fields[1])
    stages: dict[str, geometry.Measures] = {}
    try:
        for stage in geometry.stages_for(pred):
            measures, warnings = geometry.judge_stage(_stage(opts, file, declared, stage), stage)
            stages[stage] = measures
            res.messages += [Message("note", "", f"stage {stage}: {w}") for w in warnings]
        g = geometry.evaluate(fields, stages)
    except geometry.StageError as e:
        res.verdict, res.detail = e.verdict, e.detail
        res.messages += [Message("error", "", line) for line in e.lines]
        return
    res.checks.append(CheckResult(name, pred, g.passed, g.detail, measured=g.measured))
    if res.verdict == "pass" and not g.passed:
        failed = [c for c in res.checks if not c.passed]
        res.verdict, res.detail = "fail", f"{len(failed)} of {len(res.checks)} checks failed"


def stray_geometry(
    opts: Options, file: Path, shown: str, defines: overrides.Defines = (), case: str = ""
) -> CaseResult | None:
    """An error if the file draws geometry outside its cases, which would leak into every stage.

    defines are a set= of the file's geometry cases, named by case: what lies outside the cases
    can depend on the variables a set changes.
    """
    if geometry.probe(opts.binary, opts.backend) is not None:
        return None
    run_defines = {**_case_defines("", defines), "$st_stage": '"ab"'}
    where = f" with the set of case {case!r}" if defines else ""
    try:
        measures, _ = geometry.judge_stage(
            _run(opts, file, _nonce(), run_defines, export="stl"), "none"
        )
    except geometry.StageError as e:
        return CaseResult(
            shown, None, e.verdict, f"rendering with no case selected{where}: {e.detail}"
        )
    if not measures.empty:
        return CaseResult(
            shown,
            None,
            "error",
            f"geometry outside st_case{where} ({measures.triangles} triangles): it would leak "
            "into every geometry check",
        )
    return None


def run_all(
    opts: Options,
    files: list[Path],
    shown: Callable[[Path], str],
    select: Callable[[str], bool] = lambda _id: True,
) -> list[CaseResult]:
    """List every file, then run every selected case, in file then declaration order."""
    with ThreadPoolExecutor(max_workers=max(1, opts.jobs)) as pool:
        listings = list(pool.map(lambda f: list_file(opts, f, shown(f)), files))
        jobs: list[tuple[int, Callable[[], CaseResult]]] = []
        out: list[CaseResult | None] = []
        runs: dict[int, tuple[Path, Declared]] = {}  # index into out -> what was run
        for listing in listings:
            name = shown(listing.file)
            if listing.error is not None:
                if select(name):
                    out.append(listing.error)
                continue
            if listing.implicit is not None:
                if select(name):
                    out.append(listing.implicit)
                continue
            for d in listing.cases:
                if select(f"{name}::{d.name}"):
                    runs[len(out)] = (listing.file, d)
                    jobs.append(
                        (len(out), lambda f=listing.file, n=name, d=d: run_case(opts, f, n, d))
                    )
                    out.append(None)
        for index, result in zip(
            [i for i, _ in jobs], pool.map(lambda job: job[1](), jobs), strict=True
        ):
            out[index] = result
        # One stray-geometry render per file and distinct set among its geometry cases.
        groups: dict[tuple[Path, overrides.Defines], list[tuple[str, CaseResult]]] = {}
        for i, (f, d) in runs.items():
            r = out[i]
            if r is not None and r.geometry is not None:
                groups.setdefault((f, d.defines), []).append((d.name, r))
        strays = pool.map(
            lambda key: stray_geometry(opts, key[0], shown(key[0]), key[1], groups[key][0][0]),
            groups,
        )
        results = [r for r in out if r is not None]
        for key, stray in zip(groups, strays, strict=True):
            if stray is None:
                continue
            for _, r in groups[key]:
                if r.verdict != "unsupported":
                    r.verdict, r.detail = "error", "geometry outside st_case leaked into this check"
            last = max(i for i, r in enumerate(results) if r.file == stray.file)
            results.insert(last + 1, stray)
    return results
