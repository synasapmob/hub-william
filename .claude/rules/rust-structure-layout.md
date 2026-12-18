---
paths:
  - "**/*.rs"
---

# Rust structure layout

How to lay out files and modules in every Rust crate of this repository.

## Modules

- A module with submodules is a folder with a `mod.rs`: `object_storage/mod.rs`
  and `object_storage/tests.rs`. Never put `object_storage.rs` next to an
  `object_storage/` folder.
- A module without submodules stays a single file: `keys.rs`.
- Tests follow the folder they test: `tests.rs` and `database_tests.rs` sit
  inside the module folder. A module that keeps its tests in a `tests/` folder
  keeps them there.

## Group files that share a name

- When two or more files in a folder start with the same name, move them into a
  folder with that name. Example: `usage.rs` and `usage_report.rs` become
  `usage/mod.rs` and `usage/report.rs`.
- Drop the shared prefix inside the folder: `usage/report.rs`, not
  `usage/usage_report.rs`.
- A file that only one module uses, such as a script it reads with
  `include_str!`, goes in that module's folder along with its test. Example:
  `install.rs`, `gateway.sh` and `gateway_sh_test.py` become `install/mod.rs`,
  `install/gateway.sh` and `install/gateway_sh_test.py`.

## Nesting a module deeper

- Change the `super::` paths it uses: `super::database_error` becomes
  `super::super::database_error`.
- Change the paths that import it: `usage_report::` becomes `usage::report::`.
- Check that `pub(super)` items can still be reached from where they are used.
- `include_str!` paths resolve from the file that calls them, so keep the
  included file beside it.

## Moving files

- Move with `git mv` so history follows the file.
- Search the whole repository for the old path before you finish, not only the
  Rust code: config files, scripts, docs and READMEs often name files by path.
- Run these in the crate's folder:
  - `cargo fmt --check`
  - `cargo check --all-targets`, with every feature the crate's `Cargo.toml`
    defines (for example `--features database-tests`)
  - `cargo test`
- If a Python test moved, run its folder:
  `python3 scripts/served/served_run_tests.py <folder>`.
- If a script generates or reads a file that moved, run that script's check.
  Example: `pnpm catalogue:check` after moving `gateway.sh`.
