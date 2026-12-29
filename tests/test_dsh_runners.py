# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The DSH adapters that ship with nanolize (nanolize.runners.dsh_*)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import nanolize
from nanolize import confinement, execution, pair
from nanolize.runners import _dsh_session as session
from nanolize.runners import dsh_author, dsh_controller, dsh_role

SRC = str(Path(nanolize.__file__).resolve().parents[1])

DSH_STUB = r'''#!%s
import json, os, re, sys
from pathlib import Path
here = Path(__file__).resolve().parent
plan = json.loads((here / "plan.json").read_text())
counter = here / "count"
number = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(number))
step = plan[min(number, len(plan)) - 1]
prompt = sys.stdin.read()
patch = sys.argv[sys.argv.index("--patch") + 1] if "--patch" in sys.argv else None
schema = re.search(r"JSON schema in the file (\S+) to the file (\S+) \(create it", prompt)
with (here / "calls.jsonl").open("a") as stream:
    stream.write(json.dumps({
        "argv": sys.argv[1:], "cwd": os.getcwd(), "prompt": prompt,
        "env_dsh_home": os.environ.get("DSH_HOME"),
        "env_home": os.environ.get("HOME"),
        "env_key": os.environ.get("DEEPSEEK_API_KEY"),
        "patch": Path(patch).read_text() if patch and Path(patch).is_file() else None,
        "schema": Path(schema.group(1)).read_text() if schema else None,
    }) + "\n")
for line in step.get("events", []):
    print(line if isinstance(line, str) else json.dumps(line), flush=True)
if "answer" in step and schema:
    Path(schema.group(2)).write_text(step["answer"] if isinstance(step["answer"], str) else json.dumps(step["answer"]))
sys.exit(step.get("exit", 0))
''' % sys.executable

BWRAP_STUB = r'''#!%s
import json, os, sys
from pathlib import Path
arguments, here = sys.argv[1:], Path(__file__).resolve().parent
if arguments == ["--version"]:
    raise SystemExit(0)
takes = {"--ro-bind": 2, "--bind": 2, "--dev": 1, "--dev-bind": 2, "--proc": 1, "--tmpfs": 1, "--remount-ro": 1,
         "--unshare-pid": 0, "--unshare-ipc": 0, "--chdir": 1, "--die-with-parent": 0}
at = 0
while at < len(arguments) and arguments[at] in takes:
    at += 1 + takes[arguments[at]]
if arguments[at + 1:] == ["--version"]:
    raise SystemExit(0)
with (here / "bwrap.jsonl").open("a") as stream:
    stream.write(json.dumps(arguments) + "\n")
os.execvp(arguments[at], arguments[at:])
''' % sys.executable


def _step_end(inp=100, out=20, cache_read=10, cache_write=5, turn=1, step=1, usage=True):
    event = {"type": "status", "phase": "step_end", "turn": turn, "step": step}
    if usage:
        event["usage"] = {"inputTokens": inp, "outputTokens": out, "cacheReadTokens": cache_read,
                          "cacheWriteTokens": cache_write, "totalTokens": inp + out + cache_read + cache_write}
    return event


def _final(text, reason="completed", error=None, session_id="session-1"):
    if error is not None:
        why = {"kind": "error", "error": {"code": error[0], "message": error[1]}}
    else:
        why = {"kind": reason}
    return {"type": "final", "sessionId": session_id, "reason": why, "text": text}


def _tool_call(call_id, tool, **arguments):
    return {"type": "tool_call", "callId": call_id, "tool": tool, "input": arguments}


def _tool_result(call_id, result, status="completed", **extra):
    return {"type": "tool_result", "callId": call_id, "status": status, "result": result, **extra}


def _make_stub_bin(root: Path):
    bindir = root / "bin"
    bindir.mkdir()
    for name, body in (("dsh", DSH_STUB), ("bwrap", BWRAP_STUB)):
        p = bindir / name
        p.write_text(body, encoding="utf-8")
        p.chmod(0o755)
    return bindir


def _run_adapter(module_name, args, *, cwd, env):
    cmd = [sys.executable, "-P", "-c",
           f"import sys; sys.path.insert(0, {SRC!r}); from nanolize.runners import {module_name} as m; raise SystemExit(m.main(sys.argv[1:]))",
           *args]
    return subprocess.run(cmd, cwd=str(cwd), env=env, input="Task instructions\n",
                          text=True, capture_output=True, timeout=30)


class DshSessionConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="nanolize-dsh-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def _load(self, value, adapter="author"):
        cfg = self.root / "dsh.json"
        cfg.write_text(json.dumps(value))
        return session.load(cfg, adapter)

    def test_load_defaults_and_validation(self):
        loaded = self._load({"model": "deepseek-v4-pro", "effort": "low"})
        self.assertEqual(loaded["model"], "deepseek-v4-pro")
        self.assertEqual(loaded["effort"], "low")
        self.assertEqual(loaded["sandbox"], "bwrap")
        self.assertEqual(loaded["author"]["tools"], "bash,read,edit,write")
        self.assertEqual(loaded["controller"]["tools"], "bash,read")
        self.assertEqual(loaded["role"]["tools"], "bash,read,write")

        self.assertIsNone(self._load({})["model"])
        self.assertEqual(self._load({})["effort"], "high")

        with self.assertRaisesRegex(session.Refused, "provider requires model"):
            self._load({"provider": "deepseek-official"})
        with self.assertRaisesRegex(session.Refused, "author.tools"):
            self._load({"author": {"tools": "bash,subagent"}})
        with self.assertRaisesRegex(session.Refused, "grep and glob"):
            self._load({"author": {"tools": "bash,grep"}})
        with self.assertRaisesRegex(session.Refused, "effort"):
            self._load({"effort": "turbo"})
        with self.assertRaisesRegex(session.Refused, "permission_mode"):
            self._load({"permission_mode": "bypass"})
        forced = self._load({"sandbox": "none", "permission_mode": "danger-full-access"}, "author")
        self.assertEqual(session.permission(forced), "danger-full-access")

    def test_command_overlay_disables_context_delegation_and_keeps_tools(self):
        loaded = self._load({"model": "deepseek-v4-pro", "provider": "deepseek-official", "effort": "low",
                             "sandbox": "none"}, "author")
        found = {"dsh": "/usr/local/bin/dsh", "bwrap": "/usr/bin/bwrap"}
        cmd = session.command(loaded, "bash,read,edit,write", found)
        self.assertEqual(cmd[:3], ["/usr/local/bin/dsh", "--profile", "headless"])
        self.assertIn("--patch", cmd)
        self.assertIn("--json", cmd)
        self.assertEqual(cmd[cmd.index("--permission-mode") + 1], "workspace-write")
        self.assertEqual(cmd[cmd.index("--approval-policy") + 1], "never")
        self.assertEqual(cmd[-1], "-")
        self.assertNotIn("--add-dir", cmd)
        overlay = Path(cmd[cmd.index("--patch") + 1]).read_text(encoding="utf-8")
        for row in ("agent-instructions", "skill-filesystem", "tool-skill", "subagent", "tool-subagent",
                    "agent-team", "ptc-runtime", "tool-jobs", "tool-web", "mcp-resources", "plan-mode",
                    "tool-goal", "tool-todo", "session-title", "auxiliary-model"):
            self.assertIn("- id: " + row + "\n  disabled: true", overlay)
        self.assertIn("- id: agent-default-model\n  config:\n    provider: \"deepseek-official\"\n"
                      "    model: \"deepseek-v4-pro\"\n    reasoningEffort: \"low\"", overlay)
        self.assertIn("    read: true\n    readImage: false\n    write: true\n    edit: true\n    applyPatch: false",
                      overlay)
        self.assertIn("- id: tool-bash\n  config:\n    enableRunInBackground: false\n    promoteOnTimeout: false",
                      overlay)
        self.assertIn("- id: tool-fs-search\n  disabled: true", overlay)

        controller = self._load({"model": "deepseek-flash", "sandbox": "none"}, "controller")
        cmd = session.command(controller, "bash,read", found, writable=False)
        overlay = Path(cmd[cmd.index("--patch") + 1]).read_text(encoding="utf-8")
        self.assertEqual(cmd[cmd.index("--permission-mode") + 1], "read-only")
        self.assertIn("    read: true\n    readImage: false\n    write: false\n    edit: false\n    applyPatch: false",
                      overlay)

        handoff = self.root / "handoff"
        handoff.mkdir()
        role = self._load({"sandbox": "none", "role": {"tools": "bash,read,write,grep,glob"}}, "role")
        cmd = session.command(role, role["role"]["tools"], found, handoff=handoff)
        self.assertEqual(cmd[cmd.index("--add-dir") + 1], str(handoff))
        overlay = Path(cmd[cmd.index("--patch") + 1]).read_text(encoding="utf-8")
        self.assertNotIn("- id: tool-fs-search\n  disabled: true", overlay)

    def test_permission_mode_uses_outer_sandbox_when_bubblewrap_runs(self):
        sandboxed = self._load({"model": "deepseek-flash", "sandbox": "bwrap"}, "author")
        found = {"dsh": "/usr/local/bin/dsh", "bwrap": "/usr/bin/bwrap"}
        self.assertEqual(session.permission(sandboxed), "danger-full-access")
        self.assertEqual(session.permission(sandboxed, writable=False), "danger-full-access")
        handoff = self.root / "handoff"
        handoff.mkdir()
        cmd = session.command(sandboxed, "bash,read,edit,write", found, handoff=handoff)
        self.assertEqual(cmd[cmd.index("--permission-mode") + 1], "danger-full-access")
        self.assertNotIn("--add-dir", cmd)

    def test_environment_replaces_the_accounts_dsh_home(self):
        loaded = self._load({"sandbox": "none"}, "author")
        workspace = self.root / "work"
        workspace.mkdir()
        with mock.patch.dict(os.environ, {"DSH_HOME": "/home/someone/.dsh", "DEEPSEEK_API_KEY": "sk-test"}):
            made = session.environment(loaded, "author", workspace)
        self.assertNotEqual(made["DSH_HOME"], "/home/someone/.dsh")
        self.assertTrue(made["DSH_HOME"].endswith(".dsh"))
        self.assertEqual(made["DEEPSEEK_API_KEY"], "sk-test")
        self.assertTrue(Path(made["DSH_HOME"]).is_dir())

    def test_api_key_file_gives_the_session_its_key_without_an_ambient_one(self):
        keyfile = self.root / "deepseek.key"
        keyfile.write_text("sk-from-file\nsecond line ignored\n", encoding="utf-8")
        loaded = self._load({"sandbox": "none", "api_key_file": str(keyfile)}, "author")
        workspace = self.root / "work"
        workspace.mkdir()
        with mock.patch.dict(os.environ, {"DSH_HOME": "/home/someone/.dsh"}):
            os.environ.pop("DEEPSEEK_API_KEY", None)
            made = session.environment(loaded, "author", workspace)
        self.assertEqual(made["DEEPSEEK_API_KEY"], "sk-from-file")
        with self.assertRaisesRegex(session.Refused, "api_key_file must be an absolute path"):
            self._load({"api_key_file": "relative.key"})
        missing = self._load({"sandbox": "none", "api_key_file": str(self.root / "absent.key")}, "author")
        with self.assertRaisesRegex(session.Refused, "api_key_file cannot be read"):
            session.environment(missing, "author", workspace)
        empty = self.root / "empty.key"
        empty.write_text("\n", encoding="utf-8")
        blank = self._load({"sandbox": "none", "api_key_file": str(empty)}, "author")
        with self.assertRaisesRegex(session.Refused, "api_key_file holds no key"):
            session.environment(blank, "author", workspace)

    def test_read_parses_usage_commands_tools_references_and_errors(self):
        log = self.root / "events.jsonl"
        events = [
            {"type": "session", "sessionId": "session-1", "cwd": str(self.root)},
            {"type": "status", "phase": "turn_start", "turn": 1},
            _tool_call("c1", "bash", command="cat .nanolize-rewrite/reference/pkg/a.py && false", description="x"),
            _tool_result("c1", "out\n[exit code: 2]"),
            _tool_call("c2", "read", file_path=".nanolize-rewrite/reference/pkg/b.py"),
            _tool_result("c2", "ok"),
            _tool_call("c3", "write", file_path="pkg/c.py", content="x"),
            _tool_result("c3", "failed", status="error", error={"name": "FsError", "code": "FS_IO_ERROR"}),
            _step_end(inp=50, out=10, cache_read=20, cache_write=5),
            _final("done"),
        ]
        log.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
        parsed = session.read(log, lent=["pkg/a.py", "pkg/b.py", "pkg/c.py"])
        self.assertTrue(parsed["from_result"])
        self.assertTrue(parsed["whole"])
        self.assertTrue(session.finished(0, parsed["result"]))
        self.assertEqual(parsed["result"]["result"], "done")
        self.assertEqual(parsed["result"]["num_turns"], 1)
        self.assertEqual(parsed["counts"], {"input": 50, "output": 10, "cache_read": 20, "cache_creation": 5})
        self.assertEqual(parsed["opened"], {"pkg/a.py", "pkg/b.py"})
        self.assertEqual(len(parsed["commands"]), 1)
        self.assertEqual(parsed["commands"][0]["exit_code"], 2)
        self.assertEqual(len(parsed["calls"]), 3)
        self.assertEqual(parsed["calls"][1], {"type": "nanolize.tool", "schema_version": 1, "tool": "read", "ok": True})
        self.assertEqual(parsed["calls"][2], {"type": "nanolize.tool", "schema_version": 1, "tool": "write", "ok": False})

        # A failed turn ends with a final event and an error reason; an omitted step usage is not whole.
        err_log = self.root / "err.jsonl"
        err_events = [
            {"type": "status", "phase": "turn_start", "turn": 1},
            _step_end(usage=False),
            {"type": "status", "phase": "turn_end", "turn": 1,
             "reason": {"kind": "error", "error": {"code": "AUTH", "message": "401 authentication_error"}}},
            _final("", error=("AUTH", "401 authentication_error")),
        ]
        err_log.write_text("\n".join(json.dumps(e) for e in err_events) + "\n", encoding="utf-8")
        parsed = session.read(err_log)
        self.assertTrue(parsed["from_result"])
        self.assertFalse(parsed["whole"])
        self.assertFalse(session.finished(0, parsed["result"]))
        self.assertTrue(parsed["result"]["is_error"])
        self.assertIn("AUTH: 401 authentication_error", parsed["result"]["result"])
        self.assertIn("AUTH: 401 authentication_error", parsed["said"])

        # A runner failure before any turn prints an error event and a diagnostic line, no final.
        crash_log = self.root / "crash.jsonl"
        crash_log.write_text(
            json.dumps({"type": "error", "message": "unknown option '--permission-mode'"}) + "\n"
            + "dsh: unknown option '--permission-mode'\n", encoding="utf-8")
        parsed = session.read(crash_log)
        self.assertFalse(parsed["from_result"])
        self.assertIsNone(parsed["result"])
        self.assertIn("unknown option '--permission-mode'", parsed["said"])
        self.assertFalse(session.finished(1, parsed["result"]))


class DshAdapterIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="nanolize-dsh-e2e-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bindir = _make_stub_bin(self.root)
        self.workspace = self.root / "work"
        self.workspace.mkdir()
        self.record_dir = self.root / "records"
        self.settings = self.root / "dsh-runners.json"
        self.settings.write_text(json.dumps({
            "model": "deepseek-v4-pro",
            "effort": "low",
            "sandbox": "none",
            "record_dir": str(self.record_dir),
            "author": {"attempts": 1},
        }))
        self.env = {
            **os.environ,
            "PATH": str(self.bindir) + os.pathsep + os.environ.get("PATH", ""),
            "DEEPSEEK_API_KEY": "sk-test",
        }

    def _calls(self):
        lines = (self.bindir / "calls.jsonl").read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def test_dsh_author_emits_usage_and_opened_references(self):
        ref_dir = self.workspace / ".nanolize-rewrite"
        ref_dir.mkdir()
        (ref_dir / "reference.json").write_text(json.dumps({"files": ["pkg/core.py"]}))
        (self.bindir / "plan.json").write_text(json.dumps([{
            "exit": 0,
            "events": [
                {"type": "session", "sessionId": "session-a", "cwd": str(self.workspace)},
                _tool_call("r1", "read", file_path=".nanolize-rewrite/reference/pkg/core.py"),
                _tool_result("r1", "x"),
                _step_end(inp=100, out=25, cache_read=10, cache_write=5),
                _final("implemented"),
            ],
        }]))
        proc = _run_adapter("dsh_author", ["--settings", str(self.settings)], cwd=self.workspace, env=self.env)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        events = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        by_type = {ev["type"]: ev for ev in events}
        self.assertEqual(by_type["nanolize.usage"]["usage"]["input_tokens"], 115)
        self.assertEqual(by_type["nanolize.usage"]["usage"]["output_tokens"], 25)
        self.assertEqual(by_type["nanolize.reference"]["opened"], 1)
        call = self._calls()[0]
        self.assertEqual(call["argv"][:2], ["--profile", "headless"])
        self.assertIn("--json", call["argv"])
        self.assertEqual(call["argv"][-1], "-")
        self.assertEqual(call["cwd"], os.path.realpath(self.workspace))
        self.assertEqual(call["env_key"], "sk-test")
        self.assertNotEqual(call["env_dsh_home"], str(Path.home() / ".dsh"))
        self.assertIn("- id: agent-instructions\n  disabled: true", call["patch"])
        self.assertIn("Task instructions", call["prompt"])

    def test_dsh_controller_retries_malformed_and_saves_json_answer(self):
        schema_path = self.root / "schema.json"
        result_path = self.root / "result.json"
        schema_path.write_text(json.dumps({
            "type": "object", "required": ["calls"],
            "properties": {"calls": {"type": "array"}},
        }))
        (self.bindir / "plan.json").write_text(json.dumps([
            {"exit": 0, "events": [_step_end(), _final("not json")]},
            {"exit": 0, "events": [_step_end(), _final('{"calls": []}')]},
        ]))
        proc = _run_adapter("dsh_controller", ["--settings", str(self.settings), str(result_path), str(schema_path)],
                            cwd=self.workspace, env=self.env)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertEqual(json.loads(result_path.read_text()), {"calls": []})
        self.assertEqual(len(self._calls()), 2)

    def test_dsh_role_writes_handoff_answer_and_emits_commands_and_usage(self):
        schema_path = self.root / "role-schema.json"
        result_path = self.root / "role-result.json"
        schema_path.write_text(json.dumps({"type": "object", "required": ["status"]}))
        (self.bindir / "plan.json").write_text(json.dumps([{
            "exit": 0,
            "answer": {"status": "ok"},
            "events": [
                {"type": "session", "sessionId": "session-r", "cwd": str(self.workspace)},
                _tool_call("b1", "bash", command="echo check", description="echo"),
                _tool_result("b1", "check\n[exit code: 0]"),
                _step_end(inp=40, out=8, cache_read=0, cache_write=0),
                _final("wrote answer"),
            ],
        }]))
        proc = _run_adapter("dsh_role", ["--settings", str(self.settings), str(result_path), str(schema_path)],
                            cwd=self.workspace, env=self.env)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertEqual(json.loads(result_path.read_text()), {"status": "ok"})
        events = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        types = [ev["type"] for ev in events]
        self.assertIn("nanolize.command", types)
        self.assertIn("nanolize.usage", types)
        call = self._calls()[0]
        self.assertIn("--add-dir", call["argv"])
        handoff = call["argv"][call["argv"].index("--add-dir") + 1]
        self.assertTrue(Path(handoff).name.startswith("answer-"))

    def test_missing_credential_fails_like_a_runner_that_could_not_run(self):
        (self.bindir / "plan.json").write_text(json.dumps([{
            "exit": 1,
            "events": [
                {"type": "status", "phase": "turn_start", "turn": 1},
                {"type": "status", "phase": "turn_end", "turn": 1,
                 "reason": {"kind": "error", "error": {"code": "MISSING_CREDENTIAL", "message": "no API key"}}},
                _final("", error=("MISSING_CREDENTIAL", "no API key")),
                "dsh: MISSING_CREDENTIAL: no API key",
            ],
        }]))
        proc = _run_adapter("dsh_author", ["--settings", str(self.settings)], cwd=self.workspace, env=self.env)
        self.assertEqual(proc.returncode, 1, proc.stderr + proc.stdout)
        events = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        errors = [ev for ev in events if ev["type"] == "error"]
        self.assertTrue(errors)
        self.assertIn("MISSING_CREDENTIAL", errors[0]["message"])
        results = [ev for ev in events if ev["type"] == "result"]
        self.assertTrue(results and results[0]["is_error"])

    def test_branch_pair_and_confinement_recognize_dsh(self):
        jid = "b" * 32
        self.assertEqual(execution.job_branch([sys.executable, "-P", "-m", "nanolize.runners.dsh_author",
                                               "--settings", str(self.settings)], jid),
                         "dsh/nanolize-" + jid)
        sandboxed_cfg = self.root / "dsh-bwrap.json"
        sandboxed_cfg.write_text(json.dumps({"sandbox": "bwrap"}))
        self.assertTrue(pair._adapter_isolates([sys.executable, "-P", "-m", "nanolize.runners.dsh_author",
                                                "--settings", str(sandboxed_cfg)]))
        self.assertFalse(pair._adapter_isolates([sys.executable, "-P", "-m", "nanolize.runners.dsh_author",
                                                 "--settings", str(self.settings)]))
        self.assertIn("DSH_HOME", confinement.OUTSIDE)
        fake_home = self.root / "home"
        (fake_home / ".dsh").mkdir(parents=True)
        with mock.patch.dict(os.environ, {"HOME": str(fake_home)}):
            self.assertIn(confinement.real(fake_home / ".dsh"), confinement.kept_back())


TARGET_DSH = "0.4.0-rc.1"  # the DSH release the generated overlay and event reader are checked against
DSH_BIN_ENV = "NANOLIZE_DSH_BIN"  # an isolated executable dsh of TARGET_DSH; the real-dsh tests skip without it


def _mock_messages(script):
    """A local Messages-compatible server: replies one scripted SSE turn per request, in order."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def do_POST(self):
            size = int(self.headers.get("content-length", "0"))
            body = json.loads(self.rfile.read(size).decode("utf-8"))
            seen.append({"path": self.path, "headers": dict(self.headers), "body": body})
            reply = script.pop(0)
            payload = "".join("data: " + json.dumps(event) + "\n\n" for event in reply).encode("utf-8")
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.send_header("content-length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, seen


def _sse_message_start(model, inp, cache_read=0, cache_write=0):
    return {"type": "message_start", "message": {"id": "msg", "model": model, "usage": {
        "input_tokens": inp, "cache_read_input_tokens": cache_read, "cache_creation_input_tokens": cache_write,
        "output_tokens": 0}}}


def _sse_text(text, out=7):
    return [
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": out}},
        {"type": "message_stop"},
    ]


def _sse_tool_use(call_id, name, arguments, out=12):
    return [
        {"type": "content_block_start", "index": 0, "content_block": {"type": "tool_use", "id": call_id, "name": name, "input": {}}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "input_json_delta", "partial_json": json.dumps(arguments)}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "tool_use"}, "usage": {"output_tokens": out}},
        {"type": "message_stop"},
    ]


class DshTargetVersionIntegrationTests(unittest.TestCase):
    """Real headless dsh of TARGET_DSH against the adapter's own overlay, permission mode and event reader.

    Skipped unless NANOLIZE_DSH_BIN names an isolated executable dsh of TARGET_DSH (install one with
    ``npm install --prefix <dir> @deepseek-ai/dsh@0.4.0-rc.1`` and point NANOLIZE_DSH_BIN at a wrapper
    that runs it with Node ^24.22.3 || >=26.13.1). No model credentials are needed: the Messages route
    points at a local mock server.
    """

    @classmethod
    def setUpClass(cls):
        binary = os.environ.get(DSH_BIN_ENV)
        if not binary or not os.access(binary, os.X_OK):
            raise unittest.SkipTest("set " + DSH_BIN_ENV + " to an isolated dsh " + TARGET_DSH + " executable")
        home = tempfile.mkdtemp(prefix="nanolize-dsh-version-")
        try:
            got = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=60,
                                 env={**os.environ, "DSH_HOME": home})
        finally:
            shutil.rmtree(home, ignore_errors=True)
        version = (got.stdout or got.stderr).strip()
        if version != TARGET_DSH:
            raise unittest.SkipTest("dsh " + version + " is not the target release " + TARGET_DSH)
        cls.dsh = Path(binary).resolve()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="nanolize-dsh-real-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bindir = self.root / "bin"
        self.bindir.mkdir()
        os.symlink(self.dsh, self.bindir / "dsh")
        self.workspace = self.root / "work"
        self.workspace.mkdir()
        self.settings_path = self.root / "dsh.json"
        self.env = {**os.environ, "PATH": str(self.bindir) + os.pathsep + os.environ.get("PATH", "")}
        for name in ("DEEPSEEK_API_KEY", "DSH_HOME", "DSH_PERMISSION_MODE"):
            self.env.pop(name, None)

    def _settings(self, value, adapter="author"):
        self.settings_path.write_text(json.dumps(value), encoding="utf-8")
        return session.load(self.settings_path, adapter)

    def test_real_dsh_runs_the_overlay_tool_loop_and_reports_usage_and_exit_code(self):
        (self.workspace / "AGENTS.md").write_text("NANOLIZE-AGENTS-MARKER: never loaded into a session\n", encoding="utf-8")
        server, seen = _mock_messages([
            [_sse_message_start("deepseek-flash", 100, 40, 5), *_sse_tool_use(
                "toolu_1", "bash", {"description": "Print hi and fail", "command": "printf 'hi\\n'; exit 3"})],
            [_sse_message_start("deepseek-flash", 180, 0, 0), *_sse_text("all done", 7)],
        ])
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        settings = self._settings({"model": "deepseek-flash", "effort": "low", "sandbox": "none",
                                   "permission_mode": "danger-full-access", "record_dir": str(self.root / "rec")},
                                  "author")
        with mock.patch.dict(os.environ, {"PATH": self.env["PATH"], "DSH_HOME": str(self.root / "account-dsh")}):
            found = session.programs(settings)
            self.assertEqual(found["dsh"], str(self.bindir / "dsh"))
            command = session.command(settings, "bash,read,edit,write", found)
            overlay = Path(command[command.index("--patch") + 1])
            # The local Messages route stands in for the provider; every other row is the adapter's own overlay.
            overlay.write_text(overlay.read_text(encoding="utf-8")
                               + "- id: llm-deepseek\n  config:\n    baseURL: "
                               + json.dumps(f"http://127.0.0.1:{server.server_address[1]}") + "\n",
                               encoding="utf-8")
            environment = session.environment(settings, "author", self.workspace)
            environment["PATH"] = self.env["PATH"]
            environment["DEEPSEEK_API_KEY"] = "sk-mock"
            log = self.root / "events.jsonl"
            code, stopped = session.run(command, self.workspace, "Do the thing\n", log, 90, grace=10, env=environment)
        self.assertEqual((code, stopped), (0, False), log.read_text(encoding="utf-8", errors="replace")[-3000:])
        self.assertTrue(log.is_file())
        parsed = session.read(log)
        self.assertTrue(session.finished(code, parsed["result"]), log.read_text(encoding="utf-8", errors="replace")[-2000:])
        self.assertTrue(parsed["whole"])
        self.assertEqual(parsed["result"]["result"], "all done")
        self.assertEqual(parsed["result"]["num_turns"], 2)
        self.assertEqual(parsed["counts"], {"input": 280, "output": 19, "cache_read": 40, "cache_creation": 5})
        self.assertEqual(len(parsed["commands"]), 1)
        self.assertEqual(parsed["commands"][0]["exit_code"], 3)
        self.assertEqual(parsed["commands"][0]["command"], "printf 'hi\\n'; exit 3")
        # What the real dsh sent to the provider: the model, effort, key and only the role's tools, with
        # no AGENTS.md of the workspace in the request, and the bash result visible on the second step.
        self.assertEqual(len(seen), 2)
        first = seen[0]
        self.assertEqual(first["path"], "/v1/messages")
        self.assertEqual(first["headers"].get("x-api-key"), "sk-mock")
        self.assertEqual(first["body"]["model"], "deepseek-flash")
        self.assertEqual(first["body"]["thinking"], {"type": "enabled"})
        self.assertEqual(first["body"]["output_config"], {"effort": "low"})
        self.assertEqual(sorted(t["name"] for t in first["body"]["tools"]), ["bash", "edit", "read", "write"])
        for request in seen:
            self.assertNotIn("NANOLIZE-AGENTS-MARKER", json.dumps(request["body"]))
        second = seen[1]
        results = [block for message in second["body"]["messages"] for block in message.get("content", [])
                   if isinstance(block, dict) and block.get("type") == "tool_result"]
        self.assertEqual(len(results), 1)
        self.assertIn("hi", json.dumps(results[0]))
        self.assertIn("[exit code: 3]", json.dumps(results[0]))

    def test_real_dsh_without_credential_fails_through_the_author_adapter(self):
        settings = self.root / "runners.json"
        settings.write_text(json.dumps({"model": "deepseek-flash", "effort": "low", "sandbox": "none",
                                        "permission_mode": "danger-full-access", "record_dir": str(self.root / "rec"),
                                        "author": {"attempts": 1}}), encoding="utf-8")
        proc = _run_adapter("dsh_author", ["--settings", str(settings)], cwd=self.workspace,
                            env={**self.env, **{"PATH": str(self.bindir) + os.pathsep + self.env["PATH"]}})
        self.assertEqual(proc.returncode, 1, proc.stderr + proc.stdout)
        events = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        errors = [event for event in events if event["type"] == "error"]
        self.assertTrue(errors)
        self.assertIn("MISSING_CREDENTIAL", errors[0]["message"])
        results = [event for event in events if event["type"] == "result"]
        self.assertTrue(results and results[0]["is_error"])
        records = list((self.root / "rec").glob("*/events.jsonl"))
        self.assertEqual(len(records), 1)
        real = [json.loads(line) for line in records[0].read_text(encoding="utf-8").splitlines() if line.startswith("{")]
        self.assertEqual([event["type"] for event in real if event.get("type") in ("session", "final")],
                         ["session", "final"])
        self.assertEqual(real[-1]["reason"]["kind"], "error")
        self.assertEqual(real[-1]["reason"]["error"]["code"], "MISSING_CREDENTIAL")


if __name__ == "__main__":
    unittest.main()
