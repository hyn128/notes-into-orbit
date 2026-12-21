#!/usr/bin/env python3
"""Back up a vault folder before reorganizing it.

  python3 vault_backup.py <vault> [backup folder]

Writes <vault name>-backup-YYYYMMDD-HHMMSS.zip next to the vault folder (or into the backup folder given), with
every file in the vault, hidden folders such as .obsidian/ included and .git/ left out. Then opens the zip again
and checks that every file is in it with the same size. The vault itself is not changed.

To restore: unzip it into an empty folder and compare, or copy single files back.
"""
import os
import sys
import time
import zipfile

SKIP = {".git"}


def files_of(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP)
        for n in sorted(files):
            p = os.path.join(d, n)
            if os.path.isfile(p) and not os.path.islink(p):
                yield p


def backup(root, dest=None):
    root = os.path.abspath(root)
    dest = os.path.abspath(dest or os.path.dirname(root))
    if dest == root or dest.startswith(root + os.sep):
        raise SystemExit("The backup must go outside the vault folder.")
    os.makedirs(dest, exist_ok=True)
    name = f"{os.path.basename(root)}-backup-{time.strftime('%Y%m%d-%H%M%S')}.zip"
    out = os.path.join(dest, name)
    sizes = {}
    with zipfile.ZipFile(out, "x", zipfile.ZIP_DEFLATED) as z:
        for p in files_of(root):
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            z.write(p, rel)
            sizes[rel] = os.path.getsize(p)
    with zipfile.ZipFile(out) as z:
        got = {i.filename: i.file_size for i in z.infolist()}
        bad = z.testzip()
    missing = [r for r, n in sizes.items() if got.get(r) != n]
    if bad or missing:
        raise SystemExit(f"Backup check failed: {bad or ', '.join(missing[:5])}. Do not reorganize.")
    total = sum(sizes.values())
    return out, len(sizes), total


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    out, n, total = backup(args[0], args[1] if len(args) > 1 else None)
    print(f"backup: {out}\n{n} files, {total:,} bytes, checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
