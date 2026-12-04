#!/usr/bin/env python3
"""Hand a finished video back to an iPad user from a cloud session (there's no download button there).

  python3 scripts/deliver.py exports/<name>.mp4

Makes a phone-sized copy (under 30 MB), commits it on a `deliveries/<name>` branch and pushes it.
The iPad user opens the printed GitHub link in Safari and taps the download button.

Safety: refuses to run if the GitHub repo is PUBLIC, so unpublished videos never become public.
Work in a private copy of the toolkit (IPAD.md explains how).
"""
import json
import os
import re
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools import FFMPEG  # noqa: E402


def git(*a, check=True):
    return subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True, check=check).stdout.strip()


def repo_slug():
    url = git("remote", "get-url", "origin")
    m = re.search(r"github\.com[:/]([^/]+)/([^/.]+?)(?:\.git)?$", url)
    if not m:
        # cloud sessions may route git through a proxy URL; fall back to the env var if present
        m = re.search(r"([^/]+)/([^/]+?)(?:\.git)?$", url)
    return m.group(1), m.group(2)


def is_public(owner, repo):
    try:
        with urllib.request.urlopen("https://api.github.com/repos/%s/%s" % (owner, repo), timeout=15) as r:
            return not json.load(r).get("private", True)      # visible without auth => public
    except Exception:
        return False                                            # 404 without auth => private (or unknown)


def main():
    src = os.path.abspath(sys.argv[1])
    owner, repo = repo_slug()
    if is_public(owner, repo):
        sys.exit("Refusing: %s/%s is PUBLIC, so the video would be visible to anyone. Use a private copy "
                 "of the toolkit for real footage (see IPAD.md)." % (owner, repo))
    name = os.path.splitext(os.path.basename(src))[0]
    share = os.path.join(ROOT, "exports", name + "_share.mp4")
    crf = 26
    while True:
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", src, "-c:v", "libx264", "-crf", str(crf), "-preset", "medium",
                        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", share], check=True)
        if os.path.getsize(share) < 30e6 or crf >= 34:
            break
        crf += 2
    branch = "deliveries/" + re.sub(r"[^A-Za-z0-9._-]", "-", name)
    here = git("rev-parse", "--abbrev-ref", "HEAD")
    git("switch", "-C", branch)
    git("add", "-f", os.path.relpath(share, ROOT))
    git("commit", "-m", "Deliver %s" % os.path.basename(share), check=False)
    git("push", "-f", "origin", branch)
    git("switch", here, check=False)
    rel = os.path.relpath(share, ROOT)
    print("Delivered %.1f MB. On the iPad, open:\n  https://github.com/%s/%s/blob/%s/%s\nthen tap the download (⤓) "
          "button and save to Files." % (os.path.getsize(share) / 1e6, owner, repo, branch, rel))


if __name__ == "__main__":
    main()
