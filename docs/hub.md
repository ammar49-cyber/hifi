# The hifi hub

The hub is hifi's package/registry layer - the way people share
repositories and reusable history. Design doc; the server lands post-0.1.0,
but the CLI surface ships now so scripts written against it are stable.

## What people can do with it

| Command | What it does |
|---------|--------------|
| `hifi hub publish` | push the current repository to the hub (creates it if absent) |
| `hifi hub install <name>` | clone a published repository by short name |
| `hifi hub search <text>` | find published repositories |
| `hifi hub info <name>` | metadata: description, default branch, latest tag |
| `hifi hub list` | the user's published repositories |
| `hifi hub unpublish <name>` | remove a repository from the hub |
| `hifi hub whoami` | verify the stored credentials |

Short names resolve on the hub: `hifi hub install ammar/hifi` behaves
like a full clone of the published repository, plus a local alias.

## Model

- A hub account maps to a namespace: `<user>/<repo>` is the canonical
  repository name. Publishing from a local repo records its name.
- The hub speaks the SAME smart HTTP endpoints hifi already uses
  (info/refs + upload-pack), so a hub is just a hifi-aware host with
  an index. No new wire protocol.
- Push uses receive-pack (Phase 7); publish v0 wraps the same command
  with hub naming and defaults.

## CLI surface now, server later

`hifi hub` ships as a stub that prints the planned subcommands and
exits non-zero until the hub service exists - the namespace is
reserved so the commands never change shape under users' scripts.

## Credentials

Stored in hifi's config (never in the repository), section:

    [hub]
        user = <name>
        token = <token>

`hifi hub whoami` validates against the hub. Tokens are never logged.
