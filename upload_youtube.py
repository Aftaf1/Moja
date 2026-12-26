"""Compatibility alias forwarding to upload.py."""

from upload import build_package, load_affiliates, main, match_mentioned_tools, upload_video

__all__ = [
    "build_package",
    "load_affiliates",
    "main",
    "match_mentioned_tools",
    "upload_video",
]

if __name__ == "__main__":
    main()
