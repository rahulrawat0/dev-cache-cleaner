# dev-cache-cleaner

Your disk is full. It is probably `node_modules`.

Old projects quietly keep gigabytes of regenerable caches: `node_modules`,
`__pycache__`, `.next`, Rust `target`, Xcode `DerivedData` and friends.
This tool finds them, shows how much each one eats and how long it has
been untouched, and deletes only the ones you confirm. **Dry-run by
default** — it reports first and deletes nothing until you say so.
Offline, zero dependencies, Python 3.10+.

## Install

```bash
pip install git+https://github.com/rahulrawat0/dev-cache-cleaner
```

Or run it without installing:

```bash
git clone https://github.com/rahulrawat0/dev-cache-cleaner
cd dev-cache-cleaner
PYTHONPATH=src python -m dev_cache_cleaner.cli examples/demo-project
```

## Use

```bash
dev-cache-cleaner ~/projects            # report only (dry run)
dev-cache-cleaner --min-size 100 ~/projects   # only caches 100 MB+
dev-cache-cleaner --older-than 90 ~/projects  # untouched for 90+ days
dev-cache-cleaner --sort age ~/projects       # oldest first
dev-cache-cleaner --json ~/projects           # machine-readable output
dev-cache-cleaner --delete ~/projects         # delete, after confirmation
dcc ~/projects                                # short alias
```

Example output on the bundled demo project:

```text
$ dev-cache-cleaner examples/demo-project
    4.9 KB  examples/demo-project/node_modules  [node, 1 files, untouched 0d, back via: npm/yarn/pnpm install]
    2.0 KB  examples/demo-project/__pycache__  [python, 1 files, untouched 0d, back via: recreated when Python runs]

2 cache(s), 6.8 KB total reclaimable.
Dry run only — nothing deleted. Add --delete to remove them.
```

## What it looks for

Only well-known directories that their tool regenerates on the next
install, build or run:

| Directory | Comes back via |
|---|---|
| `node_modules`, `.next`, `.nuxt`, `.turbo`, `.parcel-cache` | install / build |
| `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.tox` | running Python / the tool |
| `target` (only next to `Cargo.toml` or `pom.xml`) | `cargo build` / `mvn package` |
| `.gradle`, `vendor/bundle`, `.terraform` | Gradle / `bundle install` / `terraform init` |
| `Pods`, `DerivedData` | `pod install` / Xcode |
| `.cache` | the owning tool |

Build-output folders like `dist` and `build` are deliberately **not**
listed — they can contain hand-made files. A folder named `target` is
only treated as a build cache when a Rust or Maven project file sits
next to it, so a photo folder called `target` is never touched.

## Safety rules

- **Dry-run by default.** `--delete` still asks for confirmation;
  `--yes` skips the prompt for scripts.
- **Symlinks are never followed**, counted or deleted.
- Before deleting, every path is re-checked: it must be inside the
  folder you scanned, be a real directory, and still match a known
  cache name. Anything else is refused.
- Nested caches are counted once (a `node_modules` inside
  `node_modules` is not double-counted), and `.git` is never entered.
- Exit codes: `0` ok, `2` bad path — safe to use in scripts and CI.

Deleting a cache never deletes your source code, but the next
install/build of that project will need to download or rebuild it, so
prefer `--older-than` for projects you still work on daily.

## Tests

```bash
pip install pytest
python -m pytest tests/ -q   # 12 tests
```

## License

MIT — see [LICENSE](LICENSE).
