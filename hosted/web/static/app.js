/* kembar early-access shell: small, dependency-free, and honest about every state. */
"use strict";

const PAGE = document.body.dataset.page;

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else node.setAttribute(key, value);
  }
  for (const child of children) {
    if (child === null || child === undefined) continue;
    node.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return node;
}

/* Server copy is authoritative in English; when the chosen language is Indonesian, the fields a
   caller shows are translated here, at the one boundary every API answer crosses. */
const SERVER_ID = {
  "The timeline export is unavailable for this master.": "Ekspor linimasa tidak tersedia untuk master ini.",
  "This master is not available.": "Master ini tidak tersedia.",
  "A master is already queued or rendering for your account.": "Akunmu sudah memiliki master dalam antrean atau sedang dirender.",
  "No master render allowance remains.": "Jatah render master sudah habis.",
  "The master render allowance could not be confirmed.": "Jatah render master gagal diperiksa.",
  "The master could not be prepared. You can retry.": "Master gagal disiapkan. Kamu bisa coba lagi.",
  "The master did not finish in time. You can retry.": "Render master melewati batas waktu. Kamu bisa coba lagi.",
  "The approved edit changed before the master was ready.": "Edit yang disetujui berubah sebelum master siap.",
  "A cut would land inside speech. Try selecting a wider phrase that ends at a pause.": "Salah satu potongan akan mengenai ucapan. Pilih frasa yang lebih panjang hingga jeda.",
  "Choose a width and vertical position within the overlay guides.": "Pilih lebar dan posisi vertikal di dalam batas overlay.",
  "Choose valid settings and a position inside the video.": "Pilih pengaturan yang valid dan posisi di dalam video.",
  "Keep the overlay within the video and give it at least 1.2 seconds.": "Atur overlay di dalam durasi video dengan panjang minimal 1,2 detik.",
  "Choose a time that does not overlap another editable overlay.": "Pilih waktu yang tidak bertumpuk dengan overlay lain.",
  "Model-assisted visual selection is unavailable. Start styling with local visuals.": "Pemilihan visual dengan AI sedang tidak tersedia. Mulai styling dengan visual lokal.",
  "Early access is not recorded for this account yet, so hosted editing cannot start; the terms are still being settled.": "Akses awal belum tercatat untuk akun ini, jadi pengeditan hosted belum dapat dimulai; ketentuannya masih sedang ditetapkan.",
  "This account's address is not on the waitlist, so hosted editing cannot start.": "Alamat akun ini tidak ada di daftar tunggu, jadi pengeditan hosted belum dapat dimulai.",
  "Previews, revisions and downloads stay available; another master needs a new allowance.": "Pratinjau, revisi, dan unduhan tetap tersedia; master lain perlu jatah baru.",
  "The effective policy does not allow a saved project.": "Kebijakan yang berlaku tidak mengizinkan proyek tersimpan.",
  "This cut is not available.": "Potongan ini tidak tersedia.",
  "Your account is not currently admitted to start editing.": "Akunmu saat ini belum diizinkan untuk mulai mengedit.",
  "Attach one valid source and pin a style before generating a cut.": "Lampirkan satu sumber yang valid dan pin satu style sebelum membuat potongan.",
  "The source video is unavailable.": "Video sumber tidak tersedia.",
  "Choose a source video no longer than 30 minutes.": "Pilih video sumber maksimal 30 menit.",
  "Choose a source video with a single audio track.": "Pilih video sumber dengan satu trek audio.",
  "This playback link expired. Refresh the draft to continue.": "Tautan pemutaran ini kedaluwarsa. Segarkan draf untuk melanjutkan.",
  "No worker picked up this cut in time. Submit it again.": "Tidak ada worker yang mengambil potongan ini tepat waktu. Kirim lagi.",
  "This draft has changed. Reload the current draft and review it before trying again.": "Draf ini sudah berubah. Muat ulang draf saat ini dan tinjau sebelum mencoba lagi.",
  "Wait for the current cut request to finish.": "Tunggu permintaan potongan saat ini selesai.",
  "Wait for the current styling request to finish before changing the cut.": "Tunggu permintaan styling saat ini selesai sebelum mengubah potongan.",
  "Approve the current draft before styling.": "Setujui draf saat ini sebelum styling.",
  "That restore would also keep audio from a neighboring removal that is still cut.": "Pemulihan itu juga akan mempertahankan audio dari potongan tetangga yang masih terpotong.",
  "That span cannot be restored from this draft.": "Rentang itu tidak dapat dipulihkan dari draf ini.",
  "Use one exact quote, e.g. Keep “this line” or Hapus “kalimat ini”. For repeated quotes, specify the occurrence. To restore a removal or pause, use its displayed number.": "Gunakan satu kutipan persis, misalnya Keep “this line” atau Hapus “kalimat ini”. Untuk kutipan berulang, sebutkan kemunculannya. Untuk memulihkan potongan atau jeda, gunakan nomor yang ditampilkan.",
  "We could not find usable speech in the video.": "Kami tidak menemukan ucapan yang dapat dipakai di video.",
  "The editorial service is unavailable. Try again later.": "Layanan editorial tidak tersedia. Coba lagi nanti.",
  "The editorial service did not return a usable cut plan.": "Layanan editorial tidak mengembalikan rencana potongan yang dapat dipakai.",
  "The cut could not be finished. No new draft was published and your previous draft is unchanged. Try again.": "Potongan gagal selesai dibuat. Draf baru tidak diterbitkan dan draf sebelumnya tidak berubah. Coba lagi.",
  "Processing did not finish. Try again.": "Pemrosesan tidak selesai. Coba lagi.",
  "That correction did not change the cut.": "Koreksi itu tidak mengubah potongan.",
  "The selected gap has no measurable length in the source.": "Celah yang dipilih tidak punya panjang yang terukur di sumber.",
  "Reload the current draft and choose another removal or pause.": "Muat ulang draf saat ini dan pilih potongan atau jeda lain.",
  "The quoted span has no spoken word the editor can match.": "Rentang yang dikutip tidak punya kata terucap yang bisa dicocokkan editor.",
  "Quote a neighboring word, or use the numbered removal selector.": "Kutip kata tetangga, atau gunakan pemilih potongan bernomor.",
  "Reload the current draft and restore a longer word or the whole removal.": "Muat ulang draf saat ini dan pulihkan kata yang lebih panjang atau seluruh potongan.",
  "The remaining removal would begin or end with punctuation the editor cannot match.": "Potongan yang tersisa akan mulai atau berakhir dengan tanda baca yang tidak bisa dicocokkan editor.",
  "Restore the whole numbered removal instead of a single word, or reload the current draft.": "Pulihkan seluruh potongan bernomor, bukan satu kata, atau muat ulang draf saat ini.",
  "This edit preview is not available.": "Pratinjau edit ini tidak tersedia.",
  "Your account is not currently admitted to start styling.": "Akunmu saat ini belum diizinkan untuk mulai styling.",
  "The cut or edit has changed. Reload and review the current revision; a changed cut needs regenerated styling.": "Potongan atau edit sudah berubah. Muat ulang dan tinjau revisi saat ini; potongan yang berubah perlu styling yang dibuat ulang.",
  "Wait for the current cut request to finish before styling.": "Tunggu permintaan potongan saat ini selesai sebelum styling.",
  "The approved cut is unavailable. Reload the draft and try again.": "Potongan yang disetujui tidak tersedia. Muat ulang draf dan coba lagi.",
  "Wait for the current styling request to finish.": "Tunggu permintaan styling saat ini selesai.",
  "Review and approve the current edit preview before continuing.": "Tinjau dan setujui pratinjau edit saat ini sebelum melanjutkan.",
  "Select an approved named style for this project before styling.": "Pilih style bernama yang sudah disetujui untuk proyek ini sebelum styling.",
  "Approve the current version of the named style before styling.": "Setujui versi style bernama saat ini sebelum styling.",
  "Reload your saved styles and select the current version before styling.": "Muat ulang style tersimpanmu dan pilih versi saat ini sebelum styling.",
  "Select a named style saved by your own account before styling.": "Pilih style bernama yang disimpan akunmu sendiri sebelum styling.",
  "The saved style catalog is unavailable. Reload saved styles and select the named style again.": "Katalog style tersimpan tidak tersedia. Muat ulang style tersimpan dan pilih lagi style bernama itu.",
  "This playback link expired. Refresh the preview to continue.": "Tautan pemutaran ini kedaluwarsa. Segarkan pratinjau untuk melanjutkan.",
  "No worker picked up this styling request in time. Submit it again.": "Tidak ada worker yang mengambil permintaan styling ini tepat waktu. Kirim lagi.",
  "The styling attempt expired and is being retried.": "Percobaan styling kedaluwarsa dan sedang dicoba lagi.",
  "The styled preview could not be rendered or verified. No new preview was published.": "Pratinjau bergaya tidak dapat dirender atau diverifikasi. Pratinjau baru tidak diterbitkan.",
  "The stills were rejected. Start styling again to review new stills.": "Stills ditolak. Mulai styling lagi untuk meninjau stills baru.",
  "No stills are waiting for approval.": "Tidak ada stills yang menunggu persetujuan.",
  "Only a running analysis can be cancelled.": "Hanya analisis yang sedang berjalan yang dapat dibatalkan.",
  "The analysis was cancelled. Start again to analyze references.": "Analisis dibatalkan. Mulai lagi untuk menganalisis referensi.",
  "Styling did not finish. Try again.": "Styling tidak selesai. Coba lagi.",
  "The interpreter needs one more detail before it can change the preview.": "Interpreter perlu satu detail lagi sebelum dapat mengubah pratinjau.",
  "That change is not available for this preview.": "Perubahan itu tidak tersedia untuk pratinjau ini.",
  "Your request was not sent anywhere: interpretation needs your consent.": "Permintaanmu tidak dikirim ke mana pun: penafsiran perlu persetujuanmu.",
  "Request interpretation is not configured here. Nothing was changed.": "Penafsiran permintaan tidak terkonfigurasi di sini. Tidak ada yang diubah.",
  "The interpretation could not be validated. Nothing was changed.": "Penafsiran tidak dapat divalidasi. Tidak ada yang diubah.",
  "That request would not change the current preview.": "Permintaan itu tidak akan mengubah pratinjau saat ini.",
  "Name one aspect to change: captions, visuals, music or sound effects.": "Sebutkan satu aspek yang diubah: caption, visual, musik, atau efek suara.",
  "Ask only about captions, visuals, music or sound effects.": "Tanya hanya tentang caption, visual, musik, atau efek suara.",
  "Turn on consent for this request, then send it again. Without it, your words are never sent to a model.": "Aktifkan persetujuan untuk permintaan ini, lalu kirim lagi. Tanpanya, kata-katamu tidak pernah dikirim ke model.",
  "Ask the workspace operator to configure an interpreter. You can keep reviewing the current preview.": "Minta operator workspace mengonfigurasi interpreter. Kamu tetap dapat meninjau pratinjau saat ini.",
  "Rephrase the request, or name one of captions, visuals, music or sound effects.": "Ubah redaksi permintaan, atau sebutkan salah satu dari caption, visual, musik, atau efek suara.",
  "The named trait already has that value; ask for a different change.": "Ciri itu sudah punya nilai tersebut; minta perubahan lain.",
  "Open the project and select an approved named style, then approve the cut.": "Buka proyek dan pilih style bernama yang sudah disetujui, lalu setujui potongan.",
  "Open saved styles, approve the current version of that named style, then select it again.": "Buka style tersimpan, setujui versi saat ini dari style bernama itu, lalu pilih lagi.",
  "Reload saved styles and select the current approved version of that named style.": "Muat ulang style tersimpan dan pilih versi style bernama itu yang disetujui saat ini.",
  "Select a named style saved under your own account and approve its current version.": "Pilih style bernama yang disimpan di akunmu sendiri dan setujui versi saat ini.",
  "Reload saved styles and select the named style again.": "Muat ulang style tersimpan dan pilih lagi style bernama itu.",
  "Ask for one change in plain English or Indonesian, for example: make the captions bigger, hide captions, no zoom, more cards, add music, no music, or matikan efek suara. Your words are sent for interpretation only after you consent, and the interpreter may ask a question or decline instead of changing the preview.": "Minta satu perubahan dalam bahasa Inggris atau Indonesia yang polos, misalnya: make the captions bigger, hide captions, no zoom, more cards, add music, no music, atau matikan efek suara. Kata-katamu dikirim untuk ditafsirkan hanya setelah kamu menyetujui, dan interpreter dapat bertanya atau menolak daripada mengubah pratinjau.",
  "Write a short request.": "Tulis permintaan singkat.",
  "Captions are hidden on this preview.": "Caption disembunyikan di pratinjau ini.",
  "This learning review is not available.": "Tinjauan pembelajaran ini tidak tersedia.",
  "The cut, edit or approval changed. Review the current edit before retrying.": "Potongan, edit, atau persetujuan berubah. Tinjau edit saat ini sebelum mencoba lagi.",
  "The named style could not be confirmed. Reload saved styles, then retry.": "Style bernama tidak dapat dipastikan. Muat ulang style tersimpan, lalu coba lagi.",
  "The applied changes could not be verified. Continue without saving or retry.": "Perubahan yang diterapkan tidak dapat diverifikasi. Lanjut tanpa menyimpan atau coba lagi.",
  "The learning result could not be verified. Retry or continue without saving.": "Hasil pembelajaran tidak dapat diverifikasi. Coba lagi atau lanjut tanpa menyimpan.",
  "Learning did not finish. Retry or continue without saving.": "Pembelajaran tidak selesai. Coba lagi atau lanjut tanpa menyimpan.",
  "Learning did not start in time. Retry or continue without saving.": "Pembelajaran tidak dimulai tepat waktu. Coba lagi atau lanjut tanpa menyimpan.",
  "Learning did not finish in time. Retry or continue without saving.": "Pembelajaran tidak selesai tepat waktu. Coba lagi atau lanjut tanpa menyimpan.",
  "Wait for learning to finish before retrying.": "Tunggu pembelajaran selesai sebelum mencoba lagi.",
  "Review a current proposal with reusable changes before continuing.": "Tinjau proposal saat ini dengan perubahan yang bisa dipakai ulang sebelum melanjutkan.",
  "This style has a newer approved version. A new review is required; nothing was saved.": "Style ini punya versi yang disetujui lebih baru. Tinjauan baru diperlukan; tidak ada yang disimpan.",
  "Kept for this video because the request limits its scope.": "Tetap untuk video ini karena permintaan membatasi ruang lingkupnya.",
  "A content-specific choice stays with this video.": "Pilihan khusus konten tetap di video ini.",
  "The final setting matches the original preview; there is no net preference.": "Pengaturan akhir sama dengan pratinjau awal; tidak ada preferensi bersih.",
  "Card counts depend on this video's content.": "Jumlah kartu tergantung pada konten video ini.",
  "Caption settings are inactive because the final preview hides captions.": "Pengaturan caption tidak aktif karena pratinjau akhir menyembunyikan caption.",
  "Video instructions stay with this project.": "Instruksi video tetap di proyek ini.",
  "Reusable changes are ready to review. Nothing was saved.": "Perubahan yang bisa dipakai ulang siap ditinjau. Tidak ada yang disimpan.",
  "No reusable preference was found. Nothing was saved.": "Tidak ditemukan preferensi yang bisa dipakai ulang. Tidak ada yang disimpan.",
  "You lose access to this project's footage and results through it. Your account render usage is unchanged, and styles saved separately from the project are unchanged.": "Kamu kehilangan akses ke rekaman dan hasil proyek ini melaluinya. Pemakaian render akunmu tidak berubah, dan style yang disimpan terpisah dari proyek tidak berubah.",
  "The project changed since the confirmation; preview the deletion again and confirm it.": "Proyek berubah sejak konfirmasi; pratinjau penghapusan lagi dan konfirmasi.",
  "This project was deleted; use a new command to start new work.": "Proyek ini sudah dihapus; gunakan perintah baru untuk memulai pekerjaan baru.",
  "Deletion could not be confirmed. Return to Saved work to check the project, then retry the same confirmation; preview and confirm again if the project changed.": "Penghapusan tidak dapat dikonfirmasi. Kembali ke Karya tersimpan untuk memeriksa proyek, lalu coba konfirmasi yang sama lagi; pratinjau dan konfirmasi lagi jika proyek berubah.",
  "Preview the project deletion and explicitly confirm it.": "Pratinjau penghapusan proyek dan konfirmasi dengan tegas.",
  "This project is not available. Return to Saved work.": "Proyek ini tidak tersedia. Kembali ke Karya tersimpan.",
  "this project is not available; return to Saved work": "proyek ini tidak tersedia; kembali ke Karya tersimpan",
  "this project is not available": "proyek ini tidak tersedia",
  "This project is not available.": "Proyek ini tidak tersedia.",
  "That project is not available.": "Proyek itu tidak tersedia.",
  "Open the project to continue from its current stage.": "Buka proyek untuk melanjutkan dari tahap saat ini.",
  "Open the project to review its saved style and instructions.": "Buka proyek untuk meninjau style dan instruksi yang tersimpan.",
  "Deletion preview is unavailable. Return to Saved work and retry the preview.": "Pratinjau penghapusan tidak tersedia. Kembali ke Karya tersimpan dan coba pratinjau lagi.",
  "Sign in again to analyze references.": "Masuk lagi untuk menganalisis referensi.",
  "Sign in to upload footage.": "Masuk untuk mengunggah rekaman.",
  "Sign in to continue.": "Masuk untuk melanjutkan.",
  "Sign in to select a style.": "Masuk untuk memilih style.",
  "Sign in to request a style draft.": "Masuk untuk meminta draf style.",
  "Sign in to see a style draft.": "Masuk untuk melihat draf style.",
  "Sign in to review your style proposal.": "Masuk untuk meninjau proposal style-mu.",
  "Sign in to save a style.": "Masuk untuk menyimpan style.",
  "Sign in to see your saved styles.": "Masuk untuk melihat style tersimpanmu.",
  "Enter the email address you registered with.": "Masukkan alamat email yang kamu pakai saat mendaftar.",
  "a valid email address is required": "diperlukan alamat email yang valid",
  "a link token is required": "diperlukan token tautan",
  "this link is not valid": "tautan ini tidak valid",
  "We could not record the sign-in link. Try again in a moment.": "Kami tidak dapat mencatat tautan masuk. Coba lagi sebentar lagi.",
  "That sign-in link is not valid.": "Tautan masuk itu tidak valid.",
  "That sign-in link has expired or was already used.": "Tautan masuk itu sudah kedaluwarsa atau sudah dipakai.",
  "Request a new sign-in link.": "Minta tautan masuk baru.",
  "Your saved work could not be loaded. Try again.": "Karya tersimpanmu tidak dapat dimuat. Coba lagi.",
  "A command identifier is required.": "Diperlukan pengenal perintah.",
  "The project could not be created. Try again.": "Proyek tidak dapat dibuat. Coba lagi.",
  "Send a revision, a request and a consent choice.": "Kirim revisi, permintaan, dan pilihan persetujuan.",
  "Unknown edit action.": "Aksi edit tidak dikenal.",
  "Unknown learning action.": "Aksi pembelajaran tidak dikenal.",
  "The deletion preview could not be prepared. Try again.": "Pratinjau penghapusan tidak dapat disiapkan. Coba lagi.",
  "Confirm the deletion preview first.": "Konfirmasi pratinjau penghapusan dulu.",
  "Deletion could not be completed. Try again.": "Penghapusan tidak dapat diselesaikan. Coba lagi.",
  "This project changed since you previewed the deletion.": "Proyek ini berubah sejak kamu mempratinjau penghapusannya.",
  "This upload is not available. Start a new upload.": "Unggahan ini tidak tersedia. Mulai unggahan baru.",
  "Start a new upload and send the complete file.": "Mulai unggahan baru dan kirim file lengkapnya.",
  "Choose footage at most 2,000,000,000 bytes.": "Pilih rekaman maksimal 2.000.000.000 byte.",
  "Upload a video with the configured container, codecs and audio.": "Unggah video dengan container, codec, dan audio yang terkonfigurasi.",
  "Retry when the configured media service is available.": "Coba lagi saat layanan media yang terkonfigurasi tersedia.",
  "Retry when the upload service is available.": "Coba lagi saat layanan unggah tersedia.",
  "Retry with a new upload when the service is available.": "Coba lagi dengan unggahan baru saat layanan tersedia.",
  "The upload could not be completed.": "Unggahan tidak dapat diselesaikan.",
  "Upload a complete video supported by this service.": "Unggah video lengkap yang didukung layanan ini.",
  "Upload a video with the configured container, codecs and audio policy.": "Unggah video dengan container, codec, dan kebijakan audio yang terkonfigurasi.",
  "Upload a video containing decodable frames.": "Unggah video yang berisi frame yang dapat didekode.",
  "Retry starting the upload.": "Coba mulai unggahan lagi.",
  "Use raw footage intake for one source video only.": "Gunakan intake rekaman mentah untuk satu video sumber saja.",
  "Choose exactly one raw footage file.": "Pilih tepat satu file rekaman mentah.",
  "Declare the complete file size, at most 2,000,000,000 bytes.": "Nyatakan ukuran file lengkap, maksimal 2.000.000.000 byte.",
  "This project already has footage. Use a project with an empty source.": "Proyek ini sudah punya rekaman. Gunakan proyek dengan sumber kosong.",
  "This project already has footage.": "Proyek ini sudah punya rekaman.",
  "This project is unavailable or already has footage.": "Proyek ini tidak tersedia atau sudah punya rekaman.",
  "This style is not available. Reload saved styles and choose one.": "Style ini tidak tersedia. Muat ulang style tersimpan dan pilih satu.",
  "This draft is not available.": "Draf ini tidak tersedia.",
  "Reload saved styles and review the version before selecting it.": "Muat ulang style tersimpan dan tinjau versi sebelum memilihnya.",
  "Review and approve the current style proposal.": "Tinjau dan setujui proposal style saat ini.",
  "Choose another name for this style.": "Pilih nama lain untuk style ini.",
  "Sign in to add a built-in style.": "Masuk untuk menambahkan style bawaan.",
  "Send an empty request to add a built-in style.": "Kirim permintaan kosong untuk menambahkan style bawaan.",
  "Enter up to 4,000 characters of video instructions or leave them out.": "Masukkan instruksi video maksimal 4.000 karakter atau kosongkan.",
  "Enter a name of 1-100 characters without control characters.": "Masukkan nama 1-100 karakter tanpa karakter kontrol.",
  "Enter a name of 1–100 characters without control characters.": "Masukkan nama 1–100 karakter tanpa karakter kontrol.",
  "Provide the version of the style proposal you reviewed.": "Berikan versi proposal style yang kamu tinjau.",
  "Reload saved styles or retry the same save.": "Muat ulang style tersimpan atau coba simpan yang sama lagi.",
  "Open the project and retry when selection is available.": "Buka proyek dan coba lagi saat pemilihan tersedia.",
  "The style could not be selected.": "Style tidak dapat dipilih.",
  "Select captions, pacing, or both.": "Pilih caption, tempo, atau keduanya.",
  "Describe what to study in 1-4,000 characters of plain text.": "Jelaskan apa yang dipelajari dalam 1-4.000 karakter teks biasa.",
  "Describe what to study in 1–4,000 characters of plain text.": "Jelaskan apa yang dipelajari dalam 1–4.000 karakter teks biasa.",
  "Choose one source for the draft.": "Pilih satu sumber untuk draf.",
  "Choose 3-6 distinct validated references.": "Pilih 3-6 referensi tervalidasi yang berbeda.",
  "Choose 3–6 distinct validated references.": "Pilih 3–6 referensi tervalidasi yang berbeda.",
  "Provide adjusted caption or pacing settings.": "Berikan pengaturan caption atau tempo yang disesuaikan.",
  "Only measured traits can be corrected.": "Hanya ciri yang terukur yang dapat dikoreksi.",
  "Change at least one measured setting to revise the proposal.": "Ubah sedikitnya satu pengaturan terukur untuk merevisi proposal.",
  "There is no measured style proposal to review yet.": "Belum ada proposal style terukur untuk ditinjau.",
  "Review the current style proposal before taking this action.": "Tinjau proposal style saat ini sebelum melakukan tindakan ini.",
  "Private reference intake is unavailable.": "Intake referensi pribadi tidak tersedia.",
  "Retry when the draft service is available.": "Coba lagi saat layanan draf tersedia.",
  "The style draft could not be reviewed.": "Draf style tidak dapat ditinjau.",
  "Choose a non-empty reference video within the size limit.": "Pilih video referensi tidak kosong dalam batas ukuran.",
  "Retry with the complete file and its exact size.": "Coba lagi dengan file lengkap dan ukuran persisnya.",
  "Retry with one bounded binary file stream.": "Coba lagi dengan satu aliran file biner terbatas.",
  "Choose a smaller reference video.": "Pilih video referensi yang lebih kecil.",
  "Choose a supported, complete video with an audio track.": "Pilih video lengkap yang didukung dengan trek audio.",
  "Retry when the reference service is available.": "Coba lagi saat layanan referensi tersedia.",
  "Choose references again.": "Pilih referensi lagi.",
  "The reference could not be stored.": "Referensi tidak dapat disimpan.",
  "Retry when saved styles are available.": "Coba lagi saat style tersimpan tersedia.",
  "Open the project to check its style, then retry selection.": "Buka proyek untuk memeriksa style-nya, lalu coba pemilihan lagi.",
  "Enter an Instagram handle, not a link.": "Masukkan handle Instagram, bukan tautan.",
  "Try 3–6 validated private references instead, or retry Instagram later.": "Coba 3–6 referensi pribadi yang tervalidasi, atau coba Instagram lagi nanti.",
  "Retry Instagram later. Private references are an alternative when that route is enabled.": "Coba Instagram lagi nanti. Referensi pribadi adalah alternatif saat rute itu aktif.",
  "Try again with readable, validated private references.": "Coba lagi dengan referensi pribadi yang tervalidasi dan dapat dibaca.",
  "That request is too large.": "Permintaan itu terlalu besar.",
  "Choose a non-empty footage file.": "Pilih file rekaman yang tidak kosong.",
  "That file is too large.": "File itu terlalu besar.",
  "This host is not allowed.": "Host ini tidak diizinkan.",
  "The request could not be completed.": "Permintaan tidak dapat diselesaikan.",
  "This request is not from the application.": "Permintaan ini bukan dari aplikasi.",
  "Send only the style id, version and optional instructions.": "Kirim hanya id style, versi, dan instruksi opsional.",
  "Send only the traits, the instructions and the reference ids.": "Kirim hanya ciri, instruksi, dan id referensi.",
  "Send only the fields for this cut request.": "Kirim hanya kolom untuk permintaan potongan ini.",
  "Send only the cut revision for this styling request.": "Kirim hanya revisi potongan untuk permintaan styling ini.",
  "Send only the exact edit and learning review identity.": "Kirim hanya identitas persis edit dan tinjauan pembelajaran.",
  "Send only the exact edit revision.": "Kirim hanya revisi edit yang persis.",
  "Send only the revision, the request and your consent.": "Kirim hanya revisi, permintaan, dan persetujuanmu.",
  "This route accepts GET or POST.": "Rute ini menerima GET atau POST.",
  "Reference videos you upload are analyzed locally into a style proposal you can review. Instagram references are not connected.": "Video referensi yang kamu unggah dianalisis secara lokal menjadi proposal style yang dapat kamu tinjau. Referensi Instagram belum terhubung.",
  "an authenticated account is required": "diperlukan akun yang sudah masuk",
  "a well-formed grant event is required": "diperlukan event hibah yang valid",
  "an authenticated account is required": "diperlukan akun yang sudah masuk"
};

const SERVER_PATTERNS = [
  [/^Delete (\d+) existing projects? to free enough capacity, then create again\.$/,
    "Hapus $1 proyek yang ada untuk mengosongkan kapasitas, lalu buat lagi."],
  [/^Removal (\d+) would also be kept\.$/, "Potongan $1 juga akan dipertahankan."],
  [/^Restore Removal (\d+) first so both are kept, then request this again; or reload to keep the current cut\.$/,
    "Pulihkan Potongan $1 dulu agar keduanya dipertahankan, lalu minta lagi; atau muat ulang untuk mempertahankan potongan saat ini."],
  [/^Word (\d+) has no measurable length in the source\.$/, "Kata $1 tidak punya panjang yang terukur di sumber."],
  [/^Change caption size from (.+?)% to (.+?)%\.(\s|$)/, "Ubah ukuran caption dari $1% menjadi $2%.$3"],
  [/^Change words per caption from (.+?) to (.+?)\.(\s|$)/, "Ubah jumlah kata per caption dari $1 menjadi $2.$3"],
  [/^Hide captions \(they were shown\)\./, "Sembunyikan caption (sebelumnya ditampilkan)."],
  [/^Change zooms from (.+?) to (.+?)\.(\s|$)/, "Ubah zoom dari $1 menjadi $2.$3"],
  [/^Change background music from (.+?) to (.+?)\.(\s|$)/, "Ubah musik latar dari $1 menjadi $2.$3"],
  [/^Change sound effects from (.+?) to (.+?)\.(\s|$)/, "Ubah efek suara dari $1 menjadi $2.$3"],
  [/^(\d+) captions$/, "$1 caption"],
  [/^(\d+) cards$/, "$1 kartu"],
  [/^(\d+) zooms$/, "$1 zoom"]
];

function ts(text) {
  if (currentLang !== "id" || typeof text !== "string" || !text) return text;
  const exact = SERVER_ID[text];
  if (exact) return exact;
  for (const [pattern, replacement] of SERVER_PATTERNS) {
    if (pattern.test(text)) return text.replace(pattern, replacement);
  }
  /* Server refusals append a detail after the named message; translate both halves. */
  const prefix = Object.keys(SERVER_ID)
    .filter((en) => en.length > 20 && text.startsWith(en + " "))
    .sort((a, b) => b.length - a.length)[0];
  if (prefix) return SERVER_ID[prefix] + " " + ts(text.slice(prefix.length + 1));
  return text;
}

const LOCALIZE_KEYS = new Set(["message", "guidance", "summary", "approval_message",
  "revision_guidance", "error", "detail", "captions", "cards", "zooms"]);

function localizePayload(payload) {
  if (!payload || typeof payload !== "object") return payload;
  for (const [key, value] of Object.entries(payload)) {
    if (typeof value === "string" && LOCALIZE_KEYS.has(key)) payload[key] = ts(value);
    else if (value && typeof value === "object") localizePayload(value);
  }
  return payload;
}

function bi(enText, idText) {
  return currentLang === "id" ? idText : enText;
}

async function api(path, options) {
  const settings = { method: "GET", credentials: "same-origin", headers: {} };
  if (options && options.method) settings.method = options.method;
  if (options && options.body !== undefined) {
    settings.headers["Content-Type"] = "application/json";
    settings.body = JSON.stringify(options.body);
  }
  const response = await fetch(path, settings);
  let payload = null;
  try { payload = await response.json(); } catch (error) { payload = null; }
  localizePayload(payload);
  if (!response.ok) {
    const failure = new Error((payload && payload.message) || t("That request did not go through."));
    failure.status = response.status;
    failure.code = payload && payload.error;
    failure.payload = payload;
    throw failure;
  }
  return payload;
}

function setStatus(node, message, kind) {
  if (!node) return;
  node.hidden = false;
  node.textContent = message;
  if (kind) node.dataset.kind = kind;
  else delete node.dataset.kind;
}

function clearStatus(node) {
  if (!node) return;
  node.textContent = "";
  node.hidden = true;
  delete node.dataset.kind;
}

function formatDate(iso) {
  if (!iso) return "—";
  const when = new Date(iso);
  if (Number.isNaN(when.getTime())) return "—";
  const locale = document.documentElement.lang === "id" ? "id-ID" : "en-US";
  return when.toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });
}

function formatSize(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes >= 1000 * 1000 * 1000) return (bytes / (1000 * 1000 * 1000)).toFixed(2) + " GB";
  if (bytes >= 1000 * 1000) return (bytes / (1000 * 1000)).toFixed(1) + " MB";
  if (bytes >= 1000) return Math.round(bytes / 1000) + " KB";
  return bytes + (document.documentElement.lang === "id" ? " byte" : " bytes");
}

function stageLabel(stage) {
  if (stage === "setup") return t("Setup");
  if (stage === "cut_review") return t("Cut review");
  if (stage === "styling") return t("Styling");
  if (stage === "edit_review") return t("Edit preview review");
  return stage ? String(stage) : "—";
}

function svgIcon(pathD, size) {
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("width", String(size || 18));
  svg.setAttribute("height", String(size || 18));
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.8");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(NS, "path");
  path.setAttribute("d", pathD);
  svg.append(path);
  return svg;
}

const UPLOAD_ICON_D = "M12 16V4M7 9l5-5 5 5M4 20h16";

let toastTimer = null;
function showToast(message) {
  const toast = document.getElementById("toast");
  if (!toast) return;
  toast.textContent = message;
  toast.hidden = false;
  if (toastTimer) window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => { toast.hidden = true; }, 4500);
}

function wireRail() {
  const root = document.body;
  let pref = false;
  try { pref = window.localStorage.getItem("kembar-rail") === "1"; } catch (error) { pref = false; }
  function apply() {
    const narrow = window.innerWidth < 1100;
    root.classList.toggle("narrow", narrow);
    root.classList.toggle("rail", narrow || pref);
  }
  const toggle = document.getElementById("rail-toggle");
  if (toggle) toggle.addEventListener("click", () => {
    pref = !pref;
    try { window.localStorage.setItem("kembar-rail", pref ? "1" : "0"); } catch (error) { /* private mode */ }
    toggle.setAttribute("aria-label", pref ? t("Expand the sidebar") : t("Collapse the sidebar"));
    toggle.title = pref ? t("Expand the sidebar") : t("Collapse the sidebar");
    apply();
  });
  window.addEventListener("resize", apply);
  apply();
}

function wireNewProject() {
  const button = document.getElementById("new-project");
  if (!button) return;
  button.addEventListener("click", async () => {
    if (button.disabled) return;
    button.disabled = true;
    const label = button.querySelector(".lb");
    if (label) label.textContent = t("Starting…");
    try {
      const result = await api("/api/work", { method: "POST", body: { command: crypto.randomUUID() } });
      if (result.project) { window.location.assign("/work/" + result.project.id); return; }
      showToast(result.guidance || t("The project could not be started."));
    } catch (error) {
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      showToast(((error.payload && error.payload.message) || t("The project could not be started.")) + guidance);
    } finally {
      button.disabled = false;
      if (label) label.textContent = t("New project");
    }
  });
}

function wireNavCounts() {
  const workCount = document.getElementById("nav-count-work");
  const styleCount = document.getElementById("nav-count-references");
  if (!workCount && !styleCount) return;
  (async () => {
    try {
      const work = await api("/api/work");
      if (workCount && work && Array.isArray(work.projects)) workCount.textContent = String(work.projects.length);
    } catch (error) { /* the page itself reports loading failures */ }
    try {
      const catalog = await api("/api/styles");
      if (styleCount && catalog && Array.isArray(catalog.styles)) styleCount.textContent = String(catalog.styles.length);
    } catch (error) { /* the page itself reports loading failures */ }
  })();
}

function showFailure(container, message, retry) {
  container.replaceChildren();
  const panel = el("div", { class: "panel" },
    el("h2", { text: t("Something did not load") }),
    el("p", { class: "status", "data-kind": "error", role: "alert", text: message }));
  if (retry) {
    const button = el("button", { class: "secondary", type: "button", text: t("Try again") });
    button.addEventListener("click", retry);
    panel.append(button);
  }
  container.append(panel);
  container.hidden = false;
}

function showInlineFailure(node, message, retry) {
  if (!node) return;
  node.hidden = false;
  node.replaceChildren(document.createTextNode(message));
  node.dataset.kind = "error";
  const button = el("button", { class: "secondary", type: "button", text: t("Try again") });
  button.addEventListener("click", retry);
  node.append(" ", button);
}

function toSignIn() {
  window.location.replace("/access");
}

function wireTheme() {
  const button = document.getElementById("theme-toggle");
  const root = document.documentElement;
  let saved = null;
  try { saved = window.localStorage.getItem("kembar-theme"); } catch (error) { saved = null; }
  if (saved === "light" || saved === "dark") root.dataset.theme = saved;
  if (!button) return;
  button.addEventListener("click", () => {
    const dark = root.dataset.theme === "dark"
      || (root.dataset.theme !== "light"
        && window.matchMedia("(prefers-color-scheme: dark)").matches);
    const choice = dark ? "light" : "dark";
    root.dataset.theme = choice;
    try { window.localStorage.setItem("kembar-theme", choice); } catch (error) { /* private mode */ }
  });
}

/* ------------------------------------------------------------------ language */

let currentLang = "en";

const ID_TEXT = {
  "workspace.stage": "Tahap edit",
  "workspace.setup": "Penyiapan",
  "workspace.cut": "Tinjauan potongan",
  "workspace.styling": "Styling",
  "workspace.edit": "Pratinjau edit",
  "workspace.continue": "Lanjut ke styling",
  "workspace.new": "Baru",
  "workspace.feedback": "Panel masukan",
  "workspace.sideSize": "Lebar panel masukan",
  "workspace.media": "Media",
  "workspace.text": "Teks",
  "workspace.captions": "Caption",
  "workspace.audio": "Suara",
  "workspace.goCut": "Buka tinjauan potongan",
  "workspace.seeEdit": "Buka pratinjau edit",
  "workspace.approvedCut": "Potongan yang disetujui",
  "workspace.footageReady": "Rekaman terpasang",
  "workspace.styleReady": "Gaya dipilih",
  "workspace.export": "Ekspor",
  "workspace.tools": "Alat proyek",
  "workspace.details": "Detail",
  "workspace.notes": "Catatan",
  "workspace.drafts": "Draf",
  "workspace.examples": "Contoh",
  "workspace.transcript": "Transkrip",
  "workspace.addNote": "Tambah catatan di sini",
  "workspace.references": "Kelola gaya",
  "workspace.theme": "Tema",
  "workspace.close": "Tutup panel",
  "workspace.downloadPreview": "Unduh pratinjau",
  "proj.master.title": "Master final",
  "proj.master.start": "Render master",
  "proj.master.refresh": "Periksa status master",
  "proj.transcript-select": "Pilih kata untuk dipotong atau dikembalikan. Tahan Shift saat mengeklik untuk memilih rentang.",
  "proj.transcript-apply": "Terapkan pilihan",
  "proj.transcript-clear": "Kosongkan pilihan",
  "proj.history.compare": "Bandingkan draf",
  "proj.overlay.title": "Atur overlay",
  "proj.studio.cut": "Potongan awal",
  "proj.studio.open": "Buka editor",
  "editor.project": "Kembali ke proyek",
  "editor.title": "Editor",
  "editor.stills": "Tinjau frame",
  "editor.empty": "Buka proyek dan render edit untuk mulai memakai linimasa.",
  "proj.studio.feedback": "Masukan",
  "proj.studio.export": "Render master",
  "proj.studio.properties": "Properti",
  "proj.studio.select": "Pilih klip atau overlay di linimasa.",
  "proj.studio.trimStart": "Pangkas awal hingga posisi putar",
  "proj.studio.trimEnd": "Pangkas akhir hingga posisi putar",
  "proj.studio.canvasMove": "Geser overlay terpilih",
  "proj.studio.canvasResize": "Ubah ukuran overlay terpilih",
  "proj.studio.apply": "Render perubahan",
  "proj.edit.details": "Detail pratinjau",
  "proj.overlay.card": "Overlay",
  "proj.overlay.width": "Lebar (% bingkai)",
  "proj.overlay.top": "Jarak dari atas (% bingkai)",
  "proj.overlay.center": "Titik tengah horizontal (% bingkai)",
  "proj.overlay.start": "Mulai (detik)",
  "proj.overlay.end": "Selesai (detik)",
  "proj.overlay.reset": "Batalkan perubahan",
  "proj.overlay.apply": "Pratinjau perubahan overlay",
  "nav.newproject": "Proyek baru",
  "nav.work": "Karya tersimpan",
  "nav.references": "Referensi",
  "nav.signout": "Keluar",
  "foot.early": "kembar akses awal",
  "acc.title": "Edit berikutnya dimulai di sini.",
  "acc.lede": "Masuk dengan alamat email yang kamu pakai saat mendaftar early access. Kami kirim tautan sekali pakai; tidak perlu kata sandi.",
  "acc.email.label": "Alamat email",
  "acc.email.note": "Gunakan alamat yang sama dengan saat mendaftar.",
  "acc.send": "Kirim tautan masuk",
  "acc.link.title": "Membuka tautanmu",
  "acc.link.checking": "Memeriksa tautan masuk ini…",
  "acc.link.retry": "Pakai formulir lagi",
  "work.title": "Karya tersimpan",
  "work.checking": "Memeriksa aksesmu…",
  "work.delete.title": "Hapus proyek ini?",
  "work.delete.cancel": "Batal",
  "work.delete.confirm": "Hapus proyek",
  "proj.stage.setup": "Penyiapan",
  "proj.stage.cut": "Tinjauan potongan",
  "proj.stage.styling": "Styling",
  "proj.stage.edit": "Pratinjau edit",
  "proj.title": "Proyek",
  "proj.loading": "Memuat proyek ini…",
  "proj.fact.started": "Dimulai",
  "proj.fact.stage": "Tahap",
  "proj.fact.footage": "Rekaman",
  "proj.setup.title": "Penyiapan proyek",
  "proj.setup.meta": "Lampirkan satu video sumber dan pin satu style untuk memulai.",
  "proj.setup.file": "File rekaman",
  "proj.setup.upload": "Unggah rekaman",
  "proj.setup.instructions": "Instruksi untuk video ini (opsional)",
  "proj.setup.pin": "Pin style",
  "proj.cut.title": "Potongan awal",
  "proj.cut.intro": "Tinjau draf sebelum styling. Draf baru tidak menyetujui potongan.",
  "proj.cut.generate": "Buat potongan",
  "proj.cut.playback": "Pemutaran tidak tersedia atau tautan kedaluwarsa.",
  "proj.cut.refresh": "Segarkan pemutaran",
  "proj.cut.mirror": "Teks di rekaman ini terlihat terbalik (mirror). Balik potongannya agar teks terbaca benar.",
  "proj.cut.flip": "Balik potongan ini",
  "proj.cut.transcript": "Transkrip dan potongan",
  "proj.cut.transcript.help": "Teks biasa berarti dipertahankan. Kata yang dihapus ditandai; catatan jeda menunjukkan waktu yang dipangkas dari celah. Gunakan tombol Restore untuk mengembalikan potongan atau jeda.",
  "proj.cut.ask": "Minta koreksi",
  "proj.cut.help": "Kutip transkripnya, misalnya Keep “kalimat ini” atau Hapus “kalimat ini”. Hitung kutipan berulang dari awal transkrip lengkap, termasuk kata yang dihapus, lalu tambahkan “occurrence 2” atau “kemunculan 2”. Gunakan “Restore removal 2” / “Kembalikan potongan 2” atau “Restore pause 2” / “Kembalikan jeda 2” dengan nomor yang ditampilkan. Untuk mengatur tempo, coba “leave longer pauses” / “panjangkan jeda” atau “tighten pauses” / “persingkat jeda”.",
  "proj.cut.send": "Kirim permintaan koreksi",
  "proj.cut.step.transcribing": "Mendengarkan videomu dan membuat transkrip",
  "proj.cut.step.choosing": "Memilih pengambilan ulang, awal yang salah, dan jeda mati untuk dibuang",
  "proj.cut.step.timeline": "Menyusun potongan di timeline",
  "proj.cut.step.rendering": "Merender video potongan",
  "proj.cut.step.verifying": "Mendengarkan ulang hasil render, kata per kata",
  "proj.cut.leave": "Kamu boleh meninggalkan halaman ini — pemrosesan berlanjut dan proyek tetap tersimpan di Karya tersimpan.",
  "proj.cut.notesHint": "Catatan koreksi aktif setelah draf pertama selesai.",
  "proj.edit.title": "Pratinjau edit",
  "proj.visual.consent": "Gunakan AI untuk memilih visual",
  "proj.visual.help": "Cuplikan transkrip dari potongan yang disetujui dikirim ke",
  "proj.visual.media": "Video dan audio tetap di server ini.",
  "proj.edit.start": "Mulai styling",
  "proj.edit.fact.result": "Hasil",
  "proj.edit.fact.cutrev": "Revisi potongan",
  "proj.edit.fact.style": "Style terpilih",
  "proj.edit.fact.stylever": "Versi style",
  "proj.edit.applies.title": "Yang diterapkan pratinjau ini",
  "proj.edit.applies.body": "Caption, visual, dan suara berasal dari style terpilih dan potongan yang disetujui.",
  "proj.edit.provenance": "Asal-usul",
  "proj.edit.meta1": "Ini pratinjau edit, bukan master final yang disetujui. Setujui pratinjau persis ini setelah meninjau; jatah render akhir dan style tersimpanmu tidak berubah.",
  "proj.edit.meta2": "Untuk mengubah potongan, minta koreksi di Potongan awal di atas. Potongan yang berubah perlu disetujui dan styling dibuat ulang sebelum edit bisa disetujui lagi.",
  "proj.learn.title": "Belajar dari edit ini",
  "proj.learn.applied": "Perubahan diterapkan",
  "proj.learn.candidates": "Kandidat yang bisa dipakai ulang",
  "proj.learn.kept": "Tetap di video ini",
  "proj.learn.meta": "Pilih preferensi yang ingin dipakai saat mulai styling berikutnya.",
  "proj.taste.scope": "Terapkan ke",
  "proj.taste.style": "Style ini",
  "proj.taste.account": "Semua proyek saya",
  "proj.taste.project": "Proyek ini",
  "proj.taste.save": "Simpan preferensi terpilih",
  "proj.taste.title": "Preferensi edit tersimpan",
  "proj.learn.retry": "Ulangi pembelajaran",
  "proj.learn.refresh": "Segarkan pembelajaran",
  "proj.learn.continue": "Lanjut tanpa menyimpan",
  "proj.interp.summary": "Bagaimana permintaan perubahan ditafsirkan",
  "proj.interp.detail": "Permintaan perubahan dikirim ke interpreter terkonfigurasi hanya setelah kamu menyetujuinya untuk permintaan itu. Interpreter bisa bertanya atau menolak; tanpa persetujuan atau layanan terkonfigurasi, tidak ada yang dikirim dan pratinjau tetap sama.",
  "proj.conv.title": "Permintaan perubahan",
  "proj.conv.ask": "Minta perubahan",
  "proj.conv.help": "Jelaskan satu hal yang ingin diubah dalam bahasa Inggris atau Indonesia yang polos, misalnya “make the captions bigger”, “no zoom”, “add music” atau “matikan efek suara”. Hanya aspek itu yang berubah di pratinjau berikutnya.",
  "proj.conv.consent": "Kirim kata-kataku ke interpreter terkonfigurasi untuk permintaan ini",
  "proj.conv.send": "Kirim permintaan",
  "ref.title": "Referensi",
  "ref.lede": "Buat gaya dari video dengan tempo dan caption yang kamu inginkan.",
  "ref.loading": "Memuat batas referensi…",
  "ref.choose": "Pilih video referensi",
  "ref.files.label": "Video referensi",
  "ref.files.note": "Unggah 3–6 video. Berkasmu tersimpan secara pribadi di server ini. Analisis bisa memakan beberapa menit.",
  "ref.traits.legend": "Ciri yang diukur",
  "ref.traits.captions": "Caption",
  "ref.traits.pacing": "Tempo",
  "ref.instructions.label": "Apa yang perlu Kembar ukur?",
  "ref.instructions.ph": "Caption dan tempo. Jangan tiru musik atau transisi kreatornya.",
  "ref.analyze": "Analisis referensi",
  "ref.proposal": "Proposal style",
  "ref.proposal.note": "Diukur dari referensi yang kamu unggah. Tinjau sebelum menyetujui; menyetujui tidak menyimpannya.",
  "ref.approve": "Setujui proposal",
  "ref.correct.title": "Sesuaikan pengaturan terukur",
  "ref.correct.size": "Ukuran caption (% dari frame)",
  "ref.correct.y": "Posisi caption (% dari atas)",
  "ref.correct.words": "Kata per caption",
  "ref.correct.lines": "Baris",
  "ref.correct.case": "Huruf",
  "ref.correct.pacing": "Tempo (potongan per menit)",
  "ref.correct.apply": "Terapkan koreksi",
  "ref.cancel": "Batalkan analisis",
  "ref.name.label": "Nama style",
  "ref.save": "Simpan style",
  "ref.saved.title": "Style kamu",
  "ref.saved.note": "Pilih gaya tersimpan saat menyiapkan proyek.",
  "ref.builtin.title": "Style bawaan",
  "ref.builtin.note": "Mulai dari style bawaan. Tambahkan satu untuk dipakai saat kamu menyiapkan proyek.",
  "skip": "Lewati ke konten",
  "brand.home": "Beranda kembar",
  "rail.collapse": "Ciutkan sidebar",
  "rail.expand": "Lebarkan sidebar",
  "theme.toggle": "Ganti tema warna",
  "lang.group": "Bahasa",
  "nav.main": "Navigasi utama",
  "proj.stages": "Tahap proyek",
  "proj.fact.style": "Style",
  "proj.setup.style": "Style",
  "proj.cut.version": "Draf saat ini",
  "proj.cut.approve": "Setujui potongan",
  "proj.cut.video": "Video draf saat ini",
  "proj.edit.stage": "Pratinjau edit · memuat…",
  "proj.edit.version": "Pratinjau edit",
  "proj.edit.playback": "Pemutaran tidak tersedia atau tautan kedaluwarsa.",
  "proj.edit.refresh": "Segarkan pemutaran",
  "proj.edit.approve": "Setujui edit",
  "proj.edit.download": "Unduh video",
  "proj.stills.title": "Tinjauan stills",
  "proj.stills.help": "Periksa sheet sebelum render penuh: kartu bersih dari wajahmu, caption terbaca, tidak ada yang menutupi pembicara.",
  "proj.stills.sheet": "Sheet stills pratinjau edit",
  "proj.stills.approve": "Setujui stills",
  "proj.stills.reject": "Tolak stills",
  "proj.notes.title": "Catatan bertimestamp",
  "proj.notes.help": "Pin catatan di momen yang sedang kamu tonton. Catatan tersimpan di browser ini.",
  "proj.notes.pinCut": "Pin catatan di pemutar cut",
  "proj.notes.pinEdit": "Pin catatan di pemutar edit",
  "proj.edit.video": "Video pratinjau edit bergaya",
  "ref.notmeasured": "belum diukur",
  "title.access": "Masuk · kembar.",
  "title.work": "Karya tersimpan · kembar.",
  "title.project": "Proyek · kembar.",
  "title.editor": "Editor · kembar.",
  "title.references": "Referensi · kembar."
};

const ID_DYN = {
  "Setup": "Penyiapan",
  "Cut review": "Tinjauan potongan",
  "Styling": "Styling",
  "Edit preview review": "Tinjau pratinjau edit",
  "Open project": "Buka proyek",
  "Delete": "Hapus",
  "Add to edit request": "Tambahkan ke permintaan edit",
  "Flip this cut": "Balik potongan ini",
  "Unflip this cut": "Kembalikan seperti semula",
  "Start a project": "Mulai proyek",
  "Start without footage": "Mulai tanpa rekaman",
  "Drop a video here": "Letakkan video di sini",
  "or choose a file — we will start a project and attach it": "atau pilih file — kami akan membuat proyek dan melampirkannya",
  "Waiting for footage": "Menunggu rekaman",
  "Footage attached": "Rekaman terlampir",
  "No footage yet": "Belum ada rekaman",
  "Project started ": "Proyek dimulai ",
  "Approved": "Disetujui",
  "Approve cut": "Setujui potongan",
  "Approve edit": "Setujui edit",
  "Generate cut": "Buat potongan",
  "Retry initial cut": "Buat ulang potongan awal",
  "Start styling": "Mulai styling",
  "Retry styling": "Ulangi styling",
  "The project could not be started.": "Proyek tidak dapat dimulai.",
  "Starting…": "Memulai…",
  "New project": "Proyek baru",
  "Saved projects": "Proyek tersimpan",
  "Final renders": "Render akhir",
  "No room left on this allowance.": "Jatah ini sudah penuh.",
  "One saved project is included in this early access.": "Satu proyek tersimpan termasuk dalam akses awal ini.",
  "One successful final render for the whole early access. Deleting a project does not free it.": "Satu render akhir yang berhasil untuk seluruh akses awal. Menghapus proyek tidak membebaskannya.",
  "Your projects": "Proyek kamu",
  "No saved projects yet": "Belum ada proyek tersimpan",
  "A project keeps your footage, references and results together.": "Proyek menyimpan rekaman, referensi, dan hasilmu menjadi satu.",
  "Your access is pending": "Aksesmu tertunda",
  "This address is not active yet": "Alamat ini belum aktif",
  "Something did not load": "Ada yang tidak termuat",
  "Try again": "Coba lagi",
  "That request did not go through.": "Permintaan itu tidak berhasil.",
  "Expand the sidebar": "Lebarkan sidebar",
  "Collapse the sidebar": "Ciutkan sidebar",
  "Checking this sign-in link…": "Memeriksa tautan masuk ini…",
  "We could not check that link. Try again.": "Kami tidak dapat memeriksa tautan itu. Coba lagi.",
  "Checking that address…": "Memeriksa alamat itu…",
  "That address is not on the early-access list yet. Use the address you registered with.": "Alamat itu belum ada di daftar akses awal. Gunakan alamat yang kamu pakai saat mendaftar.",
  "We could not check that address. Try again.": "Kami tidak dapat memeriksa alamat itu. Coba lagi.",
  "Updating your saved work…": "Memperbarui karya tersimpanmu…",
  "Loading your saved work…": "Memuat karya tersimpanmu…",
  "Your access is not active yet.": "Aksesmu belum aktif.",
  "The footage could not be uploaded.": "Rekaman tidak dapat diunggah.",
  "The footage could not be uploaded. Check your connection and try again.": "Rekaman tidak dapat diunggah. Periksa koneksimu dan coba lagi.",
  "Deleting…": "Menghapus…",
  "Project deleted. Your account render usage is unchanged.": "Proyek dihapus. Pemakaian render akunmu tidak berubah.",
  "The project could not be deleted.": "Proyek tidak dapat dihapus.",
  "The deletion preview could not be prepared.": "Pratinjau penghapusan tidak dapat disiapkan.",
  "This allowance has no room for a project.": "Jatah ini tidak punya ruang untuk proyek.",
  "Loading this project…": "Memuat proyek ini…",
  "Started ": "Dimulai ",
  "Attached": "Terlampir",
  "Not attached yet": "Belum terlampir",
  "This project could not be loaded.": "Proyek ini tidak dapat dimuat.",
  "Not pinned": "Belum dipin",
  "Loading approved styles…": "Memuat style yang disetujui…",
  "No approved styles available": "Tidak ada style yang disetujui",
  "No approved styles are available on this account yet. Add a built-in style from References, or review and approve a style from your references, before one can be pinned.": "Belum ada style yang disetujui di akun ini. Tambahkan style bawaan dari Referensi, atau tinjau dan setujui style dari referensimu, sebelum satu dapat dipin.",
  "Add to my styles": "Tambahkan ke styleku",
  "In your styles": "Sudah ada di styleku",
  "Adding…": "Menambahkan…",
  "The built-in style could not be added.": "Style bawaan tidak dapat ditambahkan.",
  "Added to your styles. It is now available when you set up a project.": "Ditambahkan ke stylemu. Sekarang tersedia saat kamu menyiapkan proyek.",
  "Styles could not be loaded": "Style tidak dapat dimuat",
  "The style list could not be loaded. Reload this page to try again.": "Daftar style tidak dapat dimuat. Muat ulang halaman ini untuk mencoba lagi.",
  "Choose one footage file first.": "Pilih satu file rekaman dulu.",
  "Footage attached. Generate the initial cut when you are ready.": "Rekaman terlampir. Buat potongan awal saat kamu siap.",
  "Footage attached. Pin a style to start the cut.": "Rekaman terlampir. Pin satu style untuk memulai potongan.",
  "Footage attached. Reload this page to see the current state.": "Rekaman terlampir. Muat ulang halaman ini untuk melihat keadaan saat ini.",
  "Choose an approved style first.": "Pilih style yang disetujui dulu.",
  "The style could not be pinned.": "Style tidak dapat dipin.",
  "Original speech (English / Indonesian)": "Ucapan asli (Bahasa Inggris / Bahasa Indonesia)",
  "This draft replaces ": "Draf ini menggantikan ",
  ". Review the new cut; approval does not carry over.": ". Tinjau potongan baru; persetujuan tidak diteruskan.",
  "Removal ": "Potongan ",
  " · source ": " · sumber ",
  "Restore removal ": "Kembalikan potongan ",
  "Restore pause ": "Kembalikan jeda ",
  "[Removed: ": "[Dihapus: ",
  "Previous draft": "Draf sebelumnya",
  "Last confirmed draft": "Draf terakhir yang dipastikan",
  "Current draft": "Draf saat ini",
  "Saved draft": "Draf tersimpan",
  "Last loaded draft · ": "Draf terakhir yang dimuat · ",
  "Corrections remain available. A changed cut needs regenerated styling.": "Koreksi tetap tersedia. Potongan yang berubah perlu styling yang dibuat ulang.",
  "Previous draft · approval and styling are paused while the correction is pending.": "Draf sebelumnya · persetujuan dan styling dijeda saat koreksi tertunda.",
  "Corrections are paused while styling replacement is pending.": "Koreksi dijeda saat penggantian styling tertunda.",
  "Cut review is no longer active.": "Tinjauan potongan tidak lagi aktif.",
  "Approved cut · ": "Potongan disetujui · ",
  ". Approval does not start styling.": ". Persetujuan tidak memulai styling.",
  "This draft is not approved.": "Draf ini belum disetujui.",
  "This request is already queued or processing.": "Permintaan ini sudah antre atau sedang diproses.",
  "Correction queued or processing. The previous preview is still available.": "Koreksi antre atau sedang diproses. Pratinjau sebelumnya tetap tersedia.",
  "Preparing your draft. You can leave and return to this project.": "Menyiapkan drafmu. Kamu dapat pergi dan kembali ke proyek ini.",
  "The request did not change the cut. Your current draft is unchanged.": "Permintaan itu tidak mengubah potongan. Drafmu saat ini tidak berubah.",
  " The draft is unchanged. Review it or retry the correction.": " Draf tidak berubah. Tinjau atau coba koreksi lagi.",
  "Approval saved for this draft.": "Persetujuan tersimpan untuk draf ini.",
  "Draft ready to review.": "Draf siap ditinjau.",
  "Ready to generate the first draft.": "Siap membuat draf pertama.",
  "Attach one source video and pin a style to start.": "Lampirkan satu video sumber dan pin satu style untuk memulai.",
  "Current draft and approval status are unconfirmed. Retry to check.": "Draf saat ini dan status persetujuan belum terkonfirmasi. Coba lagi untuk memeriksa.",
  "The cut status could not be loaded.": "Status potongan tidak dapat dimuat.",
  "The draft changed before your request could be saved. Review the current draft before trying again.": "Draf berubah sebelum permintaanmu dapat disimpan. Tinjau draf saat ini sebelum mencoba lagi.",
  "Checking current cut and edit status…": "Memeriksa status potongan dan edit saat ini…",
  "You: ": "Kamu: ",
  "Accepted": "Diterima",
  "Question": "Pertanyaan",
  "Declined": "Ditolak",
  "No change": "Tidak ada perubahan",
  "This edit preview replaces ": "Pratinjau edit ini menggantikan ",
  ". Review the new version; approval does not carry over.": ". Tinjau versi baru; persetujuan tidak diteruskan.",
  "Captions from the selected style.": "Caption dari style terpilih.",
  "Sound effects: ": "Efek suara: ",
  "Music: ": "Musik: ",
  "Framing: ": "Bingkai: ",
  "on": "aktif",
  "off": "nonaktif",
  "Reload the current preview before approving.": "Muat ulang pratinjau saat ini sebelum menyetujui.",
  "Approved edit · ": "Edit disetujui · ",
  ". Learning reviews the applied changes; your saved style is unchanged.": ". Pembelajaran meninjau perubahan yang diterapkan; style tersimpanmu tidak berubah.",
  "This edit is not approved. Review this exact revision before approving.": "Edit ini belum disetujui. Tinjau revisi persis ini sebelum menyetujui.",
  " · result ": " · hasil ",
  " · cut ": " · potongan ",
  " · style ": " · style ",
  " · version ": " · versi ",
  "Previous preview": "Pratinjau sebelumnya",
  "Stale edit preview": "Pratinjau edit basi",
  "Edit preview": "Pratinjau edit",
  "No preview yet": "Belum ada pratinjau",
  "No preview": "Tidak ada pratinjau",
  "Last confirmed preview": "Pratinjau terakhir yang dipastikan",
  "Last loaded preview · ": "Pratinjau terakhir yang dimuat · ",
  "Styling is processing. The previous preview is still available.": "Styling sedang diproses. Pratinjau sebelumnya tetap tersedia.",
  "Preparing your edit preview. You can leave and return to this project.": "Menyiapkan pratinjau editmu. Kamu dapat pergi dan kembali ke proyek ini.",
  " The previous preview is unchanged. You can retry.": " Pratinjau sebelumnya tidak berubah. Kamu dapat mencoba lagi.",
  "This preview uses an older style input. Reload saved styles and select the current style before styling again.": "Pratinjau ini memakai input style yang lebih lama. Muat ulang style tersimpan dan pilih style saat ini sebelum styling lagi.",
  "This preview was made from an older cut. Review the current cut and start styling again.": "Pratinjau ini dibuat dari potongan yang lebih lama. Tinjau potongan saat ini dan mulai styling lagi.",
  "Edit preview ready for review. It is not an approved master.": "Pratinjau edit siap ditinjau. Ini bukan master yang disetujui.",
  "Ready to style the approved cut.": "Siap menata potongan yang disetujui.",
  "Approve the current cut and select a named style before styling.": "Setujui potongan saat ini dan pilih style bernama sebelum styling.",
  "Current preview and approval status are unconfirmed. Retry to check.": "Pratinjau saat ini dan status persetujuan belum terkonfirmasi. Coba lagi untuk memeriksa.",
  "The edit preview status could not be loaded.": "Status pratinjau edit tidak dapat dimuat.",
  "The approved cut is not available.": "Potongan yang disetujui tidak tersedia.",
  "This styling request is already queued or processing.": "Permintaan styling ini sudah antre atau sedang diproses.",
  "Turn on consent before sending your words for interpretation. Nothing was sent.": "Aktifkan persetujuan sebelum mengirim kata-katamu untuk ditafsirkan. Tidak ada yang dikirim.",
  "Change request accepted. The current preview stays available until the new one is ready.": "Permintaan perubahan diterima. Pratinjau saat ini tetap tersedia sampai yang baru siap.",
  "This change request is already queued or processing.": "Permintaan perubahan ini sudah antre atau sedang diproses.",
  "That change could not be applied.": "Perubahan itu tidak dapat diterapkan.",
  "The change could not be submitted. Your unsent request is still here; try again.": "Perubahan tidak dapat dikirim. Permintaanmu yang belum terkirim masih ada; coba lagi.",
  "Start learning": "Mulai pembelajaran",
  "Retry learning": "Ulangi pembelajaran",
  "Current edit approval is unconfirmed. Refresh the edit to check.": "Persetujuan edit saat ini belum terkonfirmasi. Segarkan edit untuk memeriksa.",
  "Applied in edit: ": "Diterapkan di edit: ",
  "Edit revision": "Revisi edit",
  "Cut revision": "Revisi potongan",
  "Named style": "Style bernama",
  "Name unavailable": "Nama tidak tersedia",
  "Base version": "Versi dasar",
  "Current version": "Versi saat ini",
  "Unavailable": "Tidak tersedia",
  "Continued without saving. Your saved style is unchanged.": "Dilanjutkan tanpa menyimpan. Style tersimpanmu tidak berubah.",
  "Checking the applied changes for reusable preferences… Nothing has been saved.": "Memeriksa perubahan yang diterapkan untuk preferensi yang bisa dipakai ulang… Tidak ada yang disimpan.",
  "No reusable changes.": "Tidak ada perubahan yang bisa dipakai ulang.",
  "No video-specific exclusions.": "Tidak ada pengecualian khusus video.",
  "Captions": "Caption",
  "Visuals": "Visual",
  "Music": "Musik",
  "Sound effects": "Efek suara",
  "Change": "Perubahan",
  "No applied corrections.": "Tidak ada koreksi yang diterapkan.",
  "This style has a newer approved version. These suggestions use the displayed base version. A new review is required; nothing was saved.": "Style ini punya versi yang disetujui lebih baru. Saran ini memakai versi dasar yang ditampilkan. Tinjauan baru diperlukan; tidak ada yang disimpan.",
  "This edit was approved before learning was available. Approve it again to start learning.": "Edit ini disetujui sebelum pembelajaran tersedia. Setujui lagi untuk memulai pembelajaran.",
  "This learning review is no longer current. Review the current edit before retrying.": "Tinjauan pembelajaran ini tidak lagi mutakhir. Tinjau edit saat ini sebelum mencoba lagi.",
  "This edit is not approved yet. Approve it to start learning.": "Edit ini belum disetujui. Setujui untuk memulai pembelajaran.",
  "This learning review does not match the approved edit. Refresh the edit to check.": "Tinjauan pembelajaran ini tidak cocok dengan edit yang disetujui. Segarkan edit untuk memeriksa.",
  "Learning could not be confirmed. Refresh to check, or continue without saving.": "Pembelajaran tidak dapat dipastikan. Segarkan untuk memeriksa, atau lanjut tanpa menyimpan.",
  "Checking the applied changes again…": "Memeriksa lagi perubahan yang diterapkan…",
  "Learning could not be restarted. Refresh to check.": "Pembelajaran tidak dapat dimulai ulang. Segarkan untuk memeriksa.",
  "No files chosen.": "Tidak ada file yang dipilih.",
  "Unnamed file": "File tanpa nama",
  "Sent with the references when you analyze.": "Dikirim bersama referensi saat kamu menganalisis.",
  "Your sign-in expired.": "Sesi masukmu kedaluwarsa.",
  "A reference video could not be uploaded.": "Video referensi tidak dapat diunggah.",
  "A reference video could not be uploaded. Check your connection and try again.": "Video referensi tidak dapat diunggah. Periksa koneksimu dan coba lagi.",
  "not measured": "belum diukur",
  " word": " kata",
  " words": " kata",
  " case": " case",
  "% down": "% ke bawah",
  "% size": "% ukuran",
  " cuts a minute": " potongan per menit",
  "Proposal approved. Name the style and save it.": "Proposal disetujui. Beri nama style dan simpan.",
  "Some references could not be fully measured.": "Beberapa referensi tidak dapat diukur sepenuhnya.",
  "Proposal ready. Review it, then approve it to save a style.": "Proposal siap. Tinjau, lalu setujui untuk menyimpan style.",
  "The analysis was declined.": "Analisis ditolak.",
  "The analysis did not finish.": "Analisis tidak selesai.",
  "Analysis is still running after 10 minutes, so this page stopped checking. It can take a few minutes more; analyze again to keep waiting.": "Analisis masih berjalan setelah 10 menit, jadi halaman ini berhenti memeriksa. Mungkin perlu beberapa menit lagi; analisis lagi untuk terus menunggu.",
  "The analysis status could not be checked.": "Status analisis tidak dapat diperiksa.",
  " Retrying…": " Mencoba lagi…",
  "Choose at least one trait: captions or pacing.": "Pilih sedikitnya satu ciri: caption atau tempo.",
  "Describe what the style should take from these references.": "Jelaskan apa yang harus diambil style dari referensi ini.",
  "Uploads complete. Starting analysis…": "Unggahan selesai. Memulai analisis…",
  "The references could not be analyzed.": "Referensi tidak dapat dianalisis.",
  "Approving the proposal…": "Menyetujui proposal…",
  "The proposal could not be approved.": "Proposal tidak dapat disetujui.",
  "Name the style before saving.": "Beri nama style sebelum menyimpan.",
  "The style could not be saved.": "Style tidak dapat disimpan.",
  "Untitled style": "Style tanpa nama",
  "Loading the reference limits…": "Memuat batas referensi…",
  "The reference limits could not be loaded.": "Batas referensi tidak dapat dimuat.",
  "Your saved work could not be loaded.": "Karya tersimpanmu tidak dapat dimuat.",
  "No interpreter is configured for this workspace. Your words are never sent anywhere and change requests are not available.": "Tidak ada interpreter yang terkonfigurasi untuk workspace ini. Kata-katamu tidak pernah dikirim ke mana pun dan permintaan perubahan tidak tersedia."
};

function t(en) {
  if (currentLang !== "id") return en;
  return ID_DYN[en] || ts(en);
}

function applyLang(lang) {
  currentLang = lang;
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach((node) => {
    const key = node.getAttribute("data-i18n");
    if (node.dataset.enText === undefined) node.dataset.enText = node.textContent;
    node.textContent = lang === "id" && ID_TEXT[key] ? ID_TEXT[key] : node.dataset.enText;
  });
  document.querySelectorAll("[data-i18n-ph]").forEach((node) => {
    const key = node.getAttribute("data-i18n-ph");
    if (node.dataset.enPh === undefined) node.dataset.enPh = node.getAttribute("placeholder") || "";
    node.setAttribute("placeholder", lang === "id" && ID_TEXT[key] ? ID_TEXT[key] : node.dataset.enPh);
  });
  document.querySelectorAll("[data-i18n-label]").forEach((node) => {
    const key = node.getAttribute("data-i18n-label");
    if (node.dataset.enLabel === undefined) node.dataset.enLabel = node.getAttribute("aria-label") || "";
    node.setAttribute("aria-label", lang === "id" && ID_TEXT[key] ? ID_TEXT[key] : node.dataset.enLabel);
  });
  document.querySelectorAll("[data-i18n-title]").forEach((node) => {
    const key = node.getAttribute("data-i18n-title");
    if (node.dataset.enTitle === undefined) node.dataset.enTitle = node.getAttribute("title") || node.textContent || "";
    const translated = lang === "id" && ID_TEXT[key] ? ID_TEXT[key] : node.dataset.enTitle;
    if (node.hasAttribute("title")) node.setAttribute("title", translated);
    if (node.tagName === "TITLE") node.textContent = translated;
  });
  document.querySelectorAll(".lang-seg button").forEach((button) => {
    const on = button.dataset.lang === lang;
    button.classList.toggle("on", on);
    button.setAttribute("aria-pressed", on ? "true" : "false");
  });
}

function wireLang() {
  let saved = null;
  try { saved = window.localStorage.getItem("kembar-lang"); } catch (error) { saved = null; }
  if (saved === "id" || saved === "en") currentLang = saved;
  else if ((window.navigator.language || "").toLowerCase().startsWith("id")) currentLang = "id";
  applyLang(currentLang);
  document.querySelectorAll(".lang-seg button").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.dataset.lang === currentLang) return;
      try { window.localStorage.setItem("kembar-lang", button.dataset.lang); } catch (error) { /* private mode */ }
      window.location.reload();
    });
  });
}

function wireSignOut() {
  const button = document.getElementById("sign-out");
  if (!button) return;
  button.addEventListener("click", async () => {
    button.disabled = true;
    try { await api("/api/access/signout", { method: "POST", body: {} }); } catch (error) { /* still leave */ }
    toSignIn();
  });
}

function allowanceCard(title, decision, note) {
  const figure = decision && decision.limit !== null && decision.limit !== undefined
    ? bi(`${decision.used} of ${decision.limit}`, `${decision.used} dari ${decision.limit}`)
    : "—";
  const card = el("section", { class: "allowance" },
    el("h2", { text: title }),
    el("p", { class: "figure", text: figure }));
  const details = [];
  if (decision && decision.remaining !== null && decision.remaining !== undefined) {
    details.push(decision.remaining === 0
      ? t("No room left on this allowance.")
      : currentLang === "id" ? `${decision.remaining} masih tersedia.` : `${decision.remaining} still available.`);
  }
  if (note) details.push(note);
  if (decision && decision.guidance) details.push(decision.guidance);
  if (details.length) card.append(el("p", { text: details.join(" ") }));
  return card;
}

/* ------------------------------------------------------------------ access */
function startAccess() {
  const form = document.getElementById("request-form");
  const email = document.getElementById("email");
  const button = document.getElementById("request-button");
  const status = document.getElementById("access-status");
  const linkState = document.getElementById("link-state");
  const linkMessage = document.getElementById("link-message");
  const linkRetry = document.getElementById("link-retry");

  if (!form) return;

  linkRetry.addEventListener("click", () => {
    linkState.hidden = true;
    form.hidden = false;
    email.focus();
  });

  const hash = window.location.hash || "";
  const match = hash.match(/(?:^#|&)token=([^&]+)/);
  if (match) {
    history.replaceState(null, "", window.location.pathname);
    form.hidden = true;
    linkState.hidden = false;
    let token = null;
    try { token = decodeURIComponent(match[1]); } catch (error) { token = null; }
    if (!token) {
      setStatus(linkMessage, t("That sign-in link is not valid."), "error");
      linkRetry.hidden = false;
      linkRetry.focus();
      return;
    }
    setStatus(linkMessage, t("Checking this sign-in link…"), "muted");
    api("/api/access/verify", { method: "POST", body: { token } })
      .then(() => window.location.replace("/work"))
      .catch((error) => {
        const message = error.payload
          ? error.payload.message
          : t("We could not check that link. Try again.");
        setStatus(linkMessage, message, "error");
        if (error.payload && error.payload.guidance) {
          linkMessage.textContent += " " + error.payload.guidance;
        }
        linkRetry.hidden = false;
        linkRetry.focus();
      });
    return;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearStatus(status);
    if (!email.value.trim()) {
      email.setAttribute("aria-invalid", "true");
      setStatus(status, t("Enter the email address you registered with."), "error");
      email.focus();
      return;
    }
    email.removeAttribute("aria-invalid");
    button.disabled = true;
    setStatus(status, t("Checking that address…"), "muted");
    try {
      const result = await api("/api/access/request", { method: "POST", body: { email: email.value } });
      if (result.outcome === "link_sent") {
        setStatus(status,
          bi(`If that address is on the early-access list, a sign-in link is on its way. It expires ${formatDate(result.expires_at)}.`,
             `Jika alamat itu ada di daftar akses awal, tautan masuk sedang dikirim. Tautannya kedaluwarsa ${formatDate(result.expires_at)}.`),
          "ok");
      } else {
        setStatus(status,
          t("That address is not on the early-access list yet. Use the address you registered with."),
          "blocked");
      }
    } catch (error) {
      const message = (error.payload && error.payload.message) || t("We could not check that address. Try again.");
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(status, message + guidance, "error");
    } finally {
      button.disabled = false;
    }
  });
}

/* -------------------------------------------------------------------- work */
function startWork() {
  const status = document.getElementById("work-status");
  const body = document.getElementById("work-body");
  const dialog = document.getElementById("delete-dialog");
  const dialogForm = dialog.querySelector("form");
  const dialogSubject = document.getElementById("delete-subject");
  const dialogConsequence = document.getElementById("delete-consequence");
  const dialogStatus = document.getElementById("delete-status");
  const confirmButton = document.getElementById("delete-confirm");
  let trigger = null;
  let pending = null;
  let admission = null;

  async function load(successMessage) {
    body.hidden = true;
    if (successMessage) setStatus(status, t("Updating your saved work…"), "muted");
    else setStatus(status, t("Loading your saved work…"), "muted");
    try {
      const session = await api("/api/session");
      if (!session.authenticated) { toSignIn(); return; }
      admission = session.admission;
      if (!admission.allowed) { renderBlocked(); return; }
      const work = await api("/api/work");
      renderWork(work);
      if (successMessage) setStatus(status, successMessage, "ok");
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      showFailure(body, (error.payload && error.payload.message) || t("Your saved work could not be loaded."), () => load());
    } finally {
      if (!successMessage) clearStatus(status);
    }
  }

  function renderBlocked() {
    body.replaceChildren();
    const state = admission.state;
    const heading = state === "paid_access_pending" ? t("Your access is pending") : t("This address is not active yet");
    body.append(el("section", { class: "panel" },
      el("h2", { text: heading }),
      el("p", { class: "lede", text: admission.guidance || t("Your access is not active yet.") })));
    body.hidden = false;
  }

  function startButton(label) {
    const button = el("button", { class: "primary", type: "button", text: label });
    button.addEventListener("click", async () => {
      button.disabled = true;
      button.textContent = t("Starting…");
      try {
        const result = await api("/api/work", { method: "POST", body: { command: crypto.randomUUID() } });
        if (result.project) {
          window.location.assign("/work/" + result.project.id);
          return;
        }
        setStatus(status, result.guidance || t("The project could not be started."), "blocked");
      } catch (error) {
        const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
        setStatus(status, ((error.payload && error.payload.message) || t("The project could not be started.")) + guidance,
          "error");
      } finally {
        button.disabled = false;
        button.textContent = label;
      }
    });
    return button;
  }

  function uploadSource(projectId, file, onProgress) {
    return new Promise((resolve) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", "/api/work/" + encodeURIComponent(projectId) + "/source");
      xhr.upload.onprogress = (progress) => {
        if (progress.lengthComputable && onProgress) {
          onProgress(Math.round((progress.loaded / progress.total) * 100));
        }
      };
      xhr.onload = () => {
        let payload = null;
        try { payload = JSON.parse(xhr.responseText); } catch (error) { payload = null; }
        localizePayload(payload);
        if (xhr.status >= 200 && xhr.status < 300) { resolve(payload || {}); return; }
        if (xhr.status === 401) { toSignIn(); resolve(null); return; }
        const guidance = payload && payload.guidance ? " " + payload.guidance : "";
        setStatus(status, ((payload && payload.message) || t("The footage could not be uploaded.")) + guidance, "error");
        resolve(null);
      };
      xhr.onerror = () => {
        setStatus(status, t("The footage could not be uploaded. Check your connection and try again."), "error");
        resolve(null);
      };
      xhr.send(file);
    });
  }

  function dropStarter() {
    const sub = el("span", { class: "hd-sub", text: bi("or choose a video file", "atau pilih berkas video") });
    const input = el("input", { id: "work-drop-file", type: "file", accept: "video/*", class: "visually-hidden" });
    const label = el("label", { class: "hd-box", for: "work-drop-file" },
      svgIcon(UPLOAD_ICON_D, 20),
      el("span", {},
        el("span", { class: "hd-title", text: t("Drop a video here") }),
        sub),
      input);
    async function startWithFile(file) {
      if (!file || input.disabled) return;
      if (file.type && !file.type.startsWith("video/")) {
        setStatus(status, bi("Choose a video file.", "Pilih berkas video."), "error");
        return;
      }
      input.disabled = true;
      sub.textContent = bi("Starting a project for " + (file.name || "your footage") + "…",
        "Memulai proyek untuk " + (file.name || "rekamanmu") + "…");
      try {
        const result = await api("/api/work", { method: "POST", body: { command: crypto.randomUUID() } });
        if (!result.project) {
          setStatus(status, result.guidance || t("The project could not be started."), "blocked");
          return;
        }
        const projectId = result.project.id;
        sub.textContent = bi("Uploading " + (file.name || "footage") + " (" + formatSize(file.size) + ")…",
          "Mengunggah " + (file.name || "rekaman") + " (" + formatSize(file.size) + ")…");
        const payload = await uploadSource(projectId, file, (pct) => {
          sub.textContent = bi("Uploading " + (file.name || "footage") + "… " + pct + "%",
            "Mengunggah " + (file.name || "rekaman") + "… " + pct + "%");
        });
        if (payload === null) return;
        window.location.assign("/work/" + projectId);
      } catch (error) {
        if (error.status === 401) { toSignIn(); return; }
        const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
        setStatus(status, ((error.payload && error.payload.message) || t("The project could not be started.")) + guidance, "error");
      } finally {
        input.disabled = false;
        input.value = "";
      }
    }
    input.addEventListener("change", () => startWithFile(input.files?.[0]));
    label.addEventListener("dragover", event => {
      event.preventDefault();
      if (!input.disabled) label.classList.add("is-dragging");
    });
    label.addEventListener("dragleave", event => {
      if (!label.contains(event.relatedTarget)) label.classList.remove("is-dragging");
    });
    label.addEventListener("drop", event => {
      event.preventDefault();
      label.classList.remove("is-dragging");
      if (event.dataTransfer.files.length > 1) {
        setStatus(status, bi("Drop one video file at a time.", "Unggah satu berkas video setiap kali."), "error");
        return;
      }
      startWithFile(event.dataTransfer.files[0]);
    });
    return label;
  }

  function projectCard(project) {
    const started = formatDate(project.created_at);
    const path = "/work/" + encodeURIComponent(project.id);
    const inEdit = project.stage === "styling" || project.stage === "edit_review";
    const label = inEdit ? bi("Open edit", "Buka edit") : project.stage === "cut_review"
      ? bi("Review cut", "Tinjau potongan") : bi("Continue project", "Lanjutkan proyek");
    const open = el("a", { class: "button-link", href: path, text: label });

    const remove = el("button", { class: "danger", type: "button", text: t("Delete") });
    remove.addEventListener("click", () => beginDelete(project, remove));

    const thumb = el("div", { class: "project-thumb", "aria-hidden": "true" },
      svgIcon("M3 6h18v12H3zM10 9l5 3-5 3z", 22));
    if (project.edit_revision || project.stage === "cut_review") {
      const kind = project.edit_revision ? "edit" : "cut";
      const endpoint = "/api" + path + "/" + kind;
      api(endpoint).then(({ review }) => {
        if (!review || !thumb.isConnected) return;
        const still = el("video", { muted: "", playsinline: "", preload: "metadata", tabindex: "-1" });
        still.addEventListener("loadeddata", () => thumb.classList.add("has-preview"), { once: true });
        still.src = endpoint + "/" + encodeURIComponent(review.id) + "/video?playback=" + encodeURIComponent(review.playback);
        thumb.append(still);
      }).catch(() => { /* The project can still open if a preview is unavailable. */ });
    }

    return el("li", {},
      el("article", { class: "project-card" },
        thumb,
        el("div", {},
          el("h2", { text: started }),
          el("p", { class: "project-status", text: project.has_source ? stageLabel(project.stage) : t("Waiting for footage") })),
        el("div", { class: "actions" }, open, remove)));
  }

  function renderWork(work) {
    body.replaceChildren();
    const allowances = el("div", { class: "allowances" },
      allowanceCard(t("Saved projects"), work.project_allowance,
        work.project_allowance.limit === 1 ? t("One saved project is included in this early access.") : ""),
      allowanceCard(t("Final renders"), work.master_allowance,
        work.master_allowance.limit === 1
          ? t("One successful final render for the whole early access. Deleting a project does not free it.")
          : ""));

    const section = el("section", { "aria-labelledby": "projects-heading" });
    const headingRow = el("div", { class: "sh" },
      el("h2", { id: "projects-heading", text: work.projects.length ? t("Your projects") : t("No saved projects yet") }));
    if (work.projects.length && work.project_allowance.allowed) {
      const start = startButton(t("Start a project"));
      start.className = "primary btn-s";
      headingRow.append(start);
    }
    section.append(headingRow);

    if (!work.projects.length) {
      const empty = el("div", { class: "empty" });
      if (work.project_allowance.allowed) {
        empty.append(dropStarter());
        const startWithout = startButton(t("Start without footage"));
        startWithout.className = "secondary btn-s";
        empty.append(startWithout);
      } else {
        empty.append(el("p", { text: t("A project keeps your footage, references and results together.") }));
        empty.append(el("p", { text: work.project_allowance.guidance || t("This allowance has no room for a project.") }));
      }
      section.append(empty);
    } else {
      const list = el("ul", { class: "project-list" });
      for (const project of work.projects) list.append(projectCard(project));
      section.append(list);
    }
    body.append(section, el("details", { class: "work-allowance" },
      el("summary", { text: bi("Project and export allowance", "Jatah proyek dan ekspor") }), allowances));
    body.hidden = false;
  }

  async function beginDelete(project, button) {
    trigger = button;
    button.disabled = true;
    clearStatus(dialogStatus);
    try {
      const preview = await api("/api/work/" + project.id + "/delete-preview", { method: "POST", body: {} });
      pending = { project, preview };
      dialogSubject.textContent = t("Project started ") + formatDate(project.created_at);
      dialogConsequence.textContent = preview.message;
      dialog.showModal();
    } catch (error) {
      const message = (error.payload && error.payload.message) || t("The deletion preview could not be prepared.");
      setStatus(status, message, "error");
      button.disabled = false;
    }
  }

  dialogForm.addEventListener("submit", async (event) => {
    if (!pending || !event.submitter || event.submitter.value !== "confirm") return;
    event.preventDefault();
    confirmButton.disabled = true;
    setStatus(dialogStatus, t("Deleting…"), "muted");
    try {
      await api("/api/work/" + pending.preview.project_id + "/delete", {
        method: "POST",
        body: { contents: pending.preview.contents, token: pending.preview.token }
      });
      dialog.close("deleted");
      pending = null;
      await load(t("Project deleted. Your account render usage is unchanged."));
    } catch (error) {
      const message = (error.payload && error.payload.message) || t("The project could not be deleted.");
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(dialogStatus, message + guidance, "error");
    } finally {
      confirmButton.disabled = false;
    }
  });

  dialog.addEventListener("close", () => {
    pending = null;
    if (trigger) { trigger.disabled = false; trigger.focus(); trigger = null; }
  });

  load();
}

/* ----------------------------------------------------------------- project */
function notifyReview(source, pending = false) {
  document.dispatchEvent(new CustomEvent("project-review-change", { detail: { source, pending } }));
}

const WORKSPACE_ICONS = {
  new: "M12 5v14M5 12h14",
  videos: "M3 5h18v14H3zM10 9l5 3-5 3z",
  styles: "m12 3 9 5-9 5-9-5Zm-9 9 9 5 9-5M3 16l9 5 9-5",
  transcript: "M4 6h16M4 12h16M4 18h10",
  media: "M3 4h18v16H3zM3 17l6-6 4 4 3-3 5 5M16 8h.01",
  text: "M4 6h16M12 6v13M9 19h6M4 6v3m16-3v3",
  captions: "M3 5h18v14H3zM7 10h4m3 0h3M7 14h10",
  properties: "M4 6h8m4 0h4M4 12h3m4 0h9M4 18h11m4 0h1M14 4v4m-5 2v4m8 2v4",
  audio: "M9 18V5l11-2v12M9 18c0 1.1-1.3 2-3 2s-3-.9-3-2 1.3-2 3-2 3 .9 3 2Zm11-3c0 1.1-1.3 2-3 2s-3-.9-3-2 1.3-2 3-2 3 .9 3 2Z",
  theme: "M20 15a8 8 0 0 1-11-11A8 8 0 1 0 20 15Z",
  more: "M5 12h.01M12 12h.01M19 12h.01",
  export: "M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5",
  notes: "M21 11.5a8 8 0 0 1-8 8h-2l-6 2v-5a8 8 0 1 1 16-5ZM8 11h8m-8 4h5",
  close: "m6 6 12 12M18 6 6 18"
};

const SOUND_LABELS = {
  "whoosh-in": () => bi("Whoosh in", "Sapuan masuk"),
  pop: () => "Pop",
  zoom: () => "Zoom",
  hit: () => bi("Hit", "Ketukan"),
  impact: () => bi("Impact", "Dentuman"),
  "whoosh-out": () => bi("Whoosh out", "Sapuan keluar")
};

function drawWorkspaceOptions(kind, settings) {
  const { apply, time, caption, looks, cues, music, hasEffects, previewSound } = settings;
  const status = el("p", { class: "workspace-option-status status", role: "status" });
  const form = el("form", { class: "workspace-options", "data-options-kind": kind });
  const action = (text, callback, type = "button") => {
    const button = el("button", { type, text, class: type === "submit" ? "" : "secondary" });
    if (callback) button.addEventListener("click", callback);
    return button;
  };
  async function commit(option, values) {
    const controls = [...form.elements].filter(control => !control.disabled);
    controls.forEach(control => { control.disabled = true; });
    setStatus(status, bi("Queuing changes…", "Mengantre perubahan…"), "muted");
    try {
      await apply(option, values);
      setStatus(status, bi("Changes queued", "Perubahan masuk antrean"), "ok");
    } catch (error) {
      setStatus(status, error.message, "error");
    } finally {
      controls.forEach(control => { control.disabled = false; });
    }
  }
  function field(label, input, unit) {
    return el("label", { class: "workspace-option-field" }, el("span", { text: label }),
      unit ? el("span", { class: "workspace-number" }, input,
        el("span", { class: "workspace-unit", text: unit })) : input);
  }
  function pair(...fields) {
    return el("div", { class: "workspace-option-pair" }, ...fields);
  }
  function tiles(entries, selected, changed) {
    const choices = entries.map(([key, title]) => {
      const radio = el("input", { type: "radio", name: "look", value: key });
      radio.checked = key === selected;
      radio.addEventListener("change", () => changed?.(key));
      return el("label", { class: "workspace-look", "data-look": key },
        radio, el("span", { class: "workspace-look-preview", "aria-hidden": "true" },
          el("span", { class: "workspace-look-sample", text: "Aa" })),
        el("span", { text: title }));
    });
    return el("fieldset", { class: "workspace-look-set" },
      el("legend", { text: bi("Style", "Gaya") }), el("div", { class: "workspace-look-grid" }, ...choices));
  }
  function number(name, value, min, max, step) {
    const input = el("input", { name, type: "number", min, max, step, required: true });
    const bounded = Math.min(max, Math.max(min, value));
    input.value = step === 1 ? Math.round(bounded) : bounded.toFixed(1);
    return input;
  }
  function color(name, value) {
    return el("input", { name, type: "color", value: /^#[0-9a-f]{6}$/i.test(value || "") ? value : "#ffffff" });
  }
  let submit;
  if (kind === "captions") {
    const size = number("size_pct", caption.size_pct ?? 6, 2, 12, 0.1);
    const position = number("y_pct", caption.y_pct ?? 70, 15, 85, 0.1);
    const words = number("words_per_caption", caption.words_per_caption ?? 3, 1, 12, 1);
    const ink = color("color", caption.color);
    const highlight = color("highlight_color", caption.highlight_color || caption.color);
    const names = { plain: bi("Plain", "Polos"), bold: bi("Bold", "Tebal"),
      karaoke: "Karaoke", minimal: "Minimal" };
    const selected = caption.present === false ? "hidden" : caption.style;
    const choices = [["current", bi("Current", "Saat ini")], ...Object.keys(looks).map(key => [key, names[key] || key]),
      ["hidden", bi("Off", "Mati")]];
    form.append(tiles(choices, choices.some(([key]) => key === selected) ? selected : "current", key => {
        const look = looks[key];
        if (!look) return;
        size.value = look.size_pct ?? size.value;
        words.value = look.words_per_caption ?? words.value;
        ink.value = look.color ?? "#ffffff";
        highlight.value = look.highlight_color ?? ink.value;
      }),
      pair(field(bi("Size", "Ukuran"), size, "%"), field(bi("From top", "Dari atas"), position, "%")),
      field(bi("Words at a time", "Kata per caption"), words),
      pair(field(bi("Color", "Warna"), ink), field(bi("Highlight", "Sorotan"), highlight)));
    submit = data => {
      const look = data.get("look");
      const values = { size_pct: size.valueAsNumber, y_pct: position.valueAsNumber,
        words_per_caption: words.valueAsNumber, color: ink.value, highlight_color: highlight.value };
      if (look !== "current" && look !== "hidden") values.look = look;
      return commit("editor_captions", look === "hidden" ? { present: false } : values);
    };
    form.append(action(bi("Apply captions", "Terapkan caption"), null, "submit"));
  } else if (kind === "audio") {
    const sounds = el("select", {}, ...cues.map(cue => {
      return el("option", { value: cue, text: SOUND_LABELS[cue]?.() || cue });
    }));
    form.append(el("h3", { text: bi("Background music", "Musik latar") }),
      action(music ? bi("Turn off music", "Matikan musik") : bi("Turn on music", "Nyalakan musik"),
        () => commit(music ? "music_off" : "music_on", {})),
      el("h3", { class: "workspace-option-divider", text: bi("Sound effects", "Efek suara") }),
      field(bi("Choose a sound", "Pilih suara"), sounds));
    if (previewSound) form.append(action(bi("Listen", "Dengarkan"), async () => {
      try { await previewSound(sounds.value); clearStatus(status); }
      catch (error) { setStatus(status, bi("This sample could not be played.", "Sampel suara ini gagal diputar."), "error"); }
    }));
    form.append(action(bi("Add at playhead", "Tambahkan di playhead"), null, "submit"));
    if (hasEffects) {
      const clear = action(bi("Clear sound effects", "Hapus semua efek suara"), () => commit("sfx_off", {}));
      clear.className = "danger";
      form.append(clear);
    }
    submit = () => commit("editor_sound", { cue: sounds.value, time: time() });
  } else {
    const content = el("textarea", { name: "text", rows: 2, maxlength: 120, required: true,
      placeholder: bi("Enter text…", "Tulis teks untuk video…") });
    const size = number("size_pct", 7, 2, 16, 0.1);
    const position = number("y_pct", 40, 10, 90, 1);
    const duration = number("duration", 3, 0.5, 15, 0.1);
    form.append(tiles([["plain", bi("Plain", "Polos")], ["outline", bi("Outline", "Garis tepi")],
      ["box", bi("Box", "Kotak")], ["block", bi("Block", "Balok")]], "outline"),
      field(bi("Text", "Teks"), content), field(bi("Duration", "Durasi"), duration, bi("sec", "dtk")),
      pair(field(bi("Size", "Ukuran"), size, "%"), field(bi("From top", "Dari atas"), position, "%")),
      action(bi("Add at playhead", "Tambahkan di playhead"), null, "submit"));
    submit = data => commit("editor_text", { text: content.value.trim(), look: data.get("look"), time: time(),
      duration: duration.valueAsNumber, size_pct: size.valueAsNumber, y_pct: position.valueAsNumber });
  }
  form.addEventListener("submit", event => { event.preventDefault(); submit(new FormData(form)); });
  form.append(status);
  return form;
}

function startProject() {
  const status = document.getElementById("project-status");
  const body = document.getElementById("project-body");
  const shell = document.getElementById("workspace-shell");
  const workspace = document.getElementById("workspace");
  const projectId = window.location.pathname.split("/")[2];
  const context = document.getElementById("workspace-context");
  const contextSize = document.getElementById("workspace-side-size");
  const closeContext = document.getElementById("workspace-close");
  const feedback = document.getElementById("workspace-feedback");
  const exportButton = document.querySelector(".workspace-export");
  const modes = [...document.querySelectorAll("[data-workspace-mode]")];
  const tools = [...document.querySelectorAll("[data-workspace-tool]")];
  const assetTools = [...document.querySelectorAll("[data-workspace-asset]")];
  const propertiesTool = assetTools.find(button => button.dataset.workspaceAsset === "properties");
  const views = document.querySelectorAll("[data-workspace-view]");
  const actions = document.querySelectorAll("[data-workspace-action]");
  const panels = context.querySelectorAll("[data-context]");
  const cutVideo = document.getElementById("cut-video");
  const stylingVideo = document.getElementById("styling-cut-video");
  const transcript = document.getElementById("workspace-transcript");
  const transcriptToggle = document.querySelector("[data-transcript-toggle]");
  const assetPanel = document.getElementById("workspace-assets");
  const assetTitle = document.getElementById("workspace-assets-title");
  const assetIcon = document.getElementById("workspace-assets-icon");
  const assetBody = document.getElementById("workspace-assets-body");
  const properties = document.getElementById("workspace-properties");
  const assetClose = document.getElementById("workspace-assets-close");
  const reviewCut = document.getElementById("workspace-review-cut");
  const seeEdit = document.getElementById("workspace-see-edit");
  let mode, tool, asset, returnAsset, editPlayback, setup, referencesStarted = false;
  let pickedStage = false, setupReady = false, hasCut = false, cutApproved = false;
  let hasEdit = false, editCurrent = false, editApproved = false, stylingBusy = false, editConfirmed = false;
  let assets = {};

  for (const slot of shell.querySelectorAll("[data-workspace-icon]")) {
    slot.append(svgIcon(WORKSPACE_ICONS[slot.dataset.workspaceIcon], 18));
  }
  wireNewProject();

  function setContextWidth(width) {
    const size = Math.max(264, Math.min(440, Math.round(width)));
    workspace.style.setProperty("--workspace-side-width", size + "px");
    contextSize.setAttribute("aria-valuenow", String(size));
    try { localStorage.setItem("kembar-workspace-side-width", size); } catch (error) { /* optional setting */ }
  }
  try {
    const stored = Number(localStorage.getItem("kembar-workspace-side-width"));
    if (stored > 0) setContextWidth(stored);
  } catch (error) { /* optional setting */ }
  contextSize.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    event.preventDefault();
    contextSize.setPointerCapture(event.pointerId);
  });
  contextSize.addEventListener("pointermove", event => {
    if (contextSize.hasPointerCapture(event.pointerId)) {
      setContextWidth(context.getBoundingClientRect().right - event.clientX);
    }
  });
  contextSize.addEventListener("keydown", event => {
    if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    setContextWidth(context.clientWidth + (event.key === "ArrowLeft" ? 16 : -16));
  });

  function showTool(next) {
    tool = next;
    context.hidden = !tool;
    workspace.classList.toggle("has-context", !!tool);
    for (const button of tools) {
      button.setAttribute("aria-expanded", String(button.dataset.workspaceTool === tool));
    }
    feedback.setAttribute("aria-expanded", String(!!tool));
    closeContext.hidden = tool === "styling";
    for (const panel of panels) panel.hidden = panel.dataset.context !== tool;
    document.getElementById("cut-history").open = tool === "drafts" && mode === "cut";
    document.getElementById("edit-history").open = tool === "drafts" && mode === "edit";
    if (tool === "references" && !referencesStarted) {
      referencesStarted = true;
      startReferences(style => setup.loadStyles(style.id));
    }
  }

  function drawAssets() {
    if (!asset || asset === "properties") return;
    const rows = assets[asset] || [];
    assetBody.replaceChildren();
    if (assets.options && ["captions", "audio", "text"].includes(asset)) {
      assetBody.append(drawWorkspaceOptions(asset, assets.options));
    }
    if (!rows.length) {
      if (assets.options && asset !== "media") return;
      assetBody.append(el("p", { class: "meta workspace-sidebar-empty",
        text: bi("No items in this draft", "Belum ada item di draf ini") }));
      return;
    }
    assetBody.append(el("ul", { class: "workspace-asset-list" }, ...rows.map(item => {
      const seek = el("button", { type: "button", class: "secondary" },
        el("span", { class: "workspace-asset-time", text: editorClock(item.start) }),
        el("span", { class: "workspace-asset-label", text: item.label }));
      seek.addEventListener("click", () => item.open ? item.open() : (editPlayback.currentTime = item.start));
      return el("li", {}, seek);
    })));
  }

  function showAssets(next) {
    assets.options?.stopSample?.();
    asset = next;
    assetPanel.hidden = !asset;
    properties.hidden = asset !== "properties";
    assetBody.hidden = asset === "properties";
    workspace.classList.toggle("has-assets", !!asset);
    for (const button of assetTools) {
      const expanded = button.dataset.workspaceAsset === asset;
      button.setAttribute("aria-expanded", String(expanded));
      if (expanded) {
        assetTitle.textContent = button.textContent.trim();
        assetIcon.replaceChildren(svgIcon(WORKSPACE_ICONS[asset], 17));
      }
    }
    drawAssets();
  }

  function defaultTool(next) {
    if (next === "styling") return "styling";
    return window.matchMedia("(min-width: 841px)").matches && (next === "cut" || next === "edit") ? "notes" : null;
  }

  function showMode(next) {
    const changed = mode !== next;
    const previous = mode === "cut" ? cutVideo : mode === "edit" ? editPlayback?.player : null;
    if (changed) previous?.pause();
    if (changed && mode === "styling") stylingVideo.pause();
    if (changed && status.dataset.kind === "ok") clearStatus(status);
    mode = next;
    shell.dataset.mode = workspace.dataset.mode = mode;
    for (const view of views) view.hidden = view.dataset.workspaceView !== mode;
    for (const action of actions) action.hidden = action.dataset.workspaceAction !== mode;
    for (const button of modes) {
      const active = button.dataset.workspaceMode === mode;
      button.setAttribute("aria-pressed", String(active));
      if (active) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
    }
    for (const section of context.querySelectorAll("[data-workspace-for]")) {
      section.hidden = section.dataset.workspaceFor !== mode;
    }
    const review = mode === "cut" || mode === "edit";
    feedback.hidden = !review;
    transcriptToggle.hidden = mode !== "cut";
    exportButton.hidden = mode !== "edit";
    for (const button of assetTools) button.hidden = button !== propertiesTool && mode !== "edit";
    for (const button of tools) {
      if (["notes", "drafts"].includes(button.dataset.workspaceTool)) button.hidden = !review;
    }
    if (mode !== "edit") showAssets(null);
    if (mode === "styling" && cutVideo.src && stylingVideo.src !== cutVideo.src) stylingVideo.src = cutVideo.src;
    if (changed) showTool(defaultTool(mode));
  }

  function syncStages() {
    const stageState = {
      setup: { available: true, done: setupReady },
      cut: { available: setupReady || hasCut, done: cutApproved },
      styling: { available: cutApproved || stylingBusy || editCurrent, done: editCurrent },
      edit: { available: hasEdit, done: editApproved }
    };
    for (const [index, button] of modes.entries()) {
      const stage = stageState[button.dataset.workspaceMode];
      button.disabled = !stage.available;
      button.classList.toggle("is-complete", stage.done);
      button.querySelector(".stage-number").textContent = stage.done ? "✓" : index + 1;
    }
    propertiesTool.disabled = !stageState.edit.available;
    document.querySelector('[data-workspace-action="cut"]').hidden = mode !== "cut" || !hasCut;
    document.querySelector('[data-workspace-action="edit"]').hidden = mode !== "edit" || !hasEdit;
    reviewCut.hidden = !setupReady;
    seeEdit.hidden = !editCurrent || stylingBusy;
  }

  function setSetup(view) {
    const ready = view.has_source && !!view.style;
    const justFinished = !setupReady && ready && mode === "setup";
    setupReady = ready;
    document.getElementById("workspace-source-ready").hidden = !view.has_source;
    document.getElementById("workspace-style-ready").hidden = !view.style;
    if (!mode || !ready) {
      hasEdit = !!view.edit_revision;
      stylingBusy = view.stage === "styling";
      showMode(ready ? stylingBusy ? "styling" : view.stage === "edit_review" && hasEdit ? "edit" : "cut" : "setup");
    }
    if (justFinished && tool === "references") showTool(null);
    syncStages();
  }

  function openStage(next) {
    const button = modes.find(item => item.dataset.workspaceMode === next);
    if (button.disabled) return;
    if (next !== "styling") returnAsset = null;
    pickedStage = true;
    showMode(next);
  }

  for (const button of modes) button.addEventListener("click", () => openStage(button.dataset.workspaceMode));
  reviewCut.addEventListener("click", () => openStage("cut"));
  seeEdit.addEventListener("click", () => openStage("edit"));
  document.getElementById("cut-continue").addEventListener("click", () => {
    openStage("styling");
    modes.find(button => button.dataset.workspaceMode === "styling").focus();
  });
  transcriptToggle.addEventListener("click", () => {
    transcript.hidden = !transcript.hidden;
    transcriptToggle.setAttribute("aria-expanded", String(!transcript.hidden));
  });
  feedback.addEventListener("click", () => showTool(tool ? null : "notes"));
  for (const button of tools) {
    button.addEventListener("click", () => {
      const next = button.dataset.workspaceTool;
      showTool(next === tool && !context.contains(button) ? (mode === "styling" ? "styling" : null) : next);
      if (tool && window.matchMedia("(max-width: 840px)").matches) closeContext.focus({ preventScroll: true });
    });
  }
  for (const button of assetTools) {
    button.addEventListener("click", () => {
      const next = button.dataset.workspaceAsset;
      if (next === "properties" && mode !== "edit") openStage("edit");
      showAssets(next === asset ? null : next);
      if (asset && window.matchMedia("(max-width: 840px)").matches) assetClose.focus({ preventScroll: true });
    });
  }
  function closeTool() {
    const trigger = tools.find(button => button.dataset.workspaceTool === tool && !context.contains(button));
    showTool(mode === "styling" ? "styling" : null);
    (trigger || feedback).focus({ preventScroll: true });
  }
  function closeAssets() {
    const trigger = assetTools.find(button => button.dataset.workspaceAsset === asset);
    showAssets(null);
    trigger?.focus({ preventScroll: true });
  }
  closeContext.addEventListener("click", closeTool);
  context.addEventListener("keydown", event => {
    if (event.key === "Escape" && !event.defaultPrevented) closeTool();
  });
  assetClose.addEventListener("click", closeAssets);
  assetPanel.addEventListener("keydown", event => {
    if (event.key === "Escape" && !event.defaultPrevented) closeAssets();
  });

  function openDeepLink() {
    const hash = window.location.hash;
    if (hash === "#master-panel" && hasEdit) { openStage("edit"); showTool("export"); }
    if (["#edit-timeline", "#edit-panel", "#edit-history", "#edit-conversation"].includes(hash)) openStage("edit");
    if (hash === "#cut-panel" || hash === "#cut-history") openStage("cut");
    if (hash.endsWith("-history") && (mode === "cut" || mode === "edit")) showTool("drafts");
    if ((hash === "#edit-conversation" || hash === "#notes-panel") && (mode === "cut" || mode === "edit")) showTool("notes");
  }

  async function load() {
    body.hidden = true;
    setStatus(status, t("Loading this project…"), "muted");
    try {
      const project = await api("/api/work/" + encodeURIComponent(projectId));
      document.getElementById("project-title").textContent = bi("Project · ", "Proyek · ") + formatDate(project.created_at);
      document.getElementById("project-started").textContent = formatDate(project.created_at);
      document.getElementById("project-stage").textContent = stageLabel(project.stage);
      document.getElementById("project-source").textContent = project.has_source ? t("Attached") : t("Not attached yet");
      body.hidden = false;
      clearStatus(status);
      setSetup(project);
      workspace.hidden = false;
      document.getElementById("workspace-tools").hidden = false;
      exportButton.disabled = false;
      setup = startSetup(projectId, project, setSetup);
      startCutReview("/api/work/" + encodeURIComponent(projectId) + "/cut", result => {
        hasCut = !!result.review;
        cutApproved = !!result.review?.approval;
        syncStages();
        if (!pickedStage && mode === "cut" && cutApproved && !hasEdit) showMode("styling");
        if (mode === "styling" && hasCut && stylingVideo.src !== cutVideo.src) stylingVideo.src = cutVideo.src;
      });
      editPlayback = startEditReview("/api/work/" + encodeURIComponent(projectId) + "/edit", () => showAssets("properties"),
        data => {
          const wasBusy = stylingBusy;
          const wasCurrent = editCurrent;
          hasEdit = !!data.review;
          editCurrent = hasEdit && !data.review.stale;
          editApproved = editCurrent && !!data.approval_usable;
          stylingBusy = ["queued", "running", "stills_ready"].includes(data.state);
          if (data.state === "stills_ready") stylingVideo.pause();
          syncStages();
          if (mode === "styling" && (wasBusy || !wasCurrent) && !stylingBusy && editCurrent && data.state !== "failed") {
            showMode("edit");
            if (returnAsset) showAssets(returnAsset);
            returnAsset = null;
          }
          if (!editConfirmed) { editConfirmed = true; openDeepLink(); }
        }, data => { assets.options?.stopSample?.(); assets = data; drawAssets(); },
        () => {
          returnAsset = asset;
          openStage("styling");
        });
      startMaster("/api/work/" + encodeURIComponent(projectId) + "/master");
      wireNotes(projectId, () => mode, { cut: cutVideo, edit: editPlayback }, openStage);
      openDeepLink();
      window.addEventListener("hashchange", openDeepLink);
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      showInlineFailure(status, (error.payload && error.payload.message) || t("This project could not be loaded."), () => load());
    }
  }

  load();
}

function startSetup(projectId, project, setSetup) {
  const panel = document.getElementById("setup-panel");
  const styleFact = document.getElementById("project-style");
  const startedFact = document.getElementById("project-started");
  const stageFact = document.getElementById("project-stage");
  const sourceFact = document.getElementById("project-source");
  const sourceForm = document.getElementById("source-form");
  const sourceFile = document.getElementById("source-file");
  const sourceUpload = document.getElementById("source-upload");
  const sourceProgress = document.getElementById("source-progress");
  const sourceStatus = document.getElementById("source-status");
  const styleForm = document.getElementById("style-form");
  const styleChoice = document.getElementById("style-choice");
  const styleLibrary = document.getElementById("workspace-style-library");
  const styleInstructions = document.getElementById("style-instructions");
  const stylePin = document.getElementById("style-pin");
  const styleStatus = document.getElementById("style-status");
  const pageStatus = document.getElementById("project-status");
  const endpoint = "/api/work/" + encodeURIComponent(projectId);
  let styles = [];
  let uploading = false;
  let pinning = false;

  function drawStyle(style) {
    styleFact.textContent = style ? style.id + " · v" + style.version : t("Not pinned");
  }

  function drawVisibility(view) {
    panel.hidden = false;
    sourceForm.hidden = !!view.has_source;
    styleForm.hidden = !view.has_source || !!view.style;
  }

  function draw(view) {
    startedFact.textContent = formatDate(view.created_at);
    stageFact.textContent = stageLabel(view.stage);
    sourceFact.textContent = view.has_source ? t("Attached") : t("Not attached yet");
    drawStyle(view.style || null);
    drawVisibility(view);
    setSetup(view);
  }

  async function reloadFacts() {
    const view = await api(endpoint);
    draw(view);
    return view;
  }

  async function loadStyles(preferred = styleChoice.value) {
    styleChoice.disabled = true;
    styleChoice.hidden = false;
    styleLibrary.hidden = true;
    stylePin.disabled = true;
    styleChoice.replaceChildren(el("option", { value: "", text: t("Loading approved styles…") }));
    try {
      const catalog = await api("/api/styles");
      styles = (catalog && catalog.styles) || [];
      styleChoice.replaceChildren();
      if (!styles.length) {
        styleChoice.append(el("option", { value: "", text: t("No approved styles available") }));
        setStatus(styleStatus, t("No approved styles are available on this account yet. Add a built-in style from References, or review and approve a style from your references, before one can be pinned."), "muted");
        return;
      }
      for (const style of styles) {
        styleChoice.append(el("option", { value: style.id, text: style.name }));
      }
      if (styles.some(style => style.id === preferred)) styleChoice.value = preferred;
      styleLibrary.replaceChildren(...styles.map(style => {
        const radio = el("input", { type: "radio", name: "workspace-style", value: style.id });
        radio.checked = style.id === styleChoice.value;
        radio.addEventListener("change", () => { if (radio.checked) styleChoice.value = style.id; });
        return el("label", { class: "workspace-style-card" }, radio,
          el("span", {}, el("strong", { text: style.name })));
      }));
      styleChoice.hidden = true;
      styleLibrary.hidden = false;
      styleChoice.disabled = false;
      stylePin.disabled = false;
      clearStatus(styleStatus);
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      styles = [];
      styleChoice.replaceChildren(el("option", { value: "", text: t("Styles could not be loaded") }));
      setStatus(styleStatus, (error.payload && error.payload.message) || t("The style list could not be loaded. Reload this page to try again."), "error");
    }
  }

  sourceForm.addEventListener("submit", (event) => {
    event.preventDefault();
    if (uploading) return;
    const file = sourceFile.files && sourceFile.files[0];
    if (!file) {
      setStatus(sourceStatus, t("Choose one footage file first."), "error");
      sourceFile.focus();
      return;
    }
    uploading = true;
    sourceUpload.disabled = true;
    sourceProgress.hidden = false;
    sourceProgress.value = 0;
    setStatus(sourceStatus, bi("Uploading " + (file.name || "footage") + " (" + formatSize(file.size) + ")…",
      "Mengunggah " + (file.name || "rekaman") + " (" + formatSize(file.size) + ")…"), "muted");
    const xhr = new XMLHttpRequest();
    xhr.open("POST", endpoint + "/source");
    xhr.upload.onprogress = (progress) => {
      if (!progress.lengthComputable) return;
      sourceProgress.value = Math.round((progress.loaded / progress.total) * 100);
    };
    xhr.onload = async () => {
      uploading = false;
      sourceUpload.disabled = false;
      sourceProgress.hidden = true;
      let payload = null;
      try { payload = JSON.parse(xhr.responseText); } catch (error) { payload = null; }
      localizePayload(payload);
      if (xhr.status >= 200 && xhr.status < 300) {
        sourceForm.hidden = true;
        notifyReview("setup");
        try {
          const view = await reloadFacts();
          setStatus(pageStatus, view.style
            ? t("Footage attached. Generate the initial cut when you are ready.")
            : t("Footage attached. Pin a style to start the cut."), "ok");
        } catch (error) {
          if (error.status === 401) { toSignIn(); return; }
          setStatus(pageStatus, t("Footage attached. Reload this page to see the current state."), "muted");
        }
        return;
      }
      if (xhr.status === 401) { toSignIn(); return; }
      const message = (payload && payload.message) || t("The footage could not be uploaded.");
      const guidance = payload && payload.guidance ? " " + payload.guidance : "";
      setStatus(sourceStatus, message + guidance, "error");
    };
    xhr.onerror = () => {
      uploading = false;
      sourceUpload.disabled = false;
      sourceProgress.hidden = true;
      setStatus(sourceStatus, t("The footage could not be uploaded. Check your connection and try again."), "error");
    };
    xhr.send(file);
  });

  styleForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (pinning) return;
    const chosen = styles.find((style) => style.id === styleChoice.value);
    if (!chosen) {
      setStatus(styleStatus, t("Choose an approved style first."), "error");
      styleChoice.focus();
      return;
    }
    pinning = true;
    stylePin.disabled = true;
    setStatus(styleStatus, bi("Pinning " + chosen.name + "…", "Memin " + chosen.name + "…"), "muted");
    const body = { style_id: chosen.id, version: chosen.version };
    const instructions = styleInstructions.value.trim();
    if (instructions) body.instructions = instructions;
    try {
      const result = await api(endpoint + "/style", { method: "POST", body });
      if (result.project) draw(result.project);
      else styleForm.hidden = true;
      notifyReview("setup");
      setStatus(pageStatus, bi("Style pinned: " + chosen.name + " (v" + chosen.version + ").",
        "Style dipin: " + chosen.name + " (v" + chosen.version + ")."), "ok");
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      const message = (error.payload && error.payload.message) || t("The style could not be pinned.");
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(styleStatus, message + guidance, "error");
    } finally {
      pinning = false;
      stylePin.disabled = false;
    }
  });

  drawStyle(project.style || null);
  drawVisibility(project);
  if (!project.style) loadStyles();
  return { loadStyles };
}

function editorClock(seconds) {
  const whole = Math.max(0, Math.floor(seconds));
  return Math.floor(whole / 60) + ":" + String(whole % 60).padStart(2, "0");
}

function cutSegments(lengths, duration) {
  let offset = 0;
  return (lengths || []).map(length => {
    const start = Math.min(offset, duration);
    offset += length;
    return { start, end: Math.min(offset, duration) };
  }).filter(part => part.end > part.start);
}

class EditorPlayback extends EventTarget {
  constructor(player) {
    super();
    this.forward = event => this.dispatchEvent(new Event(event.type));
    this.events = ["loadedmetadata", "durationchange", "timeupdate", "play", "pause", "ended", "volumechange", "ratechange"];
    this.use(player);
  }
  use(player) {
    for (const name of this.events) this.player?.removeEventListener(name, this.forward);
    this.player = player;
    for (const name of this.events) player.addEventListener(name, this.forward);
    this.dispatchEvent(new Event("timeupdate"));
  }
  get currentTime() { return this.player.currentTime; }
  set currentTime(time) { this.player.currentTime = time; }
  get duration() { return this.player.duration; }
}

function wireTransport(container, currentPlayer, eventSource, fullscreenTarget) {
  const play = el("button", { type: "button", class: "secondary workspace-icon-button" });
  const time = el("output", { class: "workspace-clock" });
  const back = el("button", { type: "button", class: "secondary", text: "−5s",
    "aria-label": bi("Back five seconds", "Mundur lima detik") });
  const forward = el("button", { type: "button", class: "secondary", text: "+5s",
    "aria-label": bi("Forward five seconds", "Maju lima detik") });
  const rates = [0.5, 1, 1.25, 1.5, 2];
  const speed = el("select", { "aria-label": bi("Playback speed", "Kecepatan putar") },
    ...rates.map(rate => el("option", { value: rate, text: rate + "×" })));
  const sound = el("button", { type: "button", class: "secondary" });
  const full = el("button", { type: "button", class: "secondary",
    text: bi("Full screen", "Layar penuh") });
  const left = el("div", { class: "workspace-transport-group" }, play, back, forward, time);
  const right = el("div", { class: "workspace-transport-group" }, speed, sound, full);
  container.append(left, right);
  function draw() {
    const player = currentPlayer();
    const ready = Number.isFinite(player.duration) && player.duration > 0;
    const label = player.paused ? bi("Play", "Putar") : bi("Pause", "Jeda");
    const mark = player.paused ? "M8 5l12 7-12 7z" : "M9 5v14m6-14v14";
    if (play.getAttribute("aria-label") !== label) {
      play.setAttribute("aria-label", label);
      play.title = label;
      play.replaceChildren(svgIcon(mark, 16));
    }
    time.textContent = editorClock(player.currentTime) + " / " + (ready ? editorClock(player.duration) : "0:00");
    sound.textContent = player.muted ? bi("Unmute", "Nyalakan suara") : bi("Mute", "Bisukan");
    sound.setAttribute("aria-pressed", String(player.muted));
    speed.value = player.playbackRate || 1;
    for (const control of [play, back, forward, speed, sound, full]) control.disabled = !ready;
    full.hidden = typeof fullscreenTarget.requestFullscreen !== "function";
  }
  async function toggle() {
    const player = currentPlayer();
    if (play.disabled) return;
    if (!player.paused) { player.pause(); return; }
    if (player.currentTime >= player.duration) player.currentTime = 0;
    await player.play().catch(() => {});
  }
  function step(seconds) {
    const player = currentPlayer();
    player.currentTime = Math.max(0, Math.min(player.duration, player.currentTime + seconds));
  }
  play.addEventListener("click", toggle);
  back.addEventListener("click", () => step(-5));
  forward.addEventListener("click", () => step(5));
  speed.addEventListener("change", () => { currentPlayer().playbackRate = Number(speed.value); });
  sound.addEventListener("click", () => { const player = currentPlayer(); player.muted = !player.muted; draw(); });
  full.addEventListener("click", () => fullscreenTarget.requestFullscreen().catch(() => {}));
  fullscreenTarget.addEventListener("click", event => {
    if (event.target.tagName === "VIDEO") toggle();
  });
  for (const name of ["timeupdate", "durationchange", "play", "pause", "ended", "volumechange", "ratechange"]) {
    eventSource.addEventListener(name, draw);
  }
  container.hidden = false;
  draw();
  return left;
}

function drawEditorTimeline(node, video, duration, lanes, editor) {
  node.replaceChildren();
  node.hidden = !duration;
  if (node.updateClock) video.removeEventListener("timeupdate", node.updateClock);
  if (!duration) return;
  const time = el("output", { class: "timeline-time" });
  node.append(el("div", { class: "timeline-header" },
    el("h3", { text: bi("Timeline", "Linimasa") }), editor?.toolbar, time));
  if (editor?.active) {
    node.append(el("p", { class: "timeline-help meta",
      text: bi("Drag an overlay to move it. Drag either edge to trim.",
        "Geser overlay untuk memindahkannya. Tarik tepi kiri atau kanan untuk mengubah durasinya.") }));
  }
  const rail = el("input", { type: "range", min: 0, max: duration, step: 0.01, value: 0,
    "aria-label": bi("Seek through the video", "Geser posisi pemutaran") });
  function showTime() {
    const current = Math.min(duration, video.currentTime || 0);
    rail.value = current;
    time.textContent = editorClock(current) + " / " + editorClock(duration);
    node.style.setProperty("--playhead", 100 * current / duration + "%");
  }
  node.updateClock = showTime;
  video.addEventListener("timeupdate", showTime);
  showTime();
  rail.addEventListener("input", () => { video.currentTime = Number(rail.value); });
  const ruler = el("div", { class: "timeline-ruler", "aria-hidden": "true" });
  const tickCount = Math.min(4, Math.max(1, Math.floor(duration)));
  for (let i = 0; i <= tickCount; i += 1) {
    ruler.append(el("span", { text: editorClock(duration * i / tickCount) }));
  }
  const grid = editor ? el("div", { class: "studio-tracks" }) : node;
  if (editor) node.append(el("div", { class: "studio-timeline-scroll" }, grid));
  grid.append(el("div", { class: "timeline-row" }, el("span", { class: "timeline-label",
    text: bi("Playback", "Pemutaran") }), el("div", {}, ruler, rail)));
  for (const [name, segments, lane] of lanes) {
    if (!segments.length) continue;
    const track = el("div", { class: "timeline-track", "data-lane": lane });
    for (const segment of segments) {
      const label = segment.kind?.replaceAll("_", " ") || name;
      const button = el("button", { type: "button", class: "timeline-segment", tabindex: segment.box || segment.clip ? 0 : -1,
        "aria-label": label + " · " + editorClock(segment.start), title: label + " · " + editorClock(segment.start) });
      paintTimelineSegment(button, segment, duration);
      if (segment.box && editor) {
        editor.bind(button, track, segment, label);
      } else if (segment.clip && editor) {
        editor.bindClip(button, track, segment, label);
      } else {
        button.addEventListener("click", () => { video.currentTime = segment.start; });
        if (editor && segment.kind) button.append(el("span", { class: "timeline-clip-name", text: label }));
      }
      track.append(button);
    }
    track.append(el("span", { class: "timeline-playhead", "aria-hidden": "true" }));
    grid.append(el("div", { class: "timeline-row" }, el("span", { class: "timeline-label", text: name }), track));
  }
}

function paintTimelineSegment(button, { start, end }, duration) {
  button.style.left = 100 * start / duration + "%";
  button.style.width = 100 * (end - start) / duration + "%";
}

function draftComparison(endpoint, panel, stage, pauseMain) {
  const select = el("select", { "aria-label": bi("Previous draft", "Draf sebelumnya") });
  const status = el("p", { class: "meta", role: "status" });
  const older = el("button", { type: "button", class: "secondary",
    text: bi("Load older drafts", "Muat draf lebih lama"), hidden: true });
  const toggle = el("button", { type: "button", class: "secondary", hidden: true,
    text: bi("Compare", "Bandingkan"), "aria-expanded": "false", "aria-controls": stage.id });
  const watch = el("button", { type: "button", class: "secondary", text: bi("Watch draft", "Tonton draf") });
  const view = el("div", { class: "draft-compare" });
  const currentPlayer = el("video", { controls: true, playsinline: true, preload: "metadata",
    "aria-label": bi("Current draft", "Draf saat ini") });
  const previousPlayer = el("video", { muted: true, playsinline: true, preload: "metadata",
    "aria-label": bi("Previous draft", "Draf sebelumnya") });
  previousPlayer.muted = true;
  view.append(el("div", {}, el("p", { text: bi("Current draft", "Draf saat ini") }), currentPlayer),
    el("div", {}, el("p", { text: bi("Previous draft", "Draf sebelumnya") }), previousPlayer));
  stage.append(watch, view);
  panel.append(status, select, toggle, older);
  select.hidden = true;
  let rows = [], active = null, generation = 0;
  function compare(open) {
    stage.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = open ? bi("Watch draft", "Tonton draf") : bi("Compare", "Bandingkan");
    if (open) pauseMain();
    else { currentPlayer.pause(); previousPlayer.pause(); }
  }
  watch.addEventListener("click", () => { compare(false); toggle.focus(); });
  toggle.addEventListener("click", () => compare(stage.hidden));
  function syncTime() {
    if (stage.hidden || previousPlayer.readyState < 1) return;
    const time = Math.min(currentPlayer.currentTime, previousPlayer.duration);
    if (Math.abs(previousPlayer.currentTime - time) > 0.12) previousPlayer.currentTime = time;
  }
  function syncPlayback() {
    syncTime();
    if (stage.hidden || currentPlayer.paused || currentPlayer.currentTime >= previousPlayer.duration) {
      previousPlayer.pause();
    } else if (previousPlayer.paused) {
      previousPlayer.play().catch(() => {});
    }
  }
  for (const event of ["play", "pause", "seeking", "ended"]) currentPlayer.addEventListener(event, syncPlayback);
  currentPlayer.addEventListener("timeupdate", syncTime);
  previousPlayer.addEventListener("loadedmetadata", syncPlayback);
  function redraw() {
    const current = rows.find(row => row.current);
    const chosen = rows.find(row => !row.current && row.id === select.value);
    toggle.hidden = !current || !chosen;
    if (toggle.hidden) { compare(false); return; }
    const url = row => endpoint + "/" + row.id + "/video?playback=" + encodeURIComponent(row.playback);
    if (currentPlayer.getAttribute("src") !== url(current)) currentPlayer.src = url(current);
    if (previousPlayer.getAttribute("src") !== url(chosen)) previousPlayer.src = url(chosen);
  }
  async function load(more = false) {
    const request = ++generation;
    const previous = select.value;
    older.disabled = true;
    try {
      const cursor = more && rows.length ? "?before=" + encodeURIComponent(rows.at(-1).id) : "";
      const { drafts } = await api(endpoint + "/history" + cursor);
      if (request !== generation || !panel.open) return;
      rows = more ? [...rows, ...drafts] : drafts;
      const options = rows.filter(row => !row.current);
      select.replaceChildren(...options.map(row => el("option", { value: row.id,
        text: row.id.slice(0, 8) + " · " + editorClock(row.duration) })));
      if (options.some(row => row.id === previous)) select.value = previous;
      select.hidden = !options.length;
      older.hidden = drafts.length < 20;
      status.textContent = options.length ? "" : bi("No previous drafts yet.", "Belum ada draf sebelumnya.");
      redraw();
    } catch (error) {
      if (request === generation) status.textContent = error.message;
    } finally { if (request === generation) older.disabled = false; }
  }
  panel.addEventListener("toggle", () => {
    if (panel.open) load();
    else {
      ++generation;
      compare(false);
    }
  });
  older.addEventListener("click", () => load(true));
  select.addEventListener("change", redraw);
  for (const player of [currentPlayer, previousPlayer]) {
    player.addEventListener("error", () => {
      if (!panel.open) return;
      const retry = el("button", { type: "button", class: "secondary", text: bi("Refresh draft playback", "Muat ulang video draf") });
      retry.addEventListener("click", () => load());
      status.replaceChildren(retry);
    });
  }
  return revision => {
    if (active === revision) return;
    active = revision;
    if (panel.open) load();
  };
}

function startCutReview(endpoint, confirmStage) {
  const panel = document.getElementById("cut-panel");
  const status = document.getElementById("cut-status");
  const progressCard = document.getElementById("cut-progress");
  const progressTitle = document.getElementById("cut-progress-title");
  const progressState = document.getElementById("cut-progress-state");
  const progressElapsed = document.getElementById("cut-progress-elapsed");
  const progressSteps = [...document.querySelectorAll("#cut-progress-steps li")];
  const splicesNote = document.getElementById("cut-splices");
  const correctionWrap = document.getElementById("cut-correction-wrap");
  const notesHint = document.getElementById("cut-notes-hint");
  const start = document.getElementById("cut-start");
  const review = document.getElementById("cut-review");
  const version = document.getElementById("cut-version");
  const replacement = document.getElementById("cut-replacement");
  const video = document.getElementById("cut-video");
  wireTransport(document.getElementById("cut-transport"), () => video, video, video.parentElement);
  video.controls = false;
  video.addEventListener("loadedmetadata", () => {
    video.closest(".cut-grid").classList.toggle("cut-portrait", video.videoHeight > video.videoWidth);
  });

  const playbackError = document.getElementById("cut-playback-error");
  const refreshPlayback = document.getElementById("cut-refresh-playback");
  const transcript = document.getElementById("cut-transcript");
  const batch = document.getElementById("cut-batch");
  const clearSelection = document.getElementById("cut-unselect");
  const selectionLabel = document.getElementById("cut-selection");
  const updateHistory = draftComparison(endpoint, document.getElementById("cut-history"),
    document.getElementById("cut-compare-stage"), () => video.pause());
  const selected = new Map();
  const cutTimeline = document.getElementById("cut-timeline");
  let lastWord = null, correctionLocked = true;

  function showSelection() {
    for (const button of transcript.querySelectorAll("[data-word]")) {
      button.setAttribute("aria-pressed", String(selected.has(Number(button.dataset.word))));
      button.disabled = correctionLocked;
    }
    batch.disabled = correctionLocked || !selected.size;
    clearSelection.disabled = correctionLocked || !selected.size;
    cutTimeline.dataset.selectable = String(!correctionLocked);
    if (cutTimeline.selectionHint) cutTimeline.selectionHint.hidden = correctionLocked;
    const cuts = [...selected.values()].filter(kind => kind === "cut").length;
    const restores = selected.size - cuts;
    selectionLabel.textContent = selected.size ? bi(
      cuts + " to cut · " + restores + " to restore",
      cuts + " dipotong · " + restores + " dikembalikan") : "";
  }

  function bindCutRange(draft) {
    const track = cutTimeline.querySelector(".timeline-track");
    if (!track) return;
    const hint = el("p", { class: "meta timeline-help",
      text: bi("Drag across the track to select spoken words to cut.",
               "Tarik pada jalur video untuk memilih kata yang akan dipotong.") });
    cutTimeline.append(hint);
    cutTimeline.selectionHint = hint;
    const words = draft.tokens.filter(token => token.kind !== "pause");
    const mark = el("span", { class: "timeline-playhead cut-selection-band", "aria-hidden": "true", hidden: true });
    track.append(mark);
    let selection;
    function clock(x) {
      const bounds = track.getBoundingClientRect();
      return Math.min(1, Math.max(0, (x - bounds.left) / bounds.width)) * draft.duration;
    }
    track.addEventListener("pointerdown", event => {
      if (correctionLocked || event.button !== 0 || !event.isPrimary) return;
      selection = { id: event.pointerId, x: event.clientX, time: clock(event.clientX), active: false };
    });
    track.addEventListener("pointermove", event => {
      if (!selection || selection.id !== event.pointerId || !event.buttons || correctionLocked) return;
      if (!selection.active && Math.abs(event.clientX - selection.x) < 4) return;
      if (!selection.active) track.setPointerCapture(event.pointerId);
      selection.active = true;
      const time = clock(event.clientX);
      mark.hidden = false;
      paintTimelineSegment(mark, { start: Math.min(selection.time, time), end: Math.max(selection.time, time) },
        draft.duration);
    });
    function finish(event) {
      if (!selection || selection.id !== event.pointerId) return;
      if (selection.active && event.type === "pointerup" && !correctionLocked) {
        const time = clock(event.clientX);
        const start = Math.min(selection.time, time), end = Math.max(selection.time, time);
        if (!event.shiftKey) selected.clear();
        for (const [ordinal, word] of words.entries()) {
          if (selected.size >= 512) break;
          if (word.kind === "retained" && word.time < end && word.end > start) selected.set(ordinal, "cut");
        }
        video.currentTime = start;
        video.pause();
        lastWord = null;
        showSelection();
      }
      selection = null;
      mark.hidden = true;
    }
    for (const type of ["pointerup", "pointercancel", "lostpointercapture", "pointerleave"]) {
      track.addEventListener(type, event => {
        if (type !== "pointerleave" || !selection?.active) finish(event);
      });
    }
  }

  function wordButton(token, ordinal) {
    const kind = token.kind === "retained" ? "cut" : "restore";
    const button = el("button", { type: "button", class: "transcript-word", "data-word": ordinal,
      "data-selection-kind": kind, "aria-pressed": "false",
      "aria-label": (kind === "cut" ? bi("Cut ", "Potong ") : bi("Restore ", "Kembalikan ")) + token.text });
    button.append(document.createTextNode(token.text));
    button.addEventListener("click", event => {
      const first = event.shiftKey && lastWord !== null ? Math.min(lastWord, ordinal) : ordinal;
      const last = event.shiftKey && lastWord !== null ? Math.max(lastWord, ordinal) : ordinal;
      const adding = !selected.has(ordinal);
      for (const word of transcript.querySelectorAll("[data-word]")) {
        const index = Number(word.dataset.word);
        if (index >= first && index <= last) {
          if (adding && selected.size < 512) selected.set(index, word.dataset.selectionKind);
          else if (!adding) selected.delete(index);
        }
      }
      lastWord = ordinal;
      showSelection();
    });
    return button;
  }
  const form = document.getElementById("cut-correction");
  const note = document.getElementById("cut-note");
  const send = document.getElementById("cut-send");
  const approve = document.getElementById("cut-approve");
  const continueToEdit = document.getElementById("cut-continue");
  const approvalStatus = document.getElementById("cut-approval-status");
  const mirrorWarn = document.getElementById("cut-mirror");
  const flipButton = document.getElementById("cut-flip");
  let visibleRevision = null;
  let spokenWords = [], spokenWord;
  // Playback grants live ten minutes (cuts.py PLAYBACK_SECONDS): renew the src
  // before its grant expires, and recover once from a failed load, instead of
  // leaving a frozen frame the play button can no longer start. lastKnownTime
  // survives a failed load resetting currentTime to 0.
  let playbackTimer = null, playbackRecoveryAt = 0, lastKnownTime = 0;
  video.addEventListener("timeupdate", () => {
    const time = video.currentTime;
    lastKnownTime = time;
    const next = spokenWords.find(word => word.start <= time && time < word.end)?.button;
    if (next === spokenWord) return;
    spokenWord?.removeAttribute("aria-current");
    next?.setAttribute("aria-current", "true");
    spokenWord = next;
    if (next && transcript.clientHeight && !video.paused && !transcript.contains(document.activeElement)) {
      const area = transcript.getBoundingClientRect(), word = next.getBoundingClientRect();
      if (word.bottom > area.bottom || word.top < area.top) {
        transcript.scrollTop += word.top - area.top - area.height / 3;
      }
    }
  });
  let submittedCorrection = null;
  let timer;
  let generation = 0;
  let submitting = false;
  let lastFailure = null;

  let lastState = null;

  function timecode(seconds) {
    const whole = Math.floor(seconds);
    return String(Math.floor(whole / 60)).padStart(2, "0") + ":" + String(whole % 60).padStart(2, "0");
  }

  const CUT_STEPS = ["transcribing", "choosing", "timeline", "rendering", "verifying"];
  let busySince = null;
  let progressTimer = null;

  function stopProgressTimer() {
    if (progressTimer) { clearInterval(progressTimer); progressTimer = null; }
    busySince = null;
  }

  // The worker reports its current pipeline step; until it claims the job the
  // honest state is queued. Steps before the reported one are done.
  function updateProgress(result) {
    const busy = result.state === "queued" || result.state === "running";
    if (!busy) {
      progressCard.hidden = true;
      stopProgressTimer();
      return;
    }
    progressCard.hidden = false;
    if (busySince === null) busySince = Date.now();
    if (!progressTimer) {
      progressTimer = setInterval(() => {
        progressElapsed.textContent = timecode((Date.now() - busySince) / 1000);
      }, 1000);
    }
    progressElapsed.textContent = timecode((Date.now() - busySince) / 1000);
    progressTitle.textContent = result.review
      ? bi("Kembar is preparing a new draft", "Kembar sedang menyiapkan draf baru")
      : bi("Kembar is preparing your first cut", "Kembar sedang menyiapkan potongan pertamamu");
    progressState.textContent = result.state === "queued"
      ? bi("Waiting for a free slot on the server", "Menunggu giliran di server")
      : bi("Working on it now", "Sedang dikerjakan sekarang");
    const current = CUT_STEPS.indexOf(result.progress);
    progressSteps.forEach((li, i) => {
      const state = result.state === "running" && current >= 0
        ? (i < current ? "done" : i === current ? "active" : "pending") : "pending";
      li.dataset.state = state;
      if (state === "active") li.setAttribute("aria-current", "step");
      else li.removeAttribute("aria-current");
    });
  }

  // Announce a live-region change only when the visible text actually changes.
  function live(node, message, kind) {
    if (!node) return;
    node.hidden = false;
    if (node.textContent !== message) node.textContent = message;
    if (kind) node.dataset.kind = kind;
    else delete node.dataset.kind;
  }

  function failure(message, retry) {
    if (lastFailure === message) return;
    lastFailure = message;
    showInlineFailure(status, message, retry);
  }

  function lockCorrections(locked) {
    send.disabled = locked;
    note.readOnly = locked;
    correctionLocked = locked;
    showSelection();
    for (const button of transcript.querySelectorAll("[data-cut-restore]")) button.disabled = locked;
  }

  // Renew the playback grant half a minute before it expires, while the
  // listener is still working. A grant already past that point per this
  // clock (skew) is left to the recovery path in showPlaybackError, so a
  // wrong client clock cannot spin refreshes.
  function schedulePlaybackRenewal(draft) {
    clearTimeout(playbackTimer);
    playbackTimer = null;
    const expires = Number((draft.playback || "").split(".")[0]);
    if (!Number.isFinite(expires) || expires <= 0) return;
    const delay = expires * 1000 - Date.now() - 30000;
    if (delay <= 0) return;
    playbackTimer = setTimeout(() => {
      playbackTimer = null;
      if (!submitting) refresh(null, true);
    }, delay);
  }

  function draw(draft, reloadPlayback) {
    const changed = visibleRevision !== draft.id;
    if (!changed && !reloadPlayback) return;
    playbackError.hidden = true;
    refreshPlayback.hidden = true;
    const resource = endpoint + "/" + encodeURIComponent(draft.id);
    const grant = "?playback=" + encodeURIComponent(draft.playback);
    const track = el("track", { kind: "captions", srclang: "mul",
      label: t("Original speech (English / Indonesian)"), src: resource + "/captions" + grant });
    track.addEventListener("error", () => {
      if (video.contains(track)) showPlaybackError();
    });
    // A reload of this same draft (grant renewal or recovery) keeps the
    // listener's place; a new draft starts at the beginning, as before.
    const resumeAt = changed ? 0 : Math.max(video.currentTime || 0, lastKnownTime || 0);
    const resumePlaying = !changed && !video.paused;
    video.replaceChildren(track);
    video.src = resource + "/video" + grant;
    schedulePlaybackRenewal(draft);
    if (resumeAt > 0 || resumePlaying) {
      video.addEventListener("loadedmetadata", () => {
        if (video.duration > 0 && video.currentTime < resumeAt) video.currentTime = Math.min(resumeAt, video.duration);
        if (resumePlaying) video.play().catch(() => {});
      }, { once: true });
    }
    if (!changed) return;
    // Only clear text the creator actually submitted and that was applied.
    if (submittedCorrection && submittedCorrection.revision === visibleRevision
        && submittedCorrection.text === note.value) note.value = "";
    submittedCorrection = null;
    if (visibleRevision) live(replacement, t("This draft replaces ") + visibleRevision.slice(0, 8)
      + t(". Review the new cut; approval does not carry over."), "muted");
    else { replacement.hidden = true; replacement.textContent = ""; }
    visibleRevision = draft.id;
    updateHistory(draft.id);
    selected.clear();
    lastWord = null;
    const spans = cutSegments(draft.segments, draft.duration);
    drawEditorTimeline(cutTimeline, video, draft.duration,
      [[bi("Kept segments", "Bagian yang dipakai"), spans]]);
    bindCutRange(draft);
    const lines = document.createDocumentFragment();
    function restore(label) {
      const button = el("button", { type: "button", class: "secondary transcript-pause-restore", text: label,
        "data-cut-restore": "" });
      button.addEventListener("click", () => {
        if (!button.disabled && visibleRevision === draft.id && !submitting) {
          submit("corrections", { revision: draft.id, text: label });
        }
      });
      return button;
    }
    let line = el("p");
    let hasTime = false;
    let removal = null;
    let removalWords = null;
    let wordOrdinal = 0;
    let inLine = 0;
    spokenWords = [];
    for (const [i, token] of draft.tokens.entries()) {
      if (token.kind === "removed") {
        if (!removalWords || removal !== token.removal) {
          removalWords = el("span", { class: "transcript-removed-words" });
          const reasons = {
            retake: bi("Retake", "Pengambilan ulang"),
            false_start: bi("False start", "Awal yang salah"),
            filler: bi("Filler", "Kata pengisi"),
            manual: bi("Manual cut", "Potongan manual"),
            pause: bi("Cut with a pause", "Dipotong bersama jeda")
          };
          const when = timecode(token.source_time);
          line.append(el("span", { class: "transcript-removal" },
            el("span", { class: "transcript-removal-name", text: (reasons[token.reason] || bi("Removed", "Dipotong")) + " · " + when }),
            removalWords, token.removal ? restore(t("Restore removal ") + token.removal) : null));
          removal = token.removal;
        }
        removalWords.append(el("span", {}, el("span", { class: "visually-hidden", text: t("[Removed: ") }),
          el("del", {}, wordButton(token, wordOrdinal++)), el("span", { class: "visually-hidden", text: "]" })), " ");
      }
      else if (token.kind === "pause") {
        removalWords = null;
        line.append(el("span", { class: "transcript-pause" },
          el("span", { class: "transcript-pause-label", text: bi("[Pause " + token.pause + " · trimmed: " + token.seconds + " s]",
            "[Jeda " + token.pause + " · dipangkas: " + token.seconds + " dtk]") }),
          " ", restore(t("Restore pause ") + token.pause)), " ");
      }
      else {
        removalWords = null;
        if (!hasTime) {
          const at = timecode(token.time);
          const seek = el("button", { type: "button", class: "secondary transcript-timecode", text: at,
            "aria-label": bi("Seek draft to " + at, "Loncat ke " + at + " di draf") });
          seek.addEventListener("click", () => { video.currentTime = token.time; });
          line.append(seek, " ");
          hasTime = true;
        }
        const word = wordButton(token, wordOrdinal++);
        spokenWords.push({ start: token.time, end: token.end, button: word });
        word.addEventListener("click", event => {
          if (!event.shiftKey) video.currentTime = token.time;
        });
        line.append(word, " ");
      }
      // Paragraphs follow sentence boundaries (with a length cap) so a break
      // never lands mid-sentence the way a fixed token count did.
      inLine += 1;
      const endsSentence = token.kind !== "pause" && /[.!?…]$/.test(token.text || "");
      if ((inLine >= 24 && endsSentence) || inLine >= 64) {
        lines.append(line);
        line = el("p");
        hasTime = false;
        removal = null;
        removalWords = null;
        inLine = 0;
      }
    }
    if (line.hasChildNodes()) lines.append(line);
    transcript.replaceChildren(lines);
    const splices = draft.splices_in_speech || [];
    if (splicesNote && splices.length) {
      const times = splices.slice(0, 3).map((t) => timecode(t)).join(", ");
      splicesNote.textContent = bi(
        splices.length + (splices.length === 1 ? " join landed inside speech at " : " joins landed inside speech at ")
          + times + (splices.length > 3 ? "…" : "")
          + ". Listen around there — it can sound like a click.",
        splices.length + (splices.length === 1 ? " sambungan mengenai ucapan di " : " sambungan mengenai ucapan di ")
          + times + (splices.length > 3 ? "…" : "")
          + ". Dengarkan di titik itu — bisa terdengar seperti klik.");
      splicesNote.hidden = false;
    } else if (splicesNote) {
      splicesNote.hidden = true;
      splicesNote.textContent = "";
    }
    review.hidden = false;
  }

  async function refresh(requestError, reloadPlayback = false, notice = null) {
    clearTimeout(timer);
    const request = ++generation;
    approve.disabled = true;
    lockCorrections(true);
    try {
      const result = await api(endpoint);
      if (request !== generation) return;
      const busy = result.state === "queued" || result.state === "running";
      updateProgress(result);
      document.getElementById("project-stage").textContent = stageLabel(result.stage);
      start.hidden = !result.can_start || busy;
      start.disabled = false;
      start.textContent = result.state === "failed" ? t("Retry initial cut") : t("Generate cut");
      if (result.review) draw(result.review, reloadPlayback);
      if (mirrorWarn) mirrorWarn.hidden = !result.mirror_suspected;
      if (flipButton) {
        flipButton.hidden = !result.mirror_suspected || busy || !result.can_correct;
        flipButton.textContent = result.flipped ? t("Unflip this cut") : t("Flip this cut");
        flipButton.dataset.flip = result.flipped ? "0" : "1";
      }
      if (result.state === "failed" || result.state === "no_change") submittedCorrection = null;
      const reviewable = result.stage === "cut_review" && !!result.review && !busy;
      const approved = reviewable && !!result.review.approval;
      continueToEdit.hidden = !approved || !!result.edit_in_progress;
      approve.hidden = approved;
      lockCorrections(busy || !result.can_correct);
      if (correctionWrap) correctionWrap.hidden = !result.review;
      if (notesHint) notesHint.hidden = !!result.review;
      approve.disabled = busy || result.edit_in_progress || !reviewable || approved;
      approve.classList.toggle("approved", approved);
      approve.textContent = approved ? t("Approved") : t("Approve cut");
      live(version, t(busy ? "Previous draft" : result.state === "failed" ? "Last confirmed draft"
        : reviewable ? "Current draft" : "Saved draft") + " · " + (result.review
        ? result.review.id.slice(0, 8) : "—"));
      live(approvalStatus, !result.review ? "" : result.can_correct && result.stage !== "cut_review"
        ? t("Corrections remain available. A changed cut needs regenerated styling.")
        : busy ? t("Previous draft · approval and styling are paused while the correction is pending.")
        : result.edit_in_progress ? t("Corrections are paused while styling replacement is pending.")
        : !reviewable ? t("Cut review is no longer active.")
        : approved ? t("Approved cut · ") + result.review.id.slice(0, 8)
          + t(". Approval does not start styling.")
        : t("This draft is not approved."));
      lastFailure = null;
      if (requestError) live(status, requestError, "error");
      else if (busy) {
        // The progress card carries the state; keep the slim status line
        // only for submit notices that are not part of it.
        if (notice) live(status, notice, "muted");
        else { status.hidden = true; status.textContent = ""; }
      } else if (result.state === "no_change") {
        live(status, t("The request did not change the cut. Your current draft is unchanged."), "muted");
      } else if (result.error) {
        live(status, result.error + (result.review
          ? t(" The draft is unchanged. Review it or retry the correction.") : ""), "error");
      } else if (result.review) {
        status.hidden = true;
      } else {
        live(status, result.can_start ? t("Ready to generate the first draft.")
          : t("Attach one source video and pin a style to start."), "muted");
      }
      confirmStage(result);
      if (busy) timer = setTimeout(() => refresh(), 2000);
      const state = JSON.stringify([result.stage, result.state, result.review && result.review.id,
        result.review && result.review.approval, result.edit_in_progress]);
      const changed = lastState !== null && lastState !== state;
      lastState = state;
      if (changed) notifyReview("cut");
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      progressCard.hidden = true;
      stopProgressTimer();
      start.disabled = true;
      approve.disabled = true;
      lockCorrections(true);
      if (error.status === 404) {
        review.hidden = true;
        clearTimeout(playbackTimer);
        playbackTimer = null;
        video.removeAttribute("src");
        video.replaceChildren();
        video.load();
        transcript.replaceChildren();
        replacement.hidden = true;
        start.hidden = true;
        approvalStatus.textContent = "";
        if (correctionWrap) correctionWrap.hidden = true;
        if (notesHint) notesHint.hidden = false;
        live(status, t("This cut is not available."), "error");
        return;
      }
      if (visibleRevision) {
        live(version, t("Last loaded draft · ") + visibleRevision.slice(0, 8));
        live(approvalStatus, t("Current draft and approval status are unconfirmed. Retry to check."));
      }
      failure(t("The cut status could not be loaded."), () => refresh());
    }
  }

  async function submit(action, body, typed = false) {
    if (submitting) return;
    submitting = true;
    clearTimeout(timer);
    const request = ++generation;
    start.disabled = true;
    approve.disabled = true;
    lockCorrections(true);
    notifyReview("cut", true);
    try {
      const result = await api(endpoint + "/" + action, { method: "POST", body });
      if (request !== generation) return;
      if (typed) submittedCorrection = body;
      await refresh(null, false, result.outcome === "replayed" ? t("This request is already queued or processing.") : null);
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      await refresh(error.code === "stale_revision"
        ? t("The draft changed before your request could be saved. Review the current draft before trying again.")
        : error.message);
    } finally {
      submitting = false;
      notifyReview("cut");
    }
  }

  function showPlaybackError() {
    playbackError.hidden = false;
    refreshPlayback.hidden = false;
    // An expired or invalidated grant is the usual cause, and it is fixable
    // without asking the listener to hunt for a button: fetch a fresh one
    // and reload this draft at the same place. Throttled so a load that
    // keeps failing retries at most occasionally, and reset by loadeddata
    // once playback works again.
    const now = Date.now();
    if (!submitting && now - playbackRecoveryAt > 5000) {
      playbackRecoveryAt = now;
      refresh(null, true);
    }
  }
  video.addEventListener("error", () => { if (video.error && video.hasAttribute("src")) showPlaybackError(); });
  video.addEventListener("loadeddata", () => { playbackRecoveryAt = 0; });
  refreshPlayback.addEventListener("click", () => { if (!submitting) refresh(null, true); });
  start.addEventListener("click", () => submit("start", {}));
  approve.addEventListener("click", () => {
    if (!approve.disabled && visibleRevision) submit("approve", { revision: visibleRevision });
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    if (!send.disabled && visibleRevision) {
      submit("corrections", { revision: visibleRevision, text: note.value }, true);
    }
  });
  clearSelection.addEventListener("click", () => {
    selected.clear();
    lastWord = null;
    showSelection();
  });
  batch.addEventListener("click", () => {
    if (!batch.disabled && visibleRevision) {
      const selection = { cut: [], restore: [] };
      for (const [ordinal, kind] of selected) selection[kind].push(ordinal);
      submit("batch", { revision: visibleRevision, selection });
    }
  });
  if (flipButton) flipButton.addEventListener("click", () => {
    if (flipButton.hidden || flipButton.disabled || !visibleRevision || send.disabled) return;
    note.value = flipButton.dataset.flip === "1" ? "flip" : "unflip";
    submit("corrections", { revision: visibleRevision, text: note.value }, true);
  });
  document.addEventListener("project-review-change", event => {
    if (event.detail.source === "cut" || submitting) return;
    if (event.detail.pending) {
      ++generation;
      clearTimeout(timer);
      progressCard.hidden = true;
      stopProgressTimer();
      start.disabled = true;
      approve.disabled = true;
      lockCorrections(true);
      live(approvalStatus, t("Checking current cut and edit status…"));
    } else refresh();
  });
  window.addEventListener("focus", () => { if (!submitting) refresh(); });
  panel.hidden = false;
  refresh();
}

/* ------------------------------------------------------------ edit preview */
function startEditReview(endpoint, openProperties, confirmStage, showAssets, openStyling) {
  const learning = startLearningReview(endpoint.replace(/\/edit$/, "/learning"));
  const panel = document.getElementById("edit-panel");
  const status = document.getElementById("edit-status");
  const previewStatus = document.getElementById("edit-preview-status");
  const stylingProgress = document.getElementById("workspace-styling-progress");
  const header = document.getElementById("edit-stage-header");
  const start = document.getElementById("edit-start");
  const visualOption = document.getElementById("edit-visual-option");
  const visualConsent = document.getElementById("edit-visual-consent");
  const visualProvider = document.getElementById("edit-visual-provider");
  let visualEndpoint = null;
  const review = document.getElementById("edit-review");
  const version = document.getElementById("edit-version");
  const replacement = document.getElementById("edit-replacement");
  const video = document.getElementById("edit-video");
  const timeline = document.getElementById("edit-timeline");
  const historyPanel = document.getElementById("edit-history");
  const updateHistory = draftComparison(endpoint, historyPanel, document.getElementById("edit-compare-stage"),
    () => playback.player.pause());
  const overlay = document.getElementById("edit-overlay");
  const cardSelect = document.getElementById("overlay-card");
  const overlayWidth = document.getElementById("overlay-width");
  const overlayTop = document.getElementById("overlay-top");
  const overlayCenter = document.getElementById("overlay-center");
  const overlayStart = document.getElementById("overlay-start");
  const overlayEnd = document.getElementById("overlay-end");
  const overlayStatus = document.getElementById("overlay-status");
  const overlayReset = document.getElementById("overlay-reset");
  const playback = new EditorPlayback(video);
  const canvas = document.getElementById("edit-live");
  const canvasHandle = document.getElementById("edit-canvas-overlay");
  const resizeHandle = document.getElementById("edit-resize-overlay");
  const canvasStatus = document.getElementById("edit-canvas-status");
  const inspectorEmpty = document.getElementById("edit-inspector-empty");
  const clipInspector = document.getElementById("edit-clip-inspector");
  const clipTitle = document.getElementById("edit-clip-title");
  const clipRange = document.getElementById("edit-clip-range");
  const trimStart = document.getElementById("edit-trim-start");
  const trimEnd = document.getElementById("edit-trim-end");
  const undo = el("button", { type: "button", class: "secondary", text: bi("Undo", "Urungkan"), disabled: true });
  const redo = el("button", { type: "button", class: "secondary", text: bi("Redo", "Ulangi"), disabled: true });
  const zoom = el("input", { type: "range", min: 1, max: 5, step: 1, value: 1,
    "aria-label": bi("Timeline zoom", "Skala linimasa") });
  const split = el("button", { type: "button", class: "secondary",
    text: bi("Split", "Bagi"), title: bi("Split at the playhead (S)", "Bagi di posisi putar (S)"), hidden: true });
  const remove = el("button", { type: "button", class: "secondary",
    text: bi("Delete", "Hapus"), title: bi("Delete selected clip", "Hapus klip terpilih"), hidden: true });
  const toolbar = el("div", { class: "studio-timeline-tools" }, split, remove, zoom);
  const transportStart = wireTransport(document.getElementById("edit-transport"), () => playback.player, playback,
    canvas.parentElement);
  transportStart.append(undo, redo);
  video.controls = false;
  const overlayButtons = new Map();
  const draft = new Map();
  const past = [], future = [];
  let livePlayer = null, livePlan = null, editCanApprove = false, fieldError = "";
  let cards = [], overlayReady = false, overlaySubmitting = false, overlayEnabled = false;
  let duration = 0, minimum = 0, timelineLinked = location.hash === "#edit-timeline";
  let footageInfo = null, selectedClip = null;

  function paintTransport() {
    const card = selectedCard();
    const item = card && (draft.get(card.index) || card);
    canvasHandle.hidden = !(livePlayer && overlayEnabled && item &&
      item.start <= playback.currentTime && playback.currentTime < item.end);
    resizeHandle.hidden = canvasHandle.hidden;
    if (canvasHandle.hidden) return;
    for (const [i, name] of ["left", "top", "width", "height"].entries()) {
      canvasHandle.style[name] = item.box[i] + "%";
    }
    resizeHandle.style.left = item.box[0] + item.box[2] + "%";
    resizeHandle.style.top = item.box[1] + item.box[3] + "%";
  }
  for (const event of playback.events) playback.addEventListener(event, paintTransport);

  function syncLive() {
    if (!livePlayer) return;
    if (livePlan.hostedScene) {
      const scene = livePlan.hostedScene;
      livePlayer.update({ ...scene, tracks: scene.tracks.map(track => ({ ...track, items: track.items.map(item => {
        const edit = draft.get(item.hostedCard);
        if (!edit) return item;
        const [x, y, width, height] = edit.box;
        return { ...item, x: (x + width / 2) * scene.width / 100, y: (y + height / 2) * scene.height / 100,
          w: width * scene.width / 100, h: height * scene.height / 100, start: edit.start, end: edit.end };
      }) })) });
    } else livePlayer.setPlan({ ...livePlan, cards: livePlan.cards.map((card, index) => {
      const item = draft.get(index);
      return item ? { ...card, start: item.start, end: item.end, box: item.box } : card;
    }) });
    paintTransport();
  }

  function showRender() {
    const time = playback.currentTime;
    livePlayer?.dispose?.();
    livePlayer = livePlan = null;
    canvas.hidden = canvasHandle.hidden = resizeHandle.hidden = true;
    video.hidden = false;
    playback.use(video);
    if (video.readyState && time <= video.duration) video.currentTime = time;
  }
  async function showLive(revision) {
    let plan;
    try {
      const resource = endpoint + "/" + revision + "/composition";
      ({ plan } = await api(resource));
      if (visibleRevision !== revision) return null;
      if (!plan) {
        canvasStatus.textContent = bi("Playing the rendered draft.", "Sedang memutar draf hasil render.");
        return null;
      }
      await import("/assets/editor-player/live.js");
      if (visibleRevision !== revision) return null;
      window.remotion_staticBase = resource + "/media";
      if (plan.hostedScene) {
        const scene = plan.hostedScene;
        for (const asset of Object.values(scene.assets)) {
          asset.url = resource + "/media/" + (asset.proxy || asset.src).split("/").map(encodeURIComponent).join("/");
        }
      }
      const currentTime = video.currentTime;
      video.pause();
      canvas.hidden = false;
      livePlan = plan;
      livePlayer = plan.hostedScene
        ? window.KembarPlayer.mountScene(canvas, plan.hostedScene)
        : window.KembarPlayer.mount(canvas, plan);
      livePlayer.currentTime = currentTime;
      playback.use(livePlayer);
      video.hidden = true;
      canvasStatus.textContent = "";
      syncLive();
      return plan;
    } catch {
      if (visibleRevision === revision) {
        showRender();
        canvasStatus.textContent = bi("Playing the rendered draft. Changes appear after rendering.",
          "Sedang memutar draf hasil render. Perubahan muncul setelah dirender.");
      }
      return plan || null;
    }
  }

  function lockOverlay(locked) {
    overlayEnabled = !locked && overlayReady && !overlaySubmitting;
    for (const input of overlay.elements) input.disabled = !overlayEnabled;
    timeline.dataset.editable = String(overlayEnabled);
    updateOverlay();
  }

  function clipAtPlayhead() {
    if (!footageInfo) return -1;
    return selectedClip ?? footageInfo.clips.findIndex(clip => clip.start <= playback.currentTime && playback.currentTime < clip.end);
  }

  function splitValues() {
    const index = clipAtPlayhead();
    const clip = footageInfo?.clips[index];
    if (!clip) return null;
    const frame = 1 / footageInfo.fps;
    const time = Math.round(playback.currentTime / frame) * frame;
    return time >= clip.start + frame - 1e-5 && time <= clip.end - frame + 1e-5
      ? { op: "split", index, time } : null;
  }

  function paintClipControls() {
    split.hidden = remove.hidden = !footageInfo;
    const values = splitValues();
    const clip = selectedClip === null ? null : footageInfo?.clips[selectedClip];
    const canEdit = overlayEnabled && !draft.size && !fieldError;
    split.disabled = !canEdit || !values;
    trimStart.disabled = trimEnd.disabled = !canEdit || !values;
    remove.disabled = !canEdit || !clip || footageInfo.clips.length < 2;
    for (const button of timeline.querySelectorAll("[data-clip-index]")) {
      button.setAttribute("aria-pressed", String(Number(button.dataset.clipIndex) === selectedClip));
    }
  }
  playback.addEventListener("timeupdate", paintClipControls);

  async function editClip(values) {
    if (!overlayEnabled || !values) return;
    try {
      await submitOption("editor_clip", values);
    } catch (error) {
      if (error.status === 401) toSignIn();
      else live(canvasStatus, error.message, "error");
    }
  }
  split.onclick = () => editClip(splitValues());
  remove.onclick = () => editClip({ op: "remove", index: selectedClip });
  function trimToPlayhead(edge) {
    const values = splitValues();
    if (!values || selectedClip === null) return;
    editClip({ op: "trim", index: selectedClip, edge, by: values.time - footageInfo.clips[selectedClip][edge] });
  }
  trimStart.onclick = () => trimToPlayhead("start");
  trimEnd.onclick = () => trimToPlayhead("end");

  function selectClip(index) {
    selectedClip = index;
    const clip = index === null ? null : footageInfo.clips[index];
    clipInspector.hidden = !clip;
    overlay.hidden = !!clip || !cards.length;
    inspectorEmpty.hidden = !!clip || !!cards.length;
    if (clip) {
      clipTitle.textContent = bi("Clip ", "Klip ") + (index + 1);
      clipRange.textContent = clip.start.toFixed(3) + " – " + clip.end.toFixed(3) + " s";
      openProperties();
    }
    paintClipControls();
    paintTransport();
  }
  timeline.addEventListener("keydown", event => {
    if (event.target.matches("input") || event.altKey || event.repeat) return;
    if (!split.disabled && (event.key.toLowerCase() === "s" ||
        ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "b"))) {
      event.preventDefault();
      split.click();
    } else if (!remove.disabled && ["Backspace", "Delete"].includes(event.key)) {
      event.preventDefault();
      remove.click();
    }
  });

  function bindClip(button, track, { clip, kind }, label) {
    const { index, in: source, start, end } = clip;
    button.dataset.clipIndex = index;
    button.classList.add("timeline-footage");
    button.append(el("span", { class: "timeline-handle", "data-edge": "start", "aria-hidden": "true" }),
      el("span", { class: "timeline-clip-name", text: label || kind }),
      el("span", { class: "timeline-handle", "data-edge": "end", "aria-hidden": "true" }));
    let drag, moved;
    button.addEventListener("click", event => {
      if (event.detail && moved) return;
      playback.player.pause();
      if (event.detail) {
        const bounds = track.getBoundingClientRect();
        playback.currentTime = Math.max(start, Math.min(end, (event.clientX - bounds.left) / bounds.width * duration));
      }
      selectClip(index);
    });
    button.addEventListener("pointerdown", event => {
      moved = false;
      const edge = event.target.dataset.edge;
      if (!edge || !overlayEnabled || draft.size || fieldError || !event.isPrimary || event.button !== 0) return;
      drag = { id: event.pointerId, x: event.clientX, edge, delta: 0 };
      button.setPointerCapture(event.pointerId);
    });
    button.addEventListener("pointermove", event => {
      if (!drag || drag.id !== event.pointerId || !overlayEnabled) return;
      const dx = event.clientX - drag.x;
      if (Math.abs(dx) < 3 && !moved) return;
      moved = true;
      const { fps, clips, source_duration: sourceDuration } = footageInfo;
      const previous = clips[index - 1];
      const lower = previous ? previous.in + previous.end - previous.start : 0;
      const upper = clips[index + 1]?.in ?? sourceDuration;
      const length = end - start;
      const delta = Math.round(dx / track.getBoundingClientRect().width * duration * fps) / fps;
      const [min, max] = drag.edge === "start" ? [lower - source, length - 1 / fps]
        : [1 / fps - length, upper - source - length];
      drag.delta = Math.max(min, Math.min(max, delta));
      paintTimelineSegment(button, { start, end: end + drag.delta * (drag.edge === "start" ? -1 : 1) }, duration);
    });
    for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
      button.addEventListener(type, event => {
        if (!drag || drag.id !== event.pointerId) return;
        const { edge, delta } = drag;
        drag = null;
        paintTimelineSegment(button, clip, duration);
        if (event.type === "pointerup" && moved && Math.abs(delta) > 1e-5) {
          selectClip(index);
          editClip({ op: "trim", index, edge, by: delta });
        }
      });
    }
  }

  function selectedCard() {
    if (selectedClip !== null) return null;
    return cards.find(item => String(item.index) === cardSelect.value);
  }

  function captureDraft() { return new Map(draft); }
  function record(before) {
    if (JSON.stringify([...before]) === JSON.stringify([...draft])) return;
    past.push(before);
    if (past.length > 100) past.shift();
    future.length = 0;
    updateOverlay();
  }
  function restore(from, to) {
    if (!overlayEnabled || !from.length) return;
    to.push(captureDraft());
    const next = from.pop();
    draft.clear();
    for (const [index, item] of next) draft.set(index, item);
    showCard();
    syncLive();
  }
  undo.addEventListener("click", () => restore(past, future));
  redo.addEventListener("click", () => restore(future, past));
  zoom.addEventListener("input", () => { timeline.style.setProperty("--timeline-zoom", zoom.value); });

  function rangeError() {
    return cards.some(card => {
      const item = draft.get(card.index);
      if (!item || (card.start === item.start && card.end === item.end)) return false;
      return cards.some(other => {
        if (other === card) return false;
        const clip = draft.get(other.index) || other;
        return clip.start < item.end && item.start < clip.end;
      });
    });
  }

  function timingError(start, end, card) {
    if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end > duration) {
      return t("Keep the overlay within the video and give it at least 1.2 seconds.");
    }
    if (start === card.start && end === card.end) return "";
    if (end - start < minimum - 0.000001) {
      return t("Keep the overlay within the video and give it at least 1.2 seconds.");
    }
    return "";
  }

  function stageFields() {
    const card = selectedCard();
    if (!card) return;
    const start = overlayStart.valueAsNumber, end = overlayEnd.valueAsNumber;
    const width = overlayWidth.valueAsNumber, top = overlayTop.valueAsNumber, center = overlayCenter.valueAsNumber;
    const height = Math.round(card.box[3] * width / card.box[2] * 1000) / 1000;
    const x = Math.round((center - width / 2) * 1000) / 1000;
    const geometryChanged = width !== card.box[2] || top !== card.box[1] || Math.abs(x - card.box[0]) > 0.0005;
    fieldError = timingError(start, end, card) || (geometryChanged &&
      (!Number.isFinite(width) || !Number.isFinite(top) || !Number.isFinite(center) || width < 8 || width > 87 ||
       x < 0 || x + width > 100.01 || top < 7.9 || top + height > 85.4)
      ? bi("Keep the overlay inside the frame guides.", "Posisikan overlay di dalam panduan bingkai.") : "");
    if (!fieldError) {
      if (!geometryChanged && start === card.start && end === card.end) draft.delete(card.index);
      else draft.set(card.index, { index: card.index, start, end,
        box: geometryChanged ? [x, top, width, height] : card.box });
      syncLive();
    }
    overlayStatus.textContent = updateOverlay() || "";
    return !!overlayStatus.textContent;
  }

  function updateOverlay() {
    approve.disabled = !statusConfirmed || !editCanApprove || overlaySubmitting || !!draft.size || !!fieldError;
    paintClipControls();
    const card = selectedCard();
    if (!card) return;
    const error = fieldError || (rangeError() ? t("Choose a time that does not overlap another editable overlay.") : "");
    for (const [item, button] of overlayButtons) {
      const selected = item === card;
      button.setAttribute("aria-pressed", String(selected));
      button.classList.toggle("invalid", selected && !!error);
      paintTimelineSegment(button, draft.get(item.index) || item, duration);
    }
    overlay.querySelector('[type="submit"]').disabled = !overlayEnabled || !draft.size || !!error;
    overlayReset.disabled = !overlayEnabled || (!draft.size && !fieldError);
    undo.disabled = !overlayEnabled || !past.length;
    redo.disabled = !overlayEnabled || !future.length;
    paintTransport();
    return error;
  }

  function showCard(seek = false) {
    const card = selectedCard();
    if (!card) return;
    const item = draft.get(card.index) || card;
    fieldError = "";
    overlayStart.value = item.start;
    overlayEnd.value = item.end;
    overlayWidth.value = item.box[2];
    overlayTop.value = item.box[1];
    overlayCenter.value = item.box[0] + item.box[2] / 2;
    overlayWidth.min = Math.min(8, card.box[2]);
    overlayWidth.max = Math.max(87, card.box[2]);
    overlayTop.min = Math.min(7.9, card.box[1]);
    overlayTop.max = Math.max(84.4, card.box[1]);
    overlayStatus.textContent = updateOverlay() || "";
    if (seek) playback.currentTime = (item.start + item.end) / 2;
  }

  function bindOverlay(button, track, card, label) {
    button.classList.add("timeline-overlay");
    button.append(el("span", { class: "timeline-handle", "data-edge": "start", "aria-hidden": "true" }),
      el("span", { class: "timeline-clip-name", text: label }),
      el("span", { class: "timeline-handle", "data-edge": "end", "aria-hidden": "true" }));
    overlayButtons.set(card, button);
    let drag = null, dragged = false;
    function select() {
      if (selectedClip !== null) selectClip(null);
      if (selectedCard() !== card) {
        cardSelect.value = String(card.index);
        showCard();
      }
    }
    button.addEventListener("click", event => {
      if (event.detail && dragged) return;
      if (overlayEnabled) {
        select();
        openProperties();
      }
      const item = draft.get(card.index) || card;
      playback.currentTime = (item.start + item.end) / 2;
    });
    button.addEventListener("pointerdown", event => {
      dragged = false;
      if (!overlayEnabled || !event.isPrimary || event.button !== 0) return;
      select();
      const start = overlayStart.valueAsNumber, end = overlayEnd.valueAsNumber;
      const usable = start >= 0 && end <= duration && end > start;
      drag = { id: event.pointerId, x: event.clientX, edge: event.target.dataset.edge, before: captureDraft(),
        start: usable ? start : card.start, end: usable ? end : card.end,
        originalStart: overlayStart.value, originalEnd: overlayEnd.value };
      button.setPointerCapture(event.pointerId);
    });
    button.addEventListener("pointermove", event => {
      if (!overlayEnabled || !drag || drag.id !== event.pointerId) return;
      const offset = event.clientX - drag.x;
      if (!dragged && Math.abs(offset) < 3) return;
      dragged = true;
      const delta = offset * duration / track.getBoundingClientRect().width;
      const clamp = (value, lo, hi) => Math.min(Math.max(value, lo), hi);
      const length = drag.end - drag.start;
      const minLength = Math.min(length, minimum);
      let { start, end } = drag;
      if (drag.edge === "start") start = clamp(start + delta, 0, end - minLength);
      else if (drag.edge === "end") end = clamp(end + delta, start + minLength, duration);
      else {
        start = clamp(start + delta, 0, duration - length);
        end = start + length;
      }
      overlayStart.value = start.toFixed(3);
      overlayEnd.value = end.toFixed(3);
      stageFields();
      if (playback.currentTime < start || playback.currentTime >= end) playback.currentTime = (start + end) / 2;
    });
    function finish(event) {
      if (!drag || drag.id !== event.pointerId) return;
      if (event.type !== "pointerup" && dragged) {
        overlayStart.value = drag.originalStart;
        overlayEnd.value = drag.originalEnd;
        stageFields();
      } else if (dragged) {
        record(drag.before);
        openProperties();
      }
      drag = null;
    }
    button.addEventListener("pointerup", finish);
    button.addEventListener("pointercancel", finish);
    button.addEventListener("lostpointercapture", finish);
  }

  cardSelect.addEventListener("change", () => showCard(true));
  overlayReset.addEventListener("click", () => {
    const before = captureDraft();
    draft.clear();
    showCard();
    syncLive();
    record(before);
  });
  let fieldBefore;
  overlay.addEventListener("focusin", () => { fieldBefore = captureDraft(); });
  overlay.addEventListener("input", event => {
    if (event.target !== cardSelect) stageFields();
  });
  overlay.addEventListener("change", event => {
    if (event.target !== cardSelect && fieldBefore) {
      record(fieldBefore);
      fieldBefore = captureDraft();
    }
  });
  let canvasDrag;
  function startCanvasDrag(event) {
    if (!overlayEnabled || !event.isPrimary || event.button !== 0) return;
    const card = selectedCard();
    if (!card) return;
    livePlayer.pause();
    const item = draft.get(card.index) || card;
    canvasDrag = { id: event.pointerId, x: event.clientX, y: event.clientY, box: item.box,
      resizing: event.currentTarget === resizeHandle, before: captureDraft() };
    event.currentTarget.setPointerCapture(event.pointerId);
  }
  function moveCanvasDrag(event) {
    if (!overlayEnabled || !canvasDrag || canvasDrag.id !== event.pointerId) return;
    const [left, top, width, height] = canvasDrag.box;
    const center = left + width / 2;
    const frame = canvas.getBoundingClientRect();
    if (canvasDrag.resizing) {
      const delta = (event.clientX - canvasDrag.x) * 200 / frame.width;
      const maximum = Math.min(87, (85.4 - top) * width / height, center * 2, (100 - center) * 2);
      overlayWidth.value = Math.min(maximum, Math.max(8, width + delta)).toFixed(3);
    } else {
      const delta = (event.clientY - canvasDrag.y) * 100 / frame.height;
      const horizontal = (event.clientX - canvasDrag.x) * 100 / frame.width;
      overlayCenter.value = Math.min(100 - width / 2, Math.max(width / 2, center + horizontal)).toFixed(3);
      overlayTop.value = Math.min(85.4 - height, Math.max(7.9, top + delta)).toFixed(3);
    }
    stageFields();
  }
  function endCanvasDrag(event) {
    if (!canvasDrag || canvasDrag.id !== event.pointerId) return;
    if (event.type === "pointerup") record(canvasDrag.before);
    else {
      overlayTop.value = canvasDrag.box[1];
      overlayWidth.value = canvasDrag.box[2];
      overlayCenter.value = canvasDrag.box[0] + canvasDrag.box[2] / 2;
      stageFields();
    }
    canvasDrag = null;
  }
  for (const target of [canvasHandle, resizeHandle]) {
    target.addEventListener("pointerdown", startCanvasDrag);
    target.addEventListener("pointermove", moveCanvasDrag);
    for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
      target.addEventListener(type, endCanvasDrag);
    }
  }
  canvasHandle.addEventListener("keydown", event => {
    if (!overlayEnabled || !["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    const card = selectedCard();
    const item = draft.get(card.index) || card;
    const before = captureDraft();
    const [left, top, width, height] = item.box;
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      const center = left + width / 2 + (event.key === "ArrowLeft" ? -0.5 : 0.5);
      overlayCenter.value = Math.min(100 - width / 2, Math.max(width / 2, center)).toFixed(3);
    } else {
      overlayTop.value = Math.min(85.4 - height, Math.max(7.9, top + (event.key === "ArrowUp" ? -0.5 : 0.5))).toFixed(3);
    }
    stageFields();
    record(before);
  });
  resizeHandle.addEventListener("keydown", event => {
    if (!overlayEnabled || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    const card = selectedCard();
    const item = draft.get(card.index) || card;
    const before = captureDraft();
    const [left, top, width, height] = item.box;
    const center = left + width / 2;
    const delta = event.key === "ArrowLeft" ? -0.5 : 0.5;
    overlayWidth.value = Math.min(87, (85.4 - top) * width / height, center * 2, (100 - center) * 2,
      Math.max(8, width + delta)).toFixed(3);
    stageFields();
    record(before);
  });
  async function loadTimeline(revision) {
    cards = [];
    footageInfo = selectedClip = null;
    clipInspector.hidden = true;
    showAssets({});
    draft.clear();
    past.length = future.length = 0;
    fieldError = "";
    showRender();
    overlayButtons.clear();
    overlay.hidden = true;
    inspectorEmpty.hidden = false;
    overlayStatus.textContent = "";
    drawEditorTimeline(timeline, playback, 0, []);
    try {
      const response = await api(endpoint + "/" + revision + "/timeline");
      if (visibleRevision !== revision) return;
      if (!response.timeline) {
        const showClip = () => {
          if (visibleRevision !== revision || !Number.isFinite(video.duration)) return;
          drawEditorTimeline(timeline, playback, video.duration, [[bi("Video", "Video"),
            [{ start: 0, end: video.duration, kind: bi("Rendered draft", "Draf hasil render") }], "video"]],
          { toolbar });
        };
        if (video.readyState >= 1) showClip();
        else video.addEventListener("loadedmetadata", showClip, { once: true });
        return;
      }
      const { lanes } = response.timeline;
      duration = response.timeline.duration;
      const videoSegments = cutSegments(response.timeline.segments, duration);
      const displayFootage = response.timeline.footage?.clips || (videoSegments.length ? videoSegments : [{ start: 0, end: duration }]);
      const scene = response.timeline.scene;
      minimum = response.timeline.minimum_overlay_seconds ?? 1.2;
      cards = lanes.cards.filter(card => card.box);
      function drawTracks(plan) {
        const music = plan ? !!plan.music : !!response.timeline.options?.music;
        const audio = music && !scene ? [{ start: 0, end: duration, kind: bi("Music", "Musik") }] : [];
        const effects = plan && !scene ? (plan.sfx || []).map(cue => ({ start: cue.t,
          end: Math.min(duration, cue.t + (cue.dur ?? 0.35)),
          label: cue.src.split("/").at(-1).replace(/\.wav$/, "") })) : lanes.audio || [];
        for (const cue of effects) audio.push({ ...cue,
          kind: cue.music ? bi("Music", "Musik") : SOUND_LABELS[cue.label]?.() || cue.label });
        const texts = plan && !scene ? (plan.texts || []).filter(item => item.text)
          .map(item => ({ start: item.start, end: item.end, label: item.text })) : lanes.text || [];
        overlayButtons.clear();
        drawEditorTimeline(timeline, playback, duration, [
          [bi("Video", "Video"), displayFootage.map((part, index) => ({ ...part,
            clip: footageInfo ? { ...part, index } : null,
            kind: videoSegments.length || footageInfo
              ? bi("Clip ", "Klip ") + (index + 1) : bi("Approved cut", "Potongan disetujui") })), "video"],
          [bi("Overlays", "Overlay"), lanes.cards, "overlays"],
          [bi("Text", "Teks"), texts.map(item => ({ ...item, kind: item.label })), "text"],
          [bi("Captions", "Caption"), lanes.captions, "captions"],
          [bi("Zooms", "Zoom"), lanes.zooms, "zooms"],
          [bi("Audio", "Audio"), audio, "audio"]
        ], { active: cards.length > 0, bind: bindOverlay, bindClip, toolbar });
        updateOverlay();
        paintClipControls();
        showAssets({
          media: [...displayFootage.map((part, index) => ({ start: part.start, label: bi("Clip ", "Klip ") + (index + 1) })),
            ...lanes.cards.map(card => ({ start: card.start, label: card.kind.replaceAll("_", " "),
              open: card.box ? () => overlayButtons.get(card)?.click() : null }))],
          text: texts,
          captions: lanes.captions.map((item, index) => ({ start: item.start,
            label: item.label || (!scene && plan?.captions?.chunks?.[index]?.text)
              || bi("Caption ", "Caption ") + (index + 1) })),
          audio: audio.map(item => ({ start: item.start, label: item.kind })),
          options: {
            apply: submitOption, time: () => Math.floor(playback.currentTime * 1000) / 1000,
            caption: plan?.captions?.style || response.timeline.options?.captions || {},
            looks: response.timeline.caption_looks || {}, cues: response.timeline.sound_cues || [],
            music, hasEffects: effects.some(item => !item.music),
            previewSound: cue => {
              stopSample();
              playback.player.pause();
              soundSample = new Audio("/assets/editor-sounds/" + encodeURIComponent(cue) + ".wav");
              return soundSample.play();
            },
            stopSample
          }
        });
      }
      overlayStart.max = overlayEnd.max = duration;
      cardSelect.replaceChildren(...cards.map(card => el("option", { value: card.index,
        text: editorClock(card.start) + " · " + card.kind.replaceAll("_", " ") })));
      overlay.hidden = !cards.length;
      inspectorEmpty.hidden = !!cards.length;
      drawTracks();
      showCard();
      lockOverlay(!statusConfirmed);
      showLive(revision).then(plan => {
        if (plan && visibleRevision === revision) {
          footageInfo = response.timeline.footage;
          drawTracks(plan);
        }
      });
      if (timelineLinked) {
        timelineLinked = false;
        if (!stillsBox.hidden && stillsImg.src) await stillsImg.decode().catch(() => {});
        document.getElementById("edit-version").scrollIntoView();
      }
    } catch (error) {
      if (visibleRevision !== revision) return;
      timeline.hidden = false;
      const retry = el("button", { type: "button", class: "secondary",
        text: bi("Retry timeline", "Muat ulang linimasa") });
      retry.addEventListener("click", () => loadTimeline(revision));
      timeline.replaceChildren(retry);
    }
  }
  overlay.addEventListener("submit", async event => {
    event.preventDefault();
    if (!overlayEnabled || submitting || revisionSubmitting || !visibleRevision || stageFields() || !draft.size) return;
    const revision = visibleRevision;
    const changes = [...draft.values()].map(item => ({ index: item.index, width: item.box[2],
      top: item.box[1], center: item.box[0] + item.box[2] / 2, start: item.start, end: item.end }));
    overlaySubmitting = true;
    lockOverlay(true);
    notifyReview("edit", true);
    try {
      await api(endpoint + "/overlay", { method: "POST", body: { revision, changes } });
      await refresh();
    } catch (error) {
      overlayStatus.textContent = error.message;
      await refresh();
    } finally {
      overlaySubmitting = false;
      lockOverlay(!statusConfirmed);
      notifyReview("edit");
    }
  });
  let soundSample;
  function stopSample() {
    soundSample?.pause();
    soundSample = null;
  }
  async function submitOption(option, values) {
    if (!statusConfirmed || !overlayReady || submitting || revisionSubmitting || overlaySubmitting || !visibleRevision) {
      throw new Error(bi("Wait for the current draft to finish.", "Tunggu draf saat ini selesai."));
    }
    if (draft.size || fieldError) {
      throw new Error(bi("Apply or discard the overlay changes first.", "Terapkan atau buang perubahan overlay dulu."));
    }
    overlaySubmitting = true;
    stopSample();
    lockOverlay(true);
    approve.disabled = true;
    notifyReview("edit", true);
    try {
      await api(endpoint + "/options", { method: "POST", body: { revision: visibleRevision, option, values } });
      await refresh();
      if (!stylingProgress.hidden || !stillsBox.hidden) openStyling();
    } finally {
      overlaySubmitting = false;
      lockOverlay(!statusConfirmed);
      notifyReview("edit");
    }
  }

  const playbackError = document.getElementById("edit-playback-error");
  const refreshPlayback = document.getElementById("edit-refresh-playback");
  const result = document.getElementById("edit-result");
  const cutRevision = document.getElementById("edit-cut-revision");
  const styleVersion = document.getElementById("edit-style-version");
  const styleId = document.getElementById("edit-style-id");
  const approve = document.getElementById("edit-approve");
  const download = document.getElementById("edit-download");
  const stillsBox = document.getElementById("edit-stills");
  const stillsImg = document.getElementById("edit-stills-sheet");
  const stillsApprove = document.getElementById("edit-stills-approve");
  const stillsReject = document.getElementById("edit-stills-reject");
  const projectId = endpoint.split("/").filter(Boolean)[2];
  let currentCutRevision = null;
  const approvalStatus = document.getElementById("edit-approval-status");
  const behavior = document.getElementById("edit-behavior");
  const provenance = document.getElementById("edit-provenance");
  const turns = document.getElementById("edit-turns");
  const form = document.getElementById("edit-revision");
  const note = document.getElementById("edit-note");
  const consent = document.getElementById("edit-consent");
  const consentLabel = consent?.nextElementSibling;
  const remoteConsentText = consentLabel?.textContent;
  const clarification = document.getElementById("edit-clarification");
  const send = document.getElementById("edit-send");
  const interpreter = document.getElementById("edit-interpreter-detail");
  let visibleRevision = null;
  let timer;
  let generation = 0;
  let submitting = false;
  let revisionSubmitting = false;
  let interpreterAvailable = false;
  let renderedTurns = "";
  let lastFailure = null;
  let statusConfirmed = false;
  let lastState = null;

  function lockRevision(locked) {
    if (!form) return;
    send.disabled = locked || !statusConfirmed || !form.dataset.ready || !interpreterAvailable
      || !visibleRevision || !consent.checked;
    note.readOnly = locked;
    consent.disabled = locked;
  }

  // Turns are the creator's own words and the named reply. Build nodes from text, never markup.
  function drawTurns(list) {
    if (!turns) return;
    const key = JSON.stringify(list || []);
    if (key === renderedTurns) return;
    renderedTurns = key;
    turns.replaceChildren();
    for (const turn of list || []) {
      const item = document.createElement("li");
      const asked = document.createElement("p");
      asked.className = "turn-request";
      asked.textContent = t("You: ") + turn.request;
      const answered = document.createElement("p");
      answered.className = "turn-reply";
      const label = { revision: t("Accepted"), clarification: t("Question"), decline: t("Declined"),
        no_change: t("No change") }[turn.kind] || turn.kind;
      answered.textContent = label + " · " + turn.message + " · " + short(turn.parent);
      item.append(asked, answered);
      turns.appendChild(item);
    }
    turns.hidden = !(list && list.length);
  }

  function short(id) { return id ? id.slice(0, 8) : "—"; }

  // Announce a live-region change only when the text really changes: no repeated chatter on poll.
  function live(node, message, kind) {
    if (!node) return;
    node.hidden = false;
    if (node.textContent !== message) node.textContent = message;
    if (kind) node.dataset.kind = kind;
    else delete node.dataset.kind;
  }

  function failure(message, retry) {
    if (lastFailure === message) return;
    lastFailure = message;
    showInlineFailure(status, message, retry);
    showInlineFailure(previewStatus, message, retry);
  }

  function draw(preview, reloadPlayback) {
    const changed = visibleRevision !== preview.id;
    if (!changed && !reloadPlayback) return;
    playbackError.hidden = true;
    refreshPlayback.hidden = true;
    const resource = endpoint + "/" + encodeURIComponent(preview.id) + "/video";
    const grant = "?playback=" + encodeURIComponent(preview.playback);
    video.src = resource + grant;
    if (download) {
      download.href = resource + grant + "&download=1";
      download.hidden = false;
    }
    if (!changed) return;
    if (visibleRevision) {
      live(replacement, t("This edit preview replaces ") + short(visibleRevision)
        + t(". Review the new version; approval does not carry over."), "muted");
    } else {
      replacement.hidden = true;
      replacement.textContent = "";
    }
    visibleRevision = preview.id;
    updateHistory?.(preview.id);
    if (changed) loadTimeline(preview.id);
    if (result) {
      result.textContent = preview.id;
      cutRevision.textContent = preview.cut_revision;
      styleId.textContent = preview.style_id;
      styleVersion.textContent = preview.style_version;
      const p = preview.provenance || {};
      behavior.textContent = (preview.captions || t("Captions from the selected style."))
        + " " + (preview.cards || "") + " " + (preview.zooms || "")
        + " " + t("Sound effects: ") + (preview.sfx ? t(preview.sfx) : "—")
        + ". " + t("Music: ") + (preview.music ? t(preview.music) : "—")
        + ". " + t("Framing: ") + (preview.aspect || "9:16") + ".";
      provenance.textContent = [p.engine_commit, p.style_id, p.style_version, p.cut_revision,
        p.guidance_digest, p.instructions_digest].filter(Boolean)
        .map((value, i) => (i % 2 === 0 ? "" : " ") + String(value).slice(0, 12)).join(" · ");
    }
    review.hidden = false;
  }

  async function refresh(requestError, reloadPlayback = false, notice = null) {
    clearTimeout(timer);
    const request = ++generation;
    learning?.invalidate();
    if (start) start.disabled = true;
    approve.disabled = true;
    statusConfirmed = false;
    lockOverlay(true);
    lockRevision(true);
    try {
      const data = await api(endpoint);
      if (request !== generation) return;
      const busy = data.state === "queued" || data.state === "running" || data.state === "stills_ready";
      stylingProgress.hidden = !busy || data.state === "stills_ready";
      if (visualConsent && (currentCutRevision !== data.cut_revision || visualEndpoint !== data.visual_endpoint)) {
        visualConsent.checked = false;
      }
      currentCutRevision = data.cut_revision;
      visualEndpoint = data.visual_endpoint;
      if (visualProvider) visualProvider.textContent = visualEndpoint ? new URL(visualEndpoint).host : "";
      statusConfirmed = true;
      document.getElementById("project-stage").textContent = stageLabel(data.stage);
      start.hidden = !data.can_start || busy;
      visualOption.hidden = start.hidden || !data.visual_prep_available;
      if (visualOption.hidden) visualConsent.checked = false;
      start.disabled = false;
      start.textContent = data.state === "failed" ? t("Retry styling") : t("Start styling");
      if (data.review) draw(data.review, reloadPlayback);
      editCanApprove = !!(data.can_approve && data.review?.id === visibleRevision);
      approve.disabled = !editCanApprove || !!draft.size || !!fieldError;
      const editApproved = !!(data.review && data.approval_usable && data.review.id === visibleRevision);
      approve.classList.toggle("approved", editApproved);
      approve.textContent = editApproved ? t("Approved") : t("Approve edit");
      live(approvalStatus, !data.review ? "" : data.approval_blocker
        ? data.approval_message || t("Reload the current preview before approving.")
        : data.approval_usable ? bi("This draft is approved.", "Draf ini sudah disetujui.")
        : bi("Review this draft before approving.", "Tinjau draf ini sebelum menyetujuinya."));
      drawTurns(data.conversation);
      if (stillsBox) {
        const stills = data.stills;
        stillsBox.hidden = !(data.state === "stills_ready" && stills?.sheet_grant);
        if (!stillsBox.hidden) {
          stillsImg.src = "/api/work/" + encodeURIComponent(projectId)
            + "/edit/stills/sheet?job=" + encodeURIComponent(stills.job_id)
            + "&playback=" + encodeURIComponent(stills.sheet_grant);
        }
        stillsApprove.hidden = !data.can_approve_stills;
        stillsReject.hidden = !data.can_approve_stills;
        stillsApprove.disabled = !data.can_approve_stills;
        stillsReject.disabled = !data.can_approve_stills;
      }
      if (form) form.dataset.ready = data.can_revise ? "1" : "";
      overlayReady = !!(data.can_revise && !busy);
      lockOverlay(false);
      interpreterAvailable = !!(data.interpreter && data.interpreter.available);
      if (interpreter) {
        const local = data.interpreter?.name === "local";
        consentLabel.textContent = local ? bi("Process this change request locally", "Proses permintaan ini secara lokal")
          : currentLang === "id" ? ID_TEXT["proj.conv.consent"] : remoteConsentText;
        interpreter.textContent = local
          ? bi("The local interpreter accepts the example commands. Your request stays on this server.",
            "Pemroses lokal menerima perintah contoh. Permintaanmu tetap di server ini.")
          : data.interpreter && data.interpreter.available
          ? bi("Change requests are interpreted by the configured " + data.interpreter.name
              + " service, and only after you consent to send your words. The service can ask a "
              + "question or decline instead of changing the preview.",
            "Permintaan perubahan ditafsirkan oleh layanan " + data.interpreter.name
              + " yang terkonfigurasi, dan hanya setelah kamu menyetujui pengiriman kata-katamu. "
              + "Layanan dapat bertanya atau menolak daripada mengubah pratinjau.")
          : t("No interpreter is configured for this workspace. Your words are never sent anywhere "
            + "and change requests are not available.");
      }
      lockRevision(revisionSubmitting);
      learning?.confirm(data);
      const identity = data.review
        ? t(" · result ") + data.review.id + t(" · cut ") + data.review.cut_revision
          + t(" · style ") + data.review.style_id + t(" · version ") + data.review.style_version
        : "";
      const label = busy ? t("Previous preview") : data.review && data.review.stale
        ? t("Stale edit preview") : data.review ? t("Edit preview") : t("No preview yet");
      live(header, stageLabel(data.stage) + " · " + label + identity);
      live(version, t(busy ? "Previous preview" : data.state === "failed" ? "Last confirmed preview"
        : data.review && data.review.stale ? "Stale edit preview"
          : data.review ? "Edit preview" : "No preview"));
      lastFailure = null;
      if (requestError) live(status, requestError, "error");
      else if (busy) {
        live(status, notice || (data.review
          ? t("Styling is processing. The previous preview is still available.")
          : t("Preparing your edit preview. You can leave and return to this project.")), "muted");
      } else if (data.error) {
        live(status, data.error + (data.review
          ? t(" The previous preview is unchanged. You can retry.") : ""), "error");
       } else if (data.review && data.review.stale && data.stale_reason === "style") {
         live(status, t("This preview uses an older style input. Reload saved styles and select the current style before styling again."),
           "error");
       } else if (data.review && data.review.stale) {
         live(status, t("This preview was made from an older cut. Review the current cut and start styling again."),
          "error");
      } else if (data.review) {
        live(status, bi("Styling complete. The edit is ready to review.", "Styling selesai. Pratinjau siap ditinjau."), "ok");
      } else {
        live(status, data.can_start ? t("Ready to style the approved cut.")
          : t("Approve the current cut and select a named style before styling."), "muted");
      }
      if (data.review && (busy || data.review.stale || data.error || requestError)) {
        live(previewStatus, status.textContent, status.dataset.kind);
      } else clearStatus(previewStatus);
      confirmStage(data);
      if (busy) timer = setTimeout(() => refresh(), 2000);
      const state = JSON.stringify([data.stage, data.state, data.review && data.review.id,
        data.approval_blocker, data.approval_usable]);
      const changed = lastState !== null && lastState !== state;
      lastState = state;
      if (changed) notifyReview("edit");
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      stylingProgress.hidden = true;
      if (start) start.disabled = true;
      approve.disabled = true;
      statusConfirmed = false;
      lockRevision(true);
      live(approvalStatus, t("Current preview and approval status are unconfirmed. Retry to check."));
      if (error.status === 404) {
        learning?.hide();
        review.hidden = true;
        showRender();
        video.removeAttribute("src");
        video.replaceChildren();
        video.load();
        replacement.hidden = true;
        start.hidden = true;
        visualOption.hidden = true;
        visualConsent.checked = false;
        form.dataset.ready = "";
        interpreterAvailable = false;
        lockRevision(false);
        clarification.hidden = true;
        clarification.textContent = "";
        turns.replaceChildren();
        turns.hidden = true;
        renderedTurns = "";
        live(status, t("This edit preview is not available."), "error");
        live(previewStatus, status.textContent, "error");
        confirmStage({ state: "idle", review: null });
        return;
      }
      if (visibleRevision) live(version, t("Last loaded preview · ") + short(visibleRevision));
      failure(t("The edit preview status could not be loaded."), () => refresh());
    }
  }

  async function submit() {
    if (submitting) return;
    submitting = true;
    clearTimeout(timer);
    const request = ++generation;
    start.disabled = true;
    approve.disabled = true;
    statusConfirmed = false;
    learning.invalidate();
    lockRevision(true);
    notifyReview("edit", true);
    try {
      const revision = currentCutRevision;
      if (!revision) throw new Error(t("The approved cut is not available."));
      const body = { revision };
      if (!visualOption.hidden && visualConsent.checked) {
        body.visual_consent = true;
        body.visual_endpoint = visualEndpoint;
      }
      const result = await api(endpoint + "/start", { method: "POST", body });
      if (request !== generation) return;
      await refresh(null, false, result.outcome === "replayed"
        ? t("This styling request is already queued or processing.") : null);
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      await refresh((error.payload && error.payload.message)
        ? error.payload.message + ((error.payload.guidance && " " + error.payload.guidance) || "")
        : error.message);
    } finally {
      submitting = false;
      notifyReview("edit");
    }
  }

  async function submitRevision() {
    if (revisionSubmitting || !visibleRevision || send.disabled) return;
    if (!consent.checked) {
      live(clarification, t("Turn on consent before sending your words for interpretation. Nothing was sent."), "error");
      note.setAttribute("aria-invalid", "true");
      return;
    }
    revisionSubmitting = true;
    learning.invalidate();
    approve.disabled = true;
    notifyReview("edit", true);
    const typed = note.value;
    lockRevision(true);
    clearTimeout(timer);
    const request = ++generation;
    let accepted = false;
    try {
      const answer = await api(endpoint + "/revise", {
        method: "POST", body: { revision: visibleRevision, text: typed, consent: true } });
      if (request !== generation) return;
      accepted = true;
      note.value = "";
      note.removeAttribute("aria-invalid");
      live(clarification, t("Change request accepted. The current preview stays available until the new one is ready."), "muted");
      await refresh(null, false, answer.outcome === "replayed"
        ? t("This change request is already queued or processing.") : null);
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      if (error.payload) {
        live(clarification, (error.payload.message || t("That change could not be applied."))
          + ((error.payload.guidance && " " + error.payload.guidance) || ""), "error");
      } else {
        live(clarification, t("The change could not be submitted. Your unsent request is still here; try again."), "error");
      }
      note.setAttribute("aria-invalid", "true");
      await refresh();
    } finally {
      revisionSubmitting = false;
      if (!accepted) note.value = typed;
      lockRevision(false);
      notifyReview("edit");
    }
  }

  async function approveEdit() {
    if (submitting || revisionSubmitting || overlaySubmitting || draft.size ||
        approve.disabled || !statusConfirmed || !visibleRevision) return;
    submitting = true;
    learning?.invalidate();
    const revision = visibleRevision;
    const request = ++generation;
    clearTimeout(timer);
    approve.disabled = true;
    lockRevision(true);
    notifyReview("edit", true);
    try {
      await api(endpoint + "/approve", { method: "POST", body: { revision } });
      if (request !== generation) return;
      await refresh();
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      await refresh(error.message);
    } finally {
      submitting = false;
      notifyReview("edit");
    }
  }

  function showPlaybackError() {
    playbackError.hidden = false;
    refreshPlayback.hidden = false;
  }
  video.addEventListener("error", () => { if (video.error && video.hasAttribute("src")) showPlaybackError(); });
  refreshPlayback.addEventListener("click", () => {
    if (!submitting && !revisionSubmitting) refresh(null, true);
  });
  start?.addEventListener("click", submit);
  approve.addEventListener("click", approveEdit);

  async function stillsDecision(approveIt) {
    if (!currentCutRevision) return;
    stillsApprove.disabled = true;
    stillsReject.disabled = true;
    try {
      const action = approveIt ? "stills-approve" : "stills-reject";
      await api(endpoint + "/" + action, { method: "POST", body: { revision: currentCutRevision } });
      refresh();
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      const message = (error.payload && error.payload.message) || t("That request did not go through.");
      setStatus(status, message, "error");
    } finally {
      refresh();
    }
  }
  if (stillsApprove) stillsApprove.addEventListener("click", () => stillsDecision(true));
  if (stillsReject) stillsReject.addEventListener("click", () => stillsDecision(false));
  if (form) {
    form.addEventListener("submit", event => { event.preventDefault(); submitRevision(); });
    consent.addEventListener("change", () => lockRevision(revisionSubmitting));
    note.addEventListener("input", () => note.removeAttribute("aria-invalid"));
  }
  document.addEventListener("project-review-change", event => {
    if (event.detail.source === "edit" || submitting || revisionSubmitting || overlaySubmitting) return;
    if (event.detail.pending) {
      ++generation;
      clearTimeout(timer);
      statusConfirmed = false;
      lockOverlay(true);
      learning?.invalidate();
      if (start) start.disabled = true;
      approve.disabled = true;
      lockRevision(true);
      live(approvalStatus, t("Checking current cut and edit status…"));
    } else refresh();
  });
  window.addEventListener("focus", () => { if (!submitting && !revisionSubmitting) refresh(); });
  panel.hidden = false;
  refresh();
  return playback;
}

function startMaster(endpoint) {
  const status = document.getElementById("master-status");
  const button = document.getElementById("master-start");
  const refresh = document.getElementById("master-refresh");
  const info = document.getElementById("master-info");
  const list = document.getElementById("master-ready");
  const exportButton = document.querySelector(".workspace-export");
  let current = null, generation = 0, timer, submitting = false;

  function draw(data) {
    const active = data.renders.find(row => ["queued", "running"].includes(row.state));
    const latest = data.renders.find(row => row.revision === data.revision);
    const ready = data.renders.filter(row => row.state === "ready");
    exportButton.classList.toggle("secondary", !(data.can_render || latest?.state === "ready"));
    button.hidden = !data.can_render;
    button.disabled = !data.can_render || submitting;
    button.textContent = latest?.state === "failed"
      ? bi("Retry master", "Coba render master lagi") : bi("Render master", "Render master");
    info.hidden = !data.can_render;
    if (data.can_render) {
      info.textContent = (data.mode === "plan"
        ? bi("Renders the approved edit in full resolution.", "Merender edit yang disetujui dalam resolusi penuh.")
        : bi("Finalizes the approved video at its current quality.", "Menyiapkan master dari video yang disetujui dengan kualitas saat ini."))
        + " " + bi("Uses one allowance when ready.", "Satu jatah dipakai saat master siap.")
        + " " + bi("Remaining: ", "Sisa jatah: ") + data.remaining;
    }
    const errors = {
      master_failed: t("The master could not be prepared. You can retry."),
      master_expired: t("The master did not finish in time. You can retry."),
      master_stale: t("The approved edit changed before the master was ready."),
      master_allowance_exhausted: t("No master render allowance remains."),
      master_policy_unavailable: t("The master render allowance could not be confirmed.")
    };
    const message = active ? (active.state === "queued"
        ? bi("Master queued.", "Master masuk antrean.") : bi("Preparing master…", "Menyiapkan master…"))
      : latest?.state === "ready" ? bi("Master ready to download.", "Master siap diunduh.")
      : (latest?.state === "failed" && errors[latest.error]) || data.message || (data.can_render ? ""
        : bi("Approve the current edit to render a master.", "Setujui edit saat ini untuk merender master."));
    if (status.textContent !== message) status.textContent = message;
    const listKey = JSON.stringify([data.revision, ready.map(row => row.id)]);
    if (list.dataset.ids !== listKey) {
      list.dataset.ids = listKey;
      list.replaceChildren(...ready.map(row => el("li", {}, el("span", { class: "meta",
        text: row.revision === data.revision ? bi("Current edit", "Edit saat ini") : bi("Earlier edit", "Edit sebelumnya"),
        title: row.revision }), " ",
        el("a", { href: endpoint + "/" + row.id + "/video", download: "",
          text: bi("Download master", "Unduh master") }), " · ",
        el("a", { href: endpoint + "/" + row.id + "/export", download: "",
          text: bi("Export timeline", "Ekspor linimasa") }))));
    }
    if (active || data.blocker === "master_busy") timer = setTimeout(load, 2000);
  }

  async function load() {
    clearTimeout(timer);
    const request = ++generation;
    button.disabled = true;
    try {
      const data = await api(endpoint);
      if (request !== generation) return;
      current = data;
      refresh.hidden = true;
      draw(data);
    } catch (error) {
      if (request !== generation) return;
      current = null;
      refresh.hidden = false;
      status.textContent = error.message;
    }
  }

  button.addEventListener("click", async () => {
    if (submitting || !current?.can_render || !current.revision) return;
    submitting = true;
    ++generation;
    button.disabled = true;
    try {
      await api(endpoint, { method: "POST", body: { revision: current.revision } });
    } catch (error) {
      status.textContent = error.message;
      refresh.hidden = false;
      return;
    } finally { submitting = false; }
    await load();
  });
  refresh.addEventListener("click", load);
  document.addEventListener("project-review-change", event => {
    if (event.detail.pending) {
      ++generation;
      button.disabled = true;
    } else if (!submitting) load();
  });
  window.addEventListener("focus", () => { if (!submitting) load(); });
  load();
}

function startLearningReview(endpoint) {
  const panel = document.getElementById("learning-panel");
  const status = document.getElementById("learning-status");
  const identity = document.getElementById("learning-identity");
  const conflict = document.getElementById("learning-conflict");
  const details = document.getElementById("learning-details");
  const candidates = document.getElementById("learning-candidates");
  const exclusions = document.getElementById("learning-exclusions");
  const changes = document.getElementById("learning-changes");
  const retry = document.getElementById("learning-retry");
  const refresh = document.getElementById("learning-refresh");
  const proceed = document.getElementById("learning-continue");
  const save = document.getElementById("learning-save");
  const saveButton = save.querySelector("button");
  const preferenceScope = document.getElementById("learning-preference-scope");
  const tasteStatus = document.getElementById("taste-status");
  const tasteList = document.getElementById("taste-list");
  const labels = {
    "captions.present": bi("Show captions", "Tampilkan caption"),
    "captions.size_pct": bi("Caption size", "Ukuran caption"),
    "captions.words_per_caption": bi("Words per caption", "Kata per caption"),
    "visuals.zooms": bi("Zooms", "Zoom"),
    music: bi("Background music", "Musik latar"),
    sound: bi("Sound effects", "Efek suara")
  };
  function preferenceValue(row) {
    if (row.value === false || row.value === "off" || row.setting === "visuals.zooms") return bi("Off", "Mati");
    if (row.value === "on") return bi("On", "Aktif");
    return row.setting === "captions.size_pct" ? row.value + "%" : String(row.value);
  }
  function drawPreferences(data) {
    tasteList.replaceChildren();
    tasteStatus.textContent = data.preferences.length ? "" : bi("No saved preferences.", "Belum ada preferensi tersimpan.");
    for (const row of data.preferences) {
      const name = labels[row.setting];
      const scopeLabel = row.scope === "account" ? bi("All my projects", "Semua proyek saya")
        : row.scope === "project" ? bi("This project", "Proyek ini") : row.style_name || bi("Saved style", "Style tersimpan");
      const forget = el("button", { type: "button", class: "secondary", text: bi("Forget", "Hapus"),
        "aria-label": bi("Forget ", "Hapus ") + name + " · " + scopeLabel });
      forget.addEventListener("click", async () => {
        forget.disabled = true;
        try {
          drawPreferences(await api(endpoint + "/preferences/forget", { method: "POST", body: { preference_id: row.id } }));
          tasteStatus.textContent = bi("Preference removed.", "Preferensi dihapus.");
        } catch (error) {
          forget.disabled = false;
          tasteStatus.textContent = error.message;
        }
      });
      tasteList.append(el("li", {}, el("p", { text: name + " · " + preferenceValue(row) }),
        el("p", { class: "meta", text: scopeLabel + " · " + bi("Applied ", "Dipakai ") + row.applied
          + bi(" times", " kali") }), forget));
    }
  }
  async function loadPreferences() {
    try { drawPreferences(await api(endpoint + "/preferences")); }
    catch (error) { tasteStatus.textContent = error.message; }
  }
  loadPreferences();
  let generation = 0, source = null, current = null, submitting = false, confirmed = false, timer;
  let pendingContinue = null;
  const dismissed = new Set();

  function key(data) { return endpoint + ":" + data.analysis_id; }
  function continued(data) {
    try { return dismissed.has(key(data)) || sessionStorage.getItem(key(data)) === "continued"; }
    catch (_) { return dismissed.has(key(data)); }
  }
  function announce(text) {
    if (status.textContent !== text) status.textContent = text;
  }
  function clearResult() {
    details.hidden = true;
    save.hidden = true;
    candidates.replaceChildren(); exclusions.replaceChildren(); changes.replaceChildren();
    identity.replaceChildren();
    conflict.hidden = true; conflict.textContent = "";
    panel.removeAttribute("data-analysis");
    panel.removeAttribute("data-proposal");
    panel.removeAttribute("data-state");
  }
  function controls() {
    const canStart = current && current.state === "idle" && current.approval_id;
    retry.disabled = submitting || !confirmed || !source || !current || !(current.can_retry || canStart)
      || current.revision !== source.revision || current.approval_id !== source.approval
      || ["queued", "running"].includes(current.state) || continued(current);
    retry.textContent = canStart ? t("Start learning") : t("Retry learning");
    refresh.disabled = submitting || !source;
    saveButton.disabled = submitting || !confirmed || !current || !current.reviewable
      || !candidates.querySelector("input:checked");
  }
  function invalidate() {
    ++generation; clearTimeout(timer); source = null; confirmed = false; current = null;
    clearResult(); controls();
    panel.dataset.state = "unconfirmed";
    panel.dataset.proposal = "";
    if (!panel.hidden) announce(t("Current edit approval is unconfirmed. Refresh the edit to check."));
  }
  function list(node, rows, empty) {
    node.replaceChildren();
    if (!rows.length) node.append(el("li", { text: empty }));
    for (const row of rows) {
      node.append(el("li", {}, el("p", { text: row.summary }),
        el("p", { class: "meta", text: t("Applied in edit: ") + row.evidence.map(id => id.slice(0, 8)).join(", ") })));
    }
  }
  function draw(data) {
    clearResult();
    const style = data.style || {};
    const facts = [[t("Edit revision"), data.revision], [t("Cut revision"), data.cut_revision],
      [t("Named style"), style.name || t("Name unavailable")], [t("Base version"), style.base_version],
      [t("Current version"), style.current_version || t("Unavailable")]];
    for (const [label, value] of facts) identity.append(el("div", {}, el("dt", { text: label }), el("dd", { text: value || "—" })));
    panel.dataset.analysis = data.analysis_id || "";
    panel.dataset.proposal = data.proposal_id || "";
    panel.dataset.state = data.state;
    refresh.hidden = true;
    if (continued(data)) {
      announce(t("Continued without saving. Your saved style is unchanged."));
      return;
    }
    if (data.state === "queued" || data.state === "running") {
      announce(t("Checking the applied changes for reusable preferences… Nothing has been saved."));
    } else if (data.state === "ready" && data.result) {
      announce(data.saved ? bi("Preferences saved from this review.", "Preferensi dari review ini sudah disimpan.")
        : data.result.summary);
      details.hidden = false;
      list(candidates, data.result.candidates, t("No reusable changes."));
      save.hidden = !data.reviewable;
      if (data.reviewable) {
        candidates.replaceChildren();
        for (const row of data.result.candidates) {
          candidates.append(el("li", {}, el("label", { class: "check" },
            el("input", { type: "checkbox", value: row.setting }), el("span", { text: row.summary }))));
        }
      }
      list(exclusions, data.result.exclusions, t("No video-specific exclusions."));
      changes.replaceChildren();
      const actionLabel = (action) => currentLang === "id"
        ? ({caption_size_up: "ukuran caption naik", captions_hide: "caption disembunyikan",
            caption_words_down: "kata per caption berkurang", zoom_off: "zoom mati",
            cards_more: "kartu bertambah", cards_fewer: "kartu berkurang",
            music_on: "musik menyala", music_off: "musik mati",
            sfx_off: "efek suara mati", sfx_on: "efek suara menyala"}[action]
          || action.replaceAll("_", " "))
        : action.replaceAll("_", " ");
      for (const change of data.result.changes) changes.append(el("li", {
        text: ({captions: t("Captions"), visuals: t("Visuals"), music: t("Music"), sound: t("Sound effects")}[change.target]
          || t("Change")) + " · " + actionLabel(change.action) + " · " + change.revision.slice(0, 8) }));
      if (!data.result.changes.length) changes.append(el("li", { text: t("No applied corrections.") }));
      if (data.conflict) {
        conflict.hidden = false;
        conflict.textContent = t("This style has a newer approved version. These suggestions use the displayed base version. A new review is required; nothing was saved.");
      }
    } else {
      announce(data.message || (data.state === "idle" ? t("This edit was approved before learning was available. Approve it again to start learning.")
        : t("This learning review is no longer current. Review the current edit before retrying.")));
    }
  }
  async function load() {
    if (!source) return;
    const expected = { ...source }, request = ++generation;
    clearTimeout(timer); confirmed = false; controls();
    try {
      const data = await api(endpoint);
      if (request !== generation || !source || source.revision !== expected.revision
        || source.approval !== expected.approval) return;
      current = data;
      confirmed = data.revision === expected.revision && data.approval_id === expected.approval;
      if (!confirmed) {
        clearResult();
        announce(data.state === "idle" && data.revision === expected.revision && !data.approval_id
          ? t("This edit is not approved yet. Approve it to start learning.")
          : t("This learning review does not match the approved edit. Refresh the edit to check."));
        return;
      }
      if (pendingContinue === JSON.stringify(source) && data.analysis_id) {
        dismissed.add(key(data));
        try { sessionStorage.setItem(key(data), "continued"); } catch (_) { /* Optional browser memory. */ }
        pendingContinue = null;
      }
      draw(data);
      if (["queued", "running"].includes(data.state)) timer = setTimeout(load, 1000);
    } catch (error) {
      if (request !== generation) return;
      confirmed = false; current = null; clearResult();
      if (error.status === 401) { toSignIn(); return; }
      if (error.status === 404) { hide(); return; }
      announce(t("Learning could not be confirmed. Refresh to check, or continue without saving."));
      refresh.hidden = false;
    } finally { controls(); }
  }
  function confirm(data) {
    if (!data.review || !data.approval_usable || data.approval_blocker || data.review.stale) {
      invalidate(); panel.hidden = true; return;
    }
    source = { revision: data.review.id, approval: data.review.approval.id };
    panel.hidden = false;
    load();
  }
  retry.addEventListener("click", async () => {
    if (retry.disabled || !source || !current) return;
    const expected = { ...source }, analysis = current.analysis_id, request = ++generation;
    submitting = true; confirmed = false; clearTimeout(timer); clearResult(); controls();
    announce(t("Checking the applied changes again…"));
    try {
      if (current.state === "idle") {
        await api(endpoint + "/request", { method: "POST", body: { revision: expected.revision } });
      } else {
        await api(endpoint + "/retry", { method: "POST", body: { revision: expected.revision, analysis_id: analysis } });
      }
      if (request !== generation || !source || source.revision !== expected.revision) return;
      await load();
    } catch (error) {
      if (request !== generation) return;
      announce(error.message || t("Learning could not be restarted. Refresh to check."));
      refresh.hidden = false;
    } finally { submitting = false; controls(); }
  });
  candidates.addEventListener("change", controls);
  save.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (saveButton.disabled) return;
    const expected = current.proposal_id;
    const settings = Array.from(candidates.querySelectorAll("input:checked"), node => node.value);
    submitting = true;
    controls();
    try {
      drawPreferences(await api(endpoint + "/preferences/save", { method: "POST", body: {
        proposal_id: expected, base_version: current.style.base_version,
        preference_scope: preferenceScope.value, settings
      } }));
      if (source && current?.proposal_id === expected) await load();
    } catch (error) {
      if (current?.proposal_id === expected) announce(error.message);
    } finally { submitting = false; controls(); }
  });
  refresh.addEventListener("click", load);
  proceed.addEventListener("click", () => {
    if (current && current.analysis_id) {
      dismissed.add(key(current));
      try { sessionStorage.setItem(key(current), "continued"); } catch (_) { /* Optional browser memory. */ }
    } else if (source) pendingContinue = JSON.stringify(source);
    clearResult(); controls();
    announce(t("Continued without saving. Your saved style is unchanged."));
    document.getElementById("learning-title").focus();
  });
  function hide() {
    invalidate();
    panel.hidden = true;
    status.textContent = "";
  }
  return { invalidate, confirm, hide };
}

/* -------------------------------------------------------------- references */
function startReferences(onSaved) {
  const status = document.getElementById("references-status");
  const grid = document.getElementById("reference-grid");
  const fileInput = document.getElementById("reference-files");
  const selectionList = document.getElementById("selection-list");
  const traits = document.getElementById("trait-instructions");
  const analyze = document.getElementById("reference-analyze");
  const progress = document.getElementById("reference-progress");
  const draftStatus = document.getElementById("draft-status");
  const selectionStatus = draftStatus;
  const traitsStatus = draftStatus;
  const review = document.getElementById("draft-review");
  const captionsOut = document.getElementById("draft-captions");
  const pacingOut = document.getElementById("draft-pacing");
  const coverageOut = document.getElementById("draft-coverage");
  const approve = document.getElementById("draft-approve");
  const cancelButton = document.getElementById("draft-cancel");
  const correctBlock = document.getElementById("correct-block");
  const correctCaptions = document.getElementById("correct-captions");
  const correctPacing = document.getElementById("correct-pacing");
  const correctSize = document.getElementById("correct-size");
  const correctY = document.getElementById("correct-y");
  const correctWords = document.getElementById("correct-words");
  const correctLines = document.getElementById("correct-lines");
  const correctCase = document.getElementById("correct-case");
  const correctCuts = document.getElementById("correct-cuts");
  const correctButton = document.getElementById("draft-correct");
  const styleName = document.getElementById("style-name");
  const save = document.getElementById("draft-save");
  const savedStatus = document.getElementById("draft-saved");
  const savedSection = document.getElementById("saved-styles");
  const savedGrid = document.getElementById("saved-styles-grid");
  const POLL_MS = 3000;
  const POLL_LIMIT_MS = 10 * 60 * 1000; // 600000 ms: stop checking after ten minutes.
  let limits = { minimum: 3, maximum: 6 };
  let chosen = [];
  let draftId = null;
  let draft = null;
  let analyzingCount = 0;
  let pollTimer = null;
  let pollStarted = 0;
  let generation = 0;
  let analyzing = false;
  let approving = false;
  let saving = false;
  let savedStyle = null;

  function selectedTraits() {
    return ["captions", "pacing"];
  }

  function withinLimits() {
    return chosen.length >= limits.minimum && chosen.length <= limits.maximum;
  }

  function updateAnalyze() {
    analyze.disabled = analyzing || !withinLimits() || selectedTraits().length === 0;
  }

  fileInput.addEventListener("change", () => {
    chosen = Array.from(fileInput.files || []);
    updateAnalyze();
    selectionList.replaceChildren();
    if (!chosen.length) {
      setStatus(selectionStatus, t("No files chosen."), "muted");

      return;
    }
    let empty = 0;
    let total = 0;
    for (const file of chosen) {
      total += file.size;
      if (file.size === 0) empty += 1;
      selectionList.append(el("li", {},
        el("span", { class: "name", text: file.name || t("Unnamed file") }),
        el("span", { class: "size", text: formatSize(file.size) })));
    }
    if (chosen.length < limits.minimum) {
      setStatus(selectionStatus, bi(`Choose at least ${limits.minimum} reference videos. You chose ${chosen.length}.`,
        `Pilih sedikitnya ${limits.minimum} video referensi. Kamu memilih ${chosen.length}.`), "error");
    } else if (chosen.length > limits.maximum) {
      setStatus(selectionStatus, bi(`Choose at most ${limits.maximum} reference videos. You chose ${chosen.length}.`,
        `Pilih maksimal ${limits.maximum} video referensi. Kamu memilih ${chosen.length}.`), "error");
    } else if (empty) {
      setStatus(selectionStatus, bi(`${empty} of those files ${empty === 1 ? "is" : "are"} empty. Choose playable videos.`,
        `${empty} dari file itu kosong. Pilih video yang dapat diputar.`), "error");
    } else {
      setStatus(selectionStatus, bi(`${chosen.length} of ${limits.minimum}–${limits.maximum} chosen, ${formatSize(total)} in total. Files upload only when you choose Analyze references.`,
        `${chosen.length} dari ${limits.minimum}–${limits.maximum} dipilih, total ${formatSize(total)}. File hanya diunggah saat kamu memilih Analisis referensi.`), "ok");
    }

  });

  traits.addEventListener("input", () => {
    if (traits.value.trim()) {
      setStatus(traitsStatus, t("Sent with the references when you analyze."), "muted");
    } else {
      clearStatus(traitsStatus);
    }

  });

  function uploadReference(file, index, count) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", "/api/references");
      xhr.upload.onprogress = (event) => {
        if (!event.lengthComputable) return;
        progress.value = Math.round(((index + event.loaded / event.total) / count) * 100);
      };
      xhr.onload = () => {
        let payload = null;
        try { payload = JSON.parse(xhr.responseText); } catch (error) { payload = null; }
        if (xhr.status === 401) {
          const failure = new Error(t("Your sign-in expired."));
          failure.status = 401;
          reject(failure);
          return;
        }
        if (xhr.status >= 200 && xhr.status < 300 && payload && payload.reference_id) {
          resolve(payload.reference_id);
          return;
        }
        localizePayload(payload);
        const failure = new Error((payload && payload.message) || t("A reference video could not be uploaded."));
        failure.payload = payload;
        reject(failure);
      };
      xhr.onerror = () => reject(new Error(t("A reference video could not be uploaded. Check your connection and try again.")));
      xhr.send(file);
    });
  }

  function captionSummary(captions) {
    if (!captions || !captions.present) return t("not measured");
    const parts = [];
    if (Number.isFinite(captions.words_per_caption)) {
      parts.push(captions.words_per_caption + t(captions.words_per_caption === 1 ? " word" : " words"));
    }
    if (captions.case) {
      const caseLabel = { upper: bi("upper", "huruf besar"), lower: bi("lower", "huruf kecil"),
        sentence: bi("sentence", "kalimat"), title: bi("title", "judul") }[captions.case] || captions.case;
      parts.push(caseLabel + t(" case"));
    }
    if (Number.isFinite(captions.y_pct)) parts.push(Math.round(captions.y_pct) + t("% down"));
    if (Number.isFinite(captions.size_pct)) parts.push(captions.size_pct.toFixed(1) + t("% size"));
    return parts.length ? parts.join(", ") : t("not measured");
  }

  function pacingSummary(pacing) {
    if (!pacing || !Number.isFinite(pacing.cuts_per_min)) return t("not measured");
    return (Math.round(pacing.cuts_per_min * 10) / 10) + t(" cuts a minute");
  }

  function coverageSummary(coverage) {
    if (!coverage) return "";
    const total = Number.isFinite(coverage.selected) ? coverage.selected : coverage.target;
    if (!Number.isFinite(total)) return "";
    const parts = [];
    if (Number.isFinite(coverage.captions_analyzed)) {
      parts.push(bi(coverage.captions_analyzed + " of " + total + " references measured captions",
        coverage.captions_analyzed + " dari " + total + " referensi mengukur caption"));
    }
    if (Number.isFinite(coverage.pacing_analyzed)) {
      parts.push(bi(coverage.pacing_analyzed + " of " + total + " pacing",
        coverage.pacing_analyzed + " dari " + total + " tempo"));
    }
    return parts.length ? parts.join(", ") + "." : "";
  }

  function drawDraft(state) {
    const outcome = state.outcome;
    if (outcome === "pending" || outcome === "running") {
      if (cancelButton) cancelButton.hidden = false;
      review.hidden = true;
      setStatus(draftStatus, bi("Analyzing " + analyzingCount + " references... This can take a few minutes.",
        "Menganalisis " + analyzingCount + " referensi... Ini bisa memakan beberapa menit."), "muted");
      return;
    }
    if (outcome === "complete" || outcome === "partial") {
      if (cancelButton) cancelButton.hidden = true;
      const measured = state.draft || {};
      captionsOut.textContent = captionSummary(measured.captions);
      pacingOut.textContent = pacingSummary(measured.pacing);
      coverageOut.textContent = coverageSummary(state.coverage);
      review.hidden = false;
      const cap = measured.captions;
      const hasCaptions = !!(cap && cap.present === true);
      correctBlock.hidden = !(hasCaptions || measured.pacing);
      correctCaptions.hidden = !hasCaptions;
      correctPacing.hidden = !measured.pacing;
      correctButton.disabled = !!state.approved;
      if (hasCaptions) {
        correctSize.value = cap.size_pct ?? "";
        correctY.value = cap.y_pct ?? "";
        correctWords.value = cap.words_per_caption ?? "";
        correctLines.value = cap.lines ?? "";
        correctCase.value = cap.case || "lower";
      }
      if (measured.pacing) correctCuts.value = measured.pacing.cuts_per_min ?? "";
      if (state.approved) {
        approve.disabled = true;
        save.disabled = false;
        setStatus(draftStatus, t("Proposal approved. Name the style and save it."), "ok");
      } else {
        approve.disabled = false;
        save.disabled = true;
        if (outcome === "partial") {
          setStatus(draftStatus, t("Some references could not be fully measured.")
            + (state.guidance ? " " + state.guidance : ""), "muted");
        } else {
          setStatus(draftStatus, t("Proposal ready. Review it, then approve it to save a style."), "ok");
        }
      }
      return;
    }
    if (cancelButton) cancelButton.hidden = true;
    review.hidden = true;
    setStatus(draftStatus, (outcome === "denied" ? t("The analysis was declined.") : t("The analysis did not finish."))
      + (state.guidance ? " " + state.guidance : ""), "error");
  }

  async function pollDraft() {
    if (!draftId || !analyzing) return;
    const request = generation;
    if (Date.now() - pollStarted > POLL_LIMIT_MS) {
      analyzing = false;
      updateAnalyze();
      setStatus(draftStatus, t("Analysis is still running after 10 minutes, so this page stopped checking. It can take a few minutes more; analyze again to keep waiting."), "muted");

      return;
    }
    try {
      const state = await api("/api/styles/drafts/" + encodeURIComponent(draftId));
      if (request !== generation) return;
      draft = state;
      drawDraft(state);
      if (state.outcome === "pending" || state.outcome === "running") {
        pollTimer = setTimeout(pollDraft, POLL_MS);
      } else {
        analyzing = false;
        updateAnalyze();

      }
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      const message = (error.payload && error.payload.message) || t("The analysis status could not be checked.");
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      if (error.status === 404) {
        analyzing = false;
        updateAnalyze();
        setStatus(draftStatus, message + guidance, "error");

        return;
      }
      setStatus(draftStatus, message + guidance + t(" Retrying…"), "error");
      pollTimer = setTimeout(pollDraft, POLL_MS);
    }
  }

  analyze.addEventListener("click", async () => {
    if (analyzing) return;
    if (!withinLimits()) {
      setStatus(draftStatus, bi(`Choose ${limits.minimum}–${limits.maximum} reference videos first.`,
        `Pilih ${limits.minimum}–${limits.maximum} video referensi dulu.`), "error");
      return;
    }
    const selected = selectedTraits();
    if (!selected.length) {
      setStatus(draftStatus, t("Choose at least one trait: captions or pacing."), "error");
      return;
    }
    const instructions = traits.value.trim();
    if (!instructions) {
      setStatus(draftStatus, t("Describe what the style should take from these references."), "error");
      traits.focus();
      return;
    }
    const files = chosen.slice();
    generation += 1;
    analyzing = true;
    analyzingCount = files.length;
    updateAnalyze();
    clearTimeout(pollTimer);
    draft = null;
    draftId = null;
    savedStyle = null;
    review.hidden = true;
    clearStatus(savedStatus);
    approve.disabled = false;
    save.disabled = true;
    progress.hidden = false;
    progress.value = 0;

    try {
      const referenceIds = [];
      for (const [index, file] of files.entries()) {
        setStatus(draftStatus, bi(`Uploading ${index + 1} of ${files.length}: ${file.name || "reference video"}…`,
          `Mengunggah ${index + 1} dari ${files.length}: ${file.name || "video referensi"}…`), "muted");
        referenceIds.push(await uploadReference(file, index, files.length));
      }
      progress.value = 100;
      setStatus(draftStatus, t("Uploads complete. Starting analysis…"), "muted");
      const created = await api("/api/styles/drafts", {
        method: "POST",
        body: { traits: selected, instructions, reference_ids: referenceIds }
      });
      draftId = created.draft_id;
      progress.hidden = true;
      setStatus(draftStatus, bi("Analyzing " + referenceIds.length + " references... This can take a few minutes.",
        "Menganalisis " + referenceIds.length + " referensi... Ini bisa memakan beberapa menit."), "muted");
      pollStarted = Date.now();
      pollDraft();
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      analyzing = false;
      updateAnalyze();
      progress.hidden = true;
      const message = (error.payload && error.payload.message) || error.message || t("The references could not be analyzed.");
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(draftStatus, message + guidance, "error");

    }
  });

  approve.addEventListener("click", async () => {
    if (approving || !draft || draft.approved || !draftId) return;
    const request = generation;
    approving = true;
    approve.disabled = true;
    setStatus(draftStatus, t("Approving the proposal…"), "muted");
    try {
      const state = await api("/api/styles/drafts/" + encodeURIComponent(draftId) + "/approve", {
        method: "POST",
        body: { version: draft.version }
      });
      if (request !== generation) return;
      draft = state;
      drawDraft(state);

      styleName.focus();
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      const message = (error.payload && error.payload.message) || t("The proposal could not be approved.");
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(draftStatus, message + guidance, "error");
    } finally {
      approving = false;
      if (!draft || !draft.approved) approve.disabled = false;
    }
  });

  if (cancelButton) cancelButton.addEventListener("click", async () => {
    if (!draftId) return;
    cancelButton.disabled = true;
    try {
      const state = await api("/api/styles/drafts/" + encodeURIComponent(draftId) + "/cancel", {
        method: "POST",
        body: {}
      });
      analyzing = false;
      clearTimeout(pollTimer);
      updateAnalyze();
      draft = state;
      drawDraft(state);
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      const message = (error.payload && error.payload.message) || t("The analysis did not finish.");
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(draftStatus, message + guidance, "error");
    } finally {
      cancelButton.disabled = false;
    }
  });

  let correcting = false;
  correctButton.addEventListener("click", async () => {
    if (correcting || !draft || !draftId) return;
    const request = generation;
    const body = { version: draft.version };
    const measured = draft.draft || {};
    if (measured.captions && measured.captions.present === true) {
      body.captions = {
        present: true,
        y_pct: Number(correctY.value),
        size_pct: Number(correctSize.value),
        words_per_caption: Number.parseInt(correctWords.value, 10),
        lines: Number.parseInt(correctLines.value, 10),
        case: correctCase.value
      };
    }
    if (measured.pacing) body.pacing = { cuts_per_min: Number(correctCuts.value) };
    correcting = true;
    correctButton.disabled = true;
    try {
      const state = await api("/api/styles/drafts/" + encodeURIComponent(draftId) + "/correct", {
        method: "POST",
        body
      });
      if (request !== generation) return;
      draft = state;
      drawDraft(state);
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      const message = (error.payload && error.payload.message) || t("The proposal could not be approved.");
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(draftStatus, message + guidance, "error");
    } finally {
      correcting = false;
      correctButton.disabled = !!(draft && draft.approved);
    }
  });

  save.addEventListener("click", async () => {
    if (saving || !draft || !draft.approved || !draftId) return;
    const request = generation;
    const name = styleName.value.trim();
    if (!name) {
      setStatus(savedStatus, t("Name the style before saving."), "error");
      styleName.focus();
      return;
    }
    saving = true;
    save.disabled = true;
    clearStatus(savedStatus);
    try {
      const result = await api("/api/styles/drafts/" + encodeURIComponent(draftId) + "/save", {
        method: "POST",
        body: { version: draft.version, name }
      });
      if (request !== generation) return;
      savedStyle = (result && result.style) || { name };
      save.disabled = true;
      setStatus(savedStatus, bi("Saved: " + savedStyle.name + ". It is now available when you set up a project.",
        "Tersimpan: " + savedStyle.name + ". Sekarang tersedia saat kamu menyiapkan proyek."), "ok");

      loadSavedStyles();
      onSaved?.(savedStyle);
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      save.disabled = false;
      const message = (error.payload && error.payload.message) || t("The style could not be saved.");
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(savedStatus, message + guidance, "error");
    } finally {
      saving = false;
    }
  });

  async function loadSavedStyles() {
    if (!savedSection || !savedGrid) return;
    const builtinSection = document.getElementById("builtin-styles");
    const builtinGrid = document.getElementById("builtin-styles-grid");
    const builtinStatus = document.getElementById("builtin-status");
    try {
      const catalog = await api("/api/styles");
      const styles = (catalog && catalog.styles) || [];
      savedGrid.replaceChildren();
      if (!styles.length) { savedSection.hidden = true; }
      else {
        for (const style of styles) {
          savedGrid.append(el("div", { class: "cv-card" },
            el("div", {},
              el("b", { text: style.name || t("Untitled style") }))));
        }
        savedSection.hidden = false;
      }
      if (builtinSection && builtinGrid) {
        const builtins = (catalog && catalog.builtin_styles) || [];
        builtinGrid.replaceChildren();
        if (!builtins.length) { builtinSection.hidden = true; }
        else {
          for (const builtin of builtins) {
            const added = !!builtin.added;
            const button = el("button", { type: "button", class: "secondary",
              text: added ? t("In your styles") : t("Add to my styles") });
            if (added) button.disabled = true;
            button.addEventListener("click", async () => {
              button.disabled = true;
              button.textContent = t("Adding…");
              if (builtinStatus) clearStatus(builtinStatus);
              try {
                const result = await api("/api/styles/builtins/" + encodeURIComponent(builtin.handle),
                  { method: "POST", body: {} });
                if (builtinStatus) setStatus(builtinStatus,
                  t("Added to your styles. It is now available when you set up a project."), "ok");
                await loadSavedStyles();
                onSaved?.((result && result.style) || { name: builtin.name });
              } catch (error) {
                if (error.status === 401) { toSignIn(); return; }
                button.disabled = false;
                button.textContent = t("Add to my styles");
                const message = (error.payload && error.payload.message)
                  || t("The built-in style could not be added.");
                const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
                if (builtinStatus) setStatus(builtinStatus, message + guidance, "error");
              }
            });
            const meta = [builtin.aspect, builtin.format].filter(Boolean).join(" · ");
            const about = currentLang === "id" && builtin.about_id ? builtin.about_id : builtin.about;
            const head = [el("b", { text: builtin.name || t("Untitled style") })];
            if (meta) head.push(el("p", { class: "cv-meta", text: meta }));
            const card = [el("div", {}, ...head)];
            if (about) card.push(el("p", { class: "builtin-about", text: about }));
            card.push(button);
            builtinGrid.append(el("div", { class: "cv-card" }, ...card));
          }
          builtinSection.hidden = false;
        }
      }
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      savedSection.hidden = true;
      if (builtinSection) builtinSection.hidden = true;
    }
  }

  async function load() {
    setStatus(status, t("Loading the reference limits…"), "muted");
    try {
      const capabilities = await api("/api/references");
      for (const route of capabilities.routes) {
        if (route.id === "upload") {
          limits = { minimum: route.minimum, maximum: route.maximum };
          document.getElementById("reference-files").setAttribute("aria-describedby", "reference-note");
        }
      }
      if (currentLang !== "id") document.getElementById("trait-instructions").placeholder = capabilities.traits.example;
      grid.hidden = false;
      updateAnalyze();
      clearStatus(status);

      loadSavedStyles();
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      showInlineFailure(status, (error.payload && error.payload.message) || t("The reference limits could not be loaded."), () => load());
    }
  }

  load();
}

/* ------------------------------------------------------- timestamped notes */
/* Local annotations pinned at the player moment. They stay in this browser;
   "add to edit request" carries the timestamped text into the change form. */
function wireNotes(projectId, activeMode, players, showMode) {
  const list = document.getElementById("notes-list");
  const storageKey = "kembar-notes-" + projectId;
  let notes = [];
  try { notes = JSON.parse(window.localStorage.getItem(storageKey) || "[]"); } catch (error) { notes = []; }
  if (!Array.isArray(notes)) notes = [];

  function save() {
    try { window.localStorage.setItem(storageKey, JSON.stringify(notes)); } catch (error) { /* private mode */ }
  }

  function render() {
    list.replaceChildren();
    notes.forEach((item) => {
      const mode = item.mode === "cut" ? "cut" : "edit";
      const clock = editorClock(item.t);
      const stage = mode === "cut" ? bi("Cut", "Potongan") : "Edit";
      const time = el("button", { type: "button", class: "note-time secondary", text: clock,
        "aria-label": bi("Seek to ", "Ke ") + clock + " · " + stage });
      time.addEventListener("click", () => {
        const player = players[mode];
        showMode(mode);
        if (Number.isFinite(player.duration)) player.currentTime = Math.min(item.t, player.duration);
      });
      const field = el("textarea", { class: "note-text", rows: "2", "aria-label": stage + " · " + clock });
      field.value = item.text || "";
      field.addEventListener("input", () => { item.text = field.value; save(); });
      const add = el("button", { class: "secondary btn-s", type: "button", text: t("Add to edit request") });
      add.addEventListener("click", () => {
        const target = document.getElementById("edit-note");
        const line = "[" + clock + "] " + field.value.trim();
        const value = target.value ? target.value + "\n" + line : line;
        if (!field.value.trim() || value.length > target.maxLength) return;
        showMode("edit");
        target.value = value;
        target.dispatchEvent(new Event("input", { bubbles: true }));
        target.focus();
      });
      const remove = el("button", { class: "secondary btn-s", type: "button", text: t("Delete") });
      remove.addEventListener("click", () => {
        notes = notes.filter((n) => n.id !== item.id);
        save();
        render();
      });
      list.append(el("li", { "data-note": item.id }, el("div", { class: "note-anchor" }, time, stage),
        field, el("span", { class: "actions" }, mode === "edit" ? add : null, remove)));
    });
  }

  function pin() {
    const mode = activeMode();
    const player = players[mode];
    if (!player || !Number.isFinite(player.duration)) return;
    const id = crypto.randomUUID();
    notes.push({ id, t: player.currentTime, mode, text: "" });
    notes.sort((a, b) => a.t - b.t);
    save();
    render();
    list.querySelector(`[data-note="${id}"] .note-text`).focus();
  }

  const pinCut = document.getElementById("note-pin-cut");
  const pinEdit = document.getElementById("note-pin-edit");
  for (const [mode, button] of [["cut", pinCut], ["edit", pinEdit]]) {
    const update = () => { button.disabled = !Number.isFinite(players[mode].duration); };
    players[mode].addEventListener("durationchange", update);
    if (mode === "edit") players[mode].addEventListener("timeupdate", update);
    button.addEventListener("click", pin);
    update();
  }
  render();
}

wireLang();
if (PAGE === "access") startAccess();
if (PAGE === "work") startWork();
if (PAGE === "project" || PAGE === "editor") startProject();
if (PAGE === "references") startReferences();
wireTheme();
if (PAGE === "work" || PAGE === "references" || PAGE === "access") wireRail();
if (PAGE === "work" || PAGE === "references") { wireSignOut(); wireNewProject(); wireNavCounts(); }
