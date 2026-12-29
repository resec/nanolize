# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""For DSH only: what nanolize's three DSH adapters share (dsh_author, dsh_controller, dsh_role).

An adapter runs headless DeepSeek Harness (``dsh --profile headless --json``) for one call of
nanolize's harness and translates DSH's JSON event stream into what the harness reads. Nothing
of one host or one run is in this package: the model, optional provider and reasoning effort
(``effort``), what a session must not see and what it may read, where a call's record goes and
each adapter's limits come from one settings file (``load``). What makes an adapter one stays
in the code: a fresh session under a private, temporary ``DSH_HOME``; a generated ``--patch``
overlay that disables DSH's instruction files, skills, subagents, web tools, background jobs,
plan/goal tools and auxiliary model calls, keeps only the tools the role is given, and sets the
model and reasoning effort; dsh's own permission mode (``--permission-mode`` and
``--approval-policy never``); and the sentences that tell the model how to hand in its answer.

The settings file is one JSON object; an unknown key is refused by name:

    {"model": "...",              null (the headless profile's default, deepseek-flash) unless written
     "provider": "...",           optional explicit DSH provider route (requires model)
     "effort": "off"|"low"|"high"|"max",   DSH reasoningEffort: EFFORT unless written otherwise;
                                  null: the provider's own default
     "sandbox": "bwrap" | "none", "bwrap" unless written otherwise
     "permission_mode": "workspace-write"|"read-only"|"danger-full-access"|null,
                                  null (automatic) unless written: a session's dsh --permission-mode
     "hide": [paths],             not visible in the sandbox, beside what every sandbox keeps back
     "expose": [paths],           mounted read-only
     "record_dir": path,          where each call's prompt, events and result go
     "api_key_file": path,        a file whose first line is the DeepSeek API key: the session's
                                  environment gets it as DEEPSEEK_API_KEY (nanolize starts a
                                  job's runners with a filtered environment that drops API keys)
     "path": [directories],       first on a session's PATH
     "author": {"effort", "sandbox", "path", "timeout", "attempts", "retry_pause", "tools", "prompt_prefix",
                "base_python", "dependencies", "forbidden_in_dependencies"},
     "controller": {"effort", "sandbox", "path", "timeout", "tools", "prompt_prefix"},
     "role": {"effort", "sandbox", "path", "tools"}}

Inside a ``bwrap`` sandbox, ``~/.dsh`` is hidden (confinement.OWNERS) and every session gets its
own DSH home under its own home directory, so saved sessions, settings and plugins of the
account never enter a job session. Headless dsh reads its DeepSeek API key from the launching
environment (``DEEPSEEK_API_KEY``): the settings' ``api_key_file`` is where the adapter reads
the key from (nanolize starts a job's runners with an environment that carries no API keys);
without it the adapter passes on a key its own environment holds. The managed credential store
and the desktop sign-in of ``~/.dsh`` are disabled by the headless profile itself and ignored.
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import errno
import glob
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import time
import uuid

from .. import confinement
from ..check_sandbox import DEVICES
from . import _claude_session as shared

CLI = "dsh"
SANDBOX = shared.SANDBOX
REFUSED = shared.REFUSED
OFFLINE = shared.OFFLINE
STOPPED = shared.STOPPED
PRIVATE, PRIVATE_JSON, OUTSIDE = confinement.PRIVATE, confinement.PRIVATE_JSON, confinement.OUTSIDE
MODEL = None  # leave unset so the headless profile's default model (deepseek-flash) is used
PROVIDER = None
DEFAULT_PROVIDER = "deepseek-official"
DEFAULT_MODEL = "deepseek-flash"
EFFORT = "high"
EFFORTS = ("off", "low", "high", "max")  # DSH reasoningEffort values of the DeepSeek route
PERMISSION_MODES = ("workspace-write", "read-only", "danger-full-access")
SETTINGS = {"model": MODEL, "provider": PROVIDER, "effort": EFFORT, "sandbox": SANDBOX,
            "permission_mode": None, "hide": [], "expose": [], "record_dir": None, "api_key_file": None,
            "path": []}
BLOCKS = {
    "author": {"effort": None, "sandbox": None, "path": [], "timeout": None, "attempts": 3, "retry_pause": 180,
               "tools": "bash,read,edit,write", "prompt_prefix": [], "base_python": None, "dependencies": None,
               "forbidden_in_dependencies": []},
    "controller": {"effort": None, "sandbox": None, "path": [], "timeout": None, "tools": "bash,read",
                   "prompt_prefix": []},
    "role": {"effort": None, "sandbox": None, "path": [], "tools": "bash,read,write"},
}
# DSH native tool names a session may be given. None of them hands work to another agent.
TOOLS = ("bash", "read", "edit", "write", "grep", "glob")
READING = {"read": ("file_path",), "grep": ("path",)}
# The rows of dsh-base (v0.4.0-rc.1) an overlay disables for every nanolize session: instruction
# files, skills, delegation, plan/goal tools, background jobs, web tools, MCP resources and the
# auxiliary model calls of session titles and reviews. Rows absent from a later composition only
# print a warning from dsh; a renamed row is why the minimum version is pinned.
DISABLED = (
    "agent-instructions", "skill", "skill-filesystem", "tool-skill", "upstream-skills",
    "goal", "goal-round-driver", "command-goal", "plan-mode", "tool-todo", "tool-goal",
    "subagent", "agent-team", "tool-agent-team", "subagent-spawn-in-process",
    "subagent-fork-in-process", "tool-subagent-control", "tool-subagent", "tool-subagent-fork",
    "ptc-runtime", "tool-jobs", "web", "web-search-deepseek", "web-deepseek-api",
    "web-fetch-http", "tool-web", "mcp-resources", "session-title", "session-title-llm",
    "auxiliary-model", "auxiliary-model-session-title", "auxiliary-model-timeline-report",
    "auxiliary-model-translation", "auxiliary-model-auto-review",
)
# The file the generated overlay is written to, under a session's home, and the DSH home beside it.
OVERLAY = "runner-overlay.yml"
DSH_DIR = ".dsh"
_SAID = 500
_COUNTS = ("input", "cache_creation", "cache_read", "output")
_PLAIN_HOME = {}  # of this call without a sandbox: the session's home directory, removed when the adapter ends

Refused = shared.Refused
started_safely = shared.started_safely
private = shared.private
prefix = shared.prefix
home = shared.home
lodging = shared.lodging
discard = shared.discard
withheld = shared.withheld
apart = shared.apart
visible = shared.visible
unseen_interpreter = shared.unseen_interpreter
end_with_session = shared.end_with_session
add = shared.add
no_tokens = shared.no_tokens
usage = shared.usage
totals = shared.totals
say = shared.say
say_usage = shared.say_usage
say_opened = shared.say_opened
say_counted = shared.say_counted
refuse = shared.refuse
failed = shared.failed
write = shared.write
request = shared.request
limit = shared.limit
reserve = shared.reserve
within = shared.within
run = shared.run


def _tools(value, name):
    """A session's tool list: lowercase DSH native names from TOOLS separated by commas."""
    names = value.split(",") if isinstance(value, str) else []
    if not names or not all(tool in TOOLS for tool in names):
        raise Refused(name + " must be names separated by commas out of " + ", ".join(TOOLS)
                      + ": a session gets no other tool, so that it cannot delegate to another agent")
    if ("grep" in names) != ("glob" in names):
        raise Refused(name + ": grep and glob are one DSH plugin (tool-fs-search); list both or neither")
    return value


def _effort(value, name):
    """A session's reasoning effort: one of EFFORTS, or None for the provider's own default."""
    if value is not None and not (isinstance(value, str) and value in EFFORTS):
        raise Refused(name + " must be one of " + ", ".join(EFFORTS) + ", or null for the provider's own")
    return value


def _block(value, name):
    if not isinstance(value, dict):
        raise Refused(name + " must be an object")
    unknown = sorted(set(value) - set(BLOCKS[name]))
    if unknown:
        raise Refused("Unknown " + name + " settings: " + ", ".join(unknown))
    block = {**BLOCKS[name], **value}
    block["tools"] = _tools(block["tools"], name + ".tools")
    block["path"] = shared._paths(block["path"], name + ".path")
    if "sandbox" in value:
        shared._sandbox(block["sandbox"], name + ".sandbox")
    _effort(block["effort"], name + ".effort")
    if block.get("timeout") is not None:
        block["timeout"] = shared._number(block["timeout"], name + ".timeout", 1, 604800)
    if "prompt_prefix" in block:
        block["prompt_prefix"] = shared._paths(block["prompt_prefix"], name + ".prompt_prefix")
    if name == "author":
        if type(block["attempts"]) is not int or not 1 <= block["attempts"] <= 10:
            raise Refused("author.attempts must be an integer from 1 to 10")
        block["retry_pause"] = shared._number(block["retry_pause"], "author.retry_pause", 0, 86400)
        for key in ("base_python", "dependencies"):
            if block[key] is not None:
                block[key] = shared._path(block[key], "author." + key)
        if block["dependencies"] and not block["base_python"]:
            raise Refused("author.dependencies needs author.base_python: the dependencies are linked into "
                          "the environment the adapter makes from it")
        names = block["forbidden_in_dependencies"]
        if not isinstance(names, list) or not all(
                isinstance(item, str) and item and item not in {".", ".."} and "/" not in item and "\x00" not in item
                for item in names):
            raise Refused("author.forbidden_in_dependencies must be a list of file or directory names")
    return block


def load(path, adapter=None):
    """The settings of the three DSH adapters from the file at ``path``, checked and with defaults."""
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Refused("Settings file not found: " + str(path)) from None
    except (OSError, ValueError):
        raise Refused("Settings file cannot be read as JSON: " + str(path)) from None
    if not isinstance(value, dict):
        raise Refused("Settings file must hold one JSON object")
    unknown = sorted(set(value) - set(SETTINGS) - set(BLOCKS))
    if unknown:
        raise Refused("Unknown settings: " + ", ".join(unknown))
    settings = {**SETTINGS, **{key: value[key] for key in SETTINGS if key in value}}
    for key in ("model", "provider"):
        item = settings[key]
        if item is not None and (not isinstance(item, str) or not item.strip() or len(item) > 200 or "\x00" in item):
            raise Refused(key + " must be a non-empty string, or null for the headless profile's own")
    if settings["provider"] and not settings["model"]:
        raise Refused("provider requires model in DSH settings (the default model deepseek-flash belongs "
                      "to provider deepseek-official)")
    _effort(settings["effort"], "effort")
    shared._sandbox(settings["sandbox"], "sandbox")
    if settings["permission_mode"] is not None and (
            not isinstance(settings["permission_mode"], str) or settings["permission_mode"] not in PERMISSION_MODES):
        raise Refused("permission_mode must be one of " + ", ".join(PERMISSION_MODES) + ", or null")
    for key in ("hide", "expose", "path"):
        settings[key] = shared._paths(settings[key], key)
    if settings["record_dir"] is not None:
        settings["record_dir"] = shared._path(settings["record_dir"], "record_dir")
    if settings["api_key_file"] is not None:
        settings["api_key_file"] = shared._path(settings["api_key_file"], "api_key_file")
    for name in BLOCKS:
        settings[name] = _block(value.get(name, {}), name)
    settings["hide"] += [item for item in confinement.private() if item not in settings["hide"]]
    if adapter is not None and settings[adapter]["sandbox"] is not None:
        settings["sandbox"] = settings[adapter]["sandbox"]
    if adapter is not None and "effort" in value.get(adapter, {}):
        settings["effort"] = settings[adapter]["effort"]
    return settings


def model_name(settings):
    """The model every session runs: the settings' model, else the headless profile's default."""
    return settings["model"] or DEFAULT_MODEL


def programs(settings):
    """Where the dsh command and the sandbox program are: {"dsh": path, "bwrap": path}."""
    absolute = os.pathsep.join(entry for entry in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(entry))
    found = {name: shutil.which(name, path=absolute) if absolute else None for name in (CLI, SANDBOX)}
    if found[CLI] is None:
        raise Refused("The " + CLI + " command (DeepSeek Harness CLI, v0.4.0-rc.1 or later) is not on PATH; "
                      "this adapter runs headless dsh only")
    if settings["sandbox"] != "none" and found[SANDBOX] is None:
        raise Refused("The sandbox program " + SANDBOX + " (bubblewrap) is not on PATH. Install it, or write "
                      '"sandbox": "none" in the settings file to run sessions without a sandbox')
    if settings["sandbox"] == "none":
        print('nanolize DSH adapter: this session runs without bubblewrap ("sandbox": "none" in its '
              "settings file); dsh's own permission mode confines the commands it runs", file=sys.stderr, flush=True)
    return {name: os.path.abspath(path) if path else None for name, path in found.items()}


def session_home(settings):
    """(the home directory a session sees, the directory on disk behind it) for this call."""
    if settings["sandbox"] != "none":
        return home(), lodging()
    if "plain" not in _PLAIN_HOME:
        made = Path(tempfile.mkdtemp(prefix="dsh-home-", dir=private()))
        atexit.register(discard, made)
        _PLAIN_HOME["plain"] = made
    return _PLAIN_HOME["plain"], _PLAIN_HOME["plain"]


def _ensure_home(settings):
    """Make the session's home directory and its DSH home on the backing disk; return both paths."""
    seen, backing = session_home(settings)
    for directory in (Path(backing), Path(backing) / DSH_DIR):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(directory, 0o700)
    return seen, Path(backing) / DSH_DIR


def _overlay(settings, tools):
    """The YAML patch overlay: disable what a nanolize session must not get and keep only its tools."""
    wanted = set(tools.split(","))
    lines = ["# nanolize DSH runner overlay"]
    for row in DISABLED:
        lines += ["- id: " + row, "  disabled: true"]
    provider = settings["provider"] or DEFAULT_PROVIDER
    lines += ["- id: agent-default-model", "  config:",
              "    provider: " + json.dumps(provider),
              "    model: " + json.dumps(model_name(settings))]
    if settings["effort"] is not None:
        lines.append("    reasoningEffort: " + json.dumps(settings["effort"]))
    lines.append("- id: tool-bash")
    if "bash" in wanted:
        lines += ["  config:", "    enableRunInBackground: false", "    promoteOnTimeout: false"]
    else:
        lines += ["  disabled: true"]
    lines.append("- id: tool-fs")
    if wanted & {"read", "write", "edit"}:
        lines += ["  config:",
                  "    read: " + ("true" if "read" in wanted else "false"),
                  "    readImage: false",
                  "    write: " + ("true" if "write" in wanted else "false"),
                  "    edit: " + ("true" if "edit" in wanted else "false"),
                  "    applyPatch: false"]
    else:
        lines += ["  disabled: true"]
    if not {"grep", "glob"} <= wanted:
        lines += ["- id: tool-fs-search", "  disabled: true"]
    return "\n".join(lines) + "\n"


def permission(settings, *, writable=True):
    """The dsh --permission-mode preset of a session: the settings' explicit permission_mode; else
    inside bubblewrap the outer sandbox is the boundary and dsh runs without one of its own;
    without it dsh's own platform sandbox confines the commands (macOS Seatbelt, Linux bwrap or
    Landlock), read-only for a controller."""
    if settings["permission_mode"] is not None:
        return settings["permission_mode"]
    if settings["sandbox"] != "none":
        return "danger-full-access"
    return "workspace-write" if writable else "read-only"


def _api_key(settings):
    """The DeepSeek API key the settings' api_key_file holds on its first line, or None."""
    path = settings["api_key_file"]
    if path is None:
        return None
    try:
        with open(path, encoding="utf-8") as stream:
            key = stream.readline().strip()
    except OSError as error:
        raise Refused("api_key_file cannot be read: " + path + " (" + type(error).__name__ + ")") from None
    if not key:
        raise Refused("api_key_file holds no key: " + path)
    return key


def environment(settings, adapter, workspace, first=()):
    """A session's environment: its own DSH home, no DSH_* variable of the account's and, when
    the settings name an api_key_file, the DeepSeek API key it holds."""
    entries = []
    for entry in (*settings[adapter]["path"], *settings["path"]):
        if not os.path.isdir(entry):
            raise Refused("path names a directory that does not exist: " + entry)
        if settings["sandbox"] != "none":
            places = [(confinement.real(entry), False), *((link, True) for link in shared._links(entry))]
            if not all(confinement.under(place, [confinement.real(workspace)]) is not None
                       or visible(place, settings, itself=itself)
                       for place, itself in places):
                raise Refused("path names " + entry + ", which a session will not find: it lies under /tmp or a "
                              "hidden path. Expose it (expose), or name a directory the session sees")
        if entry not in entries:
            entries.append(entry)
    entries = [*map(str, first), *entries]
    made = {name: value for name, value in os.environ.items()
            if name not in (PRIVATE, PRIVATE_JSON) and not name.startswith("DSH_")}
    if entries:
        made["PATH"] = os.pathsep.join([*entries, *filter(None, [os.environ.get("PATH")])])
    _seen, dsh_home = _ensure_home(settings)
    if settings["sandbox"] != "none":
        for name in OUTSIDE:
            made.pop(name, None)
        made["HOME"] = str(home())
        made["DSH_HOME"] = str(home() / DSH_DIR)
    else:
        made["DSH_HOME"] = str(dsh_home)
    key = _api_key(settings)
    if key is not None:
        made["DEEPSEEK_API_KEY"] = key
    return made


def sandbox(settings, workspace, found, *, writable=True, shown=(), handoff=None, covered=(), devices=False):
    """The bubblewrap command in front of a dsh session's own, or [] for sandbox "none"."""
    if settings["sandbox"] == "none":
        return []
    workspace = Path(workspace)
    unnamed = confinement.misnamed()
    if unnamed:
        held = ", ".join(json.dumps(item) for item in unnamed)[:_SAID]
        if confinement.taken() == PRIVATE_JSON:
            raise Refused(PRIVATE_JSON + " must be one JSON array of absolute paths and holds " + held + ": what it was "
                          "to name as private cannot be hidden from a session, so none is started. nanolize writes "
                          "this variable itself for the runners it starts: leave it unset, or write such an array")
        raise Refused("What the harness named as private (" + PRIVATE + ") holds " + held
                      + ", which is no absolute path: the path that was meant cannot be hidden from a session, so none "
                      "is started.")
    _real, _under, _outermost = confinement.real, confinement.under, confinement.outermost
    hidden = [_real(path) for path in settings["hide"]] + [_real(path) for path in covered]
    for path in _outermost(hidden):
        try:
            os.stat(path)
        except OSError as error:
            if error.errno not in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP):
                raise Refused("The hidden " + str(path) + " cannot be looked at (" + type(error).__name__ + "), so it "
                              "cannot be covered and a session might read it; no session is started. Make it "
                              "reachable for this account, or do not name it") from None
    own, place, temporary = _real(private()), home(), confinement.temporary()
    kept = [item for item in withheld() if item != own]
    if _under(own, temporary) is None:
        hidden.append(own)
    if settings["record_dir"]:
        os.makedirs(settings["record_dir"], mode=0o700, exist_ok=True)
        hidden.append(_real(settings["record_dir"]))
    exposed = []
    for path in settings["expose"]:
        if not os.path.exists(path):
            raise Refused("expose names a path that does not exist: " + path)
        for link in shared._links(path):
            others = [item for item in settings["expose"] if item != path]
            if not visible(link, {**settings, "hide": hidden, "expose": others}, itself=True):
                raise Refused("expose names " + path + " through the link " + str(link) + ", which a session will "
                              "not find (it lies under /tmp or a hidden path); name what it points to: " + str(_real(path)))
        exposed.append(_real(path))
    exposed += [_real(path) for path in shown]
    started = {Path(found[CLI]), _real(found[CLI])}
    for inside in dict.fromkeys([_real(Path.home() / DSH_DIR)]):
        for program in sorted(started):
            if program != inside and program.is_relative_to(inside) and _under(program, exposed) is None:
                exposed.append(inside / program.relative_to(inside).parts[0])
    for path in (*exposed, workspace):
        for item in (*temporary, own):
            if item == path or item.is_relative_to(path):
                what = "The workspace " if path == workspace else "A session would get the exposed "
                raise Refused(what + str(path) + (" is or holds " if path == workspace else ", which is or holds ")
                              + str(item) + ", a temporary directory or the adapters' own: a session gets empty ones "
                              "of its own there. " + ("Work elsewhere" if path == workspace else "Expose less")
                              + ", or name another temporary directory (TMPDIR)")
    for path in exposed:
        for item in hidden:
            if item == path or item.is_relative_to(path):
                raise Refused("A session would see " + str(item) + ", which is hidden from it (hide, or the record "
                              "directory), through the exposed " + str(path) + "; expose less or hide the whole of it")
        for item in kept:
            if item != path and item.is_relative_to(path) and (item.exists() or item.is_symlink()):
                raise Refused("A session would see " + str(item) + ", which every sandbox keeps from its session (the "
                              "account's logins, keys and agents' sessions), through the exposed " + str(path)
                              + "; expose less, or expose " + str(item) + " itself when a session is to read it")
    for item in (*hidden, *(item for item in kept if item.exists() or item.is_symlink())):
        if item != workspace and item.is_relative_to(workspace):
            raise Refused("A session would see " + str(item) + ", which is hidden from it (hide, the record directory, "
                          "or what every sandbox keeps back), in its workspace " + str(workspace)
                          + "; it cannot lie inside a workspace")
    for program in sorted(started):
        if _under(program, hidden + kept) is not None and _under(program, exposed) is None:
            raise Refused("The " + CLI + " command (" + str(program) + ") lies under the hidden "
                          + str(_under(program, hidden + kept)) + ": no session could start it. Expose it or hide less")
    argv = [found[SANDBOX], "--ro-bind", "/", "/", "--dev", "/dev"]
    if devices:
        for device in sorted(path for pattern in DEVICES for path in glob.glob(pattern)):
            argv += ["--dev-bind", device, device]
    argv += [*confinement.PROCESSES[confinement.processes(found[SANDBOX])], "--unshare-ipc", "--tmpfs", "/tmp"]
    for path in temporary:
        if path != _real("/tmp") and path != Path(path.anchor) and path.is_dir():
            argv += ["--tmpfs", str(path)]
    covers = [path for path in _outermost(hidden + kept) if path.is_dir()]
    for path in _outermost(hidden + kept):
        if path in covers:
            argv += ["--tmpfs", str(path)]
        elif path.exists():
            argv += ["--ro-bind", os.devnull, str(path)]
    argv += ["--bind", str(lodging()), str(place)]
    for path in sorted(set(exposed), key=lambda item: (len(item.parts), str(item))):
        argv += ["--ro-bind", str(path), str(path)]
    argv += ["--bind" if writable else "--ro-bind", str(workspace), str(workspace)]
    from .. import dependencies
    told = dependencies.told()
    if told:
        try:
            argv += dependencies.mounts(dependencies.lendable(workspace, told, hidden + kept), Path(lodging()) / "lent")
        except dependencies.Refused as error:
            raise Refused(error.strerror) from None
    if handoff is not None:
        argv += ["--bind", str(handoff), str(handoff)]
    theirs = {_real(workspace), place, *exposed, *([_real(handoff)] if handoff is not None else [])}
    for path in covers:
        if path not in theirs:
            argv += ["--remount-ro", str(path)]
    return argv + ["--chdir", str(workspace), "--die-with-parent"]


def command(settings, tools, found, *, writable=True, handoff=None):
    """One headless dsh session with ``tools``: its generated overlay, own DSH home, permission mode."""
    seen, dsh_home = _ensure_home(settings)
    overlay = dsh_home / OVERLAY
    write(overlay, _overlay(settings, tools))
    shown_overlay = (Path(seen) / DSH_DIR / OVERLAY) if settings["sandbox"] != "none" else overlay
    mode = permission(settings, writable=writable)
    argv = [found[CLI], "--profile", "headless", "--patch", str(shown_overlay), "--json",
            "--permission-mode", mode, "--approval-policy", "never"]
    if handoff is not None and mode == "workspace-write":
        argv += ["--add-dir", str(handoff)]
    return argv + ["-"]


def _count(value):
    return value if type(value) is int and value >= 0 else 0


def _exit_code(event):
    """The exit status of one bash call as dsh's tool-bash reports it: the last line of its result is
    the marker ``[exit code: N]`` (or a timeout, signal or stop marker); a long result may lose that
    line to the projection's 8 KiB cap, so a completed result without a marker counts as 0."""
    text = event.get("result")
    last = text.rstrip().rsplit("\n", 1)[-1].strip() if isinstance(text, str) else ""
    found = re.fullmatch(r"\[exit code: (-?\d+)\]", last)
    if found:
        return int(found.group(1))
    if event.get("status") == "error" or last.startswith(("[timed out", "[killed by signal", "[stopped:")):
        return 1
    return 0


def read(log, lent=()):
    """Parse dsh's ``--json`` event stream into the normalized adapter summary."""
    from . import named_references

    counts = no_tokens()
    plain, opened = None, set()
    asked, used, commands, calls = {}, {}, [], []
    steps, counted = 0, 0
    final_text, error_message, saw_final = "", None, False

    for event in shared._events(log):
        if isinstance(event, str):
            plain = event or plain
            continue
        kind = event.get("type")
        if kind == "status":
            phase = event.get("phase")
            if phase == "step_end":
                steps += 1
                row = event.get("usage")
                if isinstance(row, dict):
                    counted += 1
                    counts["input"] += _count(row.get("inputTokens"))
                    counts["output"] += _count(row.get("outputTokens"))
                    counts["cache_read"] += _count(row.get("cacheReadTokens"))
                    counts["cache_creation"] += _count(row.get("cacheWriteTokens"))
            elif phase == "turn_end":
                reason = event.get("reason")
                if isinstance(reason, dict) and reason.get("kind") == "error":
                    error_message = _reason_error(reason) or error_message
        elif kind == "tool_call":
            call_id, tool = event.get("callId"), event.get("tool")
            args = event.get("input") if isinstance(event.get("input"), dict) else {}
            if lent and isinstance(tool, str):
                if tool == "bash":
                    named_references(args.get("command"), lent, opened)
                for key in READING.get(tool, ()):
                    named_references(args.get(key), lent, opened, command=False)
            if isinstance(call_id, str) and call_id:
                if tool == "bash":
                    asked[call_id] = args.get("command")
                elif isinstance(tool, str) and tool:
                    used[call_id] = tool
        elif kind == "tool_result":
            call_id = event.get("callId")
            if isinstance(call_id, str) and call_id in asked:
                run_command = asked.pop(call_id)
                if isinstance(run_command, str) and run_command:
                    commands.append({"type": "nanolize.command", "schema_version": 1, "command_id": call_id,
                                     "exit_code": _exit_code(event), "command": run_command})
                    calls.append(commands[-1])
            elif isinstance(call_id, str) and call_id in used:
                name = used.pop(call_id)
                if isinstance(name, str) and name:
                    calls.append({"type": "nanolize.tool", "schema_version": 1, "tool": name,
                                  "ok": event.get("status") != "error"})
        elif kind == "final":
            saw_final = True
            if isinstance(event.get("text"), str):
                final_text = event["text"]
            reason = event.get("reason")
            if isinstance(reason, dict) and reason.get("kind") == "error":
                error_message = _reason_error(reason) or error_message
        elif kind == "error":
            message = event.get("message")
            if isinstance(message, str) and message.strip():
                error_message = message.strip()

    whole = steps == counted
    from_result = saw_final
    is_error = bool(error_message)
    result = None
    if from_result:
        result = {"subtype": "error" if is_error else "success", "is_error": is_error,
                  "result": error_message if (is_error and error_message) else final_text,
                  "num_turns": steps, "total_cost_usd": None}
    said = error_message if error_message else (plain if not from_result else None)
    return {"result": result, "counts": counts, "from_result": from_result, "model": None, "thought": 0,
            "opened": opened, "commands": commands, "calls": calls, "whole": whole,
            "said": " ".join(said.split())[:_SAID] if said else None}


def _reason_error(reason):
    error = reason.get("error")
    if isinstance(error, dict):
        code, message = error.get("code"), error.get("message")
        if isinstance(message, str) and message.strip():
            return (code + ": " + message) if isinstance(code, str) and code else message
    if isinstance(error, str) and error.strip():
        return error
    return None


def finished(code, result):
    """Whether a dsh session ended cleanly with a completed turn and no error."""
    return code == 0 and bool(result) and result.get("subtype") == "success" and not result.get("is_error")


def answering(argv, prog, description, adapter, call):
    parser = argparse.ArgumentParser(prog=prog, description=description)
    parser.add_argument("--settings", required=True, help="the adapters' settings file (JSON)")
    parser.add_argument("result_path", help="where the answer is saved")
    parser.add_argument("schema_path", help="the JSON schema of the answer")
    options = parser.parse_args(argv)
    try:
        started_safely()
        return call(load(options.settings, adapter), Path(os.path.abspath(options.result_path)), Path(options.schema_path))
    except Refused as error:
        return refuse(error)


@contextlib.contextmanager
def record(settings, beside=None):
    if settings["record_dir"]:
        directory = Path(settings["record_dir"]) / uuid.uuid4().hex
        directory.mkdir(mode=0o700, parents=True)
        yield directory
    elif beside is not None:
        directory = Path(beside) / "dsh-session"
        directory.mkdir(mode=0o700, exist_ok=True)
        yield directory
    else:
        with tempfile.TemporaryDirectory(prefix="record-", dir=private()) as name:
            yield Path(name)


def describe(directory, settings, **fields):
    write(Path(directory) / "metadata.json", json.dumps({
        "cli": CLI, "provider": settings["provider"], "model": settings["model"],
        "effort": settings["effort"], "sandbox": settings["sandbox"],
        "started": time.time(), **fields}))
