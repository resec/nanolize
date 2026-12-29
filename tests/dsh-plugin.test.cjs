// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

"use strict";
// The DeepSeek Harness plugin bundle (.dsh-plugin/index.js): skill parsing and discovery, the
// skill provider dsh registers, and the startup check of the installed nanolize version.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { test } = require("node:test");

const ROOT = path.join(__dirname, "..");
const PLUGIN = path.join(ROOT, ".dsh-plugin");
const plugin = () => import(pathToFileURL(path.join(PLUGIN, "index.js")).href);

const SKILLS = ["nanolize", "nanolize-product", "nanolize-run", "simplify-code"];

test("parseSkillFile reads the frontmatter fields and the body after it", async () => {
  const { parseSkillFile } = await plugin();
  const parsed = parseSkillFile("---\nname: demo\ndescription: Does the demo thing.\n---\n\n# Demo\n\nBody.\n");
  assert.equal(parsed.name, "demo");
  assert.equal(parsed.description, "Does the demo thing.");
  assert.equal(parsed.content, "# Demo\n\nBody.");
  assert.equal(parseSkillFile("---\nname: 'a'\ndescription: \"Say \\\"hi\\\"\"\n---\nBody").description, "Say \"hi\"");
  assert.equal(parseSkillFile("---\nname: 'a'\ndescription: 'It''s here'\n---\nBody").description, "It's here");
  assert.throws(() => parseSkillFile("no frontmatter"), /missing YAML frontmatter/);
  assert.throws(() => parseSkillFile("---\nname: demo\n---\nBody"), /requires name and description/);
});

test("discoverSkills serves the four bundled nanolize skills with their descriptions", async () => {
  const { discoverSkills } = await plugin();
  const candidates = await discoverSkills();
  assert.deepEqual(candidates.map(candidate => candidate.name), SKILLS);
  for (const candidate of candidates) {
    assert.match(candidate.description, /\S/);
    assert.deepEqual(candidate.invocation, { modelInvocable: true, userInvocable: true });
    assert.equal(candidate.source, "bundled");
    assert.equal(candidate.provider, "dsh-nanolize");
    assert.equal(candidate.rank, 600);
    assert.equal(candidate.resourceBase.kind, "directory");
    assert.equal(candidate.resourceBase.path, path.dirname(candidate.path));
    assert.equal(candidate.locator, candidate.path);
    assert.ok(fs.existsSync(candidate.path), candidate.path);
    const text = fs.readFileSync(candidate.path, "utf8");
    assert.ok(text.startsWith("---\n"), "the skill file keeps its frontmatter");
    assert.ok(candidate.description.length > 20);
  }
});

test("the provider returns the body without frontmatter and undefined for a lost file", async () => {
  const { provider } = await plugin();
  const [first] = await provider.list();
  const definition = await provider.get(first);
  assert.equal(definition.name, first.name);
  assert.equal(definition.description, first.description);
  assert.equal(definition.provider, "dsh-nanolize");
  assert.equal(definition.resourceBase.path, first.resourceBase.path);
  assert.ok(!definition.content.startsWith("---"), "frontmatter is not part of the body");
  assert.ok(definition.content.startsWith("# "), definition.content.slice(0, 40));
  assert.ok(definition.content.length > 1000);
  assert.equal(await provider.get({ locator: path.join(PLUGIN, "skills", "missing", "SKILL.md") }), undefined);
});

test("apply registers the provider on the skills service and stays quiet with nanolize 1.2", { skip: process.platform === "win32" }, async t => {
  const { apply, provider, NANOLIZE_VERSION } = await plugin();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "dsh-nanolize-plugin-"));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const fake = path.join(dir, "nanolize");
  fs.writeFileSync(fake, `#!/bin/sh\n[ "$1" = "--version" ] && echo ${NANOLIZE_VERSION}\n`, { mode: 0o755 });
  const previous = process.env.NANOLIZE_BIN;
  process.env.NANOLIZE_BIN = fake;
  t.after(() => {
    if (previous === undefined) delete process.env.NANOLIZE_BIN;
    else process.env.NANOLIZE_BIN = previous;
  });
  const registered = [];
  const warnings = [];
  const ctx = {
    skills: { registerProvider(create) { registered.push(create({})); return () => {}; } },
    logger: { warn(message) { warnings.push(message); } },
  };
  await apply(ctx);
  assert.equal(registered.length, 1);
  assert.equal(registered[0], provider);
  assert.deepEqual(warnings, []);
});

test("versionMatches treats 1.2 and 1.2.0 as the same release and 1.2.1 as another", async () => {
  const { parseVersion, versionMatches } = await plugin();
  assert.equal(parseVersion("1.2\n"), "1.2");
  assert.equal(parseVersion("nanolize 1.2.0"), "1.2.0");
  assert.equal(parseVersion("no version here"), null);
  assert.equal(versionMatches("1.2"), true);
  assert.equal(versionMatches("1.2.0"), true);
  assert.equal(versionMatches("1.2.1"), false);
  assert.equal(versionMatches("1.10"), false);
  assert.equal(versionMatches(null), false);
});

test("checkInstallation reports a missing command with the install line", async () => {
  const { checkInstallation } = await plugin();
  const warnings = [];
  const result = await checkInstallation(undefined, {
    binary: "nanolize",
    logger: { warn(message) { warnings.push(message); } },
    stderr: false,
    execFile: async () => {
      throw Object.assign(new Error("spawn nanolize ENOENT"), { code: "ENOENT" });
    },
  });
  assert.equal(result.ok, false);
  assert.equal(result.found, null);
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /was not found/);
  assert.match(warnings[0], /needs nanolize 1\.2/);
  assert.match(warnings[0], /uv tool install --python 3\.12 git\+https:\/\/github\.com\/NVlabs\/nanolize\.git/);
});

test("checkInstallation reports a different installed version and names both releases", async () => {
  const { checkInstallation } = await plugin();
  const warnings = [];
  const result = await checkInstallation(undefined, {
    binary: "nanolize",
    logger: { warn(message) { warnings.push(message); } },
    stderr: false,
    execFile: async () => ({ stdout: "1.1.0\n", stderr: "" }),
  });
  assert.equal(result.ok, false);
  assert.equal(result.found, "1.1.0");
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /is version 1\.1\.0/);
  assert.match(warnings[0], /needs nanolize 1\.2/);
  assert.match(warnings[0], /plugin-serve --expected-version 1\.2/);
});

test("checkInstallation writes the warning to stderr as well as to the logger", async () => {
  const { checkInstallation } = await plugin();
  const written = [];
  const original = process.stderr.write;
  process.stderr.write = chunk => {
    written.push(String(chunk));
    return true;
  };
  try {
    const result = await checkInstallation(undefined, {
      binary: "nanolize",
      logger: {},
      execFile: async () => ({ stdout: "", stderr: "" }),
    });
    assert.equal(result.ok, false);
    assert.match(written.join(""), /reported no version/);
  } finally {
    process.stderr.write = original;
  }
});

test("the patch row and the provider pin the same nanolize release", async () => {
  const { NANOLIZE_VERSION } = await plugin();
  const patch = fs.readFileSync(path.join(PLUGIN, "cordis.patch.yml"), "utf8");
  assert.ok(patch.includes(`'--expected-version', '${NANOLIZE_VERSION}'`));
});
