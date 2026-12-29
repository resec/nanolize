// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

/**
 * nanolize for DeepSeek Harness (dsh): the four nanolize skills and the version check behind
 * the MCP server row of cordis.patch.yml.
 *
 * The skills are the reviewed text of nanolize/skills, mirrored into ./skills by
 * scripts/sync_dsh_skills.py. The MCP server itself runs on Python: the patch row starts
 * `nanolize plugin-serve --expected-version <NANOLIZE_VERSION>` through dsh's MCP manager.
 */
import { execFile as execFileCallback } from "node:child_process";
import { readFile, readdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";

/** The nanolize release these skills and the MCP server row were written for. */
export const NANOLIZE_VERSION = "1.2";
/** dsh's bundled-skill rank, the value of BUNDLED_SKILL_RANK in @deepseek-ai/dsh-skill. */
const BUNDLED_SKILL_RANK = 600;
const PROVIDER_NAME = "dsh-nanolize";
const SKILLS_DIR = fileURLToPath(new URL("./skills/", import.meta.url));
const INSTALL_COMMAND = "uv tool install --python 3.12 git+https://github.com/NVlabs/nanolize.git";

export const name = "dsh-nanolize";
export const inject = ["skills"];

function scalar(raw) {
  const value = raw.trim();
  if (value.length >= 2 && value.startsWith("\"") && value.endsWith("\"")) {
    try {
      return JSON.parse(value);
    } catch {
      return value.slice(1, -1);
    }
  }
  if (value.length >= 2 && value.startsWith("'") && value.endsWith("'")) {
    return value.slice(1, -1).replace(/''/g, "'");
  }
  return value;
}

/**
 * Parse one SKILL.md: the name and description of its YAML frontmatter, and the body after it.
 * The four nanolize skills carry single-line scalar values for those two fields.
 */
export function parseSkillFile(text) {
  const match = /^---\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n|$)/.exec(text);
  if (!match) throw new Error("missing YAML frontmatter");
  const fields = {};
  for (const line of match[1].split(/\r?\n/)) {
    const pair = /^([A-Za-z0-9_-]+):[ \t]*(.*)$/.exec(line);
    if (pair) fields[pair[1]] = scalar(pair[2]);
  }
  if (!fields.name || !fields.description) throw new Error("frontmatter requires name and description");
  return { name: fields.name, description: fields.description, content: text.slice(match[0].length).trim() };
}

/** Every skill directory under skillsDir that holds a readable SKILL.md, ordered by directory name. */
export async function discoverSkills(skillsDir = SKILLS_DIR) {
  const entries = await readdir(skillsDir, { withFileTypes: true });
  const candidates = [];
  for (const directory of entries.filter(entry => entry.isDirectory()).map(entry => entry.name).sort()) {
    const dir = path.join(skillsDir, directory);
    const file = path.join(dir, "SKILL.md");
    let parsed;
    try {
      parsed = parseSkillFile(await readFile(file, "utf8"));
    } catch {
      continue;
    }
    candidates.push({
      path: file,
      name: parsed.name,
      description: parsed.description,
      invocation: { modelInvocable: true, userInvocable: true },
      source: "bundled",
      provider: PROVIDER_NAME,
      resourceBase: { kind: "directory", path: dir },
      rank: BUNDLED_SKILL_RANK,
      locator: file,
    });
  }
  return candidates;
}

/** The skill provider dsh's skill registry reads the bundled nanolize skills from. */
export const provider = {
  name: PROVIDER_NAME,
  async list() {
    return discoverSkills();
  },
  async get(candidate) {
    let parsed;
    try {
      parsed = parseSkillFile(await readFile(candidate.locator, "utf8"));
    } catch {
      return undefined;
    }
    return {
      path: candidate.path,
      name: candidate.name,
      description: candidate.description,
      invocation: candidate.invocation,
      source: candidate.source,
      provider: candidate.provider,
      resourceBase: candidate.resourceBase,
      content: parsed.content,
    };
  },
};

/** The first dotted version number in text, or null. */
export function parseVersion(text) {
  const match = /\d+(?:\.\d+)+/.exec(String(text ?? ""));
  return match ? match[0] : null;
}

function versionParts(version) {
  const parts = String(version).split(".").map(part => Number.parseInt(part, 10));
  while (parts.length > 1 && parts[parts.length - 1] === 0) parts.pop();
  return parts;
}

/** Whether two dotted versions name the same release: 1.2 and 1.2.0 match, 1.2.1 does not. */
export function versionMatches(found, expected = NANOLIZE_VERSION) {
  if (!found) return false;
  const a = versionParts(found);
  const b = versionParts(expected);
  return a.length === b.length && a.every((part, index) => part === b[index]);
}

/**
 * Check the nanolize command that the MCP server row starts. A missing or other release does
 * not stop the skills from loading: it logs what is wrong and how to install the right one.
 * Never rejects; resolves to what it found.
 */
export async function checkInstallation(ctx, options = {}) {
  const expected = options.expected ?? NANOLIZE_VERSION;
  const binary = options.binary ?? process.env.NANOLIZE_BIN ?? "nanolize";
  const run = options.execFile ?? promisify(execFileCallback);
  const warn = (message) => {
    try {
      (options.logger ?? ctx?.logger)?.warn?.(message);
    } catch {
      // A logger must not break the plugin.
    }
    // dsh keeps logger output in its buffer; stderr makes the warning visible in a terminal.
    if (options.stderr !== false) {
      try {
        process.stderr.write(`${message}\n`);
      } catch {
        // A closed stderr must not break the plugin.
      }
    }
  };
  let text;
  try {
    const result = await run(binary, ["--version"], { encoding: "utf8", timeout: 10_000, windowsHide: true });
    text = `${result.stdout ?? ""}\n${result.stderr ?? ""}`;
  } catch (error) {
    const missing = error?.code === "ENOENT";
    const message = missing
      ? `dsh-nanolize: "${binary}" was not found; the nanolize skills are loaded, but the MCP server row needs nanolize ${expected} on the PATH dsh starts with. Install it: ${INSTALL_COMMAND}`
      : `dsh-nanolize: could not run "${binary} --version" (${error?.message ?? error}); the nanolize skills are loaded, but the MCP server row needs nanolize ${expected}. Install it: ${INSTALL_COMMAND}`;
    warn(message);
    return { binary, found: null, ok: false, message };
  }
  const found = parseVersion(text);
  if (versionMatches(found, expected)) return { binary, found, ok: true };
  const detail = found === null ? "reported no version" : `is version ${found}`;
  const message = `dsh-nanolize: "${binary} --version" ${detail}; this plugin needs nanolize ${expected}. The nanolize skills are loaded, but the MCP server row (nanolize plugin-serve --expected-version ${expected}) will refuse to start. Install the matching release: ${INSTALL_COMMAND}`;
  warn(message);
  return { binary, found, ok: false, message };
}

/** Register the skill provider and check the installed nanolize command before the plugin activates. */
export async function apply(ctx) {
  ctx.skills.registerProvider(() => provider);
  await checkInstallation(ctx);
}
