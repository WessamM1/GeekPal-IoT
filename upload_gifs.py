"""Optional installer for bundled League GIFs; never deletes device files."""
import json
import secrets
import shutil
from datetime import datetime
from pathlib import Path

import requests
from geekmagic_device import validate_ip, device_profile, local_device_request

ROOT = Path(__file__).resolve().parent


def main():
    for name in ("config.json", "confirmed_uploads.json", "CURRENT_DEVICE_GIFS.json"):
        if not (ROOT / name).is_file():
            raise SystemExit(f"Missing {name}; see README.md before uploading.")
    base = validate_ip(json.loads((ROOT / "config.json").read_text(encoding="utf-8")))
    mapping_file = ROOT / "v8_uploaded_gifs.json"
    mapping = json.loads(mapping_file.read_text(encoding="utf-8")) if mapping_file.exists() else {}
    if not isinstance(mapping, dict):
        raise SystemExit("GIF mapping must be a JSON object.")
    if any(not isinstance(v, str) for v in mapping.values()):
        raise SystemExit("Existing mappings must contain string paths.")
    assets = sorted((ROOT / "COMPACT_LEAGUE_GIFS").glob("*.gif"))
    print("Stop GEEK PAL first. Check device free space manually.")
    print("Existing mapped reactions will be skipped; no files will be deleted.")
    print("Device:", base)
    if input("Type START to continue: ").strip() != "START":
        return
    with requests.Session() as session:
        device_profile(session, base)
    if mapping_file.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        shutil.copy2(mapping_file, ROOT / f"v8_uploaded_gifs.backup_{stamp}.json")
    for asset in assets:
        key = asset.stem
        if key in mapping:
            print("Already mapped:", key)
            continue
        # Use a short random filename to reduce the risk of overwriting old GIFs.
        remote_name = "gp" + secrets.token_hex(3) + ".gif"
        print(f"{key}: {asset.stat().st_size / 1024:.1f} KB -> {remote_name}")
        choice = input("Upload? [y/s/q]: ").strip().lower()
        if choice == "q":
            break
        if choice != "y":
            continue
        try:
            status = local_device_request(base, "POST", "/doUpload", params={"dir": "/image/"},
                files={"file": (remote_name, asset.read_bytes(), "image/gif")}, timeout=45)
            print("HTTP status:", status)
            if input("Verify the GIF on the device; type CONFIRM: ").strip() != "CONFIRM":
                print("Not mapped. Stopping.")
                break
            mapping[key] = "/image/" + remote_name
            temp = mapping_file.with_suffix(".tmp")
            temp.write_text(json.dumps(mapping, indent=2) + "\n", encoding="utf-8")
            temp.replace(mapping_file)
            print("Mapped:", key)
        except Exception as exc:
            print("Upload failed:", exc)
            break
    print("Restart GEEK PAL to load updated mappings.")


if __name__ == "__main__":
    main()
