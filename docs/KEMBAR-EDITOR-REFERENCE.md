# Referensi editor Kembar dari Cooked

Audit ini memakai Cooked `upstream/main` pada commit `9ac7daf`, yang cocok dengan HEAD di GitHub ketika diperiksa. Tampilan desktop Cooked (Beranda, Potongan, Edit) dan Kembar (Karya, Referensi, Proyek, Editor) diperiksa di Chrome pada 1440 × 900. Alur revisi dan ekspor ditelusuri dari kode dan dokumentasi. Saat mengambil tangkapan layar Edit Cooked, bundel pemutar langsung dilewati agar ruang kerja dapat diperiksa terpisah dari pemutaran.

## Temuan audit

| Area | Temuan di Kembar | Pola Cooked yang relevan |
| --- | --- | --- |
| Karya | Kuota mendapat dua kartu besar sebelum daftar proyek. Di kartu proyek, **Open editor** dan **Open project** sama dominan, sementara tahap terlihat di dua tempat. | Rekaman dan video yang sedang dikerjakan muncul lebih awal. Kartu menunjukkan status dan satu tindakan untuk melanjutkan. |
| Referensi | Formulir unggah memenuhi layar awal dan gaya tersimpan muncul setelahnya. Label bidang mengulang judul panel. | Gaya siap pakai dapat dipilih saat memulai video. Analisis referensi punya alur tersendiri dan hasilnya masuk ke pustaka gaya. |
| Halaman proyek | Tahap dibaca dari penanda langkah, tabel metadata, dan judul panel. ID gaya dan revisi tampil menonjol. Pengguna harus menggulir untuk berpindah dari potongan ke detail edit, catatan, dan master. | Pustaka membuka proyek langsung di tahap yang dikerjakan. Aksi utama, pemutar, dan panel yang relevan terlihat bersamaan. |
| Potongan | Jeda dan kata terhapus disisipkan sebagai label dan tombol berulang. Penjelasan untuk meminta koreksi berisi sintaks yang panjang. | Kata aktif mengikuti pemutaran. Alasan potong melekat pada kata atau jeda yang dihapus. Aksi potong atau pulihkan muncul ketika ada pilihan. |
| Edit | Pada desktop, kanvas vertikal sekitar 214 × 380 px mengambang di bidang hitam yang jauh lebih lebar. Panel Properti menempati lebar tetap saat kosong. Bilah atas bertuliskan **Editor** dan tombol **Master render** kembali ke halaman proyek. **Approve edit** berada di bawah linimasa dan merentang hampir selebar layar. | Nama tahap atau tindakan berada dekat bagian atas. Alat edit, properti, dan catatan hadir bersama kanvas. Catatan, draf, dan variasi bisa dibuka selama menonton. |
| Linimasa | Jalur video tampil sebagai satu blok **Approved cut**. Caption, zoom, dan audio terlihat serupa walau fungsinya berbeda. Pada tampilan yang diperiksa, blok caption melewati tinggi jalurnya hingga bertumpuk dengan zoom. Penggeser pemutaran dan playhead berbagi waktu, tetapi menempati dua area. | Segmen video mengikuti potongan sumber. Playhead, sambungan klip, pemilihan, dan trim langsung terlihat di penggaris dan jalur. |
| Sistem visual | Ruang kerja sudah memakai permukaan gelap yang tenang dan logo Kembar. Gangguan utama datang dari label meta kapital, judul rapat, tombol berukuran tak seimbang, teks bantuan yang terus terlihat, dan jarak panel yang tidak seragam. | Pertahankan permukaan netral. Gunakan ukuran dan letak untuk membedakan tindakan utama, panel, dan metadata. Jadikan warna seleksi sebagai petunjuk untuk objek yang sedang diedit. |

Temuan ini memerlukan penataan ulang alur dan hierarki layar. Karya perlu menjawab proyek mana yang bisa dilanjutkan. Ruang kerja proyek perlu menjawab apa yang sedang ditonton, apa yang dipilih, dan apa tindakan berikutnya.

## Arah Unslop

- **Produk** untuk kreator solo yang mengubah satu rekaman panjang menjadi video talking-head siap dipublikasikan.
- **Karakter** yang tenang, presisi, dan langsung.
- **Dunia visual** meja edit video memakai permukaan grafit, garis pemisah tipis, lockup Kembar, dan Sky Blue untuk pilihan aktif.
- **Fokus visual** jatuh pada rekaman dan hasil edit. Kanvas vertikal mengikuti ruang yang tersedia dan pratinjau di Karya memakai frame proyek jika tersedia.
- **Ciri khas** berupa satu penanda waktu yang menghubungkan kata aktif, potongan, dan catatan pada frame yang sama.

## Alur Cooked

| Tahap | Cara kerja Cooked | Penerapan di Kembar |
| --- | --- | --- |
| Mulai proyek | Pilih rekaman dan style dari pustaka. Status pengerjaan tampil di proyek yang sedang dibuka. | Di Karya, tampilkan proyek terbaru dan satu aksi lanjut sesuai tahap. **Proyek baru** membawa pengguna dari unggah rekaman ke pemilihan gaya tersimpan, lalu ke Potongan. Referensi tetap menjadi tempat menganalisis dan menyimpan gaya. |
| Potongan awal | Player dan transkrip mengikuti posisi putar. Kata yang dibuang serta alasannya terlihat. Pengguna bisa memilih kata, memotong, memulihkan, mencoba hasil, lalu menyetujui potongan. | Jadikan **Potongan** mode dalam editor. Pertahankan potong dan pulihkan dari transkrip. Hubungkan perubahan ke klip rekaman asli dan posisi putar. |
| Edit | Kanvas, linimasa, dan Properties bekerja pada objek yang sama. Klik objek di kanvas atau linimasa untuk mengatur properti objek tersebut. | Jadikan **Edit** mode kerja utama setelah potongan siap. Tempatkan kanvas di tengah dan linimasa selebar ruang kerja di bawahnya. Tampilkan properti untuk objek yang dipilih dan sediakan tombol untuk menutup panel. |
| Review | Catatan terikat waktu atau rentang. Pengguna dapat melihat draf lama, membandingkan, dan meminta revisi dari proyek yang sama. | Letakkan Catatan dan Draf di panel samping. Saat catatan dipilih, pindahkan playhead ke waktunya. Tampilkan status revisi AI di ruang kerja yang sama. |
| Ekspor | Ekspor memakai komposisi versi yang sedang dibuka, termasuk perubahan manual. Perubahan setelah ekspor menandai bahwa file lama perlu dibuat ulang. | Simpan versi komposisi yang disetujui saat meminta render master. Kaitkan setiap file master ke versi tersebut dan tandai ekspor yang sudah tertinggal. |

## Ruang kerja Kembar

Cooked membuka halaman review dari pustaka video lewat `home.py:review_url`. Di Kembar, **Buka editor** menuju `/work/<project>/editor`. Arah desainnya adalah memakai area kerja tersebut untuk Potongan dan Edit, dengan Catatan dan Draf tersedia saat menonton. Rincian sumber dan gaya bisa dibuka dari nama proyek. Saat draf awal masih diproses, area kerja menunjukkan progres dan menyediakan jalan kembali ke Karya.

- **Bilah atas** memuat kembali ke Karya, nama proyek, mode Potongan atau Edit, status pekerjaan, dan tindakan utama untuk tahap itu. Detail teknis seperti ID revisi tersedia saat dibutuhkan.
- **Area kerja** memuat kanvas video dengan kontrol pemutaran. Memilih klip membuka properti yang sesuai, seperti posisi, ukuran, opasitas, atau volume. Di mode Potongan, transkrip menjadi panel utama di samping kanvas. Catatan dan draf dapat dibuka sambil menonton.
- **Linimasa di bawah** mengikuti seluruh lebar ruang kerja. Video, grafis, teks, caption, dan audio punya jalur masing-masing sesuai isi draf. Satu playhead menghubungkan kanvas, linimasa, transkrip, dan catatan. Zoom linimasa, pemisah yang bisa ditarik, dan panel yang bisa ditutup memberi ruang saat proyek bertambah padat.
- **Kontrol langsung** mencakup geser klip, trim kedua sisi, split pada playhead, hapus, undo, dan redo. Posisi dan ukuran grafis dapat diubah pada kanvas. Perubahan terlihat saat digeser atau saat playhead diputar. Perubahan manual tersimpan saat aksi selesai.

Tata letak dan identitas visual mengikuti Kembar. Perilaku yang diambil dari Cooked adalah hubungan antara objek yang dipilih, perubahan pada kanvas, pengeditan di linimasa, dan hasil ekspor.

## Perubahan yang dibutuhkan di Kembar

Editor saat ini sudah bisa memutar komposisi langsung dari render plan jika bundel dan aset tersedia, dengan MP4 sebagai alternatif. Pilihan overlay mengisi Properti. Pengguna bisa memindahkan atau mengubah ukuran overlay di kanvas, menggeser atau trim waktunya di linimasa, serta memakai undo dan redo selama sesi. **Render changes** mengantrekan revisi dari perubahan itu. Video utama, caption, zoom, dan audio masih berupa jalur navigasi atau ringkasan waktu. Pekerjaan yang tersisa adalah membuat segmen rekaman dan objek lain bisa dipilih serta diedit dengan perubahan yang tersimpan pada draf.

Di Cooked, `scene.json` memuat aset, track, item, dan waktunya. Operasi seperti memindahkan atau memotong klip mengubah scene. Pemutar langsung dan ekspor membaca komposisi tersebut. Cooked juga menyimpan scene dasar untuk membawa perubahan manual ke draf AI berikutnya. Untuk draf tanpa plan yang dapat dipetakan, Cooked bisa membuka MP4 sebagai satu klip dan menambahkan lapisan baru di atasnya.

Kembar dapat memakai `scene.from_plan` dan komposisi Remotion **Scene** sebagai dasar. Proyek hosted memerlukan adaptor untuk mengambil rekaman dan aset melalui izin proyek, menyimpan scene berversi, serta menjalankan ekspor melalui antrean yang sudah ada. Gunakan ID item yang stabil ketika item dipindah atau dipangkas. Simpan waktu sumber dan posisi klip pada hasil edit sebagai nilai berbeda supaya trim, pemulihan kata, dan pergeseran klip setelahnya dapat dihitung dengan konsisten. Draf lama yang hanya memiliki MP4 terbuka sebagai satu klip dengan kemampuan edit sesuai aset yang tersedia.

Pemeriksaan frame tetap punya tempat di pipeline. Referensi Cooked menjalankannya sebelum menyerahkan draf. Di Kembar, pemeriksaan otomatis bisa tampil sebagai status proses, dengan hasil frame tersedia untuk ditinjau ketika pengguna perlu memeriksanya.

## Urutan penerapan

1. Bawa Potongan, Edit, Catatan, dan Draf ke ruang kerja yang sama memakai fungsi yang sudah ada. Beri setiap status satu tindakan utama. Akses **Ekspor** dari ruang kerja, dengan syarat persetujuan dan aturan kuota yang berlaku.
2. Benahi kanvas dan linimasa. Pakai ritme 4 px, panel Properti yang bisa ditutup, label ringkas, timecode tabular, dan kontrol 32–36 px. Pastikan jalur dan pegangannya muat pada tinggi masing-masing. Di layar sempit, beri video ruang utama dan buka panel saat dipilih.
3. Sambungkan operasi klip ke komposisi tersimpan. Mulai dari segmen rekaman, trim, split, undo, dan penyelarasan caption sebelum membawa perubahan manual ke draf AI berikutnya. Pastikan pratinjau dan master membaca versi yang sama.

Ruang kerja sekarang terbuka dari Karya pada tahap proyek yang aktif. Bilah atas memuat Penyiapan, Tinjauan potongan, Styling, dan Pratinjau edit. Analisis referensi bisa dibuka di Penyiapan. Tinjauan potongan menampilkan pemutar dan transkrip. Styling mempertahankan pratinjau potongan dan menampilkan lembar frame saat siap ditinjau. Pratinjau edit menempatkan alat edit di kiri, kanvas dan linimasa di tengah, serta Catatan dan Draf di kanan. Perbandingan draf memakai area kanvas.

Jalur Video di Pratinjau edit menunjukkan segmen dari revisi potongan yang dipakai oleh draf itu. Untuk plan yang didukung Cooked Scene, klip bisa dipilih, dibagi di posisi putar, dipangkas dengan menarik tepinya, atau dihapus. Perubahan mengantrekan revisi dan mengikuti persetujuan lembar frame yang sudah ada. Pratinjau draf hasil revisi dan render master memakai scene yang sama dari arsip revisi. Overlay bisa digeser pada kedua sumbu di kanvas atau lewat Properti.

## Cakupan hosted pada commit acuan

| Bagian | Sumber Cooked | Status Kembar hosted |
| --- | --- | --- |
| Proyek, pustaka, dan referensi | `home.html`, `home.py`, `references.py`, `creator-teardown` | Ada unggah rekaman, pustaka proyek, analisis sampel, dan pemilihan gaya. Impor tautan sebagai sumber proyek, teardown dari profil, folder B-roll, serta pengaturan pustaka desktop belum setara. |
| Tinjauan potongan | `cut`, `review.html`, `review.py` | Ada transkrip, potong dan pulihkan kata, koreksi, serta persetujuan. Scene hosted memakai segmen dari MP4 potongan yang disetujui. Bagian yang dibuang dari rekaman mentah tetap dipulihkan lewat tahap Potongan. |
| Linimasa dan kanvas | `review-scene.js`, `scene.py`, `SCENE.md` | Ada split, trim, hapus klip, zoom linimasa, dan pengeditan overlay. Belum ada autosave operasi scene, undo lintas revisi, multi-pilih, clipboard, duplikasi linimasa, kontrol track, keyframe, atau penyuntingan audio per klip. |
| Media, teks, caption, dan suara | `review-scene.js`, `review.py`, `SceneEdit.tsx` | Ada daftar item draf, penambahan teks dan efek suara bawaan, pengaturan gaya caption, serta musik. Unggah media per linimasa, sunting kata caption per halaman, dan pustaka suara pengguna belum tersedia. |
| Catatan dan revisi | `review.py`, `SCENE.md`, `taste` | Ada catatan bertanda waktu, perbandingan draf, koreksi, dan pembelajaran preferensi. Riwayat operasi AI per item, versi paralel, dan penyimpanan catatan lintas perangkat belum setara. |
| Ekspor | `scene.py`, `review.py`, `export_nle.py`, `post` | Master MP4 terikat pada revisi yang disetujui. Ekspor proyek NLE, pilihan render cloud Cooked, dan publikasi terjadwal tidak tersedia dari hosted. |
| Alur video lain | `clips`, `trial-reels`, `product-video`, `broll-reel` | Skill desktop tersedia di repo fork. Alur mandirinya belum tersedia dari workspace hosted. |

## Uji penerapan pertama

1. Buka satu proyek dari Karya, tinjau potongan lewat transkrip, lalu lanjutkan ke ruang edit yang sama.
2. Pilih grafis dari linimasa. Pastikan grafis yang sama terseleksi di kanvas dan propertinya muncul.
3. Geser dan trim grafis. Putar melewati batas awal dan akhirnya untuk memastikan perubahan terlihat sebelum ekspor. Uji undo, redo, dan muat ulang.
4. Split satu klip video. Hapus potongan dan periksa apakah sambungan video, waktu caption, serta posisi catatan tetap sesuai isi hasil edit.
5. Buka draf pembanding dan periksa keduanya pada waktu yang sama. Buat satu revisi AI dan periksa apakah edit manual yang tidak bentrok terbawa.
6. Render master dari versi yang disetujui. Bandingkan frame sebelum, saat, dan sesudah grafis muncul, lalu pastikan durasi dan audio sesuai dengan komposisi.

## Sumber

- [Cooked, alur awal dan pilihan style](https://github.com/nextwork-projects/ai-video-editor-cooked/blob/9ac7daf/README.md)
- [Cooked, tampilan pustaka](https://github.com/nextwork-projects/ai-video-editor-cooked/blob/9ac7daf/plugins/ai-editor/lib/ai_editor/home.html)
- [Cooked, ruang kerja Potongan dan Edit](https://github.com/nextwork-projects/ai-video-editor-cooked/blob/9ac7daf/plugins/ai-editor/lib/ai_editor/review.html)
- [Cooked, halaman review dan pengeditan transkrip](https://github.com/nextwork-projects/ai-video-editor-cooked/blob/9ac7daf/plugins/ai-editor/skills/style-edit/references/review.md)
- [Cooked, scene, perubahan manual, dan ekspor](https://github.com/nextwork-projects/ai-video-editor-cooked/blob/9ac7daf/plugins/ai-editor/lib/ai_editor/SCENE.md)
- [Cooked, riwayat perubahan editor](https://github.com/nextwork-projects/ai-video-editor-cooked/blob/9ac7daf/CHANGELOG.md)
