"""Packs dist/FlutterCodeGeneratorStudio/* into release/FCGS-<version>.zip (exe at the zip root),
computes SHA-256 and writes release/update.json.

  python tools/make_release.py 1.1.0 USERNAME/REPOSITORY "New templates" "Bug fixes"
"""
import datetime
import hashlib
import json
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.environ.get("FCGS_DIST", os.path.join(ROOT, "dist", "FlutterCodeGeneratorStudio"))
OUT = os.environ.get("FCGS_RELEASE", os.path.join(ROOT, "release"))


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    version, repo, notes = argv[1].lstrip("v"), argv[2], argv[3:]
    if not os.path.isdir(DIST):
        sys.exit(f"Build first (build.bat): {DIST} not found")
    os.makedirs(OUT, exist_ok=True)
    zip_path = os.path.join(OUT, f"FCGS-{version}.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, _, files in os.walk(DIST):
            for name in files:
                full = os.path.join(folder, name)
                z.write(full, os.path.relpath(full, DIST))   # relative to DIST -> exe at the root
    h = hashlib.sha256()
    with open(zip_path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    manifest = {"version": version, "date": datetime.date.today().isoformat(), "size": os.path.getsize(zip_path),
                "url": f"https://github.com/{repo}/releases/download/v{version}/FCGS-{version}.zip",
                "sha256": h.hexdigest(), "notes": notes or ["Bug fixes and improvements"]}
    with open(os.path.join(OUT, "update.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"{zip_path}\nsha256 {manifest['sha256']}\nNext: create GitHub release v{version}, upload the zip, "
          f"commit {os.path.join(OUT, 'update.json')} to the repo root (branch main).")


if __name__ == "__main__":
    main(sys.argv)
