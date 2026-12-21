#!/usr/bin/env python3
"""Obsidian plugins. Installs community plugins into a vault so they are ready when the vault opens in Obsidian.

Usage: python3 obsidian_plugins.py list
       python3 obsidian_plugins.py install <vault path> <plugin id> [<plugin id> ...] [--dry-run]
       python3 obsidian_plugins.py file-recovery <vault path>

  list     the plugins setup offers, with what each does.
  install  downloads manifest.json, main.js and styles.css (when there is one) from the latest release of
           the plugin's own GitHub repository, puts them in <vault>/.obsidian/plugins/<id>/, adds the id to
           <vault>/.obsidian/community-plugins.json, and adds it to "obsidian_plugins" in vault.json so the
           next session can ask whether the plugins were turned on.

  file-recovery  makes sure Obsidian's core plugin File recovery (note snapshots) is on in
           <vault>/.obsidian/core-plugins.json. Without that file it changes nothing: a new vault gets Obsidian's
           defaults when it first opens, and writing a partial file could turn other core plugins off.

This is the only script here that uses the network, and only for these downloads from github.com.
A plugin folder that already exists is left as it is. Nothing is deleted.

Obsidian keeps community plugins off until the user turns them on, once per vault: when the vault is opened,
Obsidian asks whether to trust its author and enable plugins. That answer is kept by the Obsidian app, not in
the vault, so no script can give it. The script prints the steps for the user.
"""
import json
import os
import sys
import urllib.error
import urllib.request

sys.dont_write_bytecode = True

# id: (repository, name, what it does, reviewed by Obsidian staff per the community list on 2026-12-21)
PLUGINS = {
    "obsidian-excalidraw-plugin": ("zsviczian/obsidian-excalidraw-plugin", "Excalidraw",
                                   "draw and edit Excalidraw diagrams inside Obsidian and save them in the vault", True),
    "vscode-editor": ("sunxvming/obsidian-vscode-editor", "VSCode Editor",
                      "open and edit files Obsidian does not open by itself (code, config) by file extension", True),
    "show-hidden-files": ("witi42/obsidian-show-hidden-files", "Show Hidden Files",
                          "show hidden folders and files (such as .vault/) in the file list. Desktop only", False),
    "note-width-changer": ("pramodexe/obsidian-note-width-changer", "Note Width Changer",
                           "set the width of the note text with a slider", False),
}
FILES = (("manifest.json", True), ("main.js", True), ("styles.css", False))
STEPS = """Left for you, once:
1. Open this folder as a vault in Obsidian.
2. When Obsidian asks whether to trust the author of this vault and enable plugins, turn them on.
   If it does not ask: Settings > Community plugins > Turn on community plugins.
3. Check that these plugins are switched on in the same list: {names}"""


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "vault-plugin-installer"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def install(root, ids, dry=False):
    root = os.path.abspath(root)
    unknown = [i for i in ids if i not in PLUGINS]
    if unknown:
        print("Unknown plugin id: " + ", ".join(unknown) + ". See: python3 obsidian_plugins.py list")
        return 2
    done = []
    for pid in ids:
        repo = PLUGINS[pid][0]
        dest = os.path.join(root, ".obsidian", "plugins", pid)
        if os.path.isdir(dest):
            print(f"kept: {pid} (already in .obsidian/plugins/)")
            done.append(pid)
            continue
        if dry:
            print(f"would download: {pid} from https://github.com/{repo}/releases/latest")
            done.append(pid)
            continue
        got = {}
        for name, needed in FILES:
            data = fetch(f"https://github.com/{repo}/releases/latest/download/{name}")
            if data is None and needed:
                print(f"failed: {pid}: the latest release has no {name}")
                break
            if data is not None:
                got[name] = data
        else:
            man = json.loads(got["manifest.json"].decode("utf-8"))
            if man.get("id") != pid:
                print(f"failed: {pid}: the release manifest names '{man.get('id')}'")
                continue
            os.makedirs(dest, exist_ok=True)
            for name, data in got.items():
                with open(os.path.join(dest, name), "wb") as fh:
                    fh.write(data)
            size = sum(len(x) for x in got.values())
            print(f"installed: {pid} {man.get('version', '')} ({size:,} bytes)")
            done.append(pid)
    if not done:
        return 1
    enabled_path = os.path.join(root, ".obsidian", "community-plugins.json")
    enabled = load_json(enabled_path, [])
    enabled = enabled if isinstance(enabled, list) else []
    new = [p for p in done if p not in enabled]
    cfg_path = os.path.join(root, "vault.json")
    cfg = load_json(cfg_path, None)
    if not dry:
        if new:
            write_json(enabled_path, enabled + new)
        if isinstance(cfg, dict):
            have = cfg.get("obsidian_plugins") if isinstance(cfg.get("obsidian_plugins"), list) else []
            cfg["obsidian_plugins"] = have + [p for p in done if p not in have]
            write_json(cfg_path, cfg)
    if new:
        print(("would add" if dry else "added") + " to .obsidian/community-plugins.json: " + ", ".join(new))
    print()
    print(STEPS.format(names=", ".join(PLUGINS[p][1] for p in done)))
    return 0 if len(done) == len(ids) else 1


def file_recovery(root):
    path = os.path.join(root, ".obsidian", "core-plugins.json")
    data = load_json(path, None)
    if data is None:
        print("No .obsidian/core-plugins.json: left alone. Once the vault has been opened in Obsidian, check "
              "Settings > Core plugins > File recovery.")
        return 0
    if isinstance(data, dict):
        if data.get("file-recovery") is True:
            print("File recovery is already on.")
            return 0
        data["file-recovery"] = True
    elif isinstance(data, list):
        if "file-recovery" in data:
            print("File recovery is already on.")
            return 0
        data.append("file-recovery")
    else:
        print("core-plugins.json has an unknown shape: left alone.")
        return 1
    write_json(path, data)
    print("File recovery turned on in .obsidian/core-plugins.json. If Obsidian has this vault open, reopen it.")
    return 0


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = "--dry-run" in sys.argv[1:]
    if args[:1] == ["list"]:
        for pid, (repo, name, what, reviewed) in PLUGINS.items():
            note = "" if reviewed else " (not reviewed by Obsidian staff yet)"
            print(f"{pid}: {name}. {what}{note}. https://github.com/{repo}")
        return 0
    if args[:1] == ["file-recovery"] and len(args) == 2:
        return file_recovery(args[1])
    if args[:1] == ["install"] and len(args) >= 3:
        return install(args[1], args[2:], dry)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
