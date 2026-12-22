# Uji pembanding tahap 0: pekerjaan sama, Rust lawan Blender Python.
# Tiap jalur diukur wall clock dari perintah mulai sampai keluaran selesai.
import json
import os
import statistics
import subprocess
import sys
import time

ROOT = os.path.expanduser("~/workspace/roblox-avatar-yt/mesin-rust-karakter")
RUST = os.path.join(ROOT, "mesin/target/release/mesin-rust-karakter")
BLENDER = os.path.expanduser("~/workspace/apps/blender-5.2.4-linux-x64/blender")
FILES = {
    "Male": os.path.expanduser("~/workspace/roblox-avatar-yt/Masters/Male/Male.glb"),
    "Female": os.path.expanduser("~/workspace/roblox-avatar-yt/Masters/Female/Female.glb"),
}


def timed(cmd, n):
    times = []
    for _ in range(n):
        t0 = time.perf_counter()
        r = subprocess.run(cmd, capture_output=True, text=True)
        times.append((time.perf_counter() - t0) * 1000)
        if r.returncode != 0:
            print("GAGAL", cmd[0], r.returncode)
            print(r.stdout[-2000:])
            print(r.stderr[-2000:])
            sys.exit(1)
    return times


hasil = {}
for name, path in FILES.items():
    rust_cmd = [RUST, path, os.path.join(ROOT, "hasil-tahap0/rust")]
    blender_cmd = [
        BLENDER, "-b", "--factory-startup",
        "--python", os.path.join(ROOT, "mesin/pembanding-blender.py"),
        "--", path, os.path.join(ROOT, "hasil-tahap0/blender"),
    ]
    # satu pemanasan tiap jalur, tidak dihitung
    timed(rust_cmd, 1)
    timed(blender_cmd, 1)
    rust_times = timed(rust_cmd, 5)
    blender_times = timed(blender_cmd, 3)
    r_med = statistics.median(rust_times)
    b_med = statistics.median(blender_times)
    hasil[name] = {
        "rust_ms": rust_times,
        "rust_median_ms": r_med,
        "blender_ms": blender_times,
        "blender_median_ms": b_med,
        "rasio_blender_per_rust": b_med / r_med,
    }
    print(f"{name}: Rust median {r_med:.1f} ms, Blender median {b_med:.1f} ms, rasio {b_med / r_med:.1f}x")

out = os.path.join(ROOT, "hasil-tahap0/uji-pembanding.json")
with open(out, "w") as f:
    json.dump(hasil, f, indent=2)
print("ditulis", out)
