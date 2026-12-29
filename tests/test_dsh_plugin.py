# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The DeepSeek Harness plugin bundle in .dsh-plugin: manifest, patch rows, version pin and skill mirror."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / ".dsh-plugin"
SKILLS = ROOT / "nanolize" / "skills"
SYNC = ROOT / "scripts" / "sync_dsh_skills.py"


def _skill_files(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


class DshPluginBundleTests(unittest.TestCase):
    def test_package_is_a_public_dsh_bundle_with_its_own_semver(self):
        manifest = json.loads((PLUGIN / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "dsh-nanolize")
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")  # dsh checks semver.valid(version)
        self.assertFalse(manifest.get("private"), "dsh and the plugin index skip private packages")
        self.assertEqual(manifest["dsh"]["bundle"]["patch"], "./cordis.patch.yml")
        self.assertEqual(manifest["engines"]["dsh"], ">=0.4.0-rc.1")
        for name in ("index.js", "cordis.patch.yml", "skills", "README.md"):
            self.assertIn(name, manifest["files"])
            self.assertTrue((PLUGIN / name).exists(), name)

    def test_the_patch_adds_the_skill_provider_and_a_managed_mcp_server_row(self):
        patch = (PLUGIN / "cordis.patch.yml").read_text(encoding="utf-8")
        self.assertRegex(patch, r"- id: nanolize-skills\s*\n\s*name: dsh-nanolize")
        self.assertRegex(patch, r"- id: mcp-server-nanolize\s*\n\s*name: '@deepseek-ai/dsh-mcp-manager/server'")
        self.assertRegex(patch, r"\n\s*serverName: nanolize")
        self.assertRegex(patch, r"\n\s*transport: stdio")
        self.assertRegex(patch, r"\n\s*command: nanolize")
        self.assertRegex(patch, r"\n\s*args: \['plugin-serve', '--expected-version', '[^']+'\]")
        self.assertRegex(patch, r"\n\s*toolCallTimeoutMs: 1800000")
        self.assertRegex(patch, r"\n\s*toolLoading: on-demand")

    def test_the_nanolize_version_is_pinned_in_the_patch_the_provider_the_launcher_and_the_package(self):
        patch = (PLUGIN / "cordis.patch.yml").read_text(encoding="utf-8")
        expected = re.search(r"'--expected-version', '([^']+)'", patch).group(1)
        launcher = (ROOT / "scripts" / "plugin_mcp_launcher.py").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^EXPECTED_VERSION = "([^"]+)"', launcher, re.M).group(1), expected)
        provider = (PLUGIN / "index.js").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^export const NANOLIZE_VERSION = "([^"]+)"', provider, re.M).group(1), expected)
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^version = "([^"]+)"', pyproject, re.M).group(1), expected)
        package = (ROOT / "nanolize" / "__init__.py").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^__version__ = "([^"]+)"', package, re.M).group(1), expected)

    def test_the_skills_directory_is_the_mirror_of_the_reviewed_skills(self):
        self.assertEqual(_skill_files(PLUGIN / "skills"), _skill_files(SKILLS))
        check = subprocess.run([sys.executable, str(SYNC), "--check"], capture_output=True, text=True)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_every_mirrored_skill_has_a_skill_file_with_a_name_and_description(self):
        names = sorted(path.name for path in (PLUGIN / "skills").iterdir() if path.is_dir())
        self.assertEqual(names, ["nanolize", "nanolize-product", "nanolize-run", "simplify-code"])
        for name in names:
            text = (PLUGIN / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            frontmatter = re.match(r"^---\n(.*?)\n---\n", text, re.S)
            self.assertIsNotNone(frontmatter, name)
            self.assertRegex(frontmatter.group(1), rf"(?m)^name: {re.escape(name)}$")
            self.assertRegex(frontmatter.group(1), r"(?m)^description: \S")


if __name__ == "__main__":
    unittest.main()
