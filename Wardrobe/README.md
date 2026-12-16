# Female • Wardrobe

Untuk Blender 5.2.6. `master_body` tetap `Female`; gunakan commit Git untuk revisi. Tidak ada unduhan, add-on tambahan, atau kebutuhan login. Python hanya diperlukan untuk memakai panel, bukan memutar demo yang sudah dibake.

## Coba dulu

Di ZIP buka `Examples/Damia-Midnight-Walk.blend` atau `Examples/Damia-Cherry-Wave.blend`. Tekan Space. Untuk melihat garis dan warna asli pilih Material Preview atau F12. Warna solid viewport hanya mewakili warna dasar. File master tanpa kepala adalah `Female.blend`. Untuk mulai dengan contoh kepala gunakan `Walk.blend`.

1. Simpan salinan. Buka workspace **Scripting**. Di Text Editor pilih **Wardrobe.py** dari daftar teks internal dan jalankan **Run Script** (Alt+P saat kursor di editor). Tidak perlu mengaktifkan Auto Run Python global. Setelah membuka file lain, jalankan ulang jika panel belum tampil.
2. Kembali ke Layout. Di 3D View tekan **N → Outfit**. Klik nama set untuk mengganti seluruh outfit. Tindakan ini mengganti bake aktif dan mengembalikan timeline ke frame pertama.
3. **Padu padan** mengganti material atasan, legging atau sepatu secara independen. Tombol rok mengatur visibilitas viewport dan render. **Lepas outfit** menghapus set buatan mesin, bukan master atau mesh manual. Panel beroperasi pada satu master per scene.
4. **Live** berarti solver Cloth aktif. Proxy berupa kawat digunakan untuk tabrakan dan tidak ikut render. **Periksa + Bake** menyimulasikan satu rentang frame berurutan dan memeriksa semua frame sebelum menyimpan hasilnya sebagai shape key. Blender bisa berhenti merespons sementara. Simpan .blend setelah selesai. Gerakan tidak memerlukan cache eksternal.
5. **Setelah mengubah pose, action, timing, proporsi, atau keyframe**, gunakan **Reset ke Live** lalu **Periksa + Bake** lagi. Bake lama mengikuti gerak lama, bukan otomatis menyesuaikan. Reset memakai salinan parameter saat outfit dipasang, bukan teks JSON yang baru diedit. Untuk menerapkan edit profil, klik nama set lagi. Maksimum 300 frame per bake. Untuk dialog panjang, pilih potongan timeline pendek dahulu.
6. Bila gagal, lihat `CollisionGuard.json` di Text Editor: setiap baris gagal berisi [frame, jumlah pasangan segitiga rok–badan, pasangan rok non-bertetangga]. Koreksi clearance, pola atau animasi lalu jalankan ulang. `Periksa semua frame` menguji hasil, tidak memperbaiki otomatis.

## Lapisan 3D: Damia

`Female.blend`, `Walk.blend`, dan keempat contoh Damia menyimpan template 3D `Library | Damia` beserta tekstur yang dikemas. Template bukan objek yang muncul di render. Pilih set dasar dahulu lalu klik **Pasang Damia**. Tanpa set, tombol memasang Midnight juga. **Lepas Damia** hanya melepas lapisan luar. Mengganti set penuh menghapus baju luar; tombol padu padan dan Reset ke Live mempertahankannya. Tombol **Uji kontak Damia** menguji semua frame dan menyimpan `DamiaGuard.json` di Text Editor. Urutan data kegagalan: `[frame, atasan–badan, atasan–rok, atasan–diri sendiri]`. Bake juga memeriksa lapisan Damia jika aktif. Rok yang disembunyikan tetap ikut pemeriksaan. Jika simulasi baru gagal, coba ubah profil dan pasang ulang atau koreksi pose. Periksa lagi setelah mengganti action.

Sumber: `Roblox Animation/avatar/cewek/Damia_bluewhite.glb`, primitive `Handle2Mtl`. `Damia.py` menyesuaikan potongan bahu, lengan dan badan dengan profil khusus Female. Tekstur asli dipertahankan dengan koreksi kecerahan. Tali terpisah yang memotong bahu dibuang; penutup yang masuk ke badan dipangkas di rest pose. Bentuk akhir bukan salinan satu banding satu. Lapisan dasar tetap tampak di bukaan. Atasan mengikuti rig dengan skinning (bukan simulasi lengan). Hanya rok memakai solver Cloth. Pengujian lapisan ini tidak mencakup rambut, kepala atau ketebalan kain. Tidak ada klaim bahwa mesh GLB lain dapat dipasang tanpa kalibrasi.

Untuk membangun ulang dari checkout repo, buat empat bake dasar memakai `test.py` seperti di bawah, lalu `VERIFY=1 EMBED=1 blender -b --factory-startup --python-exit-code 1 -P Wardrobe/outer_test.py`. Folder sumber bake bawaan `/tmp/wardresult`; keluaran `/tmp/DamiaTests`. `EMBED=1` memperbarui file master di checkout. Berkas ZIP dapat langsung dipakai tanpa build. Hasil tes dilacak di `Reports/Damia-*.json`.

## Membuat profil sendiri

Duplikat `Items/Midnight.json`, ubah `name` (huruf ASCII, angka, spasi, _ atau -), pertahankan `master_body`, lalu **Tambah profil JSON**. Nama sama akan menimpa teks profil dengan nama tersebut. Simpan .blend. Profil juga tersedia sebagai teks `Item.<nama>.json` pada setiap file. Atasan, legging, dan sepatu menggunakan skema warna hex sRGB; `sleeve` adalah ketinggian ujung lengan dalam koordinat badan. `skirt` mengatur panjang, lebar bawah, jumlah lipit, jarak awal, dan tiga warna. `physics` mengatur massa, kekakuan tekuk, hambatan udara, jarak tabrakan, self-collision dan substep. `layer` adalah metadata urutan, belum mendukung tumpukan rok atau jaket.

## Batas teknis

- Outfit memakai salinan badan berbobot tulang dengan pita warna berbasis posisi rest. Ini metode second skin, bukan model sepatu dan kaos 3D terpisah. Mesh master disembunyikan selama set aktif dan dipulihkan saat dilepas. Pakaian pas badan tidak disimulasikan.
- Hanya rok yang berupa mesh kain independen. Polanya diukur dari irisan badan Female dan diberi ruang gerak. Bagian pinggang ditambatkan ke Pelvis/Spine. Blender Cloth menggunakan duplikat badan sederhana dengan sekitar 2.571 vertex sebagai collider. Tidak memakai cage Roblox.
- **Fit ringan + transfer bobot** adalah jalur eksperimental lain. Import mesh statis sendiri, posisikan dekat badan netral di `Female.blend` dengan transform armature identitas. Pilih satu mesh pakaian tanpa parent/modifier/weights/shape keys. Simpan salinan dulu. Tombol memproyeksikan titik dekat permukaan keluar dan menyalin bobot segitiga terdekat. Bukan auto-sizing untuk sembarang GLB. Tidak otomatis menambah fisika, pengecekan, atau kontrol ganti set untuk mesh tersebut. Jarak jauh, bagian lengan berdekatan, dan mesh bertumpuk perlu kalibrasi manual.
- Laporan di `Reports` berlaku hanya untuk kombinasi yang tercantum, frame penuh 1–96 @ 24 fps. Pemeriksaan BVH menggunakan permukaan rok dan badan visual, bukan proxy. Tidak mendeteksi seluruh kasus kain yang sepenuhnya terkurung, benturan di antara frame, rambut, aksesori, pakaian eksternal, maupun pose baru. Bukan jaminan nol clipping di semua kondisi.

## Pengujian dari repo

`blender -b --factory-startup --python-exit-code 1 -P Wardrobe/smoke.py` menguji panel dan transfer. Untuk membuat ulang empat demo di Linux: `TESTS=Midnight:Walk,Cherry:Wave,Cherry:Walk,Midnight:Wave blender -b --factory-startup --python-exit-code 1 -P Wardrobe/test.py`. Gunakan `OUT` untuk folder tujuan. `EMBED=1` menulis ulang dua file master dengan sumber dan JSON terbaru; jalankan hanya di salinan kerja Git. Hasil bake tersimpan di .blend demo, bukan di GLB. `Dialog.blend` berisi audio pribadi dan tidak disimpan ke Git.
