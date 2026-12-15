# Private infrastructure names stay out of the repo

The repo is public, but the machines and storage it runs on are not ours to describe. Machines appear only by alias (`laptop`, `cpu-48`, `a100`), and real hostnames, storage locations and paths live in a gitignored `local.toml`. A guard script blocks any commit or push that contains a name from a local denylist or a likely secret. Scripts are given only the project's own storage prefix.

## Consequences

Anyone reproducing a result supplies their own `local.toml`. Run records name a machine alias, so reported compute is tied to a class of machine and not to a specific host.
