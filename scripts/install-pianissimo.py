#!/usr/bin/env python3
"""Install or verify the pinned 8-bit Klang Pianissimo Core ML snapshot."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import urllib.parse
import urllib.request

PIN = Path(__file__).with_name("model-pins") / "pianissimo-no-coreml.json"
DEFAULT_PATH = Path.home() / "Library/Application Support/TypeWhisper-Dev/Models/KlangPianissimo"


def verified(path, entry):
    size = entry["bytes"]
    if not path.is_file() or path.stat().st_size != size:
        return False
    if "sha256" in entry:
        digest = hashlib.sha256()
        expected = entry["sha256"]
    else:
        # Small Hugging Face files use the Git object ID, including its blob header.
        digest = hashlib.sha1(f"blob {size}\0".encode())
        expected = entry["git_blob_sha1"]
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest() == expected


def install_file(path, entry, url):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", delete=False) as file:
        temporary = Path(file.name)
        try:
            with urllib.request.urlopen(url, timeout=600) as response:
                shutil.copyfileobj(response, file, length=1024 * 1024)
            file.flush()
            if not verified(temporary, entry):
                raise ValueError(f"Checksum mismatch for {entry['path']}")
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--verify-only", action="store_true", help="Check local files without network access or writes")
    args = parser.parse_args()
    pin = json.loads(PIN.read_text())
    failed = []
    for entry in pin["files"]:
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"Invalid pinned path {relative}")
        path = args.destination / relative
        if not verified(path, entry):
            if args.verify_only:
                failed.append(str(relative))
                continue
            url = f"https://huggingface.co/{pin['repository']}/resolve/{pin['revision']}/{urllib.parse.quote(str(relative))}"
            install_file(path, entry, url)
        print(f"verified {relative}")
    if failed:
        raise SystemExit("Missing or invalid files:\n" + "\n".join(failed))
    print(f"Verified {len(pin['files'])} files at {args.destination} ({pin['revision']}).")


if __name__ == "__main__":
    main()
