# SPDX-License-Identifier: Apache-2.0
"""Shared immutable schema vocabulary used by format owners and descriptions."""

SKILL_DIRECTORIES = (".agents/skills", ".claude/skills")
SKILL_FILE = "SKILL.md"
WORK_ROOT_TOKEN = "@work"
DESCENDANTS_ROOT_TOKEN = "@descendants"
DEPENDENCIES_ACTION_PREFIX = "@dependencies:"
DESCENDANTS_ACTION_PREFIX = "@descendants:"
METADATA_COMMENT_OPEN = "<!-- wio"
METADATA_COMMENT_CLOSE = "-->"
METADATA_FRONT_MATTER_DELIMITER = "+++"
METADATA_MARKER_KEY = "wio"
METADATA_MARKER_VERSION = 1
CONTRACT_METADATA_KEYS = ("id", "template", "roots", "depends_on", "actions")
CONTRACT_OPTIONAL_KEYS = ("tracks", "x")
RESERVED_WORK_ID = "none"
DEFAULT_CONTRACT_FILENAME = "README.md"
TEMPLATE_METADATA_KEYS = ("kind", "shape", "description", "actions", "contract")
TEMPLATE_FORBIDDEN_KEY = "name"
DIRECTIVE_HEADING_LEVEL = 2
DEFAULT_RULES_DIR = ".agents/wio/rules"
RULESET_MANIFEST_FILENAME = "ruleset.toml"
RULESET_MANIFEST_KEYS = ("description", "families", "rule_presets")
RULESET_PRESET_KEYS = ("rules_include", "rules_exclude")
RULE_METADATA_KEYS = ("code", "name", "description")
EXEMPT_COMMIT_SUBJECT_PREFIXES = (
    "Merge ",
    "Revert ",
    "Reapply ",
    "fixup! ",
    "squash! ",
)
