# Mesin Rust Karakter, Tahap 0

CLI Rust tipis, baca GLB, tulis ulang tanpa kehilangan data, laporan hitungan, lembar pratinjau empat sudut raster CPU.

## Bangun

```bash
export PATH=$HOME/.cargo/bin:$PATH
cd ~/workspace/roblox-avatar-yt/mesin-rust-karakter/mesin
cargo build --release --offline
```

Rust yang dipakai di VM ini 1.100.0 dari `~/.cargo/bin`, sudah terpasang sebelum tahap 0. Blender pembanding 5.2.4 LTS di `~/workspace/apps/blender-5.2.4-linux-x64/blender`.

## Pakai

```bash
~/workspace/roblox-avatar-yt/mesin-rust-karakter/mesin/target/release/mesin-rust-karakter <masukan.glb> <folder-keluaran>
```

Keluaran per berkas, `<nama>-tulis-ulang.glb`, `<nama>-lembar-4-sudut.png` 2048x512, `<nama>-laporan-rust.json`, laporan juga dicetak ke stdout. Kode keluar 1 kalau tulis ulang kehilangan data.

## Uji pembanding lawan Blender Python

```bash
python3 ~/workspace/roblox-avatar-yt/mesin-rust-karakter/mesin/uji-pembanding.py
```

Pekerjaan sama persis dua jalur, buka GLB Male dan Female, hitung, tulis GLB, lembar empat sudut. Satu pemanasan tidak dihitung, Rust 5 kali, Blender 3 kali, median wall clock. Hasil di `hasil-tahap0/uji-pembanding.json`.

Angka 22 Desember 2026, Male Rust median 77,1 ms lawan Blender 4057,4 ms rasio 52,6 kali. Female Rust 138,8 ms lawan Blender 4249,5 ms rasio 30,6 kali. Gerbang tahap 0, 10 kali lebih cepat tanpa kehilangan data, lulus dua duanya.

Tulis ulang Rust JSON semantik sama dan chunk BIN persis sama, hitungan mesh vertex segitiga node tulang sama persis. Jalur Blender ekspornya mengubah jumlah vertex karena seam terbelah, Male 5497 jadi 5747, Female 24469 jadi 26274, segitiga dan tulang tetap.

## Batas tahap 0

Belum ada lapisan kain, fisika, bobot baru, atau pose uji. Itu tahap 1 dan 2, menunggu keputusan Ariq. Pratinjau warna per mesh, bukan tekstur material, badan master memang tanpa kepala dan tanpa gambar tekstur di GLB-nya. PNG pratinjau disimpan tanpa kompresi, 3,1 MB per lembar.

## Tahap 1, lapisan pisah bagian tanpa fisika

```bash
~/workspace/roblox-avatar-yt/mesin-rust-karakter/mesin/target/release/mesin-rust-karakter lapisan <masukan.glb> <folder-keluaran>
```

Las vertex duplikat, offset lapisan sepanjang normal, pisah torso lengan L R celana L R sepatu L R, bobot salin dibersihkan per bagian, ukur tepi batas dan jarak bertanda sampel, pratinjau 6 panel depan 45 samping belakang lengan diangkat 60 derajat jalan pose sintetis, ekspor GLB badan plus lapisan. Male resep doctor, kemeja putih tanpa kerah plaket enam kancing celana hitam sepatu hitam offset 0,08 sepatu 0,055. Female lapisan generik offset 0,04 sepatu 0,045, klasifikasi dari tulang dominan, batas pinggang y 3,35.

Uji pembanding tahap 1:

```bash
python3 ~/workspace/roblox-avatar-yt/mesin-rust-karakter/mesin/uji-pembanding-tahap1.py
```

Angka 22 Desember 2026, Male Rust median 326 ms lawan Blender Python 3578 ms, rasio 11,0 kali, pekerjaan sama lapisan Male, Rust malah 6 panel pose dan ukur jarak, Blender 4 sudut diam. Female Rust median 2946 ms, pembanding Blender Female tidak dibuat tahap ini.

Gerbang tahap 1 dari rencana, lembar bentuk diam disetujui Ariq setidaknya sama rapi, bolong dan nyatu nol, waktu di bawah satu menit. Angka bolong segitiga badan wilayah baju tanpa lapisan nol, bobot silang sesudah nol, vertex bersama antar bagian nol, panel jembatan nol, waktu lulus. Vonis visual Ariq belum ada saat laporan ini ditulis.

Batasnya lapisan kaku mengikuti badan, belum fisika kain, belum kerut, belum manset ban pinggang saku, kepala tidak ikut karena GLB master tanpa kepala. Tepi batas celana Male 28 per kaki dari belahan pelvis, Female tepi batas ratusan dari potongan klasifikasi tulang, itu sambungan terpisah disengaja, bukan segitiga hilang. Jarak negatif Male di lengan dan celana berasal dari grup badan R15 yang tumpang volume di sendi, median jarak tetap tepat offset.

## Tahap 2, solver kain XPBD dan collision anti tembus

```bash
~/workspace/roblox-avatar-yt/mesin-rust-karakter/mesin/target/release/mesin-rust-karakter kain <masukan.glb> <folder-keluaran>
```

Lapisan tahap 1 dijatuhkan solver XPBD sendiri, constraint jarak regang dan tekuk, pin pita atas bawah tepi sambungan dan strip plaket, gravitasi kecil, susut rest 0,96, tarik pas badan ke jarak target, 70 substep. Collision BVH segitiga wilayah badan sendiri per bagian, sadar grup R15 yang tumpang volume di sendi, kandidat segitiga lokal per partikel supaya collision per substep cepat, jarak minimum badan 0,035. Kain lawan kain antar bagian tetangga, lengan lawan torso dan kaki kanan lawan kiri, jarak minimum 0,012. Sepatu kaku tidak disimulasikan. Hasil bake jadi mesh, normal dihitung ulang, plaket enam kancing ban pinggang manset mengikuti permukaan kain, ekspor GLB, pratinjau 6 panel smooth shading, ukur jarak bertanda semua vertex wilayah sendiri dan seluruh badan.

Uji pembanding tahap 2:

```bash
python3 ~/workspace/roblox-avatar-yt/mesin-rust-karakter/mesin/uji-pembanding-tahap2.py
```

Angka 22 Desember 2026, pekerjaan sama baju Adam doctor kain fisika Male, Rust median 859 ms lawan Blender Python 7.996 ms, rasio 9,3 kali, gerbang rencana minimal 3 kali lulus. Rust malah 6 panel termasuk pose lengan diangkat dan jalan plus ukur wilayah sendiri dan kain antar bagian, Blender 4 sudut diam.

Mutu angka Rust, bolong nol, nyatu bobot silang dan vertex bersama dan panel jembatan nol, vertex negatif wilayah sendiri 184 sebelum fisika jadi 0 sesudah, median jarak kain ke badan wilayah sendiri sekitar 0,05, minimum 0,035. Negatif seluruh badan 568 jadi 456, sisanya grup badan R15 tumpang volume di sendi yang memang tidak didorong keluar. GLB hasil Rust dibuka Blender tanpa rusak, 12 mesh kain dan detail, armature 22 tulang. Vonis visual mutu setidaknya sama doctor menunggu Ariq, itu bagian gerbang tahap 2.

Batasnya kerut masih halus, kemeja lebih polos dari doctor Blender, manset terbaca garis tipis, ban pinggang lebih tebal, celana sangat hitam di pratinjau, kepala tidak ikut karena GLB master tanpa kepala, kain kaki kanan kiri masih menyentuh di seam tengah pelvis belah dua seperti doctor, jarak minimumnya nol di seam itu walau vertex dan bobotnya terpisah.
