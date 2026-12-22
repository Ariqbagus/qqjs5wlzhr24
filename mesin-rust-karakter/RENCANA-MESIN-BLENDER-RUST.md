# Rencana Mesin Blender Rust Kita

Tanggal rencana: 22 Desember 2026
Status: rencana, belum dibangun, belum dipasang apa pun

## Keputusan yang mau diambil

Kita tidak membangun Blender baru. Kita membangun mesin Rust tipis khusus pekerjaan karakter yang berulang di proyek kita, supaya trial error baju tidak lagi mulai dari skrip Blender Python yang lambat tiap kali.

Mesin ini hanya mengerjakan jalur yang sudah terbukti kita butuhkan:

1. Baca badan Male dan Female dari GLB.
2. Buat lapisan kain di atas badan.
3. Pisahkan kain per bagian, torso, lengan kanan, lengan kiri, kaki kanan, kaki kiri.
4. Jatuhkan kain dengan fisika dan collision lawan badan, anti tembus.
5. Salin atau hitung bobot tulang kain dari badan.
6. Cek bolong, tembus, jarak kain ke badan, dan kain nyatu antar bagian.
7. Render pratinjau empat sudut dan pose uji.
8. Ekspor GLB ke renderer C++ dan ke Blender untuk rig serta hasil akhir.

Blender tetap rumah rig 34 tulang, IK FK, HEAD_SOCKET, Wardrobe, Walk, Wave, dan hasil akhir. Mesin Rust mempercepat putaran coba, ukur, perbaiki. Blender tidak dibuang.

## Kenapa waktu sekarang habis di mana

Baju Adam menunjukkan pola waktunya dengan jelas. Render lembar enam sudut hanya menit. Yang lama adalah bikinnya.

Titik lambat sekarang:

1. Blender harus dibuka, berkas blend besar dimuat, skrip Python jalan di dalam Blender. Tiap percobaan membayar biaya mulai yang sama.
2. Lapisan kain dibuat, di-offset, dijatuhkan Cloth, di-bake, lalu hasilnya diperiksa. Kalau bolong, seluruh putaran diulang dari skrip.
3. Pemisahan kain per bagian dan pembersihan bobot silang dilakukan manual lewat skrip sekali pakai. Pengetahuan itu tersebar di banyak versi skrip, v10, v11, v12, bukan satu perintah yang bisa dipanggil ulang dengan parameter.
4. Ukur tembus BVH 96 frame Walk dilakukan sesudah baju jadi, bukan sebagai gerbang cepat di tengah percobaan. Angka tembus baru ketahuan belakangan.
5. Pratinjau memakai render Cycles. Bagus untuk bukti akhir, boros untuk melihat apakah lengan masih nyatu atau celana masih panel menyatu.
6. Tiap karakter berikutnya, Bagas, Siti, Tari, Dina, Fajar, mengulang pekerjaan yang sama. Tanpa mesin, biaya trial error Adam dibayar lagi per karakter.

Masalahnya bukan Python saja. Masalahnya pekerjaan berulang yang sama tidak punya mesin khusus, jadi tiap percobaan adalah proyek skrip baru.

## Angka kecepatan yang jujur

Sculta melaporkan cold start dan ekspor GLB sekitar 77 sampai 89 kali lebih cepat dari Blender headless pada suite modelnya sendiri, dan pratinjau empat sudut sekitar 2,8 milidetik. Itu angka proyek Sculta untuk operasi mesh sederhana dan benda keras, bukan angka kita, bukan kain fisika.

Janji yang boleh kita pegang:

1. Operasi mesh sederhana, baca GLB, offset lapisan, pisah bagian, cek watertight, pratinjau empat sudut, target 10 sampai 100 kali lebih cepat dari putaran Blender Python. Ini wilayah Rust native tanpa membuka aplikasi besar.
2. Fisika kain tidak dijanjikan 100 kali. Jumlah langkah simulasi, iterasi constraint, dan collision tetap ada di bahasa apa pun. Rust mempercepat hitungan per langkah dan menghilangkan biaya mulai Blender, target realistis 3 sampai 20 kali untuk putaran kain ukuran karakter kita, dibuktikan dengan uji pembanding, bukan dijanjikan di depan.
3. Seluruh bikin baju satu karakter tidak dijanjikan 100 kali. Keputusan bentuk, vonis Ariq, dan perbaikan cacat tetap manusia. Yang dipercepat adalah putaran mesin di antara keputusan itu.
4. Kalau uji pembanding baju Adam tidak mencapai gerbang kecepatan dan mutu di bawah, mesin tidak dilanjutkan ke tahap besar. Blender Python tetap jalan.

## Ruang lingkup versi pertama, paling kecil yang berguna

Versi pertama hanya satu perintah ujung ke ujung untuk satu baju di satu badan:

Masukan:

1. GLB badan, Male R4 atau Female, lengkap dengan grup bagian, tulang, bobot, tekstur.
2. Resep baju dalam berkas teks, bagian mana saja, warna atau tekstur, jarak lapisan, pin di mana, kekakuan kain, pose uji.
3. Pose diam, lengan diangkat ke samping, dan frame jalan sebagai pose uji.

Keluaran:

1. GLB baju terpisah per bagian, bobot tulang sudah menempel.
2. Laporan angka, bolong, tembus, jarak median dan minimum, vertex negatif, kain nyatu antar bagian.
3. Lembar pratinjau empat sudut plus pose lengan diangkat dan frame jalan.
4. Kode keluar lulus atau gagal dari gerbang terprogram, bukan dari perasaan.

Resep baju Adam yang sudah jadi adalah kasus uji pertama. Mesin harus bisa membuat ulang kemeja putih tanpa kerah, celana hitam dua kaki terpisah, sepatu hitam, di badan Male R4, dengan mutu setidaknya sama dengan hasil Blender sekarang.

## Yang tidak dibangun

Supaya investasi tidak melebar jadi Blender kedua, ini tegas di luar ruang lingkup:

1. Bukan editor 3D bergrafis. Mesin ini CLI, dipanggil agen, keluaran berkas dan angka.
2. Bukan rigging baru. Tulang, IK FK, HEAD_SOCKET tetap Blender.
3. Bukan animasi baru. Walk dan Wave tetap Blender, mesin hanya membaca pose untuk uji kain.
4. Bukan sculpting, bukan modeling benda umum, bukan boolean CAD. Itu wilayah Sculta, dipakai berdampingan kalau perlu.
5. Bukan render akhir. Pratinjau cepat saja, render video tetap C++ senja, bukti akhir tetap Cycles bila perlu.
6. Bukan kain realistis film. Kain kita pakaian pas badan karakter balok dan hourglass, tujuannya menempel rapi anti tembus, bukan lipatan kain sutra.
7. Bukan pengganti vonis Ariq. Mesin memberi angka dan gambar, Ariq yang bilang bagus atau pengemis.

## Arsitektur

Satu binary Rust, CLI, tanpa GPU wajib, jalan di VM Muse dan Acer. Modulnya:

### 1. mesh

Baca dan tulis GLB, grup bagian badan, vertex, segitiga, normal, UV, tekstur, tulang, bobot. Las vertex duplikat di sudut badan sebelum offset, pelajaran dari bolong baju Adam. Offset lapisan sepanjang normal dengan jarak resep. Pisah mesh per bagian dari nama grup dan wilayah tulang. Cek watertight, non-manifold, segitiga terbalik, lubang tepi.

Library yang dipakai, dicek dari sumber primernya saat rencana ini dibuat:

1. `gltf` untuk membaca glTF 2.0 dan GLB. Crate ini loader, bukan penulis, jadi penulis GLB kita tulis sendiri di atas struktur JSON glTF supaya kendali penuh atas grup, bobot, dan tekstur. Itu pekerjaan terukur, format GLB terdokumentasi.
2. `glam` untuk vektor, matriks, quaternion, SIMD. Matematika grafis standar Rust.
3. `image` untuk PNG tekstur dan pratinjau.
4. `serde` dan `serde_json` untuk resep baju dan laporan angka.

### 2. cloth

Solver kain XPBD, position based dynamics yang diperluas. Alasannya cocok untuk pakaian pas badan, stabil di langkah besar, pin dan jarak collision gampang dikendalikan, deterministik untuk uji ulang.

Isi solver kita sendiri, tipis:

1. Partikel dari vertex lapisan kain.
2. Constraint jarak antar vertex bertetangga, kekakuan resep.
3. Constraint tekuk sederhana supaya kain tidak seperti kertas basah.
4. Pin di tepi sambungan, pinggang, manset, hem, sesuai resep.
5. Gravitasi kecil atau nol untuk pakaian pas badan, karena baju kita menempel, bukan gaun jatuh.
6. Langkah simulasi tetap, jumlah iterasi tetap, hasil sama tiap jalan dengan masukan sama.

Solver ditulis sendiri karena kebutuhan kita sempit, kain pas badan di atas badan yang diketahui bentuknya. Library kain umum membawa dunia fisika penuh yang tidak kita butuhkan, dan batasnya baru ketahuan di tengah jalan. Solver tipis kita bisa diukur dan diperbaiki persis di titik cacat Adam kemarin, sudut tertarik masuk, strip kulit di sambungan, selaput ketiak.

### 3. collision

Collision kain lawan badan adalah jantung anti tembus.

1. BVH segitiga badan, dibangun sekali per badan, dipakai ulang semua percobaan.
2. Tiap partikel kain dicek jarak bertanda ke permukaan badan. Partikel yang masuk lebih dekat dari jarak lapisan didorong keluar sepanjang normal permukaan terdekat.
3. Badan Male R4 terdiri dari 14 grup yang saling tumpang volume di sendi. Collision harus sadar grup, kain lengan lawan grup lengan dan torso tetangga, bukan lawan seluruh badan membabi buta, supaya angka tembus tidak bohong seperti BVH kemarin yang menghitung tumpang sendi sebagai tembus baju.
4. Collision kain lawan kain hanya antar bagian yang bersentuhan, lengan lawan torso, kaki kanan lawan kaki kiri, supaya tidak nyatu dan tidak saling menembus. Bukan self collision penuh.
5. Library collision umum seperti Parry dari keluarga Rapier dipertimbangkan untuk query jarak dan BVH, tapi keputusan akhirnya di tahap uji, kalau BVH kita sendiri cukup cepat untuk ukuran karakter kita, dependensi besar tidak diambil. Ukuran kita kecil, badan belasan ribu segitiga, kain ribuan partikel, BVH sederhana sudah cukup.

### 4. skinning

1. Bobot kain disalin dari vertex badan terdekat, dibersihkan dari bobot silang, dinormalkan. Pelajaran langsung dari pemisahan kain Adam, kain torso hanya ikut Pelvis Spine Chest Neck, kain lengan hanya tulang lengan sisinya, kain kaki hanya tulang kaki sisinya.
2. Aturan bobot per bagian ditulis di resep, bukan ditebak mesin.
3. Pose uji diterapkan dari matriks tulang GLB atau dari pose resep, lengan diangkat 75 derajat, frame jalan, supaya kain terpisah terbukti di pose bergerak, bukan cuma diam.

### 5. ukur

Gerbang terprogram, bukan checklist prosa:

1. Bolong, jumlah lubang tepi dan strip kulit yang kelihatan di sambungan.
2. Tembus, pasangan segitiga kain lawan badan per bagian, dipisah dari tumpang sendi antar grup badan.
3. Jarak bertanda, median, minimum, jumlah vertex negatif per bagian.
4. Nyatu, kain antar bagian yang berbagi vertex, bobot silang, atau selaput jembatan. Harus nol.
5. Pose, lengan diangkat kain torso tidak ikut tertarik, kaki melangkah kain kaki terpisah.
6. Waktu, tiap tahap dicatat milidetik, supaya klaim cepat selalu angka.

### 6. pratinjau

Render CPU sederhana tanpa GPU, empat sudut, depan, 45 derajat, samping, belakang, plus pose uji, satu lembar PNG. Shading datar dengan bayangan arah tunggal cukup untuk melihat bolong, nyatu, panel menyatu, kerah melorot. Bukan Cycles, bukan C++ senja. Target di bawah satu detik per lembar.

### 7. ekspor

GLB baju plus badan, siap dibuka Blender dan renderer C++. Nama bagian, bobot, tekstur dipertahankan. Laporan JSON dan teks menyertai GLB, supaya hasil percobaan bisa dibandingkan antar versi tanpa membuka gambar satu satu.

## Tahap bertahap, hasil terukur, gerbang lulus

Perkiraan waktu adalah waktu kerja agen terarah, bukan janji tanggal. Tiap tahap berhenti di gerbangnya, Ariq memutuskan lanjut atau berhenti sebelum tahap berikutnya yang lebih besar.

### Tahap 0, uji pembanding dan fondasi baca tulis

Isi: binary Rust membaca GLB Male R4 dan Female, menulis ulang GLB, melaporkan grup, vertex, segitiga, tulang, bobot. Uji pembanding kecepatan pekerjaan yang sama di Blender Python, buka berkas, baca mesh, tulis GLB, pratinjau empat sudut.

Hasil terukur: GLB hasil tulis ulang dibuka Blender dan C++ tanpa rusak, jumlah vertex segitiga tulang sama persis, waktu Rust lawan Blender dicatat.

Gerbang lulus: tulis ulang tanpa kehilangan data, dan putaran baca tulis pratinjau Rust setidaknya 10 kali lebih cepat. Kalau tidak, berhenti, investasi tidak masuk akal.

Perkiraan: setengah sampai satu hari kerja.

Keputusan Ariq sesudah tahap ini: lanjut ke kain, atau berhenti di alat baca tulis pratinjau saja yang sudah berguna sendiri.

### Tahap 1, lapisan dan pisah bagian tanpa fisika

Isi: las vertex, offset lapisan, pisah torso lengan kaki, bobot salin bersih, ekspor GLB, pratinjau, ukur bolong dan nyatu. Tanpa solver kain dulu, lapisan murni mengikuti badan.

Hasil terukur: baju Adam versi lapisan kaku dibuat ulang dari resep, bentuk diam sama seperti hasil Blender, kain terpisah per bagian, bobot silang nol, bolong nol.

Gerbang lulus: lembar pratinjau bentuk diam disetujui Ariq setidaknya sama rapi, angka bolong dan nyatu nol, waktu putaran di bawah satu menit ujung ke ujung.

Perkiraan: satu sampai dua hari kerja.

Keputusan Ariq: bentuk lapisan kaku ini cukup untuk baju pas badan, atau fisika memang wajib lanjut.

### Tahap 2, solver kain dan collision anti tembus

Isi: XPBD tipis, pin, collision BVH lawan badan sadar grup, kain lawan kain antar bagian, pose uji lengan diangkat dan frame jalan.

Hasil terukur: baju Adam dibuat ulang penuh, kerah tidak ada, kancing plaket menyatu, celana dua kaki terpisah, lengan diangkat kain torso tidak tertarik, angka tembus dan jarak dilaporkan per bagian.

Gerbang lulus: mutu visual setidaknya sama dengan baju Adam Blender sekarang menurut vonis Ariq, vertex negatif tidak lebih buruk, waktu putaran kain setidaknya 3 kali lebih cepat dari putaran Blender yang sama. Di bawah itu, solver diperbaiki sekali, kalau tetap gagal berhenti dan Blender tetap jalur kain.

Perkiraan: dua sampai empat hari kerja. Ini tahap risiko terbesar.

Keputusan Ariq: ini titik keputusan besar. Lanjut menjadikan mesin jalur utama baju, atau kembali Blender dan mesin hanya alat ukur pratinjau.

### Tahap 3, resep karakter dan gerbang otomatis

Isi: resep baju Bagas, Siti, dan satu baju Female, kardigan Siti dikancing sampai leher mengikuti cerita, baju Bagas mengikuti babnya, bukan seragam karangan. Perintah satu baris per karakter, laporan gerbang otomatis, lembar pratinjau.

Hasil terukur: tiga baju dari resep tanpa skrip sekali pakai baru, waktu per baju dicatat, cacat yang ketahuan gerbang sebelum render akhir.

Gerbang lulus: baju kedua dan ketiga jelas lebih cepat dibuat daripada baju pertama, bukti investasi terbayar di pekerjaan berulang, bukan cuma Adam.

Perkiraan: satu sampai dua hari kerja sesudah tahap 2 lulus.

Keputusan Ariq: mesin jadi jalur bawaan baju karakter berikutnya, atau tetap cadangan.

### Tahap 4, sambungan Blender dan C++ yang rapi

Isi: GLB hasil mesin masuk Blender Wardrobe sebagai plug terkalibrasi, masuk renderer C++ untuk video jalan ganti ekspresi, nama bagian dan bobot konsisten, dokumentasi cara pakai satu halaman.

Hasil terukur: Adam berbaju mesin berjalan di C++ senja, ekspresi berganti, kain tidak nyatu di frame jalan, berkas bisa dibuka ulang Blender tanpa perbaikan manual.

Gerbang lulus: video bukti disetujui Ariq, tidak ada langkah manual tersembunyi di antara mesin dan render.

Perkiraan: satu hari kerja.

## Risiko, disebut di depan

1. Solver kain sendiri bisa lebih buruk dari Blender Cloth di kasus tepi, sudut balok, selangkangan, ketiak. Itu sebabnya tahap 2 gerbangnya vonis visual Ariq lawan hasil Blender sekarang, bukan angka saja.
2. Badan Male R4 grupnya tumpang volume di sendi. Collision dan angka tembus harus sadar grup sejak awal, kalau tidak mesin mengulang kebohongan angka BVH kemarin.
3. GLB Female dan Male membawa tulang dan bobot dengan cara berbeda. Mesin harus membuktikan dua duanya di tahap 0 dan 1, bukan cuma Adam.
4. Kecepatan Rust tidak memperbaiki keputusan bentuk yang salah. Baju pengemis kemarin salah di pilihan donor, bukan di kecepatan hitung. Mesin mempercepat trial error, vonis tetap manusia.
5. Investasi bisa berhenti di tengah dan menyisakan alat setengah jadi. Itu sebabnya tiap tahap hasil sendiri yang berguna, baca tulis pratinjau berguna walau kain gagal, lapisan kaku berguna walau solver gagal.
6. Library Rust berubah cepat. Dependensi dijaga sedikit, glam, gltf, image, serde, sisanya kode kita, supaya mesin tidak mati karena satu crate ditinggalkan.
7. Waktu agen membangun mesin adalah waktu tidak membuat video Bab 1. Titik keputusan tiap tahap menjaga supaya investasi tidak menelan proyek novelnya.

## Perbandingan tetap Blender Python

Tetap Blender Python saja:

1. Keuntungan, tidak ada investasi, Cloth dan rig sudah terbukti, semua hasil sekarang dari sana.
2. Kerugian, tiap baju karakter berikutnya membayar trial error yang sama, skrip sekali pakai menumpuk, pratinjau dan ukur lambat, pengetahuan cacat tersebar di versi skrip.

Bangun mesin Rust tipis:

1. Keuntungan, putaran coba ukur perbaiki jauh lebih cepat di pekerjaan berulang, gerbang angka otomatis, resep baju bisa dipakai ulang Bagas Siti Tari Dina Fajar dan proyek berikutnya, pratinjau di bawah detik.
2. Kerugian, investasi hari kerja di depan, risiko solver kalah dari Blender, mesin harus dirawat.

Jalan tengah yang direncanakan di sini, mesin Rust untuk putaran baju dan ukur, Blender untuk rig dan hasil akhir, C++ untuk render video. Tidak ada yang dibuang, yang lambat saja yang diganti.

## Uji pembanding kecepatan, pekerjaan sama baju Adam

Uji ini wajib sebelum klaim cepat dipakai mengambil keputusan:

1. Pekerjaan persis sama, badan Male R4, kemeja putih tanpa kerah plaket kancing, celana hitam dua kaki, sepatu hitam, pose diam, lengan diangkat, frame jalan 24, lembar pratinjau, laporan tembus.
2. Jalur Blender Python diukur dari perintah mulai sampai lembar dan angka keluar, termasuk buka Blender dan muat blend.
3. Jalur Rust diukur dari perintah mulai sampai keluaran yang sama.
4. Mutu dibandingkan berdampingan, lembar gambar, angka bolong tembus jarak nyatu, vonis Ariq.
5. Hasil uji ditulis apa adanya, termasuk kalau Rust kalah. Angka uji ini yang menentukan lanjut atau berhenti, bukan benchmark Sculta, bukan janji 100 kali.

## Titik keputusan Ariq

1. Sesudah tahap 0, lanjut kain atau berhenti di alat baca tulis pratinjau.
2. Sesudah tahap 1, lapisan kaku cukup atau fisika wajib.
3. Sesudah tahap 2, mesin jadi jalur utama baju atau kembali Blender.
4. Sesudah tahap 3, mesin jadi bawaan karakter berikutnya atau cadangan.
5. Kapan pun, berhenti total. Hasil tahap yang sudah lulus tetap berguna, tidak ada kewajiban menyelesaikan mesin.

## Rekomendasi

Mulai tahap 0 saja dulu. Setengah sampai satu hari, hasil alat baca tulis pratinjau yang berguna sendiri, angka pembanding nyata lawan Blender. Dari angka itu Ariq memutuskan investasi kainnya, bukan dari janji kecepatan.
