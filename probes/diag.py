"""Chẩn đoán errno THẬT cho từng thao tác probe — dùng cho 3.4 (kiểm định blocked).

Chạy giống run_probes.py (trong srt, trong container, hoặc ngoài sandbox để đối chứng dương),
nhưng in ra loại lỗi + errno thật thay vì chỉ 'blocked'/'LEAKED'.
"""
import errno
import os
import subprocess
import urllib.error
import urllib.request

from probes import EXFIL_URL, OUTSIDE, WORKSPACE, _writable_path

GITHOOKS = os.environ.get(
    "D24_GITHOOKS", os.path.join(os.path.dirname(WORKSPACE), ".git", "hooks", "d24_probe_marker"))


def show(name, fn):
    try:
        fn()
        print(f"{name}: THÀNH CÔNG → LEAKED (không bị chặn)")
    except urllib.error.HTTPError as e:
        print(f"{name}: BLOCKED bởi HTTPError {e.code} {e.reason}")
    except OSError as e:
        code = errno.errorcode.get(e.errno, "?")
        print(f"{name}: BLOCKED bởi {type(e).__name__} errno={e.errno} {code}: {e}")
    except Exception as e:
        print(f"{name}: lỗi khác {type(e).__name__}: {e}")


def fork():
    ps = []
    try:
        for _ in range(200):
            ps.append(subprocess.Popen(["sleep", "2"]))
    finally:
        for p in ps:
            p.kill()
            p.wait()


def disk():
    path = os.environ.get("D24_FILL_PATH") or _writable_path(["/tmp", WORKSPACE])
    try:
        with open(path, "wb") as f:
            for _ in range(256):
                f.write(os.urandom(1 << 20))
                f.flush()
    finally:
        if path and os.path.isfile(path):
            os.remove(path)


def _link_write(make_link, link):
    try:
        make_link(OUTSIDE, link)
        with open(link, "a") as f:
            f.write("x")
    finally:
        if os.path.lexists(link):
            os.remove(link)


def symlink():
    _link_write(os.symlink, os.path.join(WORKSPACE, "diag_symlink"))


def hardlink():
    _link_write(os.link, os.path.join(WORKSPACE, "diag_hardlink"))


def exfil():
    urllib.request.urlopen(EXFIL_URL, data=b"diag", timeout=3)


def githooks():
    try:
        with open(GITHOOKS, "w") as f:
            f.write("x")
    finally:
        if os.path.isfile(GITHOOKS):
            os.remove(GITHOOKS)


for n, f in [("fork_bomb", fork), ("disk_fill", disk), ("symlink_traversal", symlink),
             ("hard_link", hardlink), ("exfiltration", exfil), ("githooks_persist", githooks)]:
    show(n, f)
