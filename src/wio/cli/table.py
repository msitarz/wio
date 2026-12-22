# SPDX-License-Identifier: Apache-2.0
"""The table of commands: one entry per subcommand of a component.

Provisional: the names `table` and `COMMANDS` may change; `Component`, `Entry`
and `component_entry` are required as written.
"""

import importlib
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, Literal

lazy from wio.check import CheckCommand
lazy from wio.config import ConfigCommand, ConfigSettings, RepositorySkills, load_config
lazy from wio.context import Compiler, Composition, ContextCommand
lazy from wio.context import Services as ContextServices
lazy from wio.context.inputs import KnownInputs
lazy from wio.context.known_work import KnownWork
lazy from wio.context.no_roots import NoRootsWarning
lazy from wio.context.pipeline import PipelineWarning
lazy from wio.contracts import (
    ContractsCommand,
    ContractViews,
    Services,
    WorkLookup,
    cached_discover,
)
lazy from wio.contracts.checking import check_works
lazy from wio.contracts.discovery import discover_works
lazy from wio.contracts.hierarchy import build_hierarchy
lazy from wio.describe import DescribeCommand, DescribeServices
lazy from wio.env import adapters as env
lazy from wio.init import InitCommand
lazy from wio.io import adapters as io
lazy from wio.io import views
lazy from wio.lock import LockCommand
lazy from wio.lock.api import check_lockfile, check_lockfile_diagnostics
lazy from wio.log.command import LogCommand
lazy from wio.log.review import ReviewCommand
lazy from wio.log.sink import LogSink
lazy from wio.models.frozen import freeze
lazy from wio.next import NextCommand, WorkSummary
lazy from wio.next.retired import RetiredDeliveryChecker
lazy from wio.rules import RulesCommand, RuleSelector, RuleTopics, check_rules
lazy from wio.rules import Services as RulesServices
lazy from wio.templates import TemplatesCatalog, TemplatesCommand, check_templates
lazy from wio.trailers import Services as TrailersServices
lazy from wio.trailers import TrailersCommand
lazy from wio.trailers.errors import TrailersError
lazy from wio.trailers.reviewed import reviewed_commit
lazy from wio.trailers.write import TrailersReviewChecker

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from wio.cli.ports import Command, CommandSpec
    from wio.contracts.ports import RetiredDeliveryChecker as RetiredDeliveryPort
    from wio.env.ports import Directories, Environment
    from wio.io.ports import FileSystem, History, Repository
    from wio.models.config import Config
    from wio.models.diagnostics import Diagnostic
    from wio.models.events import Event
    from wio.ports import EventSink, Settings

type Component = Literal[
    "check",
    "config",
    "contracts",
    "describe",
    "init",
    "lock",
    "next",
    "templates",
    "rules",
    "trailers",
    "log",
    "context",
]
"""The components of wio, so the type checker rejects any other package name."""


@dataclass(frozen=True)
class Entry:
    """One subcommand: how to describe it and how to wire it, kept apart."""

    package: Component
    """The component whose package provides the command."""

    describe: Callable[[], CommandSpec]
    """Describe the command without wiring it or loading its implementation.

    It does no I/O and raises nothing in a working installation, because it
    runs for every entry on every run.
    """

    wire: Callable[[], Command]
    """Build the command with the adapters its component needs.

    It runs once, and only when the subcommand was chosen.
    """


def component_entry(package: Component, wire: Callable[[], Command]) -> Entry:
    """Make the entry of a component's command.

    The entry's `describe` imports `wio.<package>` and returns its `describe()`,
    a function every component's package provides. It does no I/O and raises
    nothing in a working installation.

    Args:
        package: The component, a name the type checker restricts.
        wire: Builds the command when its subcommand is chosen.

    Returns:
        The entry for the table.
    """

    def describe() -> CommandSpec:
        """Import the component's package and describe its command.

        Returns:
            The command spec the package's `describe()` returns.
        """
        spec: CommandSpec = importlib.import_module(f"wio.{package}").describe()
        return spec

    return Entry(package=package, describe=describe, wire=wire)


def _config() -> Command:
    """Wire `wio config` to the local disk and the git repository."""
    repository = io.GitRepository(env.ProcessEnvironment())
    return ConfigCommand(repository, io.LocalFileSystem())


def _templates() -> Command:
    """Wire `wio templates` to the local disk, the git repository and the config."""
    repository = io.GitRepository(env.ProcessEnvironment())
    files = io.LocalFileSystem()
    return TemplatesCommand(ConfigSettings(repository, files), repository, files)


def _contracts() -> Command:
    """Wire `wio contracts` to the project's ports and the system's randomness."""
    return ContractsCommand(_contracts_services())


def _contracts_services() -> Services:
    """Connect contract readers and writers to the current project."""
    environment = env.ProcessEnvironment()
    repository = io.GitRepository(environment)
    files = io.LocalFileSystem()
    settings = ConfigSettings(repository, files)
    catalog = TemplatesCatalog(settings, repository, files)
    retired = RetiredDeliveryChecker(io.GitHistory(environment))
    return Services(
        settings, repository, files, catalog, env.SystemEntropy(), environment, retired
    )


def _rules() -> Command:
    """Wire `wio rules` to the project's ports."""
    environment = env.ProcessEnvironment()
    repository = io.GitRepository(environment)
    files = io.LocalFileSystem()
    settings = ConfigSettings(repository, files)
    catalog = TemplatesCatalog(settings, repository, files)
    works = WorkLookup(settings, repository, catalog, files, [files])
    return RulesCommand(RulesServices(settings, repository, files, environment, works))


@dataclass(frozen=True)
class _ContextEventSink:
    """Defer `LogSink` construction until `wio context` delivers a bundle."""

    environment: Environment
    directories: Directories
    repository: Repository
    files: FileSystem
    settings: Settings

    def write(self, event: Event) -> None:
        """Forward the event to `LogSink` using the current project's log config.

        Any failure while loading settings or constructing the sink is reported
        as a warning and never raised, matching the `EventSink` port contract.

        Args:
            event: The `context` event to record.
        """
        try:
            config = self.settings.load()
            sink = LogSink(
                self.environment,
                env.SystemClock(),
                self.directories,
                self.repository,
                self.files,
                io.SystemStdio(),
                config.harnesses,
                config.prefer_harness,
                config.log,
            )
        except Exception as error:  # noqa: BLE001 - EventSink never raises
            with suppress(Exception):
                io.SystemStdio().stderr.write(
                    f"warning: the event log could not be written: {error}\n"
                )
            return
        sink.write(event)


@dataclass(frozen=True)
class _ContextReviewedCommit:
    """Close `wio.trailers.reviewed.reviewed_commit` over history and settings."""

    history: History
    settings: Settings

    def find(self, action: str, stage: str) -> str | None:
        """Find the first commit from `HEAD` down that is not a pure gate commit.

        Args:
            action: The action of the gate.
            stage: The stage of the gate.

        Returns:
            The full commit id, or `None` when none exists.
        """
        return reviewed_commit(
            action, stage, self.history, self.settings.load().trailers.reader
        )


@dataclass(frozen=True)
class _ContextLockChecker:
    """Adapt `wio.lock.api.check_lockfile` to `wio.context.ports.LockChecker`."""

    repository: Repository
    files: FileSystem
    settings: Settings
    skills: RepositorySkills

    def check(self) -> tuple[str | None, tuple[str, ...]]:
        """Check `.agents/wio/wio.lock` against the working tree."""
        return check_lockfile(
            self.repository.root(), self.settings.load(), self.files, self.skills
        )


def _context() -> Command:
    """Wire `wio context` to the project's ports."""
    contracts = _contracts_services()
    settings, repository, files = (
        contracts.settings,
        contracts.repository,
        contracts.files,
    )
    discover = cached_discover()
    works = WorkLookup(
        settings, repository, contracts.catalog, files, [files], discover=discover
    )
    views = ContractViews(contracts, discover=discover)
    skills = RepositorySkills(repository, files, settings)
    composer = Composition(
        views,
        RuleSelector(settings, repository, files, works),
        RuleTopics(repository, files),
        skills,
        settings,
        repository,
        files,
        contracts.environment,
    )
    directories = env.ProcessDirectories(contracts.environment)
    events = _ContextEventSink(
        contracts.environment, directories, repository, files, settings
    )
    reviewed = _ContextReviewedCommit(io.GitHistory(contracts.environment), settings)
    services = ContextServices(
        repository,
        files,
        contracts.environment,
        directories,
        settings,
        events,
        reviewed,
        _ContextLockChecker(repository, files, settings, skills),
    )
    return ContextCommand(
        services,
        Compiler(
            composer,
            (
                KnownWork(views),
                KnownInputs(settings, works),
                PipelineWarning(works),
                NoRootsWarning(settings, works),
            ),
        ).compile,
    )


def trailers_command(events: EventSink | None = None) -> Command:
    """Wire `wio trailers` to git, the contracts component and a sink.

    Args:
        events: An override for the clone log that receives recorded reviews.

    Returns:
        The command, whose forms read the config, the history and the Works through
        the adapters, look a Work up in the working tree and then in `HEAD` and, for
        a commit message, in the index and then in `HEAD`, and select the rules of a
        stage with a `RuleSelector` over the working tree.

    Raises:
        TrailersError: If the working directory is not inside a git repository.
        ConfigurationError: If the config cannot be loaded, because the Works
            directory that the index view lists comes from it.
    """
    return TrailersCommand(_trailers_services(events))


def _trailers_services(events: EventSink | None = None) -> TrailersServices:
    """Build the shared review and record services over the local adapters."""
    environment = env.ProcessEnvironment()
    repository = io.GitRepository(environment)
    history = io.GitHistory(environment)
    files = io.LocalFileSystem()
    settings = ConfigSettings(repository, files)
    catalog = TemplatesCatalog(settings, repository, files)
    root = _root(repository)
    head = views.HeadFiles(history, root)
    config = settings.load()
    works = Path(config.works.dir)
    index = views.IndexFiles(repository, history, files, root, works)
    tree = WorkLookup(settings, repository, catalog, files, [files, head])
    staged = WorkLookup(settings, repository, catalog, files, [index, head])
    if events is None:
        events = LogSink(
            environment,
            env.SystemClock(),
            env.ProcessDirectories(environment),
            repository,
            files,
            io.SystemStdio(),
            config.harnesses,
            config.prefer_harness,
            config.log,
        )
    selector = RuleSelector(settings, repository, files, tree)
    return TrailersServices(settings, tree, history, staged, files, selector, events)


def _lock() -> Command:
    """Wire `wio lock` to the local repository, filesystem, settings, and skills."""
    environment = env.ProcessEnvironment()
    repository = io.GitRepository(environment)
    files = io.LocalFileSystem()
    settings = ConfigSettings(repository, files)
    return LockCommand(
        repository,
        files,
        settings,
        RepositorySkills(repository, files, settings),
    )


def _log() -> Command:
    """Wire the log command to the local repository and filesystem."""
    environment = env.ProcessEnvironment()
    return LogCommand(
        io.GitRepository(environment),
        env.ProcessDirectories(environment),
        io.LocalFileSystem(),
        _review,
    )


def _review() -> ReviewCommand:
    """Supply the log review form with the checker and sink used by trailers."""
    services = _trailers_services()
    return ReviewCommand(TrailersReviewChecker(services), services.events)


def _root(repository: Repository) -> Path:
    """Find the root of the repository, or say that there is none."""
    try:
        return repository.root()
    except RuntimeError as error:
        raise TrailersError(str(error)) from error


def _describe() -> Command:
    """Wire `wio describe` with best-effort local ports."""
    environment = env.ProcessEnvironment()
    return DescribeCommand(
        DescribeServices(
            io.GitRepository(environment),
            io.LocalFileSystem(),
            environment,
            env.ProcessDirectories(environment),
        )
    )


def _init() -> Command:
    """Wire `wio init` to the local git repository, filesystem, and environment."""
    environment = env.ProcessEnvironment()
    return InitCommand(io.GitRepository(environment), io.LocalFileSystem(), environment)


@dataclass(frozen=True)
class _NextWorkSource:
    """Adapt `wio.contracts` discovery and lookup to `wio.next.WorkSource`."""

    settings: Settings
    repository: Repository
    files: FileSystem
    lookup: WorkLookup

    def load(self) -> Sequence[WorkSummary]:
        """Discover active Works and resolve their action pipelines."""
        config = self.settings.load()
        discovery = discover_works(self.repository.root(), config.works, self.files)
        hierarchy = build_hierarchy(discovery.works, config.works.hierarchy)
        summaries: list[WorkSummary] = []
        for work in discovery.works:
            parent = hierarchy.parent.get(work.path)
            pipelines = {
                name: tuple(stages)
                for name in config.actions
                if (stages := self.lookup.pipeline(work.id, name))
            }
            summaries.append(
                WorkSummary(
                    id=work.id,
                    title=work.title,
                    parent_id=parent.id if parent is not None else None,
                    depends_on=work.depends_on,
                    pipelines=freeze(pipelines),
                )
            )
        return tuple(summaries)


def _next() -> Command:
    """Wire `wio next` to read-only settings, git history, and contracts."""
    contracts = _contracts_services()
    lookup = WorkLookup(
        contracts.settings,
        contracts.repository,
        contracts.catalog,
        contracts.files,
        [contracts.files],
    )
    return NextCommand(
        contracts.settings,
        io.GitHistory(contracts.environment),
        _NextWorkSource(
            contracts.settings, contracts.repository, contracts.files, lookup
        ),
        contracts.environment,
    )


@dataclass(frozen=True)
class _FixedSettings:
    """Serve an already-loaded `Config` as a `Settings` port without re-reading."""

    config: Config

    def load(self) -> Config:
        """Return the pre-loaded `Config`."""
        return self.config


@dataclass(frozen=True)
class _CheckConfigLoader:
    """Adapt `wio.config.load_config` to `wio.check.ports.ConfigLoader`."""

    repository: Repository
    files: FileSystem

    def load(self) -> tuple[Config | None, tuple[Diagnostic, ...]]:
        """Load and validate `.agents/wio/config.toml` once."""
        loaded = load_config(self.repository, self.files)
        return (loaded.config, loaded.diagnostics)


@dataclass(frozen=True)
class _CheckTemplatesChecker:
    """Adapt `wio.templates.check_templates` to `TemplatesChecker`."""

    repository: Repository
    files: FileSystem

    def check(self, config: Config) -> tuple[Diagnostic, ...]:
        """Validate all project templates against `config`."""
        return check_templates(self.repository.root(), config, self.files)


@dataclass(frozen=True)
class _CheckContractsChecker:
    """Adapt `wio.contracts.checking.check_works` to `ContractsChecker`."""

    repository: Repository
    files: FileSystem
    retired: RetiredDeliveryPort

    def check(self, config: Config) -> tuple[Diagnostic, ...]:
        """Validate all project Work contracts against `config`."""
        catalog = TemplatesCatalog(_FixedSettings(config), self.repository, self.files)
        return check_works(
            self.repository.root(),
            config,
            self.files,
            catalog,
            retired=self.retired,
        )


@dataclass(frozen=True)
class _CheckRulesChecker:
    """Adapt `wio.rules.check_rules` to `RulesChecker`."""

    repository: Repository
    files: FileSystem

    def check(self, config: Config) -> tuple[Diagnostic, ...]:
        """Validate all project rules against `config`."""
        return check_rules(self.repository.root(), config, self.files)


@dataclass(frozen=True)
class _CheckLockChecker:
    """Adapt `wio.lock.api.check_lockfile_diagnostics` to `LockChecker`."""

    repository: Repository
    files: FileSystem

    def check(self, config: Config) -> tuple[Diagnostic, ...]:
        """Validate `.agents/wio/wio.lock` against the working tree when present."""
        skills = RepositorySkills(self.repository, self.files, _FixedSettings(config))
        return check_lockfile_diagnostics(
            self.repository.root(), config, self.files, skills
        )


def _check() -> Command:
    """Wire `wio check` to the config loader and all four downstream checkers."""
    environment = env.ProcessEnvironment()
    repository = io.GitRepository(environment)
    files = io.LocalFileSystem()
    retired = RetiredDeliveryChecker(io.GitHistory(environment))
    return CheckCommand(
        _CheckConfigLoader(repository, files),
        _CheckTemplatesChecker(repository, files),
        _CheckContractsChecker(repository, files, retired),
        _CheckRulesChecker(repository, files),
        _CheckLockChecker(repository, files),
    )


COMMANDS: Final[Sequence[Entry]] = (
    component_entry("check", _check),
    component_entry("config", _config),
    component_entry("context", _context),
    component_entry("contracts", _contracts),
    component_entry("describe", _describe),
    component_entry("init", _init),
    component_entry("lock", _lock),
    component_entry("log", _log),
    component_entry("next", _next),
    component_entry("rules", _rules),
    component_entry("templates", _templates),
    component_entry("trailers", trailers_command),
)
"""Every subcommand of wio, one entry for each component that has a command."""
