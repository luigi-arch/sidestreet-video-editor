#!/usr/bin/env python3
"""Download footage from a share link into RAW/ (for cloud sessions, where there's no file upload).

  python3 scripts/fetch.py "<Dropbox or Google Drive share link>" [file-name]

Dropbox: any www.dropbox.com/scl/... or /s/... link (shared as "anyone with the link").
Google Drive: a file link (drive.google.com/file/d/<id>/view...) shared as "anyone with the link".
In a cloud session the environment must allow these hosts (see IPAD.md):
  dropbox.com, *.dropbox.com, dl.dropboxusercontent.com, drive.google.com, drive.usercontent.google.com
"""
import os
import re
import subprocess
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def direct_url(link):
    u = urllib.parse.urlparse(link)
    host = u.netloc.lower()
    if "dropbox.com" in host:
        q = dict(urllib.parse.parse_qsl(u.query))
        q["dl"] = "1"
        return urllib.parse.urlunparse(u._replace(query=urllib.parse.urlencode(q)))
    if "drive.google.com" in host or "docs.google.com" in host:
        m = re.search(r"/d/([A-Za-z0-9_-]+)", u.path) or re.search(r"[?&]id=([A-Za-z0-9_-]+)", link)
        if not m:
            sys.exit("Couldn't find the file id in that Google Drive link. Share a single FILE, not a folder.")
        return "https://drive.usercontent.google.com/download?id=%s&export=download&confirm=t" % m.group(1)
    return link


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    link = sys.argv[1]
    url = direct_url(link)
    os.makedirs(os.path.join(ROOT, "RAW"), exist_ok=True)
    tmp = os.path.join(ROOT, "RAW", ".download.part")
    print("downloading…", file=sys.stderr)
    hdr = os.path.join(ROOT, "RAW", ".download.headers")
    r = subprocess.run(["curl", "-L", "--fail", "-sS", "-D", hdr, "-o", tmp, url])
    if r.returncode != 0:
        sys.exit("Download failed. Check the link is shared publicly and the host is allowed in the "
                 "environment's network settings (IPAD.md).")
    name = sys.argv[2] if len(sys.argv) > 2 else None
    if not name:
        cd = open(hdr, errors="ignore").read()
        m = re.findall(r'filename\*?=(?:UTF-8\'\')?"?([^";\r\n]+)', cd, re.I)
        name = urllib.parse.unquote(m[-1]) if m else "footage_%d" % os.getpid()
    os.remove(hdr)
    with open(tmp, "rb") as f:
        head = f.read(512).lower()
    if b"<html" in head or b"<!doctype" in head:
        os.remove(tmp)
        sys.exit("Got a web page instead of a file: the link probably isn't public, or Drive wants a "
                 "virus-scan confirmation for this file. Share it as 'anyone with the link'.")
    dest = os.path.join(ROOT, "RAW", os.path.basename(name))
    os.replace(tmp, dest)
    print("saved %s (%.1f MB)" % (os.path.relpath(dest, ROOT), os.path.getsize(dest) / 1e6))


if __name__ == "__main__":
    main()
