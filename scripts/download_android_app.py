"""Downloads the Sauce Labs My Demo App APK used by tests/mobile and verifies its SHA-256.

An APK that is already present is verified too. A file that does not match
ANDROID_APP_SHA256 is never left behind by a download.

Usage: uv run python scripts/download_android_app.py
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "libraries"))

import config_resolver  # noqa: E402  (needs the path above)

CHUNK_SIZE = 1024 * 1024


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    variables = config_resolver.get_variables()
    target = Path(variables["ANDROID_APP"])
    url = config_resolver.get("ANDROID_APP_URL")
    expected = (config_resolver.get("ANDROID_APP_SHA256") or "").strip().lower()
    if not expected:
        print("ANDROID_APP_SHA256 is not configured: refusing to use an unverified APK.", file=sys.stderr)
        return 1
    if target.is_file():
        actual = sha256_of(target)
        if actual != expected:
            print(
                f"Checksum mismatch for the existing APK {target}\n  expected {expected}\n  actual   {actual}\n"
                "Delete the file and run this script again.",
                file=sys.stderr,
            )
            return 1
        print(f"APK already present, checksum verified: {target}")
        return 0
    if not url:
        print("ANDROID_APP_URL is not configured.", file=sys.stderr)
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    # Downloaded under another name: an interrupted download never looks like a valid APK
    partial = target.with_name(target.name + ".part")
    try:
        print(f"Downloading {url}")
        urllib.request.urlretrieve(url, partial)  # noqa: S310 (fixed https URL from config)
        actual = sha256_of(partial)
        if actual != expected:
            print(
                f"Checksum mismatch, download deleted: {url}\n  expected {expected}\n  actual   {actual}",
                file=sys.stderr,
            )
            return 1
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    print(f"Saved {target} ({target.stat().st_size // 1024} KiB), checksum verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
