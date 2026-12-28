#!/usr/bin/env python3
"""Optional Google Drive reference video sync for MojaWire (`MOJA_REF_DRIVE_FOLDER_URL`).

Mirrors the `lyric-reels-bot` pattern using `gdown`:
  - If `MOJA_REF_DRIVE_FOLDER_URL` is unset/empty, skips gracefully and exits 0.
  - Otherwise syncs `.mp4` reference videos into `assets/references/`, skipping
    already-synced files tracked via filename/size in `.sync_manifest.json`.
  - Never fails the workflow if Drive is unreachable or private.
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import tempfile

MANIFEST_NAME = ".sync_manifest.json"
MIN_VIDEO_BYTES = 20_000


def _load_json(path: Path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def _save_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _local_mp4s(out_dir: Path) -> list:
    if not out_dir.exists():
        return []
    return sorted(
        p for p in out_dir.glob("*.mp4")
        if p.is_file() and p.stat().st_size >= MIN_VIDEO_BYTES
    )


def _filter_supported_kwargs(fn, desired: dict) -> dict:
    import inspect

    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return dict(desired)
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return dict(desired)
    return {k: v for k, v in desired.items() if k in params}


def sync_drive_folder(
    drive_url: str,
    out_dir: Path = Path("assets/references"),
    status_out: Path = Path("state/drive_sync_status.json"),
) -> dict:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / MANIFEST_NAME
    manifest = _load_json(manifest_path, {"files": {}})
    known_files = manifest.get("files") if isinstance(manifest.get("files"), dict) else {}

    url = (drive_url or "").strip()
    existing_before = _local_mp4s(out_dir)

    if not url:
        status = {
            "checkedAt": now_iso,
            "status": "skipped_unset",
            "syncedCount": 0,
            "skippedCount": len(existing_before),
            "totalLocalCount": len(existing_before),
            "files": [p.name for p in existing_before],
            "note": "MOJA_REF_DRIVE_FOLDER_URL not set; skipping Drive sync gracefully.",
        }
        _save_json(status_out, status)
        print(f"[drive_refs] {status['note']} (local refs={len(existing_before)})")
        return status

    synced = []
    skipped = []
    error_msg = ""
    tmp_root = Path(tempfile.mkdtemp(prefix="moja_drive_refs_"))
    try:
        import inspect
        import gdown

        dl_folder = gdown.download_folder
        try:
            folder_params = inspect.signature(dl_folder).parameters
        except (TypeError, ValueError):
            folder_params = {}
        supports_skip = "skip_download" in folder_params or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in folder_params.values()
        )

        used_skip_listing = False
        if supports_skip:
            try:
                list_kwargs = _filter_supported_kwargs(
                    dl_folder,
                    {
                        "url": url,
                        "output": str(tmp_root),
                        "quiet": True,
                        "remaining_ok": True,
                        "skip_download": True,
                    },
                )
                entries = dl_folder(**list_kwargs) or []
                used_skip_listing = True
                for entry in entries:
                    raw_name = os.path.basename(str(getattr(entry, "path", "") or getattr(entry, "local_path", "")))
                    fid = str(getattr(entry, "id", "") or "")
                    if not raw_name.lower().endswith(".mp4"):
                        continue
                    dest = out_dir / raw_name
                    if dest.exists() and dest.stat().st_size >= MIN_VIDEO_BYTES:
                        skipped.append(raw_name)
                        known_files[raw_name] = {"id": fid, "size": dest.stat().st_size}
                        continue
                    if fid:
                        tmp_dest = tmp_root / raw_name
                        gdown.download(id=fid, output=str(tmp_dest), quiet=True)
                        if tmp_dest.exists() and tmp_dest.stat().st_size >= MIN_VIDEO_BYTES:
                            shutil.move(str(tmp_dest), str(dest))
                            synced.append(raw_name)
                            known_files[raw_name] = {"id": fid, "size": dest.stat().st_size}
            except TypeError:
                used_skip_listing = False

        if not used_skip_listing:
            # Compatible download across gdown versions (never pass unsupported kwargs like remaining_ok)
            dl_kwargs = _filter_supported_kwargs(
                dl_folder,
                {
                    "url": url,
                    "output": str(tmp_root),
                    "quiet": True,
                    "remaining_ok": True,
                },
            )
            try:
                dl_folder(**dl_kwargs)
            except TypeError:
                dl_folder(url=url, output=str(tmp_root), quiet=True)
            for mp4 in sorted(tmp_root.rglob("*.mp4")):
                if not mp4.is_file() or mp4.stat().st_size < MIN_VIDEO_BYTES:
                    continue
                dest = out_dir / mp4.name
                if dest.exists() and dest.stat().st_size == mp4.stat().st_size:
                    skipped.append(mp4.name)
                    continue
                shutil.copy2(str(mp4), str(dest))
                synced.append(mp4.name)
                known_files[mp4.name] = {"id": known_files.get(mp4.name, {}).get("id", ""), "size": dest.stat().st_size}
    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {exc}"
        print(f"[drive_refs] WARN: Drive sync failed/fallback ({error_msg}); continuing with local + cached refs.")
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    all_local = _local_mp4s(out_dir)
    manifest["files"] = known_files
    manifest["updatedAt"] = now_iso
    _save_json(manifest_path, manifest)

    status_code = "failed_fallback" if error_msg and not synced else ("synced" if synced else "up_to_date")
    status = {
        "checkedAt": now_iso,
        "status": status_code,
        "syncedCount": len(synced),
        "skippedCount": len(skipped),
        "totalLocalCount": len(all_local),
        "syncedFiles": synced,
        "files": [p.name for p in all_local],
        "error": error_msg,
    }
    _save_json(status_out, status)
    if len(all_local) == 0:
        try:
            import sys
            repo_root = str(Path(__file__).resolve().parent.parent)
            if repo_root not in sys.path:
                sys.path.insert(0, repo_root)
            from utils.alerts import send_alert

            detail = f"error={error_msg}" if error_msg else "remote folder returned 0 usable .mp4 videos"
            send_alert(
                "Drive reference sync returned 0 videos",
                f"MOJA_REF_DRIVE_FOLDER_URL is set, but {out_dir} has 0 videos after sync ({detail}).",
                level="warning",
                context=f"status={status_code}",
            )
        except Exception as exc:
            print(f"[drive_refs] WARN: optional alert hook failed ({type(exc).__name__}).")
    print(
        f"[drive_refs] status={status_code} synced={len(synced)} skipped={len(skipped)} "
        f"totalLocal={len(all_local)}"
    )
    return status


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync optional Drive reference MP4 folder into assets/references/.")
    parser.add_argument("--url", default=os.environ.get("MOJA_REF_DRIVE_FOLDER_URL", ""))
    parser.add_argument("--out-dir", default="assets/references")
    parser.add_argument("--status-out", default="state/drive_sync_status.json")
    args = parser.parse_args()
    sync_drive_folder(args.url, Path(args.out_dir), Path(args.status_out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
