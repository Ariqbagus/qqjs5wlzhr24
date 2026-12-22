# Uji pembanding tahap 2, pekerjaan sama baju Adam doctor kain fisika Male.
# Rust 5 kali, Blender 3 kali, satu pemanasan tidak dihitung, median wall clock.
import subprocess, time, statistics, json
from pathlib import Path

ROOT = Path.home() / "workspace/roblox-avatar-yt/mesin-rust-karakter"
RUST = ROOT / "mesin/target/release/mesin-rust-karakter"
BLENDER = Path.home() / "workspace/apps/blender-5.2.4-linux-x64/blender"
MALE = Path.home() / "workspace/roblox-avatar-yt/Masters/Male/Male.glb"

def timed(cmd):
    t = time.perf_counter()
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return (time.perf_counter() - t) * 1000

def rust_cmd(out):
    return [str(RUST), "kain", str(MALE), str(out)]

def blender_cmd(out):
    return [str(BLENDER), "-b", "--factory-startup", "-noaudio", "--python",
            str(ROOT / "mesin/pembanding-blender-kain.py"), "--", str(MALE), str(out)]

timed(rust_cmd(ROOT / "hasil-tahap2/rust"))
rust_ms = [timed(rust_cmd(ROOT / "hasil-tahap2/rust")) for _ in range(5)]
timed(blender_cmd(ROOT / "hasil-tahap2/blender"))
blender_ms = [timed(blender_cmd(ROOT / "hasil-tahap2/blender")) for _ in range(3)]
result = {
    "male_kain_doctor": {
        "rust_ms": rust_ms, "rust_median_ms": statistics.median(rust_ms),
        "blender_ms": blender_ms, "blender_median_ms": statistics.median(blender_ms),
    },
    "catatan": ("Pekerjaan sama baju Adam doctor, lapisan pisah bagian, fisika kain "
                "collision pin bake, plaket enam kancing ban pinggang manset, ukur jarak "
                "semua vertex, ekspor GLB, lembar pratinjau. Rust 6 panel termasuk pose "
                "lengan diangkat dan jalan plus ukur wilayah sendiri sadar grup dan kain "
                "antar bagian, Blender 4 sudut diam."),
}
result["male_kain_doctor"]["rasio_blender_per_rust"] = (
    result["male_kain_doctor"]["blender_median_ms"] / result["male_kain_doctor"]["rust_median_ms"])
out = ROOT / "hasil-tahap2/uji-pembanding.json"
out.write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
