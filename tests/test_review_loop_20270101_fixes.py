"""Regression tests for the 2027-01-01 review findings (process, output, gates, redirects, hook)."""

import contextlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "analyze-project-claims" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import claim_gates as cg  # noqa: E402
import installation_analytics  # noqa: E402
import problem_report  # noqa: E402
import skill_quality_loop  # noqa: E402
from _internal import safe_process  # noqa: E402
from _internal.skill_quality import contract  # noqa: E402

NOW = "2026-11-25T00:00:00+00:00"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _planted_gh(directory: Path) -> Path:
    name = "gh.exe" if os.name == "nt" else "gh"
    planted = directory / name
    planted.write_text("planted", encoding="utf-8")
    if os.name != "nt":
        planted.chmod(planted.stat().st_mode | stat.S_IXUSR)
    return planted


@contextlib.contextmanager
def _inside(directory: Path):
    prior = Path.cwd()
    os.chdir(directory)
    try:
        yield
    finally:
        os.chdir(prior)


class ProblemReportExecutableTests(unittest.TestCase):
    """Finding 1: gh must come from the trusted PATH, never the audited project's directory."""

    def test_command_runner_refuses_gh_planted_in_current_directory(self) -> None:
        with tempfile.TemporaryDirectory(prefix="planted-gh-") as temporary:
            project = Path(temporary)
            _planted_gh(project)
            with _inside(project), mock.patch.dict(os.environ, {"PATH": str(project)}, clear=False), \
                    mock.patch("subprocess.run") as run:
                with self.assertRaises(problem_report.ReportError) as caught:
                    problem_report.CommandRunner().run(["gh", "repo", "view"], timeout=5)
                self.assertEqual(caught.exception.code, "GITHUB_CLI_UNAVAILABLE")
                self.assertIsNone(problem_report._gh_version(("gh",)))
                run.assert_not_called()

    def test_command_runner_uses_resolved_path_without_console_window(self) -> None:
        with tempfile.TemporaryDirectory(prefix="trusted-gh-") as temporary:
            base = Path(temporary)
            project = base / "project"
            trusted = base / "bin"
            project.mkdir()
            trusted.mkdir()
            expected = _planted_gh(trusted)
            completed = subprocess.CompletedProcess([], 0, b"ok", b"")
            with _inside(project), mock.patch.dict(os.environ, {"PATH": str(trusted)}, clear=False), \
                    mock.patch("subprocess.run", return_value=completed) as run:
                problem_report.CommandRunner().run(["gh", "--version"], timeout=5)
            arguments, keywords = run.call_args
            self.assertEqual(Path(arguments[0][0]), expected.resolve())
            self.assertEqual(keywords["creationflags"], NO_WINDOW)


class NoWindowTests(unittest.TestCase):
    """Finding 6: one helper adds CREATE_NO_WINDOW (0 off Windows)."""

    def test_run_hidden_sets_creationflags(self) -> None:
        with mock.patch("subprocess.run") as run:
            safe_process.run_hidden(["x"], check=False)
        self.assertEqual(run.call_args.kwargs["creationflags"], NO_WINDOW)
        self.assertFalse(run.call_args.kwargs["check"])


class Utf8OutputTests(unittest.TestCase):
    """Finding 2: non-ASCII JSON output must not crash on a legacy code page."""

    def test_claim_gates_prints_non_ascii_under_cp950(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gates-utf8-") as temporary:
            base = Path(temporary)
            project = base / "project"
            project.mkdir()
            (project / "m.json").write_text(json.dumps({"name": "Café ✓"}, ensure_ascii=False),
                                            encoding="utf-8")
            claims = {"claims": [{
                "claim_id": "c1", "statement": "x", "role": "result", "coverage": "direct",
                "objective_ids": ["o1"],
                "criteria": [{"check_id": "k", "type": "json_value", "path": "m.json",
                              "pointer": "/name", "op": "==", "value": "x"}],
            }]}
            (base / "claims.json").write_text(json.dumps(claims), encoding="utf-8")
            environment = dict(os.environ, PYTHONIOENCODING="cp950")
            script = str(SCRIPTS / "claim_gates.py")

            def run(*arguments):
                return subprocess.run([sys.executable, "-B", script, *arguments], cwd=base, env=environment,
                                      capture_output=True, check=False, creationflags=NO_WINDOW)

            built = run("build", "--claims", "claims.json", "--output", "gates.json")
            self.assertEqual(built.returncode, 0, built.stderr)
            evaluated = run("evaluate", "--gates", "gates.json", "--project-root", "project", "--exploratory")
            self.assertEqual(evaluated.returncode, 0, evaluated.stderr.decode("utf-8", "replace"))
            receipt = json.loads(evaluated.stdout.decode("utf-8"))
            self.assertEqual(receipt["gates"][0]["checks"][0]["observed"], "Café ✓")


def _claims(*claims):
    return {"claims": list(claims)}


class ClaimGateEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="claim-gates-fix-")
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def spec(self, doc):
        spec, _ = cg.build_spec(doc, claims_path="claims.json", claims_sha256="0" * 64)
        return spec

    def test_non_utf8_evidence_is_inconclusive(self) -> None:
        """Finding 3: unreadable evidence is INCONCLUSIVE, as claim-gates.md says."""
        (self.root / "m.json").write_bytes(b'{"name": "Caf\xe9"}')
        doc = _claims({"claim_id": "c1", "statement": "x", "role": "result", "coverage": "direct",
                       "criteria": [{"check_id": "k", "type": "json_value", "path": "m.json",
                                     "pointer": "/name", "op": "==", "value": "x"}]})
        receipt = cg.evaluate_spec(self.spec(doc), self.root, now=NOW, exploratory=True)
        self.assertEqual(receipt["gates"][0]["outcome"], "INCONCLUSIVE")
        self.assertIn("not UTF-8", receipt["gates"][0]["checks"][0]["reason"])

    def test_unreadable_evidence_is_inconclusive(self) -> None:
        (self.root / "a.txt").write_text("x", encoding="utf-8")
        doc = _claims({"claim_id": "c1", "statement": "x", "role": "result", "coverage": "direct",
                       "criteria": [{"check_id": "k", "type": "sha256", "path": "a.txt", "sha256": "0" * 64}]})
        with mock.patch.object(cg, "_sha256_file", side_effect=PermissionError(13, "denied")):
            receipt = cg.evaluate_spec(self.spec(doc), self.root, now=NOW, exploratory=True)
        self.assertEqual(receipt["gates"][0]["outcome"], "INCONCLUSIVE")
        self.assertEqual(receipt["gates"][0]["checks"][0]["reason"], "evidence file is unreadable")

    def test_oversized_integer_and_deep_nesting_are_inconclusive(self) -> None:
        """Pass 3: ValueError (digit limit) and RecursionError never escape as tracebacks."""
        (self.root / "big.json").write_text('{"name": ' + "9" * 5000 + "}", encoding="utf-8")
        (self.root / "deep.json").write_text("[" * 200000 + "]" * 200000, encoding="utf-8")
        for name in ("big.json", "deep.json"):
            with self.subTest(evidence=name):
                doc = _claims({"claim_id": "c1", "statement": "x", "role": "result", "coverage": "direct",
                               "criteria": [{"check_id": "k", "type": "json_value", "path": name,
                                             "pointer": "/name", "op": "==", "value": "x"}]})
                receipt = cg.evaluate_spec(self.spec(doc), self.root, now=NOW, exploratory=True)
                self.assertEqual(receipt["gates"][0]["outcome"], "INCONCLUSIVE")
                self.assertIn("not valid JSON", receipt["gates"][0]["checks"][0]["reason"])

    def test_blocked_gate_surfaces_its_own_failed_checks(self) -> None:
        """Finding 11: a direct falsifier behind a blocked prerequisite stays visible."""
        doc = _claims(
            {"claim_id": "p1", "statement": "prereq", "role": "execution_prerequisite", "coverage": "direct",
             "criteria": [{"check_id": "present", "type": "file_exists", "path": "missing.txt"}]},
            {"claim_id": "c2", "statement": "result", "role": "result", "coverage": "direct",
             "depends_on": ["p1"],
             "criteria": [{"check_id": "present", "type": "file_exists", "path": "also-missing.txt"}]},
        )
        gates = {g["gate_id"]: g for g in
                 cg.evaluate_spec(self.spec(doc), self.root, now=NOW, exploratory=True)["gates"]}
        blocked = gates["gate:c2"]
        self.assertEqual(blocked["outcome"], "BLOCKED")
        self.assertEqual(blocked["checks_outcome"], "FAIL")
        self.assertIsNone(blocked["claim_suggestion"]["suggested_status"])
        self.assertIn("checks_outcome FAIL", blocked["claim_suggestion"]["reason"])


class _Recorder(BaseHTTPRequestHandler):
    seen: list = []

    def _record(self) -> None:
        type(self).seen.append((self.command, self.path, self.headers.get("Authorization")))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")

    do_GET = do_POST = _record

    def log_message(self, *args) -> None:  # silence test output
        return


class _Redirector(BaseHTTPRequestHandler):
    target = ""

    def _redirect(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        self.send_response(302)
        self.send_header("Location", type(self).target + self.path)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST = _redirect

    def log_message(self, *args) -> None:
        return


class RedirectRefusalTests(unittest.TestCase):
    """Finding 7: a bearer token is never resent to a redirect target."""

    def setUp(self) -> None:
        _Recorder.seen = []
        self.sink = HTTPServer(("127.0.0.1", 0), _Recorder)
        _Redirector.target = f"http://127.0.0.1:{self.sink.server_address[1]}"
        self.source = HTTPServer(("127.0.0.1", 0), _Redirector)
        self.threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in (self.sink, self.source)]
        for thread in self.threads:
            thread.start()
        self.endpoint = f"http://127.0.0.1:{self.source.server_address[1]}"

    def tearDown(self) -> None:
        for server in (self.sink, self.source):
            server.shutdown()
            server.server_close()

    def test_analytics_transport_refuses_redirect(self) -> None:
        transport = installation_analytics.ApiTransport(self.endpoint + "/v1/analytics/events", token="t" * 32)
        with self.assertRaises(installation_analytics.AnalyticsError):
            transport._post(transport.endpoint, {"event_id": "x"})
        self.assertEqual(_Recorder.seen, [])

    def test_problem_report_transport_refuses_redirect(self) -> None:
        transport = problem_report.ApiTransport(self.endpoint + "/v1/reports", token="t" * 32)
        with self.assertRaises(problem_report.ReportError):
            transport._request("GET", self.endpoint + "/v1/reports/abc")
        self.assertEqual(_Recorder.seen, [])


class HookLockTests(unittest.TestCase):
    """Finding 9: a busy store makes the Stop hook a quick no-op, inside its 5 s budget."""

    def test_hook_stop_fails_soft_when_store_is_locked(self) -> None:
        now = datetime.now(timezone.utc).replace(microsecond=0)
        receipt = contract.create_receipt(
            owner="Ian-Tseng", repository="example-producer", skill="example-producer", version="1.2.3",
            package_digest_sha256="a" * 64, outcome="completed_with_limitations",
            quality_signal="claim_evidence_gap", requested_action="analyze_quality",
            created_at=now, expires_at=now + timedelta(hours=1),
        )
        event = json.dumps({
            "hook_event_name": "Stop", "session_id": "s", "turn_id": "t", "stop_hook_active": False,
            "last_assistant_message": "done\n" + contract.format_marker(receipt),
        }).encode("utf-8")
        with tempfile.TemporaryDirectory(prefix="hook-lock-") as directory:
            holder = skill_quality_loop.QualityStore(Path(directory))
            stdout, stderr = io.StringIO(), io.StringIO()
            with holder._lock():
                started = time.monotonic()
                with mock.patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(event))), \
                        contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    code = skill_quality_loop.main(["--format", "json", "--state-dir", directory, "hook-stop"])
                elapsed = time.monotonic() - started
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.getvalue()), {})
        self.assertEqual(stderr.getvalue(), "")
        self.assertLess(elapsed, 4.0)
        self.assertGreaterEqual(elapsed, skill_quality_loop.HOOK_LOCK_TIMEOUT_SECONDS * 0.9, "the hook waited for the lock")
        self.assertLessEqual(skill_quality_loop.HOOK_LOCK_TIMEOUT_SECONDS, 3.0)

    def _hook_with_failure(self, failure: BaseException):
        event = json.dumps({"hook_event_name": "Stop"}).encode("utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory(prefix="hook-error-") as directory, \
                mock.patch.object(skill_quality_loop.QualityStore, "handle_stop_event", side_effect=failure), \
                mock.patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(event))), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = skill_quality_loop.main(["--format", "json", "--state-dir", directory, "hook-stop"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.getvalue()), {})
        return stderr.getvalue()

    def test_hook_stop_reports_other_store_errors_on_stderr(self) -> None:
        unsafe = self._hook_with_failure(contract.QualityError("QUALITY_STATE_UNSAFE", "private detail"))
        self.assertEqual(unsafe, "skill_quality_loop hook-stop: QUALITY_STATE_UNSAFE\n")
        io_error = self._hook_with_failure(PermissionError(13, "denied", "C:/private/path"))
        self.assertEqual(io_error, "skill_quality_loop hook-stop: QUALITY_STATE_IO_ERROR\n")

    def test_hook_stop_busy_store_stays_silent(self) -> None:
        self.assertEqual(self._hook_with_failure(contract.QualityError("QUALITY_STATE_BUSY", "busy")), "")


def _fresh_python(code_or_script, *arguments, cwd):
    """Run Python in a new process with no inherited sys.path changes."""

    environment = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME"}}
    command = [sys.executable, "-B"]
    command += [str(code_or_script)] if isinstance(code_or_script, Path) else ["-c", code_or_script]
    return subprocess.run([*command, *arguments], cwd=cwd, env=environment, capture_output=True, text=True,
                          check=False, creationflags=NO_WINDOW, timeout=120)


class FilePathLoadingTests(unittest.TestCase):
    """Pass-2 regression: scripts loaded by file path must import their own _internal package."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="neutral-cwd-")
        self.cwd = self.temp.name

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_services_start_from_a_neutral_directory(self) -> None:
        for service in ("reporting_service", "analytics_service"):
            with self.subTest(service=service):
                result = _fresh_python(ROOT / service / "server.py", "--help", cwd=self.cwd)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_scripts_load_by_spec_from_file_location(self) -> None:
        for name in ("problem_report.py", "installation_analytics.py"):
            with self.subTest(script=name):
                code = (
                    "import importlib.util, sys\n"
                    f"spec = importlib.util.spec_from_file_location('probe', {str(SCRIPTS / name)!r})\n"
                    "module = importlib.util.module_from_spec(spec)\n"
                    "sys.modules['probe'] = module\n"
                    "spec.loader.exec_module(module)\n"
                )
                result = _fresh_python(code, cwd=self.cwd)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_stdlib_only_scripts_still_run_isolated(self) -> None:
        """Pass 3: with -I the script folder is not importable; the UTF-8 fallback must keep them working."""
        environment = dict(os.environ, PYTHONIOENCODING="cp950")
        environment.pop("PYTHONPATH", None)
        for name in ("claim_gates.py", "lifecycle_receipt.py"):
            with self.subTest(script=name):
                result = subprocess.run([sys.executable, "-B", "-I", str(SCRIPTS / name), "--help"],
                                        cwd=self.cwd, env=environment, capture_output=True, check=False,
                                        creationflags=NO_WINDOW, timeout=120)
                self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        base = Path(self.cwd)
        (base / "project").mkdir()
        (base / "project" / "m.json").write_text(json.dumps({"name": "Café ✓"}, ensure_ascii=False),
                                                 encoding="utf-8")
        claims = {"claims": [{"claim_id": "c1", "statement": "x", "role": "result", "coverage": "direct",
                              "criteria": [{"check_id": "k", "type": "json_value", "path": "m.json",
                                            "pointer": "/name", "op": "==", "value": "x"}]}]}
        (base / "claims.json").write_text(json.dumps(claims), encoding="utf-8")
        script = str(SCRIPTS / "claim_gates.py")
        for arguments in (("build", "--claims", "claims.json", "--output", "gates.json"),
                          ("evaluate", "--gates", "gates.json", "--project-root", "project", "--exploratory")):
            result = subprocess.run([sys.executable, "-B", "-I", script, *arguments], cwd=base, env=environment,
                                    capture_output=True, check=False, creationflags=NO_WINDOW, timeout=120)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        self.assertEqual(json.loads(result.stdout.decode("utf-8"))["gates"][0]["checks"][0]["observed"],
                         "Café ✓")

    def test_maintainer_intake_loads_problem_report_contract(self) -> None:
        code = (
            "import sys\n"
            "from pathlib import Path\n"
            f"sys.path.insert(0, {str(ROOT)!r})\n"
            "from maintainer_service.intake import _load_contract\n"
            f"module = _load_contract(Path({str(ROOT)!r}))\n"
            "assert hasattr(module, 'github_body')\n"
        )
        result = _fresh_python(code, cwd=self.cwd)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
