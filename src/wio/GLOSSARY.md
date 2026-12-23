# Glossary of `src/wio`

Terms of the architecture of wio's source. They bind to this directory and its
descendants, and the nearest `GLOSSARY.md` wins. The terms of the engine are in
the [repository glossary](../../GLOSSARY.md).

| Term | Meaning |
| --- | --- |
| Component | The package under `src/wio` of one subcommand (the packages named by `Component` in [the CLI command table](cli/table.py), including `check`). `cli` is the composition root, `errors` holds the errors that packages share, and `models`, `formats`, `io`, `env`, and `ports` are shared layers, so none of them is a component. |
| Port | A `typing.Protocol` declared in a `.pyi` stub, saying what a package needs from the outside. Its consumer owns it, in `<package>/ports.pyi`, except the ports of `wio.io` and `wio.env`, which those packages own, and the ports in `src/wio/ports.pyi`, which two or more components consume identically. |
| Adapter | The implementation of a port: one per port, or for a port of `wio.env` one for each supported platform where its behavior differs. Only `wio.cli` and the unit and integration tests import adapters. |
| Environment | The `wio.env` port for what the process knows about its surroundings: its environment variables and its working directory. It is the only way `src/wio` learns the working directory, and `ProcessEnvironment` is the one place that reads it. It is not the `Environment` of a deployment or a virtual environment. |
| Envelope | The context the event sink stamps on an event log entry, alongside the format version and event type. It carries the time, working directory and harness details. [Event models](models/events.py). |
| Harness | The agent program that runs a session, such as Antigravity (`agy`), Claude Code, or Codex. The top-level [harnesses](config/README.md#harnesses) table names the environment variables by which wio recognizes it. |
| Harness session | A run of one agent within its harness, identified as the harness names its transcript. A Codex subagent's thread or an Antigravity subagent's conversation is its session; its immediate caller (such as a main Codex session) is `parent`, and its top-level conversation (such as Antigravity's root conversation) is `root`. |
| Configured threshold | An explicit UTF-8 byte limit from `[bundle.harnesses.<name>].size_threshold` or `bundle.size_threshold` in [the config model](models/config.py) (`None` when neither is set, or the minimum across matched harnesses on ambiguous multi-harness sessions). Used by `wio context` for inline-only bundle body-size warnings ([delivery.pyi](formats/delivery.pyi)). |
| Effective threshold | The integer UTF-8 byte limit used for automatic harness temporary-file delivery across `wio context` and `wio describe`: the configured threshold when set, or `DEFAULT_SIZE_THRESHOLD` (`4096` bytes) when unset, taking the minimum across matched harnesses on ambiguous multi-harness sessions ([delivery.pyi](formats/delivery.pyi)). |
