# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""For DSH only: a fresh, sandboxed, headless DeepSeek Harness session for every role of nanolize
that answers with one JSON object (test designers, test reviewers, task-effort examiner, solver
and judge).

    python -P -m nanolize.runners.dsh_role --settings FILE RESULT_PATH SCHEMA_PATH

Matches the harness contract of ``claude_role`` (effort_runner.run_agent): the session writes its
JSON answer inside an isolated handoff directory, and stdout emits every ``nanolize.command``,
``nanolize.tool``, ``nanolize.usage``, ``turn.completed`` and ``error`` event.
"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

from . import _dsh_session as session
from . import claude_role

EARLY = claude_role.EARLY
GRACE = claude_role.GRACE
DEFAULT = claude_role.DEFAULT
LARGEST = claude_role.LARGEST
_answer = claude_role._answer


def main(argv=None):
    return session.answering(argv, "python -P -m nanolize.runners.dsh_role",
                             "Run one nanolize role call as headless DSH (DSH only).", "role", _call)


def _call(settings, result_path, schema_path):
    own = settings["role"]
    found = session.programs(settings)
    workspace = Path.cwd().resolve()
    asked = session.request(result_path)
    allowed = session.limit(asked, None)
    seconds = DEFAULT if allowed is None else allowed - session.reserve(allowed, EARLY)
    handoff = Path(tempfile.mkdtemp(prefix="answer-", dir=session.private()))
    try:
        try:
            shutil.copyfile(schema_path, handoff / "schema.json")
        except OSError:
            raise session.Refused("The answer's JSON schema cannot be read: " + str(schema_path)) from None
        command = (session.sandbox(settings, workspace, found, handoff=handoff, covered=[result_path.parent], devices=True)
                   + session.command(settings, own["tools"], found, handoff=handoff))
        environment = session.environment(settings, "role", workspace)
        text = (sys.stdin.read() + "\n\nWrite your answer as one JSON object that satisfies the JSON schema in the file "
                + str(handoff / "schema.json") + " to the file " + str(handoff / "answer.json")
                + " (create it; write nothing else there). Apart from that file, work only in the current "
                "directory, do not use the network, and do not delegate to other agents.")
        if settings["sandbox"] == "none":
            text += " dsh's own sandbox confines this session's commands; change nothing outside the current directory."
        session.end_with_session()
        started = time.monotonic()
        with session.record(settings, beside=result_path.parent) as directory:
            session.describe(directory, settings, adapter="role", role=asked.get("role"), workspace=str(workspace),
                             tools=own["tools"], limit=seconds, result_path=str(result_path),
                             processes=session.apart(settings, found))
            session.write(directory / "prompt.txt", text)
            code, stopped = session.run(command, workspace, text, directory / "events.jsonl", seconds, grace=GRACE,
                                        env=environment)
            parsed = session.read(directory / "events.jsonl")
            for event in parsed["calls"]:
                session.say(event)
            ended = session.finished(code, parsed["result"])
            answer = _answer(handoff / "answer.json") if ended else None
            if answer is not None:
                result_path.write_bytes(answer)
            complete = parsed["from_result"] and parsed["whole"] and bool(session.usage(parsed["counts"])["input_tokens"])
            if complete:
                session.say_usage(parsed["counts"], (parsed["result"] or {}).get("total_cost_usd"), written=True)
            elif any(parsed["counts"].values()):
                # A stopped session, or one whose step usage dsh omitted after a failed attempt: what the
                # remaining steps reported, which the harness records as partial when an error follows.
                session.say_counted(parsed["counts"])
            if answer is None:
                session.failed("DSH session did not write a usable answer", parsed["said"])
            result = parsed["result"] or {}
            session.write(directory / "result.json", json.dumps({
                "exit_code": code, "ok": answer is not None, "timed_out": stopped,
                **session.totals([{"cost_usd": result.get("total_cost_usd"), "turns": result.get("num_turns")}]),
                "model": session.model_name(settings), "usage": session.usage(parsed["counts"]),
                "usage_from_final_event": complete,
                "seconds": time.monotonic() - started}))
        return 0 if answer is not None else 1
    finally:
        session.discard(handoff)


if __name__ == "__main__":
    raise SystemExit(main())
