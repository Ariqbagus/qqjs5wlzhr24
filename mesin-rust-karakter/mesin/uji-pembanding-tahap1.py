# Uji pembanding tahap 1, pekerjaan sama lapisan Male tanpa fisika.
# Rust 5 kali, Blender 3 kali, satu pemanasan tidak dihitung, median wall clock.
import subprocess, time, statistics, json, os
from pathlib import Path

ROOT = Path.home() / "workspace/roblox-avatar-yt/mesin-rust-karakter"
RUST = ROOT / "mesin/target/release/mesin-rust-karakter"
BLENDER = Path.home() / "workspace/apps/blender-5.2.4-linux-x64/blender"
MALE = Path.home() / "workspace/roblox-avatar-yt/Masters/Male/Male.glb"
FEMALE = Path.home() / "workspace/roblox-avatar-yt/Masters/Female/Female.glb"

def timed(cmd):
    t = time.perf_counter()
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return (time.perf_counter() - t) * 1000

def rust_cmd(src, out):
    return [str(RUST), "lapisan", str(src), str(out)]

def blender_cmd(out):
    return [str(BLENDER), "-b", "--factory-startup", "-noaudio", "--python",
            str(ROOT / "mesin/pembanding-blender-lapisan.py"), "--", str(MALE), str(out)]

result = {}
# Male Rust lawan Blender, pekerjaan sama
timed(rust_cmd(MALE, ROOT / "hasil-tahap1/rust"))
rust_male = [timed(rust_cmd(MALE, ROOT / "hasil-tahap1/rust")) for _ in range(5)]
timed(blender_cmd(ROOT / "hasil-tahap1/blender"))
blender_male = [timed(blender_cmd(ROOT / "hasil-tahap1/blender")) for _ in range(3)]
result["male"] = {
    "rust_ms": rust_male, "rust_median_ms": statistics.median(rust_male),
    "blender_ms": blender_male, "blender_median_ms": statistics.median(blender_male),
}
result["male"]["rasio_blender_per_rust"] = (
    result["male"]["blender_median_ms"] / result["male"]["rust_median_ms"])
# Female Rust saja, pembanding Blender Female tidak dibuat tahap ini
timed(rust_cmd(FEMALE, ROOT / "hasil-tahap1/rust"))
rust_female = [timed(rust_cmd(FEMALE, ROOT / "hasil-tahap1/rust")) for _ in range(5)]
result["female_rust"] = {"ms": rust_female, "median_ms": statistics.median(rust_female)}
result["catatan"] = ("Pekerjaan sama lapisan pisah bagian Male, las, offset, bobot bersih, "
                     "plaket kancing, ukur tepi, ekspor GLB, lembar pratinjau. "
                     "Rust 6 panel termasuk pose dan ukur jarak bertanda, Blender 4 sudut diam.")
out = ROOT / "hasil-tahap1/uji-pembanding.json"
out.write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
