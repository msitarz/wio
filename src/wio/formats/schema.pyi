# SPDX-License-Identifier: Apache-2.0
"""Shared schema constants, keys, delimiters, and special tokens across wio."""

from typing import Final

from wio.models.heading import HeadingLevel

SKILL_DIRECTORIES: Final[tuple[str, ...]]
"""Built-in automatic skill lookup directories searched after `skills.paths`."""

SKILL_FILE: Final[str]
"""Required skill definition filename inside each skill directory."""

WORK_ROOT_TOKEN: Final[str]
"""Special token in `stages.<name>.roots` selecting the Work's own roots."""

DESCENDANTS_ROOT_TOKEN: Final[str]
"""Special token in contract `roots` expanding to descendant Work roots."""

DEPENDENCIES_ACTION_PREFIX: Final[str]
"""Prefix for cross-Work action references targeting `depends_on` Works."""

DESCENDANTS_ACTION_PREFIX: Final[str]
"""Prefix for cross-Work action references targeting descendant Works."""

METADATA_COMMENT_OPEN: Final[str]
"""Opening line of an HTML-comment wio metadata block (`<!-- wio`)."""

METADATA_COMMENT_CLOSE: Final[str]
"""Closing delimiter of an HTML-comment wio metadata block (`-->`)."""

METADATA_FRONT_MATTER_DELIMITER: Final[str]
"""Opening and closing fence of a TOML front-matter metadata block (`+++`)."""

METADATA_MARKER_KEY: Final[str]
"""Required marker key inside front-matter metadata blocks (`wio`)."""

METADATA_MARKER_VERSION: Final[int]
"""Supported metadata marker version integer (`1`)."""

CONTRACT_METADATA_KEYS: Final[tuple[str, ...]]
"""Known wio-interpreted contract metadata keys."""

CONTRACT_OPTIONAL_KEYS: Final[tuple[str, ...]]
"""Exempt non-wio contract metadata keys (`tracks` and `[x]` table)."""

RESERVED_WORK_ID: Final[str]
"""Reserved Work id (`none`) denoting commits that belong to no Work."""

DEFAULT_CONTRACT_FILENAME: Final[str]
"""Default contract filename created by `wio contracts new` (`README.md`)."""

TEMPLATE_METADATA_KEYS: Final[tuple[str, ...]]
"""Allowed template metadata keys (`kind`, `shape`, `description`, `actions`,

`contract`).
"""

TEMPLATE_FORBIDDEN_KEY: Final[str]
"""Forbidden template metadata key (`name`, derived from the template filename)."""

DIRECTIVE_HEADING_LEVEL: Final[HeadingLevel]
"""Heading level (`2`, `##`) on which template and contract directives are read."""

DEFAULT_RULES_DIR: Final[str]
"""Hardcoded repository-relative directory holding project rulesets."""

RULESET_MANIFEST_FILENAME: Final[str]
"""Required manifest filename inside each ruleset directory (`ruleset.toml`)."""

RULESET_MANIFEST_KEYS: Final[tuple[str, ...]]
"""Allowed top-level keys of `ruleset.toml`."""

RULESET_PRESET_KEYS: Final[tuple[str, ...]]
"""Allowed keys under `[rule_presets.<name>]` in `ruleset.toml`."""

RULE_METADATA_KEYS: Final[tuple[str, ...]]
"""Allowed metadata keys in rule Markdown files (`code`, `name`, `description`)."""

EXEMPT_COMMIT_SUBJECT_PREFIXES: Final[tuple[str, ...]]
"""Git-generated commit subject prefixes exempt from requiring `Wio-*` trailers."""
