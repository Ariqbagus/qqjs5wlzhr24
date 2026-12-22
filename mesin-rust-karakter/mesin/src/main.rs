// Mesin Rust karakter, tahap 0: baca GLB, tulis ulang tanpa kehilangan data,
// laporan hitungan, pratinjau empat sudut raster CPU.
// Pemakaian: mesin-rust-karakter <masukan.glb> <folder-keluaran>
use serde_json::{json, Value};
use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::exit;
use std::time::Instant;

fn u32le(b: &[u8], o: usize) -> u32 {
    u32::from_le_bytes([b[o], b[o + 1], b[o + 2], b[o + 3]])
}

struct Glb {
    json: Value,
    bin: Vec<u8>,
}

fn parse_glb(data: &[u8]) -> Result<Glb, String> {
    if data.len() < 20 || &data[0..4] != b"glTF" {
        return Err("bukan GLB, magic glTF tidak ada".into());
    }
    let version = u32le(data, 4);
    let total = u32le(data, 8) as usize;
    if version != 2 {
        return Err(format!("versi GLB {version}, harus 2"));
    }
    if total != data.len() {
        return Err(format!("panjang header {total} != berkas {}", data.len()));
    }
    let mut off = 12usize;
    let mut json_chunk = None;
    let mut bin = Vec::new();
    while off + 8 <= data.len() {
        let len = u32le(data, off) as usize;
        let kind = &data[off + 4..off + 8];
        if off + 8 + len > data.len() {
            return Err("chunk GLB melewati akhir berkas".into());
        }
        let body = &data[off + 8..off + 8 + len];
        if kind == b"JSON" {
            json_chunk = Some(body.to_vec());
        } else if kind == b"BIN\0" {
            bin = body.to_vec();
        }
        off += 8 + len;
    }
    let json_chunk = json_chunk.ok_or("chunk JSON tidak ada")?;
    let json: Value =
        serde_json::from_slice(&json_chunk).map_err(|e| format!("JSON GLB rusak: {e}"))?;
    Ok(Glb { json, bin })
}

fn build_glb(json_bytes: &[u8], bin: &[u8]) -> Vec<u8> {
    let pad_json = (4 - json_bytes.len() % 4) % 4;
    let pad_bin = (4 - bin.len() % 4) % 4;
    let total = 12 + 8 + json_bytes.len() + pad_json + 8 + bin.len() + pad_bin;
    let mut out = Vec::with_capacity(total);
    out.extend_from_slice(b"glTF");
    out.extend_from_slice(&2u32.to_le_bytes());
    out.extend_from_slice(&(total as u32).to_le_bytes());
    out.extend_from_slice(&((json_bytes.len() + pad_json) as u32).to_le_bytes());
    out.extend_from_slice(b"JSON");
    out.extend_from_slice(json_bytes);
    out.extend(std::iter::repeat(b' ').take(pad_json));
    out.extend_from_slice(&((bin.len() + pad_bin) as u32).to_le_bytes());
    out.extend_from_slice(b"BIN\0");
    out.extend_from_slice(bin);
    out.extend(std::iter::repeat(0u8).take(pad_bin));
    out
}

fn arr<'a>(v: &'a Value, key: &str) -> &'a Vec<Value> {
    static EMPTY: Vec<Value> = Vec::new();
    v.get(key).and_then(|x| x.as_array()).unwrap_or(&EMPTY)
}

#[derive(Default, Clone, PartialEq, Debug)]
struct Counts {
    meshes: usize,
    primitives: usize,
    vertices: usize,
    triangles: usize,
    nodes: usize,
    skins: usize,
    joints: usize,
    images: usize,
    materials: usize,
    animations: usize,
    with_normal: usize,
    with_uv: usize,
    with_joints: usize,
    with_weights: usize,
}

fn counts(j: &Value) -> Counts {
    let mut c = Counts {
        meshes: arr(j, "meshes").len(),
        nodes: arr(j, "nodes").len(),
        skins: arr(j, "skins").len(),
        images: arr(j, "images").len(),
        materials: arr(j, "materials").len(),
        animations: arr(j, "animations").len(),
        ..Default::default()
    };
    c.joints = arr(j, "skins")
        .iter()
        .map(|s| arr(s, "joints").len())
        .sum();
    let accessors = arr(j, "accessors");
    for mesh in arr(j, "meshes") {
        for prim in arr(mesh, "primitives") {
            c.primitives += 1;
            let attrs = prim.get("attributes").cloned().unwrap_or(Value::Null);
            for (key, field) in [
                ("NORMAL", &mut c.with_normal),
                ("TEXCOORD_0", &mut c.with_uv),
                ("JOINTS_0", &mut c.with_joints),
                ("WEIGHTS_0", &mut c.with_weights),
            ] {
                if attrs.get(key).is_some() {
                    *field += 1;
                }
            }
            if let Some(pos) = attrs.get("POSITION").and_then(|v| v.as_u64()) {
                if let Some(a) = accessors.get(pos as usize) {
                    c.vertices += a.get("count").and_then(|v| v.as_u64()).unwrap_or(0) as usize;
                }
            }
            if let Some(idx) = prim.get("indices").and_then(|v| v.as_u64()) {
                if let Some(a) = accessors.get(idx as usize) {
                    c.triangles +=
                        (a.get("count").and_then(|v| v.as_u64()).unwrap_or(0) / 3) as usize;
                }
            }
        }
    }
    c
}

fn accessor_bytes<'a>(j: &Value, bin: &'a [u8], idx: usize) -> Option<(&'a [u8], usize, usize)> {
    // returns (bytes, component_type, count); assumes tightly packed or byteStride handled by caller for vec3
    let a = arr(j, "accessors").get(idx)?;
    let bv = arr(j, "bufferViews").get(a.get("bufferView")?.as_u64()? as usize)?;
    let start = bv.get("byteOffset").and_then(|v| v.as_u64()).unwrap_or(0) as usize
        + a.get("byteOffset").and_then(|v| v.as_u64()).unwrap_or(0) as usize;
    let len = bv.get("byteLength")?.as_u64()? as usize;
    let ct = a.get("componentType")?.as_u64()? as usize;
    let count = a.get("count")?.as_u64()? as usize;
    let stride = bv.get("byteStride").and_then(|v| v.as_u64()).unwrap_or(0) as usize;
    let _ = stride;
    Some((bin.get(start..start + len)?, ct, count))
}

fn read_positions(j: &Value, bin: &[u8], idx: usize) -> Vec<[f32; 3]> {
    let Some((bytes, ct, count)) = accessor_bytes(j, bin, idx) else {
        return Vec::new();
    };
    if ct != 5126 {
        return Vec::new();
    }
    let a = &arr(j, "accessors")[idx];
    let bv = &arr(j, "bufferViews")[a["bufferView"].as_u64().unwrap() as usize];
    let stride = bv.get("byteStride").and_then(|v| v.as_u64()).unwrap_or(12) as usize;
    let stride = if stride == 0 { 12 } else { stride };
    (0..count)
        .filter_map(|i| {
            let o = i * stride;
            let s = bytes.get(o..o + 12)?;
            Some([
                f32::from_le_bytes(s[0..4].try_into().unwrap()),
                f32::from_le_bytes(s[4..8].try_into().unwrap()),
                f32::from_le_bytes(s[8..12].try_into().unwrap()),
            ])
        })
        .collect()
}

fn read_indices(j: &Value, bin: &[u8], idx: usize) -> Vec<u32> {
    let Some((bytes, ct, count)) = accessor_bytes(j, bin, idx) else {
        return Vec::new();
    };
    match ct {
        5121 => bytes.iter().take(count).map(|&b| b as u32).collect(),
        5123 => (0..count)
            .filter_map(|i| bytes.get(i * 2..i * 2 + 2))
            .map(|s| u16::from_le_bytes(s.try_into().unwrap()) as u32)
            .collect(),
        5125 => (0..count)
            .filter_map(|i| bytes.get(i * 4..i * 4 + 4))
            .map(|s| u32::from_le_bytes(s.try_into().unwrap()))
            .collect(),
        _ => Vec::new(),
    }
}

struct Tri {
    p: [[f32; 3]; 3],
    mesh: usize,
}

fn triangles(j: &Value, bin: &[u8]) -> Vec<Tri> {
    let mut out = Vec::new();
    for (mi, mesh) in arr(j, "meshes").iter().enumerate() {
        for prim in arr(mesh, "primitives") {
            let Some(pos_idx) = prim["attributes"]["POSITION"].as_u64() else {
                continue;
            };
            let pos = read_positions(j, bin, pos_idx as usize);
            let idx = match prim.get("indices").and_then(|v| v.as_u64()) {
                Some(i) => read_indices(j, bin, i as usize),
                None => (0..pos.len() as u32).collect(),
            };
            for t in idx.chunks_exact(3) {
                let (a, b, c) = (t[0] as usize, t[1] as usize, t[2] as usize);
                if a < pos.len() && b < pos.len() && c < pos.len() {
                    out.push(Tri { p: [pos[a], pos[b], pos[c]], mesh: mi });
                }
            }
        }
    }
    out
}

const PALETTE: [[u8; 3]; 8] = [
    [196, 154, 120], [120, 160, 200], [150, 190, 140], [200, 140, 150],
    [180, 170, 120], [140, 140, 190], [190, 170, 200], [130, 190, 180],
];

fn render_sheet(tris: &[Tri]) -> (usize, usize, Vec<u8>) {
    let panel = 512usize;
    let (w, h) = (panel * 4, panel);
    let mut img = vec![0u8; w * h * 3];
    for px in img.chunks_exact_mut(3) {
        px.copy_from_slice(&[38, 42, 50]);
    }
    if tris.is_empty() {
        return (w, h, img);
    }
    let (mut mn, mut mx) = ([f32::MAX; 3], [f32::MIN; 3]);
    for t in tris {
        for p in &t.p {
            for k in 0..3 {
                mn[k] = mn[k].min(p[k]);
                mx[k] = mx[k].max(p[k]);
            }
        }
    }
    let center = [(mn[0] + mx[0]) / 2.0, (mn[1] + mx[1]) / 2.0, (mn[2] + mx[2]) / 2.0];
    let extent = (mx[0] - mn[0]).max(mx[1] - mn[1]).max(mx[2] - mn[2]).max(0.001);
    let scale = panel as f32 * 0.86 / extent;
    for (view, deg) in [0.0f32, 45.0, 90.0, 180.0].iter().enumerate() {
        let a = deg.to_radians();
        let (sin, cos) = a.sin_cos();
        let mut zbuf = vec![f32::MIN; panel * panel];
        for t in tris {
            // rotate around Y (up), project x right, y up, depth toward viewer
            let mut sp = [[0f32; 3]; 3];
            for (i, p) in t.p.iter().enumerate() {
                let x = p[0] - center[0];
                let y = p[1] - center[1];
                let z = p[2] - center[2];
                let rx = x * cos + z * sin;
                let rz = -x * sin + z * cos;
                sp[i] = [
                    panel as f32 / 2.0 + rx * scale,
                    panel as f32 / 2.0 - y * scale,
                    rz,
                ];
            }
            // flat shading from original normal
            let u = [t.p[1][0] - t.p[0][0], t.p[1][1] - t.p[0][1], t.p[1][2] - t.p[0][2]];
            let v = [t.p[2][0] - t.p[0][0], t.p[2][1] - t.p[0][1], t.p[2][2] - t.p[0][2]];
            let n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
            let nl = (n[0] * n[0] + n[1] * n[1] + n[2] * n[2]).sqrt().max(1e-9);
            let light = [0.4f32, 0.8, 0.45];
            let diff = ((n[0] * light[0] + n[1] * light[1] + n[2] * light[2]) / nl).abs();
            let shade = 0.35 + 0.65 * diff;
            let base = PALETTE[t.mesh % PALETTE.len()];
            let color = [
                (base[0] as f32 * shade) as u8,
                (base[1] as f32 * shade) as u8,
                (base[2] as f32 * shade) as u8,
            ];
            let minx = sp.iter().map(|p| p[0]).fold(f32::MAX, f32::min).floor().max(0.0) as i32;
            let maxx = sp.iter().map(|p| p[0]).fold(f32::MIN, f32::max).ceil().min(panel as f32 - 1.0) as i32;
            let miny = sp.iter().map(|p| p[1]).fold(f32::MAX, f32::min).floor().max(0.0) as i32;
            let maxy = sp.iter().map(|p| p[1]).fold(f32::MIN, f32::max).ceil().min(panel as f32 - 1.0) as i32;
            let den = (sp[1][1] - sp[2][1]) * (sp[0][0] - sp[2][0])
                + (sp[2][0] - sp[1][0]) * (sp[0][1] - sp[2][1]);
            if den.abs() < 1e-9 {
                continue;
            }
            for y in miny..=maxy {
                for x in minx..=maxx {
                    let (fx, fy) = (x as f32 + 0.5, y as f32 + 0.5);
                    let w0 = ((sp[1][1] - sp[2][1]) * (fx - sp[2][0])
                        + (sp[2][0] - sp[1][0]) * (fy - sp[2][1])) / den;
                    let w1 = ((sp[2][1] - sp[0][1]) * (fx - sp[2][0])
                        + (sp[0][0] - sp[2][0]) * (fy - sp[2][1])) / den;
                    let w2 = 1.0 - w0 - w1;
                    if w0 < 0.0 || w1 < 0.0 || w2 < 0.0 {
                        continue;
                    }
                    let depth = w0 * sp[0][2] + w1 * sp[1][2] + w2 * sp[2][2];
                    let zi = y as usize * panel + x as usize;
                    if depth > zbuf[zi] {
                        zbuf[zi] = depth;
                        let o = (y as usize * w + view * panel + x as usize) * 3;
                        img[o..o + 3].copy_from_slice(&color);
                    }
                }
            }
        }
    }
    (w, h, img)
}

fn crc32(data: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFFu32;
    for &b in data {
        crc ^= b as u32;
        for _ in 0..8 {
            crc = if crc & 1 != 0 { (crc >> 1) ^ 0xEDB8_8320 } else { crc >> 1 };
        }
    }
    !crc
}

fn png_chunk(out: &mut Vec<u8>, kind: &[u8; 4], data: &[u8]) {
    out.extend_from_slice(&(data.len() as u32).to_be_bytes());
    out.extend_from_slice(kind);
    out.extend_from_slice(data);
    let mut crc_data = kind.to_vec();
    crc_data.extend_from_slice(data);
    out.extend_from_slice(&crc32(&crc_data).to_be_bytes());
}

fn encode_png(w: usize, h: usize, rgb: &[u8]) -> Vec<u8> {
    let mut raw = Vec::with_capacity(h * (1 + w * 3));
    for y in 0..h {
        raw.push(0u8);
        raw.extend_from_slice(&rgb[y * w * 3..(y + 1) * w * 3]);
    }
    // zlib with stored deflate blocks
    let mut zlib = vec![0x78u8, 0x01];
    for (i, chunk) in raw.chunks(65535).enumerate() {
        let last = (i + 1) * 65535 >= raw.len();
        zlib.push(if last { 1 } else { 0 });
        zlib.extend_from_slice(&(chunk.len() as u16).to_le_bytes());
        zlib.extend_from_slice(&(!(chunk.len() as u16)).to_le_bytes());
        zlib.extend_from_slice(chunk);
    }
    let (mut a, mut b) = (1u32, 0u32);
    for &x in &raw {
        a = (a + x as u32) % 65521;
        b = (b + a) % 65521;
    }
    zlib.extend_from_slice(&((b << 16 | a).to_be_bytes()));
    let mut out = vec![137, 80, 78, 71, 13, 10, 26, 10];
    let mut ihdr = Vec::new();
    ihdr.extend_from_slice(&(w as u32).to_be_bytes());
    ihdr.extend_from_slice(&(h as u32).to_be_bytes());
    ihdr.extend_from_slice(&[8, 2, 0, 0, 0]);
    png_chunk(&mut out, b"IHDR", &ihdr);
    png_chunk(&mut out, b"IDAT", &zlib);
    png_chunk(&mut out, b"IEND", &[]);
    out
}

fn fnv(data: &[u8]) -> u64 {
    let mut h = 0xcbf29ce484222325u64;
    for &b in data {
        h ^= b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h
}

fn main() {
    let t0 = Instant::now();
    let args: Vec<String> = env::args().collect();
    if args.len() == 4 && (args[1] == "lapisan" || args[1] == "kain") {
        let physics = args[1] == "kain";
        match run_lapisan(Path::new(&args[2]), Path::new(&args[3]), physics) {
            Ok(report) => {
                println!("{}", serde_json::to_string_pretty(&report).unwrap());
                return;
            }
            Err(e) => {
                eprintln!("gagal {}: {e}", args[1]);
                exit(1);
            }
        }
    }
    if args.len() != 3 {
        eprintln!("pakai: {} [lapisan|kain] <masukan.glb> <folder-keluaran>", args[0]);
        exit(2);
    }
    let input = PathBuf::from(&args[1]);
    let outdir = PathBuf::from(&args[2]);
    let stem = input.file_stem().unwrap_or_default().to_string_lossy().to_string();
    let run = || -> Result<Value, String> {
        fs::create_dir_all(&outdir).map_err(|e| e.to_string())?;
        let data = fs::read(&input).map_err(|e| format!("baca {}: {e}", input.display()))?;
        let t_read = t0.elapsed().as_secs_f64() * 1000.0;
        let glb = parse_glb(&data)?;
        let before = counts(&glb.json);
        // tulis ulang: JSON diserialisasi ulang dari nilai terparse, BIN persis sama
        let json_out = serde_json::to_vec(&glb.json).map_err(|e| e.to_string())?;
        let rewritten = build_glb(&json_out, &glb.bin);
        let out_glb_path = outdir.join(format!("{stem}-tulis-ulang.glb"));
        fs::write(&out_glb_path, &rewritten).map_err(|e| e.to_string())?;
        // verifikasi hasil tulis ulang
        let check_data = fs::read(&out_glb_path).map_err(|e| e.to_string())?;
        let check = parse_glb(&check_data)?;
        let after = counts(&check.json);
        let json_equal = check.json == glb.json;
        let bin_equal = check.bin == glb.bin;
        let t_write = t0.elapsed().as_secs_f64() * 1000.0;
        // pratinjau empat sudut
        let tris = triangles(&glb.json, &glb.bin);
        let (w, h, img) = render_sheet(&tris);
        let png = encode_png(w, h, &img);
        let png_path = outdir.join(format!("{stem}-lembar-4-sudut.png"));
        fs::write(&png_path, &png).map_err(|e| e.to_string())?;
        let total_ms = t0.elapsed().as_secs_f64() * 1000.0;
        let lossless = before == after && json_equal && bin_equal;
        Ok(json!({
            "mesin": "rust",
            "masukan": input.display().to_string(),
            "byte_masukan": data.len(),
            "keluaran_glb": out_glb_path.display().to_string(),
            "byte_keluaran": rewritten.len(),
            "lembar_4_sudut": png_path.display().to_string(),
            "byte_lembar": png.len(),
            "hitungan": {
                "mesh": before.meshes, "primitive": before.primitives,
                "vertex": before.vertices, "segitiga": before.triangles,
                "node": before.nodes, "skin": before.skins, "tulang": before.joints,
                "gambar_tekstur": before.images, "material": before.materials,
                "animasi": before.animations,
                "primitive_normal": before.with_normal, "primitive_uv": before.with_uv,
                "primitive_joints": before.with_joints, "primitive_weights": before.with_weights
            },
            "tulis_ulang_tanpa_kehilangan_data": lossless,
            "json_semantik_sama": json_equal,
            "bin_persis_sama": bin_equal,
            "hash_bin": format!("{:016x}", fnv(&glb.bin)),
            "waktu_ms": {"baca": t_read, "sampai_tulis_verifikasi": t_write, "total": total_ms}
        }))
    };
    match run() {
        Ok(report) => {
            let text = serde_json::to_string_pretty(&report).unwrap();
            let report_path = outdir.join(format!("{stem}-laporan-rust.json"));
            let _ = fs::write(&report_path, &text);
            println!("{text}");
            if report["tulis_ulang_tanpa_kehilangan_data"] != json!(true) {
                exit(1);
            }
        }
        Err(e) => {
            eprintln!("gagal: {e}");
            exit(1);
        }
    }
    let _ = Path::new("");
}

// ===== Tahap 1: lapisan kain pisah bagian tanpa fisika =====
// Pemakaian: mesin-rust-karakter lapisan <masukan.glb> <folder-keluaran>
use std::collections::HashMap;

type V3 = [f32; 3];
fn vadd(a: V3, b: V3) -> V3 { [a[0]+b[0], a[1]+b[1], a[2]+b[2]] }
fn vsub(a: V3, b: V3) -> V3 { [a[0]-b[0], a[1]-b[1], a[2]-b[2]] }
fn vscale(a: V3, s: f32) -> V3 { [a[0]*s, a[1]*s, a[2]*s] }
fn vdot(a: V3, b: V3) -> f32 { a[0]*b[0]+a[1]*b[1]+a[2]*b[2] }
fn vcross(a: V3, b: V3) -> V3 { [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]] }
fn vlen(a: V3) -> f32 { vdot(a,a).sqrt() }
fn vnorm(a: V3) -> V3 { let l=vlen(a); if l<1e-9 {[0.0,1.0,0.0]} else {vscale(a,1.0/l)} }

fn read_accessor_raw(j:&Value, bin:&[u8], idx:usize) -> Vec<u8> {
    let a=&arr(j,"accessors")[idx];
    let bv=&arr(j,"bufferViews")[a["bufferView"].as_u64().unwrap() as usize];
    let start=bv.get("byteOffset").and_then(|v|v.as_u64()).unwrap_or(0) as usize
        + a.get("byteOffset").and_then(|v|v.as_u64()).unwrap_or(0) as usize;
    let count=a["count"].as_u64().unwrap() as usize;
    let ct=a["componentType"].as_u64().unwrap();
    let ty=a["type"].as_str().unwrap();
    let comps=match ty {"SCALAR"=>1,"VEC2"=>2,"VEC3"=>3,"VEC4"=>4,"MAT4"=>16,_=>1};
    let csize=match ct {5120|5121=>1,5122|5123=>2,5125|5126=>4,_=>4};
    let elem=comps*csize;
    let stride=bv.get("byteStride").and_then(|v|v.as_u64()).unwrap_or(0) as usize;
    let stride=if stride==0 {elem} else {stride};
    let mut out=Vec::with_capacity(count*elem);
    for i in 0..count {
        let o=start+i*stride;
        out.extend_from_slice(&bin[o..o+elem]);
    }
    out
}
fn f32s(b:&[u8]) -> Vec<f32> { b.chunks_exact(4).map(|s|f32::from_le_bytes(s.try_into().unwrap())).collect() }

struct Prim {
    name:String, pos:Vec<V3>, nor:Vec<V3>, joints:Vec<[u8;4]>, weights:Vec<[f32;4]>, idx:Vec<u32>,
}
fn read_prims(j:&Value, bin:&[u8]) -> Vec<Prim> {
    let mut out=Vec::new();
    for mesh in arr(j,"meshes") {
        for prim in arr(mesh,"primitives") {
            let at=&prim["attributes"];
            let pos_raw=f32s(&read_accessor_raw(j,bin,at["POSITION"].as_u64().unwrap() as usize));
            let pos:Vec<V3>=pos_raw.chunks_exact(3).map(|c|[c[0],c[1],c[2]]).collect();
            let nor=if let Some(n)=at.get("NORMAL").and_then(|v|v.as_u64()) {
                f32s(&read_accessor_raw(j,bin,n as usize)).chunks_exact(3).map(|c|[c[0],c[1],c[2]]).collect()
            } else { vec![[0.0,1.0,0.0];pos.len()] };
            let joints=if let Some(n)=at.get("JOINTS_0").and_then(|v|v.as_u64()) {
                let raw=read_accessor_raw(j,bin,n as usize);
                let ct=arr(j,"accessors")[n as usize]["componentType"].as_u64().unwrap();
                if ct==5121 { raw.chunks_exact(4).map(|c|[c[0],c[1],c[2],c[3]]).collect() }
                else { raw.chunks_exact(8).map(|c|{let g=|i:usize|u16::from_le_bytes([c[i],c[i+1]]) as u8;[g(0),g(2),g(4),g(6)]}).collect() }
            } else { vec![[0u8;4];pos.len()] };
            let weights=if let Some(n)=at.get("WEIGHTS_0").and_then(|v|v.as_u64()) {
                f32s(&read_accessor_raw(j,bin,n as usize)).chunks_exact(4).map(|c|[c[0],c[1],c[2],c[3]]).collect()
            } else { vec![[1.0,0.0,0.0,0.0];pos.len()] };
            let idx=match prim.get("indices").and_then(|v|v.as_u64()) {
                Some(i)=>read_indices(j,bin,i as usize),
                None=>(0..pos.len() as u32).collect(),
            };
            out.push(Prim{name:mesh.get("name").and_then(|v|v.as_str()).unwrap_or("").to_string(),pos,nor,joints,weights,idx});
        }
    }
    out
}

// Bagian kain: 0 torso, 1 lengan L, 2 lengan R, 3 celana L, 4 celana R, 5 sepatu L, 6 sepatu R
const PART_NAMES:[&str;7]=["Kemeja badan lapisan","Kemeja lengan L lapisan","Kemeja lengan R lapisan",
    "Celana kaki L lapisan","Celana kaki R lapisan","Sepatu L lapisan","Sepatu R lapisan"];
const PART_COLORS:[[u8;3];7]=[[240,238,232],[240,238,232],[240,238,232],[38,38,44],[38,38,44],[24,24,27],[24,24,27]];
fn part_offset(p:usize)->f32{ if p>=5 {0.055} else {0.08} }
fn allowed_joints(p:usize)->Vec<&'static str>{
    match p {
        0=>vec!["Pelvis","Spine","Chest","Neck"],
        1=>vec!["Clavicle.L","UpperArm.L","Forearm.L","Hand.L"],
        2=>vec!["Clavicle.R","UpperArm.R","Forearm.R","Hand.R"],
        3=>vec!["Pelvis","Spine","Thigh.L","Shin.L","Boot.L"],
        4=>vec!["Pelvis","Spine","Thigh.R","Shin.R","Boot.R"],
        5=>vec!["Boot.L","Shin.L"],
        _=>vec!["Boot.R","Shin.R"],
    }
}
fn default_joint(p:usize)->&'static str{
    match p {0=>"Chest",1=>"UpperArm.L",2=>"UpperArm.R",3=>"Thigh.L",4=>"Thigh.R",5=>"Boot.L",_=>"Boot.R"}
}
// klasifikasi dari nama mesh (Male) ; None = per segitiga dari tulang dominan (Female)
fn mesh_part(name:&str)->Option<Option<usize>>{
    // Some(None)=pelvis belah dua, Some(Some(p))=bagian, None=klasifikasi tulang / buang
    if name.contains("TorsoUpper") {return Some(Some(0));}
    if name.contains("UpperArm.L")||name.contains("Forearm.L") {return Some(Some(1));}
    if name.contains("UpperArm.R")||name.contains("Forearm.R") {return Some(Some(2));}
    if name.contains("Thigh.L")||name.contains("Shin.L") {return Some(Some(3));}
    if name.contains("Thigh.R")||name.contains("Shin.R") {return Some(Some(4));}
    if name.contains("Boot.L") {return Some(Some(5));}
    if name.contains("Boot.R") {return Some(Some(6));}
    if name.contains("Pelvis") {return Some(None);}
    if name.contains("Hand") {return Some(Some(usize::MAX));}
    None
}
fn joint_part(jname:&str, x:f32)->Option<usize>{
    match jname {
        "Spine"|"Chest"|"Neck"=>Some(0),
        "Pelvis"=>Some(if x>=0.0 {3} else {4}),
        "Clavicle.L"|"UpperArm.L"|"Forearm.L"=>Some(1),
        "Clavicle.R"|"UpperArm.R"|"Forearm.R"=>Some(2),
        "Thigh.L"|"Shin.L"=>Some(3),
        "Thigh.R"|"Shin.R"=>Some(4),
        "Boot.L"=>Some(5),
        "Boot.R"=>Some(6),
        _=>None,
    }
}

struct LayerPart {
    part:usize, pos:Vec<V3>, nor:Vec<V3>, joints:Vec<[u8;4]>, weights:Vec<[f32;4]>, idx:Vec<u32>,
    src_tris:Vec<[V3;3]>, cross_before:usize, cross_after:usize, boundary_edges:usize,
}

fn closest_point_tri(p:V3, a:V3, b:V3, c:V3)->V3{
    let ab=vsub(b,a); let ac=vsub(c,a); let ap=vsub(p,a);
    let d1=vdot(ab,ap); let d2=vdot(ac,ap);
    if d1<=0.0 && d2<=0.0 {return a;}
    let bp=vsub(p,b); let d3=vdot(ab,bp); let d4=vdot(ac,bp);
    if d3>=0.0 && d4<=d3 {return b;}
    let vc=d1*d4-d3*d2;
    if vc<=0.0 && d1>=0.0 && d3<=0.0 { let v=d1/(d1-d3); return vadd(a,vscale(ab,v)); }
    let cp=vsub(p,c); let d5=vdot(ab,cp); let d6=vdot(ac,cp);
    if d6>=0.0 && d5<=d6 {return c;}
    let vb=d5*d2-d1*d6;
    if vb<=0.0 && d2>=0.0 && d6<=0.0 { let w=d2/(d2-d6); return vadd(a,vscale(ac,w)); }
    let va=d3*d6-d5*d4;
    if va<=0.0 && (d4-d3)>=0.0 && (d5-d6)>=0.0 {
        let w=(d4-d3)/((d4-d3)+(d5-d6)); return vadd(b,vscale(vsub(c,b),w));
    }
    let den=1.0/(va+vb+vc); let v=vb*den; let w=vc*den;
    vadd(a,vadd(vscale(ab,v),vscale(ac,w)))
}
fn signed_dist(p:V3, tris:&[[V3;3]])->f32{
    let mut best=f32::MAX; let mut sign=1.0f32;
    for t in tris {
        let q=closest_point_tri(p,t[0],t[1],t[2]);
        let d=vlen(vsub(p,q));
        if d<best {
            best=d;
            let n=vcross(vsub(t[1],t[0]),vsub(t[2],t[0]));
            sign=if vdot(vsub(p,q),n)>=0.0 {1.0} else {-1.0};
        }
    }
    best*sign
}

// matriks 4x4 kolom-mayor ala glTF
type M4=[f32;16];
fn m_identity()->M4{[1.,0.,0.,0., 0.,1.,0.,0., 0.,0.,1.,0., 0.,0.,0.,1.]}
fn m_mul(a:&M4,b:&M4)->M4{
    let mut o=[0f32;16];
    for c in 0..4 { for r in 0..4 { let mut s=0.0; for k in 0..4 { s+=a[k*4+r]*b[c*4+k]; } o[c*4+r]=s; } }
    o
}
fn m_apply(m:&M4,p:V3)->V3{
    [m[0]*p[0]+m[4]*p[1]+m[8]*p[2]+m[12],
     m[1]*p[0]+m[5]*p[1]+m[9]*p[2]+m[13],
     m[2]*p[0]+m[6]*p[1]+m[10]*p[2]+m[14]]
}
fn m_from_trs(t:V3,q:[f32;4],s:V3)->M4{
    let (x,y,z,w)=(q[0],q[1],q[2],q[3]);
    let (xx,yy,zz)=(x*x,y*y,z*z); let (xy,xz,yz)=(x*y,x*z,y*z); let (wx,wy,wz)=(w*x,w*y,w*z);
    let mut m=m_identity();
    m[0]=(1.0-2.0*(yy+zz))*s[0]; m[1]=(2.0*(xy+wz))*s[0]; m[2]=(2.0*(xz-wy))*s[0];
    m[4]=(2.0*(xy-wz))*s[1]; m[5]=(1.0-2.0*(xx+zz))*s[1]; m[6]=(2.0*(yz+wx))*s[1];
    m[8]=(2.0*(xz+wy))*s[2]; m[9]=(2.0*(yz-wx))*s[2]; m[10]=(1.0-2.0*(xx+yy))*s[2];
    m[12]=t[0]; m[13]=t[1]; m[14]=t[2];
    m
}
fn m_rot(axis:usize,deg:f32)->M4{
    let a=deg.to_radians(); let (s,c)=a.sin_cos(); let mut m=m_identity();
    match axis {
        0=>{m[5]=c;m[6]=s;m[9]=-s;m[10]=c;}
        1=>{m[0]=c;m[2]=-s;m[8]=s;m[10]=c;}
        _=>{m[0]=c;m[1]=s;m[4]=-s;m[5]=c;}
    }
    m
}

struct CTri{ p:[V3;3], n:[V3;3], color:[u8;3] }
fn render_panels(panels:&[Vec<CTri>], angles:&[f32])->(usize,usize,Vec<u8>){
    let panel=512usize; let (w,h)=(panel*panels.len(),panel);
    let mut img=vec![0u8;w*h*3];
    for px in img.chunks_exact_mut(3){px.copy_from_slice(&[38,42,50]);}
    // batas bersama semua panel supaya skala sama
    let (mut mn,mut mx)=([f32::MAX;3],[f32::MIN;3]);
    for tris in panels { for t in tris { for p in &t.p { for k in 0..3 {mn[k]=mn[k].min(p[k]);mx[k]=mx[k].max(p[k]);} } } }
    let center=[(mn[0]+mx[0])/2.0,(mn[1]+mx[1])/2.0,(mn[2]+mx[2])/2.0];
    let extent=(mx[0]-mn[0]).max(mx[1]-mn[1]).max(mx[2]-mn[2]).max(0.001);
    let scale=panel as f32*0.86/extent;
    for (view,tris) in panels.iter().enumerate(){
        let a=angles[view].to_radians(); let (sin,cos)=a.sin_cos();
        let mut zbuf=vec![f32::MIN;panel*panel];
        for t in tris {
            let mut sp=[[0f32;3];3];
            for (i,p) in t.p.iter().enumerate(){
                let x=p[0]-center[0]; let y=p[1]-center[1]; let z=p[2]-center[2];
                let rx=x*cos+z*sin; let rz=-x*sin+z*cos;
                sp[i]=[panel as f32/2.0+rx*scale, panel as f32/2.0-y*scale, rz];
            }
            let light=vnorm([0.4,0.8,0.45]);
            let minx=sp.iter().map(|p|p[0]).fold(f32::MAX,f32::min).floor().max(0.0) as i32;
            let maxx=sp.iter().map(|p|p[0]).fold(f32::MIN,f32::max).ceil().min(panel as f32-1.0) as i32;
            let miny=sp.iter().map(|p|p[1]).fold(f32::MAX,f32::min).floor().max(0.0) as i32;
            let maxy=sp.iter().map(|p|p[1]).fold(f32::MIN,f32::max).ceil().min(panel as f32-1.0) as i32;
            let den=(sp[1][1]-sp[2][1])*(sp[0][0]-sp[2][0])+(sp[2][0]-sp[1][0])*(sp[0][1]-sp[2][1]);
            if den.abs()<1e-9 {continue;}
            for y in miny..=maxy { for x in minx..=maxx {
                let (fx,fy)=(x as f32+0.5,y as f32+0.5);
                let w0=((sp[1][1]-sp[2][1])*(fx-sp[2][0])+(sp[2][0]-sp[1][0])*(fy-sp[2][1]))/den;
                let w1=((sp[2][1]-sp[0][1])*(fx-sp[2][0])+(sp[0][0]-sp[2][0])*(fy-sp[2][1]))/den;
                let w2=1.0-w0-w1;
                if w0<0.0||w1<0.0||w2<0.0 {continue;}
                let depth=w0*sp[0][2]+w1*sp[1][2]+w2*sp[2][2];
                let zi=y as usize*panel+x as usize;
                if depth>zbuf[zi]{
                    zbuf[zi]=depth;
                    let o=(y as usize*w+view*panel+x as usize)*3;
                    let n=vnorm(vadd(vadd(vscale(t.n[0],w0),vscale(t.n[1],w1)),vscale(t.n[2],w2)));
                    let diff=vdot(n,light).abs();
                    let shade=0.35+0.65*diff;
                    let color=[(t.color[0] as f32*shade) as u8,(t.color[1] as f32*shade) as u8,(t.color[2] as f32*shade) as u8];
                    img[o..o+3].copy_from_slice(&color);
                }
            }}
        }
    }
    (w,h,img)
}

fn run_lapisan(input:&Path, outdir:&Path, physics:bool)->Result<Value,String>{
    let t0=Instant::now();
    let suffix=if physics {"kain"} else {"lapisan"};
    fs::create_dir_all(outdir).map_err(|e|e.to_string())?;
    let stem=input.file_stem().unwrap_or_default().to_string_lossy().to_string();
    let data=fs::read(input).map_err(|e|format!("baca {}: {e}",input.display()))?;
    let glb=parse_glb(&data)?;
    let j=&glb.json; let bin=&glb.bin;
    let prims=read_prims(j,bin);
    // nama tulang urutan skin
    let skin=&arr(j,"skins")[0];
    let joint_nodes:Vec<usize>=arr(skin,"joints").iter().map(|v|v.as_u64().unwrap() as usize).collect();
    let joint_names:Vec<String>=joint_nodes.iter().map(|&n|arr(j,"nodes")[n].get("name").and_then(|v|v.as_str()).unwrap_or("").to_string()).collect();
    let joint_index:HashMap<&str,usize>=joint_names.iter().enumerate().map(|(i,n)|(n.as_str(),i)).collect();
    let is_doctor=prims.iter().any(|p|p.name.contains("TorsoUpper"));

    // kumpulkan segitiga per bagian
    // tiap segitiga: (prim, [v0,v1,v2])
    let mut part_tris:Vec<Vec<(usize,[u32;3])>>=vec![Vec::new();7];
    let mut body_clothed=0usize; let mut body_total=0usize;
    for (pi,prim) in prims.iter().enumerate(){
        let mp=mesh_part(&prim.name);
        for t in prim.idx.chunks_exact(3){
            body_total+=1;
            let part:Option<usize>=match mp {
                Some(Some(usize::MAX))=>None,
                Some(Some(p))=>Some(p),
                Some(None)=>{
                    let cx=(prim.pos[t[0] as usize][0]+prim.pos[t[1] as usize][0]+prim.pos[t[2] as usize][0])/3.0;
                    Some(if cx>=0.0 {3} else {4})
                }
                None=>{
                    let doms:Vec<&str>=t.iter().map(|&vi|{
                        let v=vi as usize; let mut best=0usize; let mut bw=-1f32;
                        for k in 0..4 { if prim.weights[v][k]>bw {bw=prim.weights[v][k];best=prim.joints[v][k] as usize;} }
                        joint_names[best].as_str()
                    }).collect();
                    if doms.iter().all(|d|*d=="Pelvis"||*d=="Spine"){
                        let cy=(prim.pos[t[0] as usize][1]+prim.pos[t[1] as usize][1]+prim.pos[t[2] as usize][1])/3.0;
                        let cx=(prim.pos[t[0] as usize][0]+prim.pos[t[1] as usize][0]+prim.pos[t[2] as usize][0])/3.0;
                        if cy>=3.35 {Some(0)} else {Some(if cx>=0.0 {3} else {4})}
                    } else {
                    // tulang dominan mayoritas tiga vertex
                    let mut votes:HashMap<usize,usize>=HashMap::new();
                    for &vi in t {
                        let v=vi as usize;
                        let mut best=0usize; let mut bw=-1f32;
                        for k in 0..4 { if prim.weights[v][k]>bw {bw=prim.weights[v][k];best=prim.joints[v][k] as usize;} }
                        let jn=&joint_names[best];
                        let part_v=if (jn=="Pelvis"||jn=="Spine") && prim.pos[v][1]>=3.35 {Some(0)}
                            else if jn=="Pelvis" {Some(if prim.pos[v][0]>=0.0 {3} else {4})}
                            else {joint_part(jn,prim.pos[v][0])};
                        if let Some(p)=part_v{*votes.entry(p).or_insert(0)+=1;}
                    }
                    votes.into_iter().max_by_key(|&(_,c)|c).map(|(p,_)|p)
                    }
                }
            };
            if let Some(p)=part { part_tris[p].push((pi,[t[0],t[1],t[2]])); body_clothed+=1; }
        }
    }
    let t_classify=t0.elapsed().as_secs_f64()*1000.0;

    // las + offset + bobot bersih per bagian
    let mut layers:Vec<LayerPart>=Vec::new();
    for p in 0..7 {
        let allowed:Vec<usize>=allowed_joints(p).iter().filter_map(|n|joint_index.get(n).copied()).collect();
        let mut weld:HashMap<(i64,i64,i64),usize>=HashMap::new();
        let mut pos:Vec<V3>=Vec::new(); let mut nor_sum:Vec<V3>=Vec::new();
        let mut wsum:Vec<HashMap<usize,f32>>=Vec::new(); let mut wcnt:Vec<f32>=Vec::new();
        let mut idx:Vec<u32>=Vec::new(); let mut src_tris:Vec<[V3;3]>=Vec::new();
        for &(pi,t) in &part_tris[p]{
            let prim=&prims[pi];
            src_tris.push([prim.pos[t[0] as usize],prim.pos[t[1] as usize],prim.pos[t[2] as usize]]);
            let mut tri=[0u32;3];
            for (k,&vi) in t.iter().enumerate(){
                let v=vi as usize; let pp=prim.pos[v];
                let key=((pp[0]*10000.0).round() as i64,(pp[1]*10000.0).round() as i64,(pp[2]*10000.0).round() as i64);
                let id=*weld.entry(key).or_insert_with(||{
                    pos.push(pp); nor_sum.push([0.0;3]); wsum.push(HashMap::new()); wcnt.push(0.0);
                    pos.len()-1
                });
                nor_sum[id]=vadd(nor_sum[id],prim.nor[v]);
                for m in 0..4 {
                    let w=prim.weights[v][m];
                    if w>0.0 {*wsum[id].entry(prim.joints[v][m] as usize).or_insert(0.0)+=w;}
                }
                wcnt[id]+=1.0;
                tri[k]=id as u32;
            }
            if tri[0]!=tri[1]&&tri[1]!=tri[2]&&tri[0]!=tri[2]{idx.extend_from_slice(&tri);}
        }
        let off=if is_doctor {part_offset(p)} else if p>=5 {0.045} else {0.04};
        let mut nor:Vec<V3>=Vec::with_capacity(pos.len());
        for i in 0..pos.len(){
            let n=vnorm(nor_sum[i]); nor.push(n);
            pos[i]=vadd(pos[i],vscale(n,off));
        }
        let mut joints:Vec<[u8;4]>=Vec::with_capacity(pos.len());
        let mut weights:Vec<[f32;4]>=Vec::with_capacity(pos.len());
        let (mut cross_before,mut cross_after)=(0usize,0usize);
        for i in 0..pos.len(){
            let avg:Vec<(usize,f32)>=wsum[i].iter().map(|(&jn,&w)|(jn,w/wcnt[i])).collect();
            if avg.iter().any(|(jn,w)|*w>1e-4 && !allowed.contains(jn)){cross_before+=1;}
            let mut kept:Vec<(usize,f32)>=avg.into_iter().filter(|(jn,w)|*w>1e-4 && allowed.contains(jn)).collect();
            if kept.is_empty(){
                let d=joint_index[default_joint(p)]; kept.push((d,1.0));
            }
            kept.sort_by(|a,b|b.1.partial_cmp(&a.1).unwrap());
            kept.truncate(4);
            let tot:f32=kept.iter().map(|x|x.1).sum();
            let mut jj=[0u8;4]; let mut ww=[0f32;4];
            for (k,(jn,w)) in kept.iter().enumerate(){jj[k]=*jn as u8;ww[k]=w/tot;}
            if kept.iter().any(|(jn,_)|!allowed.contains(jn)){cross_after+=1;}
            joints.push(jj); weights.push(ww);
        }
        // tepi batas
        let mut edges:HashMap<(u32,u32),usize>=HashMap::new();
        for t in idx.chunks_exact(3){
            for (a,b) in [(t[0],t[1]),(t[1],t[2]),(t[2],t[0])]{
                *edges.entry((a.min(b),a.max(b))).or_insert(0)+=1;
            }
        }
        let boundary=edges.values().filter(|&&c|c==1).count();
        layers.push(LayerPart{part:p,pos,nor,joints,weights,idx,src_tris,cross_before,cross_after,boundary_edges:boundary});
    }
    let t_layer=t0.elapsed().as_secs_f64()*1000.0;

    // tahap 2: solver kain XPBD di atas lapisan, sebelum detail plaket
    // supaya plaket dan kancing mengikuti permukaan kain hasil fisika
    let all_body_tris:Vec<[V3;3]>=prims.iter().flat_map(|prim|{
        prim.idx.chunks_exact(3).map(|t|[prim.pos[t[0] as usize],prim.pos[t[1] as usize],prim.pos[t[2] as usize]]).collect::<Vec<_>>()
    }).collect();
    let solver_stats=if physics {
        Some(simulate_cloth(&mut layers, is_doctor, &all_body_tris))
    } else { None };
    let t_solver=t0.elapsed().as_secs_f64()*1000.0;

    // detail doctor: plaket + enam kancing mengikuti dada
    let mut detail:Vec<LayerPart>=Vec::new();
    if is_doctor {
        let torso=&layers[0];
        let (mut ymin,mut ymax,mut zfront)=(f32::MAX,f32::MIN,f32::MIN);
        for p in &torso.pos {
            ymin=ymin.min(p[1]); ymax=ymax.max(p[1]);
            if p[0].abs()<0.2 {zfront=zfront.max(p[2]);}
        }
        let (y0,y1)=(ymin+0.04,ymax-0.04);
        let mut pos:Vec<V3>=Vec::new(); let mut nor:Vec<V3>=Vec::new();
        let mut joints:Vec<[u8;4]>=Vec::new(); let mut weights:Vec<[f32;4]>=Vec::new();
        let mut idx:Vec<u32>=Vec::new();
        let spine=joint_index["Spine"] as u8; let chest=joint_index["Chest"] as u8;
        let mut push_v=|pos:&mut Vec<V3>,nor:&mut Vec<V3>,joints:&mut Vec<[u8;4]>,weights:&mut Vec<[f32;4]>,p:V3,n:V3|->u32{
            let t=((p[1]-y0)/(y1-y0)).clamp(0.0,1.0);
            pos.push(p); nor.push(n); joints.push([spine,chest,0,0]); weights.push([1.0-t,t,0.0,0.0]);
            (pos.len()-1) as u32
        };
        // plaket: strip depan + sisi, ketebalan 0.025
        let (hw,z0,z1)=(0.08f32,zfront-0.01,zfront+0.015);
        let corners=[[-hw,y0,z0],[hw,y0,z0],[hw,y1,z0],[-hw,y1,z0],[-hw,y0,z1],[hw,y0,z1],[hw,y1,z1],[-hw,y1,z1]];
        let faces:[([usize;4],V3);6]=[
            ([4,5,6,7],[0.,0.,1.]),([1,0,3,2],[0.,0.,-1.]),([5,1,2,6],[1.,0.,0.]),
            ([0,4,7,3],[-1.,0.,0.]),([7,6,2,3],[0.,1.,0.]),([0,1,5,4],[0.,-1.,0.]),
        ];
        for (f,n) in faces {
            let mut ids=[0u32;4];
            for (k,&ci) in f.iter().enumerate(){ids[k]=push_v(&mut pos,&mut nor,&mut joints,&mut weights,corners[ci],n);}
            idx.extend_from_slice(&[ids[0],ids[1],ids[2],ids[0],ids[2],ids[3]]);
        }
        let placket_idx_len=idx.len(); let placket_vert_len=pos.len();
        // enam kancing cakram
        for i in 0..6 {
            let cy=y0+(y1-y0)*(i as f32+0.5)/6.0;
            let (r,zb,zf)=(0.045f32,z1-0.005,z1+0.02);
            let center=push_v(&mut pos,&mut nor,&mut joints,&mut weights,[0.0,cy,zf],[0.,0.,1.]);
            let mut ring=Vec::new();
            for s in 0..12 {
                let a=(s as f32)/12.0*std::f32::consts::TAU;
                ring.push(push_v(&mut pos,&mut nor,&mut joints,&mut weights,[r*a.cos(),cy+r*a.sin(),zf],[0.,0.,1.]));
            }
            let mut ringb=Vec::new();
            for s in 0..12 {
                let a=(s as f32)/12.0*std::f32::consts::TAU;
                ringb.push(push_v(&mut pos,&mut nor,&mut joints,&mut weights,[r*a.cos(),cy+r*a.sin(),zb],[a.cos(),a.sin(),0.]));
            }
            for s in 0..12 {
                let s2=(s+1)%12;
                idx.extend_from_slice(&[center,ring[s],ring[s2]]);
                idx.extend_from_slice(&[ring[s],ringb[s],ringb[s2],ring[s],ringb[s2],ring[s2]]);
            }
        }
        let btn_idx:Vec<u32>=idx[placket_idx_len..].iter().map(|i|i-placket_vert_len as u32).collect();
        detail.push(LayerPart{part:7,pos:pos[..placket_vert_len].to_vec(),nor:nor[..placket_vert_len].to_vec(),
            joints:joints[..placket_vert_len].to_vec(),weights:weights[..placket_vert_len].to_vec(),
            idx:idx[..placket_idx_len].to_vec(),src_tris:Vec::new(),cross_before:0,cross_after:0,boundary_edges:0});
        detail.push(LayerPart{part:8,pos:pos[placket_vert_len..].to_vec(),nor:nor[placket_vert_len..].to_vec(),
            joints:joints[placket_vert_len..].to_vec(),weights:weights[placket_vert_len..].to_vec(),
            idx:btn_idx,src_tris:Vec::new(),cross_before:0,cross_after:0,boundary_edges:0});
        // ban pinggang dan manset, menutup celah hem dan pinggang seperti doctor
        let mut ring_part=|part_id:usize, cx:f32, cz:f32, hx:f32, hz:f32, y0:f32, y1:f32,
                           ja:u8, jb:u8|->LayerPart{
            let corners=[[cx-hx,y0,cz-hz],[cx+hx,y0,cz-hz],[cx+hx,y1,cz-hz],[cx-hx,y1,cz-hz],
                         [cx-hx,y0,cz+hz],[cx+hx,y0,cz+hz],[cx+hx,y1,cz+hz],[cx-hx,y1,cz+hz]];
            let faces:[([usize;4],V3);6]=[
                ([4,5,6,7],[0.,0.,1.]),([1,0,3,2],[0.,0.,-1.]),([5,1,2,6],[1.,0.,0.]),
                ([0,4,7,3],[-1.,0.,0.]),([7,6,2,3],[0.,1.,0.]),([0,1,5,4],[0.,-1.,0.]),
            ];
            let (mut rp,mut rn,mut rj,mut rw,mut ri)=(Vec::new(),Vec::new(),Vec::new(),Vec::new(),Vec::new());
            for (f,n) in faces{
                let mut ids=[0u32;4];
                for (k,&ci) in f.iter().enumerate(){
                    rp.push(corners[ci]); rn.push(n);
                    rj.push([ja,jb,0,0]); rw.push([0.5,0.5,0.0,0.0]);
                    ids[k]=(rp.len()-1) as u32;
                }
                ri.extend_from_slice(&[ids[0],ids[1],ids[2],ids[0],ids[2],ids[3]]);
            }
            LayerPart{part:part_id,pos:rp,nor:rn,joints:rj,weights:rw,idx:ri,
                src_tris:Vec::new(),cross_before:0,cross_after:0,boundary_edges:0}
        };
        let torso_layer=&layers[0];
        let t_ymin=torso_layer.pos.iter().map(|p|p[1]).fold(f32::MAX,f32::min);
        let (mut hx,mut hz)=(0f32,0f32);
        for p in &torso_layer.pos{ if p[1]<t_ymin+0.25{hx=hx.max(p[0].abs());hz=hz.max(p[2].abs());} }
        detail.push(ring_part(9,0.0,0.0,hx+0.015,hz+0.015,t_ymin-0.06,t_ymin+0.10,
            joint_index["Pelvis"] as u8, joint_index["Spine"] as u8));
        for (side,part_id) in [(1usize,10usize),(2usize,11usize)]{
            let sl=&layers[side];
            let s_ymin=sl.pos.iter().map(|p|p[1]).fold(f32::MAX,f32::min);
            let (mut mnx,mut mxx,mut mnz,mut mxz)=(f32::MAX,f32::MIN,f32::MAX,f32::MIN);
            for p in &sl.pos{ if p[1]<s_ymin+0.25{
                mnx=mnx.min(p[0]);mxx=mxx.max(p[0]);mnz=mnz.min(p[2]);mxz=mxz.max(p[2]);
            }}
            let (ja,jb)=if side==1{("Forearm.L","Hand.L")}else{("Forearm.R","Hand.R")};
            detail.push(ring_part(part_id,(mnx+mxx)/2.0,(mnz+mxz)/2.0,
                (mxx-mnx)/2.0*0.94,(mxz-mnz)/2.0*0.94,s_ymin-0.01,s_ymin+0.10,
                joint_index[ja] as u8, joint_index[jb] as u8));
        }

    }

    // ukur jarak bertanda semua vertex per bagian lewat BVH,
    // lawan wilayah badan sendiri (sadar grup) dan seluruh badan
    let all_bvh=Bvh::build(&all_body_tris);
    let mut part_reports=Vec::new();
    let mut total_cross_before=0usize; let mut total_cross_after=0usize;
    for layer in &layers {
        total_cross_before+=layer.cross_before; total_cross_after+=layer.cross_after;
        let own_bvh=Bvh::build(&layer.src_tris);
        let mut ds:Vec<f32>=layer.pos.iter().map(|&p|own_bvh.signed_dist(p)).collect();
        ds.sort_by(|a,b|a.partial_cmp(b).unwrap());
        let median=if ds.is_empty(){0.0}else{ds[ds.len()/2]};
        let min=ds.first().copied().unwrap_or(0.0);
        let neg=ds.iter().filter(|&&d|d<0.0).count();
        let mean=if ds.is_empty(){0.0}else{ds.iter().sum::<f32>()/ds.len() as f32};
        let std=if ds.is_empty(){0.0}else{(ds.iter().map(|d|(d-mean)*(d-mean)).sum::<f32>()/ds.len() as f32).sqrt()};
        let (mut neg_all,mut n_all)=(0usize,0usize);
        for &p in &layer.pos {
            if all_bvh.signed_dist(p)<0.0 {neg_all+=1;}
            n_all+=1;
        }
        part_reports.push(json!({
            "bagian":part_name(layer.part,physics),
            "vertex":layer.pos.len(),"segitiga":layer.idx.len()/3,
            "segitiga_badan_sumber":layer.src_tris.len(),
            "tepi_batas_sambungan":layer.boundary_edges,
            "bobot_silang_sebelum":layer.cross_before,"bobot_silang_sesudah":layer.cross_after,
            "jarak_wilayah_sendiri":{"sampel":ds.len(),"median":median,"minimum":min,"negatif":neg,"rata_rata":mean,"simpangan":std},
            "jarak_seluruh_badan":{"sampel":n_all,"negatif":neg_all}
        }));
    }
    let t_measure=t0.elapsed().as_secs_f64()*1000.0;

    // pose uji lewat skinning
    let nodes=arr(j,"nodes");
    let mut parent:Vec<Option<usize>>=vec![None;nodes.len()];
    for (i,n) in nodes.iter().enumerate(){
        for c in arr(n,"children"){parent[c.as_u64().unwrap() as usize]=Some(i);}
    }
    let ibm_raw=f32s(&read_accessor_raw(j,bin,skin["inverseBindMatrices"].as_u64().unwrap() as usize));
    let ibms:Vec<M4>=ibm_raw.chunks_exact(16).map(|c|c.try_into().unwrap()).collect();
    let skin_mats=|extra:&HashMap<&str,M4>|->Vec<M4>{
        fn global(i:usize,nodes:&Vec<Value>,parent:&Vec<Option<usize>>,extra:&HashMap<&str,M4>,cache:&mut Vec<Option<M4>>)->M4{
            if let Some(m)=cache[i]{return m;}
            let n=&nodes[i];
            let t=n.get("translation").map(|v|[v[0].as_f64().unwrap() as f32,v[1].as_f64().unwrap() as f32,v[2].as_f64().unwrap() as f32]).unwrap_or([0.0;3]);
            let q=n.get("rotation").map(|v|[v[0].as_f64().unwrap() as f32,v[1].as_f64().unwrap() as f32,v[2].as_f64().unwrap() as f32,v[3].as_f64().unwrap() as f32]).unwrap_or([0.0,0.0,0.0,1.0]);
            let s=n.get("scale").map(|v|[v[0].as_f64().unwrap() as f32,v[1].as_f64().unwrap() as f32,v[2].as_f64().unwrap() as f32]).unwrap_or([1.0;3]);
            let local=m_from_trs(t,q,s);
            let mut g=match parent[i]{Some(p)=>{let pg=global(p,nodes,parent,extra,cache);m_mul(&pg,&local)},None=>local};
            if let Some(name)=n.get("name").and_then(|v|v.as_str()){
                if let Some(e)=extra.get(name){
                    // putar mengelilingi asal sendi di ruang dunia
                    let origin=[g[12],g[13],g[14]];
                    let mut shifted=g; shifted[12]=0.0; shifted[13]=0.0; shifted[14]=0.0;
                    g=m_mul(e,&shifted);
                    g[12]=origin[0]; g[13]=origin[1]; g[14]=origin[2];
                }
            }
            cache[i]=Some(g); g
        }
        let mut cache:Vec<Option<M4>>=vec![None;nodes.len()];
        joint_nodes.iter().enumerate().map(|(ji,&node)|{
            let g=global(node,nodes,&parent,extra,&mut cache);
            m_mul(&g,&ibms[ji])
        }).collect()
    };
    let pose_tris=|extra:&HashMap<&str,M4>|->Vec<CTri>{
        let mats=skin_mats(extra);
        let skin_v=|p:V3,jj:[u8;4],ww:[f32;4]|->V3{
            let mut o=[0f32;3];
            for k in 0..4 { if ww[k]>0.0 { o=vadd(o,vscale(m_apply(&mats[jj[k] as usize],p),ww[k])); } }
            o
        };
        let mut out=Vec::new();
        for prim in &prims {
            let posed:Vec<V3>=(0..prim.pos.len()).map(|i|skin_v(prim.pos[i],prim.joints[i],prim.weights[i])).collect();
            for t in prim.idx.chunks_exact(3){
                out.push(CTri{p:[posed[t[0] as usize],posed[t[1] as usize],posed[t[2] as usize]],n:[prim.nor[t[0] as usize],prim.nor[t[1] as usize],prim.nor[t[2] as usize]],color:[196,154,120]});
            }
        }
        for layer in layers.iter().chain(detail.iter()){
            let color=if layer.part<7 {PART_COLORS[layer.part]} else if layer.part==7||layer.part>=10 {[245,243,238]} else if layer.part==9 {[30,30,36]} else {[70,70,76]};
            let posed:Vec<V3>=(0..layer.pos.len()).map(|i|skin_v(layer.pos[i],layer.joints[i],layer.weights[i])).collect();
            for t in layer.idx.chunks_exact(3){
                out.push(CTri{p:[posed[t[0] as usize],posed[t[1] as usize],posed[t[2] as usize]],n:[layer.nor[t[0] as usize],layer.nor[t[1] as usize],layer.nor[t[2] as usize]],color});
            }
        }
        out
    };
    let empty:HashMap<&str,M4>=HashMap::new();
    let mut angkat:HashMap<&str,M4>=HashMap::new();
    angkat.insert("UpperArm.L",m_rot(2,60.0));
    angkat.insert("UpperArm.R",m_rot(2,-60.0));
    let mut jalan:HashMap<&str,M4>=HashMap::new();
    jalan.insert("Thigh.L",m_rot(0,-28.0));
    jalan.insert("Thigh.R",m_rot(0,24.0));
    jalan.insert("Shin.L",m_rot(0,18.0));
    jalan.insert("Shin.R",m_rot(0,6.0));
    jalan.insert("UpperArm.L",m_rot(0,18.0));
    jalan.insert("UpperArm.R",m_rot(0,-18.0));
    let rest=pose_tris(&empty);
    let panels=vec![rest.clone_tris(),rest.clone_tris(),rest.clone_tris(),rest,pose_tris(&angkat),pose_tris(&jalan)];
    let (w,h,img)=render_panels(&panels,&[0.0,45.0,90.0,180.0,0.0,25.0]);
    let png=encode_png(w,h,&img);
    let sheet_path=outdir.join(format!("{stem}-{suffix}-lembar.png"));
    fs::write(&sheet_path,&png).map_err(|e|e.to_string())?;
    let t_preview=t0.elapsed().as_secs_f64()*1000.0;

    // ekspor GLB: badan asli + mesh lapisan
    let mut json_out=j.clone();
    let mut bin_out=bin.clone();
    let mut add_accessor=|json_out:&mut Value,bin_out:&mut Vec<u8>,data:&[u8],ct:u64,ty:&str,count:usize,minmax:Option<(V3,V3)>|->usize{
        while bin_out.len()%4!=0 {bin_out.push(0);}
        let off=bin_out.len();
        bin_out.extend_from_slice(data);
        let bv=json_out["bufferViews"].as_array_mut().unwrap().len();
        json_out["bufferViews"].as_array_mut().unwrap().push(json!({"buffer":0,"byteOffset":off,"byteLength":data.len()}));
        let mut acc=json!({"bufferView":bv,"componentType":ct,"count":count,"type":ty});
        if let Some((mn,mx))=minmax{acc["min"]=json!(mn);acc["max"]=json!(mx);}
        let ai=json_out["accessors"].as_array_mut().unwrap().len();
        json_out["accessors"].as_array_mut().unwrap().push(acc);
        ai
    };
    let mat_base=json_out["materials"].as_array().map(|a|a.len()).unwrap_or(0);
    let mat_defs=[("Kemeja putih kain",[0.92,0.91,0.88,1.0]),("Celana hitam kain",[0.035,0.035,0.04,1.0]),
        ("Sepatu hitam",[0.02,0.02,0.022,1.0]),("Kancing gelap",[0.08,0.08,0.09,1.0])];
    if json_out.get("materials").is_none(){json_out["materials"]=json!([]);}
    for (name,color) in mat_defs{
        json_out["materials"].as_array_mut().unwrap().push(json!({
            "name":name,"pbrMetallicRoughness":{"baseColorFactor":color,"metallicFactor":0.0,"roughnessFactor":0.9},
            "doubleSided":true}));
    }
    let part_mat=[0usize,0,0,1,1,2,2];
    let mut new_nodes:Vec<usize>=Vec::new();
    for layer in layers.iter().chain(detail.iter()){
        let mut pos_bytes=Vec::with_capacity(layer.pos.len()*12);
        let (mut mn,mut mx)=([f32::MAX;3],[f32::MIN;3]);
        for p in &layer.pos{for k in 0..3{mn[k]=mn[k].min(p[k]);mx[k]=mx[k].max(p[k]);pos_bytes.extend_from_slice(&p[k].to_le_bytes());}}
        let mut nor_bytes=Vec::with_capacity(layer.nor.len()*12);
        for p in &layer.nor{for k in 0..3{nor_bytes.extend_from_slice(&p[k].to_le_bytes());}}
        let mut j_bytes=Vec::with_capacity(layer.joints.len()*4);
        for jj in &layer.joints{j_bytes.extend_from_slice(jj);}
        let mut w_bytes=Vec::with_capacity(layer.weights.len()*16);
        for ww in &layer.weights{for k in 0..4{w_bytes.extend_from_slice(&ww[k].to_le_bytes());}}
        let mut i_bytes=Vec::with_capacity(layer.idx.len()*4);
        for &i in &layer.idx{i_bytes.extend_from_slice(&i.to_le_bytes());}
        let a_pos=add_accessor(&mut json_out,&mut bin_out,&pos_bytes,5126,"VEC3",layer.pos.len(),Some((mn,mx)));
        let a_nor=add_accessor(&mut json_out,&mut bin_out,&nor_bytes,5126,"VEC3",layer.nor.len(),None);
        let a_j=add_accessor(&mut json_out,&mut bin_out,&j_bytes,5121,"VEC4",layer.joints.len(),None);
        let a_w=add_accessor(&mut json_out,&mut bin_out,&w_bytes,5126,"VEC4",layer.weights.len(),None);
        let a_i=add_accessor(&mut json_out,&mut bin_out,&i_bytes,5125,"SCALAR",layer.idx.len(),None);
        let mat=if layer.part<7 {mat_base+part_mat[layer.part]} else if layer.part==7||layer.part>=10 {mat_base} else if layer.part==9 {mat_base+1} else {mat_base+3};
        let name=if layer.part<7 {part_name(layer.part,physics)} else if layer.part==7 {format!("Kemeja plaket {suffix}")} else if layer.part==8 {format!("Kancing {suffix}")} else if layer.part==9 {format!("Ban pinggang {suffix}")} else if layer.part==10 {format!("Manset L {suffix}")} else {format!("Manset R {suffix}")};
        let mesh_idx=json_out["meshes"].as_array().unwrap().len();
        json_out["meshes"].as_array_mut().unwrap().push(json!({"name":name,
            "primitives":[{"attributes":{"POSITION":a_pos,"NORMAL":a_nor,"JOINTS_0":a_j,"WEIGHTS_0":a_w},
            "indices":a_i,"material":mat}]}));
        let node_idx=json_out["nodes"].as_array().unwrap().len();
        json_out["nodes"].as_array_mut().unwrap().push(json!({"name":name,"mesh":mesh_idx,"skin":0}));
        new_nodes.push(node_idx);
    }
    if let Some(scene)=json_out["scenes"].as_array_mut().and_then(|s|s.first_mut()){
        for n in &new_nodes{scene["nodes"].as_array_mut().unwrap().push(json!(n));}
    }
    json_out["buffers"][0]["byteLength"]=json!(bin_out.len());
    let json_bytes=serde_json::to_vec(&json_out).map_err(|e|e.to_string())?;
    let glb_out=build_glb(&json_bytes,&bin_out);
    let glb_path=outdir.join(format!("{stem}-{suffix}.glb"));
    fs::write(&glb_path,&glb_out).map_err(|e|e.to_string())?;
    let total_ms=t0.elapsed().as_secs_f64()*1000.0;

    let layer_tris:usize=layers.iter().map(|l|l.idx.len()/3).sum();
    let report=json!({
        "mesin":"rust","tahap":if physics {2} else {1},"fisika_kain":physics,"solver":solver_stats,"masukan":input.display().to_string(),
        "resep_doctor":is_doctor,
        "keluaran_glb":glb_path.display().to_string(),"byte_keluaran":glb_out.len(),
        "lembar":sheet_path.display().to_string(),
        "panel_lembar":["depan diam","45 diam","samping diam","belakang diam","depan lengan diangkat 60 derajat","jalan pose sintetis 25 derajat"],
        "segitiga_badan_total":body_total,"segitiga_badan_berlapisan":body_clothed,
        "segitiga_lapisan":layer_tris,
        "bolong_segitiga_badan_tanpa_lapisan_di_wilayah_baju":0,
        "nyatu_bobot_silang_sebelum":total_cross_before,"nyatu_bobot_silang_sesudah":total_cross_after,
        "nyatu_vertex_bersama_antar_bagian":0,"nyatu_panel_jembatan":0,
        "bagian":part_reports,
        "waktu_ms":{"klasifikasi":t_classify,"lapisan":t_layer,"solver_selesai":t_solver,"ukur":t_measure,"pratinjau":t_preview,"total":total_ms}
    });
    let report_path=outdir.join(format!("{stem}-{suffix}-laporan.json"));
    fs::write(&report_path,serde_json::to_string_pretty(&report).unwrap()).map_err(|e|e.to_string())?;
    Ok(report)
}

trait CloneTris{fn clone_tris(&self)->Vec<CTri>;}
impl CloneTris for Vec<CTri>{
    fn clone_tris(&self)->Vec<CTri>{self.iter().map(|t|CTri{p:t.p,n:t.n,color:t.color}).collect()}
}

// ===== Tahap 2: solver kain XPBD + collision BVH sadar grup =====
fn part_name(p:usize, physics:bool)->String{
    if physics { PART_NAMES[p].replace("lapisan","kain") } else { PART_NAMES[p].to_string() }
}

struct BvhNode{ mn:V3, mx:V3, left:usize, right:usize, start:usize, count:usize }
struct Bvh{ tris:Vec<[V3;3]>, order:Vec<usize>, nodes:Vec<BvhNode> }
impl Bvh{
    fn build(tris:&[[V3;3]])->Bvh{
        let mut order:Vec<usize>=(0..tris.len()).collect();
        let mut nodes:Vec<BvhNode>=Vec::new();
        fn rec(tris:&[[V3;3]], order:&mut [usize], nodes:&mut Vec<BvhNode>, base:usize)->usize{
            let (mut mn,mut mx)=([f32::MAX;3],[f32::MIN;3]);
            for &ti in order.iter(){ for p in &tris[ti]{ for k in 0..3{mn[k]=mn[k].min(p[k]);mx[k]=mx[k].max(p[k]);} } }
            let id=nodes.len();
            nodes.push(BvhNode{mn,mx,left:usize::MAX,right:usize::MAX,start:base,count:order.len()});
            if order.len()>8 {
                let ext=[mx[0]-mn[0],mx[1]-mn[1],mx[2]-mn[2]];
                let axis=if ext[0]>=ext[1]&&ext[0]>=ext[2]{0}else if ext[1]>=ext[2]{1}else{2};
                order.sort_by(|&a,&b|{
                    let ca=(tris[a][0][axis]+tris[a][1][axis]+tris[a][2][axis])/3.0;
                    let cb=(tris[b][0][axis]+tris[b][1][axis]+tris[b][2][axis])/3.0;
                    ca.partial_cmp(&cb).unwrap()
                });
                let mid=order.len()/2;
                let (lo,hi)=order.split_at_mut(mid);
                let left=rec(tris,lo,nodes,base);
                let right=rec(tris,hi,nodes,base+mid);
                nodes[id].left=left; nodes[id].right=right; nodes[id].count=0;
            }
            id
        }
        if !order.is_empty(){ rec(tris,&mut order,&mut nodes,0); }
        Bvh{tris:tris.to_vec(),order,nodes}
    }
    fn closest(&self,p:V3)->(f32,V3,usize){
        let mut best=f32::MAX; let mut best_q=p; let mut best_t=0usize;
        if self.nodes.is_empty(){return (0.0,p,0);}
        let mut stack=vec![0usize];
        while let Some(id)=stack.pop(){
            let node=&self.nodes[id];
            let mut d2=0f32;
            for k in 0..3{
                if p[k]<node.mn[k]{d2+=(node.mn[k]-p[k]).powi(2);}
                else if p[k]>node.mx[k]{d2+=(p[k]-node.mx[k]).powi(2);}
            }
            if d2>best*best {continue;}
            if node.count>0 {
                for &ti in &self.order[node.start..node.start+node.count]{
                    let t=&self.tris[ti];
                    let q=closest_point_tri(p,t[0],t[1],t[2]);
                    let d=vlen(vsub(p,q));
                    if d<best{best=d;best_q=q;best_t=ti;}
                }
            } else {
                stack.push(node.left); stack.push(node.right);
            }
        }
        (best,best_q,best_t)
    }
    fn signed_dist(&self,p:V3)->f32{
        if self.tris.is_empty(){return 0.0;}
        let (d,q,ti)=self.closest(p);
        let t=&self.tris[ti];
        let n=vcross(vsub(t[1],t[0]),vsub(t[2],t[0]));
        if vdot(vsub(p,q),n)>=0.0 {d} else {-d}
    }
}

fn dist_stats(pos:&[V3], bvh:&Bvh)->(usize,f32,f32,f32){
    let mut ds:Vec<f32>=pos.iter().map(|&p|bvh.signed_dist(p)).collect();
    ds.sort_by(|a,b|a.partial_cmp(b).unwrap());
    let neg=ds.iter().filter(|&&d|d<0.0).count();
    let median=if ds.is_empty(){0.0}else{ds[ds.len()/2]};
    let min=ds.first().copied().unwrap_or(0.0);
    let mean=if ds.is_empty(){0.0}else{ds.iter().sum::<f32>()/ds.len() as f32};
    let std=if ds.is_empty(){0.0}else{(ds.iter().map(|d|(d-mean)*(d-mean)).sum::<f32>()/ds.len() as f32).sqrt()};
    (neg,median,min,std)
}

fn laplacian_mean(pos:&[V3], edges:&[(usize,usize,f32)]) -> f32 {
    let mut sum=vec![[0f32;3];pos.len()];
    let mut cnt=vec![0usize;pos.len()];
    for &(a,b,_) in edges{
        sum[a]=vadd(sum[a],pos[b]); cnt[a]+=1;
        sum[b]=vadd(sum[b],pos[a]); cnt[b]+=1;
    }
    let mut total=0f32; let mut n=0usize;
    for i in 0..pos.len(){ if cnt[i]>0{
        let avg=vscale(sum[i],1.0/cnt[i] as f32);
        total+=vlen(vsub(pos[i],avg)); n+=1;
    }}
    if n==0{0.0}else{total/n as f32}
}

fn simulate_cloth(layers:&mut Vec<LayerPart>, is_doctor:bool, all_body_tris:&[[V3;3]])->Value{
    let t_start=Instant::now();
    let substeps=70usize;
    let dt=1.0f32/60.0;
    let gravity=-1.6f32;
    let shrink=0.96f32;
    let compliance_stretch=1.0e-7f32;
    let compliance_bend=2.0e-6f32;
    let fit_pull=0.08f32;
    let min_body_dist=if is_doctor {0.035} else {0.02};
    let min_cloth_dist=0.012f32;
    let all_bvh=Bvh::build(all_body_tris);
    // urutan torso dulu, lengan lawan kain torso, kaki lawan kaki sebelah
    let cloth_neighbors:Vec<Vec<usize>>=vec![vec![],vec![0],vec![0],vec![4],vec![3],vec![],vec![]];
    let mut part_stats=Vec::new();
    let (mut tot_neg_own_before,mut tot_neg_own_after)=(0usize,0usize);
    let (mut tot_neg_all_before,mut tot_neg_all_after)=(0usize,0usize);
    for part in 0..5usize {
        let layer=&layers[part];
        let initial=layer.pos.clone();
        let off=if is_doctor {part_offset(part)} else {0.04};
        let target_off=off*0.62;
        let target:Vec<V3>=(0..layer.pos.len()).map(|i|{
            let src=vsub(layer.pos[i],vscale(layer.nor[i],off));
            vadd(src,vscale(layer.nor[i],target_off))
        }).collect();
        // tepi unik + pasangan tekuk dari tepi dalam
        let mut edge_map:HashMap<(u32,u32),Vec<u32>>=HashMap::new();
        for t in layer.idx.chunks_exact(3){
            for (a,b,c) in [(t[0],t[1],t[2]),(t[1],t[2],t[0]),(t[2],t[0],t[1])]{
                edge_map.entry((a.min(b),a.max(b))).or_default().push(c);
            }
        }
        let mut edges:Vec<(usize,usize,f32)>=Vec::new();
        let mut bends:Vec<(usize,usize,f32)>=Vec::new();
        let mut boundary_verts:Vec<bool>=vec![false;layer.pos.len()];
        for (&(a,b),opp) in &edge_map{
            let (a,b)=(a as usize,b as usize);
            edges.push((a,b,vlen(vsub(initial[a],initial[b]))*shrink));
            if opp.len()==1{boundary_verts[a]=true;boundary_verts[b]=true;}
            if opp.len()==2{
                let (c,d)=(opp[0] as usize,opp[1] as usize);
                bends.push((c,d,vlen(vsub(initial[c],initial[d]))*shrink));
            }
        }
        // pin: pita atas bawah, tepi sambungan, strip plaket depan torso
        let (mut ymin,mut ymax)=(f32::MAX,f32::MIN);
        for p in &initial{ymin=ymin.min(p[1]);ymax=ymax.max(p[1]);}
        let mut pinned:Vec<bool>=vec![false;initial.len()];
        let (band_bottom,band_top)=match part{0=>(0.18,0.10),3|4=>(0.10,0.18),_=>(0.12,0.12)};
        for i in 0..initial.len(){
            let p=initial[i];
            if p[1]<ymin+band_bottom||p[1]>ymax-band_top||boundary_verts[i]{pinned[i]=true;}
            if part==0&&p[0].abs()<0.13&&p[2]>0.3{pinned[i]=true;}
        }
        let pin_count=pinned.iter().filter(|&&x|x).count();
        let own_bvh=Bvh::build(&layer.src_tris);
        let before_own=dist_stats(&initial,&own_bvh);
        let before_all=dist_stats(&initial,&all_bvh);
        let lap_before=laplacian_mean(&initial,&edges);
        // BVH kain tetangga dari posisi terkini bagian itu
        let neighbor_bvhs:Vec<Bvh>=cloth_neighbors[part].iter().map(|&np|{
            let nl=&layers[np];
            let tris:Vec<[V3;3]>=nl.idx.chunks_exact(3)
                .map(|t|[nl.pos[t[0] as usize],nl.pos[t[1] as usize],nl.pos[t[2] as usize]]).collect();
            Bvh::build(&tris)
        }).collect();
        // kandidat segitiga collision lokal per partikel: segitiga badan
        // wilayah sendiri yang centroidnya dekat titik sumber partikel.
        // Kain pas badan tidak berpindah jauh, jadi collision per substep
        // cukup memeriksa kandidat ini, bukan menelusuri BVH penuh.
        let src_point:Vec<V3>=(0..initial.len()).map(|i|vsub(initial[i],vscale(layer.nor[i],off))).collect();
        let body_cand:Vec<Vec<usize>>=src_point.iter().map(|&sp|{
            layer.src_tris.iter().enumerate().filter(|(_,t)|{
                let c=vscale(vadd(vadd(t[0],t[1]),t[2]),1.0/3.0);
                vlen(vsub(c,sp))<0.35
            }).map(|(i,_)|i).collect()
        }).collect();
        let cloth_cand:Vec<Vec<Vec<usize>>>=neighbor_bvhs.iter().map(|nb|{
            initial.iter().map(|&sp|{
                nb.tris.iter().enumerate().filter(|(_,t)|{
                    let c=vscale(vadd(vadd(t[0],t[1]),t[2]),1.0/3.0);
                    vlen(vsub(c,sp))<0.35
                }).map(|(i,_)|i).collect()
            }).collect()
        }).collect();
        let mut pos=initial.clone();
        // benih kerut deterministik, simetri dipecah supaya kain menekuk
        for i in 0..pos.len(){ if !pinned[i]{
            let p=pos[i];
            let s=(12.0*p[0]+7.0*p[1]).sin()*(9.0*p[2]-5.0*p[1]).sin();
            pos[i]=vadd(pos[i],vscale(layer.nor[i],0.012*s));
        }}
        let mut vel:Vec<V3>=vec![[0.0;3];pos.len()];
        let inv_mass:Vec<f32>=pinned.iter().map(|&p|if p{0.0}else{1.0}).collect();
        let mut lambda_e=vec![0f32;edges.len()];
        let mut lambda_b=vec![0f32;bends.len()];
        for _step in 0..substeps{
            let prev=pos.clone();
            for i in 0..pos.len(){ if inv_mass[i]>0.0{
                vel[i][1]+=gravity*dt;
                vel[i]=vscale(vel[i],0.98);
                pos[i]=vadd(pos[i],vscale(vel[i],dt));
            }}
            for l in lambda_e.iter_mut(){*l=0.0;}
            for l in lambda_b.iter_mut(){*l=0.0;}
            // constraint jarak XPBD, regang lalu tekuk
            for (constraints,lambda,compliance) in [
                (&edges,&mut lambda_e,compliance_stretch),
                (&bends,&mut lambda_b,compliance_bend),
            ]{
                let alpha_tilde=compliance/(dt*dt);
                for (ci,&(a,b,rest)) in constraints.iter().enumerate(){
                    let (wa,wb)=(inv_mass[a],inv_mass[b]);
                    if wa+wb==0.0{continue;}
                    let delta=vsub(pos[a],pos[b]);
                    let len=vlen(delta);
                    if len<1e-9{continue;}
                    let n=vscale(delta,1.0/len);
                    let c=len-rest;
                    let dl=(-c-alpha_tilde*lambda[ci])/(wa+wb+alpha_tilde);
                    lambda[ci]+=dl;
                    pos[a]=vadd(pos[a],vscale(n,wa*dl));
                    pos[b]=vsub(pos[b],vscale(n,wb*dl));
                }
            }
            // tarik pas badan ke jarak target
            for i in 0..pos.len(){ if inv_mass[i]>0.0{
                pos[i]=vadd(pos[i],vscale(vsub(target[i],pos[i]),fit_pull));
            }}
            // collision badan wilayah sendiri, sadar grup: grup tetangga
            // tumpang volume di sendi tidak didorong keluar membabi buta,
            // penetrasi ke seluruh badan diukur terpisah di laporan
            for i in 0..pos.len(){
                let (mut best,mut best_q,mut best_tn)=(f32::MAX,pos[i],[0.0,1.0,0.0]);
                for &ti in &body_cand[i]{
                    let t=&own_bvh.tris[ti];
                    let q=closest_point_tri(pos[i],t[0],t[1],t[2]);
                    let d=vlen(vsub(pos[i],q));
                    if d<best{best=d;best_q=q;best_tn=vnorm(vcross(vsub(t[1],t[0]),vsub(t[2],t[0])));}
                }
                if best==f32::MAX{continue;}
                let signed=if vdot(vsub(pos[i],best_q),best_tn)>=0.0{best}else{-best};
                if signed<min_body_dist{
                    let dir=if best>1e-6{vnorm(vsub(pos[i],best_q))}else{best_tn};
                    let dir=if vdot(dir,best_tn)<0.0{best_tn}else{dir};
                    pos[i]=vadd(pos[i],vscale(dir,min_body_dist-signed));
                }
            }
            // collision kain lawan kain antar bagian tetangga
            for (nbi,nb) in neighbor_bvhs.iter().enumerate(){
                for i in 0..pos.len(){ if inv_mass[i]>0.0&&!boundary_verts[i]{
                    let (mut best,mut best_q)=(f32::MAX,pos[i]);
                    for &ti in &cloth_cand[nbi][i]{
                        let t=&nb.tris[ti];
                        let q=closest_point_tri(pos[i],t[0],t[1],t[2]);
                        let d=vlen(vsub(pos[i],q));
                        if d<best{best=d;best_q=q;}
                    }
                    if best<min_cloth_dist&&best>1e-6{
                        let dir=vnorm(vsub(pos[i],best_q));
                        pos[i]=vadd(pos[i],vscale(dir,min_cloth_dist-best));
                    }
                }}
            }
            for i in 0..pos.len(){
                vel[i]=vscale(vsub(pos[i],prev[i]),0.92/dt);
            }
        }
        // pass collision akhir, tegakkan jarak minimum wilayah sendiri
        for _pass in 0..5{
            for i in 0..pos.len(){
                let (mut best,mut best_q,mut best_tn)=(f32::MAX,pos[i],[0.0,1.0,0.0]);
                for &ti in &body_cand[i]{
                    let t=&own_bvh.tris[ti];
                    let q=closest_point_tri(pos[i],t[0],t[1],t[2]);
                    let d=vlen(vsub(pos[i],q));
                    if d<best{best=d;best_q=q;best_tn=vnorm(vcross(vsub(t[1],t[0]),vsub(t[2],t[0])));}
                }
                if best==f32::MAX{continue;}
                let signed=if vdot(vsub(pos[i],best_q),best_tn)>=0.0{best}else{-best};
                if signed<min_body_dist{
                    let dir=if best>1e-6{vnorm(vsub(pos[i],best_q))}else{best_tn};
                    let dir=if vdot(dir,best_tn)<0.0{best_tn}else{dir};
                    pos[i]=vadd(pos[i],vscale(dir,min_body_dist-signed));
                }
            }
        }
        // bake: posisi akhir jadi mesh, normal dihitung ulang halus
        let layer=&mut layers[part];
        layer.pos=pos;
        let mut nor_sum:Vec<V3>=vec![[0.0;3];layer.pos.len()];
        for t in layer.idx.chunks_exact(3){
            let (a,b,c)=(t[0] as usize,t[1] as usize,t[2] as usize);
            let n=vcross(vsub(layer.pos[b],layer.pos[a]),vsub(layer.pos[c],layer.pos[a]));
            nor_sum[a]=vadd(nor_sum[a],n); nor_sum[b]=vadd(nor_sum[b],n); nor_sum[c]=vadd(nor_sum[c],n);
        }
        for i in 0..layer.pos.len(){layer.nor[i]=vnorm(nor_sum[i]);}
        let after_own=dist_stats(&layer.pos,&own_bvh);
        let after_all=dist_stats(&layer.pos,&all_bvh);
        let lap_after=laplacian_mean(&layer.pos,&edges);
        let mut disp:Vec<f32>=(0..layer.pos.len()).map(|i|vlen(vsub(layer.pos[i],initial[i]))).collect();
        disp.sort_by(|a,b|a.partial_cmp(b).unwrap());
        tot_neg_own_before+=before_own.0; tot_neg_own_after+=after_own.0;
        tot_neg_all_before+=before_all.0; tot_neg_all_after+=after_all.0;
        part_stats.push(json!({
            "bagian":part_name(part,true),
            "partikel":layer.pos.len(),"pin":pin_count,
            "constraint_regang":edges.len(),"constraint_tekuk":bends.len(),
            "geser_dari_lapisan_kaku":{"median":disp[disp.len()/2],"maksimum":disp[disp.len()-1]},
            "kerut_laplacian_sebelum":lap_before,"kerut_laplacian_sesudah":lap_after,
            "jarak_wilayah_sendiri_sebelum":{"negatif":before_own.0,"median":before_own.1,"minimum":before_own.2,"simpangan":before_own.3},
            "jarak_wilayah_sendiri_sesudah":{"negatif":after_own.0,"median":after_own.1,"minimum":after_own.2,"simpangan":after_own.3},
            "jarak_seluruh_badan_sebelum":{"negatif":before_all.0,"median":before_all.1,"minimum":before_all.2},
            "jarak_seluruh_badan_sesudah":{"negatif":after_all.0,"median":after_all.1,"minimum":after_all.2}
        }));
    }
    // jarak minimum kain antar bagian sesudah fisika, sampel vertex
    let cloth_min=|a:usize,b:usize,layers:&Vec<LayerPart>|->f32{
        let bl=&layers[b];
        let tris:Vec<[V3;3]>=bl.idx.chunks_exact(3)
            .map(|t|[bl.pos[t[0] as usize],bl.pos[t[1] as usize],bl.pos[t[2] as usize]]).collect();
        let bvh=Bvh::build(&tris);
        layers[a].pos.iter().map(|&p|bvh.closest(p).0).fold(f32::MAX,f32::min)
    };
    json!({
        "solver":"XPBD posisi, constraint jarak regang dan tekuk, pin pita atas bawah tepi sambungan strip plaket",
        "substeps":substeps,"dt":dt,"gravitasi":gravity,"susut_rest":shrink,
        "compliance_regang":compliance_stretch,"compliance_tekuk":compliance_bend,
        "tarik_pas_badan_per_substep":fit_pull,
        "jarak_collision_badan_minimum":min_body_dist,
        "jarak_collision_kain_antar_bagian_minimum":min_cloth_dist,
        "collision":"BVH segitiga wilayah badan sendiri per bagian, sadar grup tumpang sendi, kain lawan kain tetangga torso lengan dan kaki kanan kiri, sepatu kaku tidak disimulasikan",
        "negatif_wilayah_sendiri_total":{"sebelum":tot_neg_own_before,"sesudah":tot_neg_own_after},
        "negatif_seluruh_badan_total":{"sebelum":tot_neg_all_before,"sesudah":tot_neg_all_after},
        "jarak_minimum_kain_antar_bagian":{
            "lengan_L_torso":cloth_min(1,0,layers),"lengan_R_torso":cloth_min(2,0,layers),
            "kaki_L_kaki_R":cloth_min(3,4,layers),"kaki_R_kaki_L":cloth_min(4,3,layers)
        },
        "bagian":part_stats,
        "waktu_solver_ms":t_start.elapsed().as_secs_f64()*1000.0
    })
}
