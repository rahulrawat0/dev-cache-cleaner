"""Command-line interface for dev-cache-cleaner.

Dry-run by default: it only reports. Deletion needs --delete and an
interactive confirmation (or --yes for scripts).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import CacheEntry, delete_entries, human_size, scan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dev-cache-cleaner",
        description=(
            "Find regenerable dev caches (node_modules, __pycache__, "
            ".next, target, ...) eating your disk, and delete them safely. "
            "Reports only unless --delete is given."
        ),
    )
    parser.add_argument(
        "paths", nargs="*", default=["."],
        help="folders to scan (default: current folder)",
    )
    parser.add_argument(
        "--min-size", type=float, default=0, metavar="MB",
        help="only show caches at least this many MB (default: 0)",
    )
    parser.add_argument(
        "--older-than", type=float, default=None, metavar="DAYS",
        help="only show caches untouched for at least this many days",
    )
    parser.add_argument(
        "--sort", choices=("size", "age"), default="size",
        help="sort by size (default) or by age, oldest first",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument(
        "--delete", action="store_true",
        help="delete the listed caches (asks for confirmation first)",
    )
    parser.add_argument(
        "--yes", action="store_true",
        help="skip the confirmation prompt (only with --delete)",
    )
    return parser


def _entry_dict(entry: CacheEntry) -> dict:
    return {
        "path": str(entry.path),
        "category": entry.category,
        "size_bytes": entry.size_bytes,
        "size": human_size(entry.size_bytes),
        "file_count": entry.file_count,
        "age_days": round(entry.age_days, 1),
        "regenerated_by": entry.regen_hint,
    }


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    min_bytes = int(args.min_size * 1024 * 1024)

    all_entries: list[tuple[Path, CacheEntry]] = []
    for raw in args.paths:
        root = Path(raw)
        try:
            found = scan(root, min_bytes=min_bytes, older_than_days=args.older_than)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        all_entries.extend((root, entry) for entry in found)

    if args.sort == "age":
        all_entries.sort(key=lambda pair: pair[1].modified_at)
    else:
        all_entries.sort(key=lambda pair: pair[1].size_bytes, reverse=True)

    total = sum(entry.size_bytes for _root, entry in all_entries)

    if args.json:
        print(json.dumps({
            "caches": [_entry_dict(entry) for _root, entry in all_entries],
            "total_bytes": total,
            "total": human_size(total),
            "deleted": False,
        }, indent=2))
        if not args.delete:
            return 0
    else:
        if not all_entries:
            print("No known dev caches found. Disk is clean (or scan a bigger folder).")
            return 0
        for _root, entry in all_entries:
            print(
                f"{human_size(entry.size_bytes):>10}  {entry.path}  "
                f"[{entry.category}, {entry.file_count} files, "
                f"untouched {entry.age_days:.0f}d, back via: {entry.regen_hint}]"
            )
        print(f"\n{len(all_entries)} cache(s), {human_size(total)} total reclaimable.")

    if not args.delete:
        if not args.json:
            print("Dry run only — nothing deleted. Add --delete to remove them.")
        return 0

    if not args.yes:
        try:
            answer = input(
                f"Delete these {len(all_entries)} cache(s) and free "
                f"{human_size(total)}? [y/N] "
            ).strip().lower()
        except EOFError:
            answer = ""
        if answer not in ("y", "yes"):
            print("Cancelled. Nothing deleted.")
            return 0

    deleted_total = 0
    for root, entry in all_entries:
        try:
            delete_entries([entry], root)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        deleted_total += entry.size_bytes
        print(f"deleted {entry.path}")
    print(f"Freed {human_size(deleted_total)}. Caches regenerate on next install/build.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
