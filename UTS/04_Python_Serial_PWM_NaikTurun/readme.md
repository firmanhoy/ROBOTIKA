# Laporan Riset Modul 4: Modulasi Kecepatan Motor DC (PWM Stepping & Direct Set) Berbasis Protokol Serial Python

**Tanggal Eksperimen:** 29 September 2026  
**File Kode Sumber:** `imclab_naik_turun.ino`, `Tes_IMCLab_naik_turun.ipynb`  
**Topik:** Pengendalian Kecepatan Variabel (PWM) Menggunakan String Parsing Berbatas Newline (`\n`) dan Sekuens Otomasi Python  

---

## 1. Tujuan Eksperimen (Goals)
1. Mengembangkan protokol komunikasi serial berbasis *string* berbatas karakter baris baru (*newline-delimited protocol*) antara Python dan ESP32 untuk mengirimkan instruksi berparameter.
2. Mengimplementasikan fungsi modulasi kecepatan motor DC secara bertahap (*incremental/decremental stepping*) maupun pengaturan nilai *duty cycle* secara langsung (*direct PWM setting*).
3. Merancang skrip otomasi profil kecepatan (*automated velocity profiling*) dan penerjemah perintah interaktif (*command wrapper*) pada Jupyter Notebook.

---

## 2. Spesifikasi Protokol Komunikasi & Parameter Sistem

Berbeda dengan Modul 1 dan Modul 2 yang membaca karakter tunggal tanpa pemisah, sistem pada Modul 4 menggunakan **paket string yang diakhiri karakter `\n` (newline)** agar mikrokontroler dapat membedakan perintah satu karakter dengan perintah multi-karakter (`PWM:xxx`).

| Input di Python (User) | Paket Data Dikirim (Tx) | Fungsi Eksekusi di ESP32 | Respon Balik ESP32 (Rx) |
| :---: | :---: | :--- | :--- |
| `'1'` | `"1\n"` | `MotorOn()` — Menyalakan motor (default `200` jika `dutyCycle == 0`) | `Motor ON, duty = <nilai>` |
| `'0'` | `"0\n"` | `MotorOff()` — Mematikan motor (`dutyCycle = 0`) | `Motor OFF, duty = 0` |
| `'+'` | `"+\n"` | `naikkanKecepatan()` — Menambah `dutyCycle` sebesar `DUTY_STEP` (`+10`, maks `255`) | `Kecepatan NAIK, duty = <nilai>` |
| `'-'` | `"-\n"` | `turunkanKecepatan()` — Mengurangi `dutyCycle` sebesar `DUTY_STEP` (`-10`, min `0`) | `Kecepatan TURUN, duty = <nilai>` |
| `'p<angka>'` (mis. `p150`) | `"PWM:150\n"` | `setDuty(150)` — Mengatur `dutyCycle` langsung ke nilai `0–255` | `Set duty = 150` |

---

## 3. Analisis Mendalam Fungsi Kode

### A. Sisi Firmware ESP32 (`imclab_naik_turun.ino`)
1. **Akumulasi Buffer Serial & Parsing (`void loop()`):**
   Mikrokontroler membaca byte yang masuk satu per satu dan menggabungkannya ke dalam variabel `String inputString` hingga mendeteksi karakter `\n` atau `\r`:
   * Jika string diawali dengan `"PWM:"` (`inputString.startsWith("PWM:")`), program memotong 4 karakter pertama menggunakan `inputString.substring(4).toInt()` untuk mengekstrak angka *duty cycle* dan memasukkannya ke fungsi `setDuty(val)`.
   * Jika bukan `"PWM:"`, program memeriksa karakter pertama (`inputString.charAt(0)`) untuk mengeksekusi perintah `'1'`, `'0'`, `'+'`, atau `'-'`.
2. **Pembatasan Nilai (*Boundary Clamping*):**
   Pada fungsi `naikkanKecepatan()`, `turunkanKecepatan()`, dan `setDuty(int val)`, diterapkan batas keamanan `DUTY_MIN = 0` dan `DUTY_MAX = 255`. Hal ini mencegah terjadinya *integer overflow/underflow* pada register PWM 8-bit ketika pengguna menekan tombol `'+'` atau `'-'` secara berulang-ulang.
3. **Sinkronisasi Indikator Visual (`applyMotor()`):**
   Ekspresi ternary `digitalWrite(ledPin, dutyCycle > 0 ? HIGH : LOW)` memastikan LED indikator pada GPIO 2 selalu menyala selama nilai PWM lebih besar dari 0, dan otomatis padam ketika nilai PWM diturunkan menggunakan perintah `'-'` hingga mencapai `0`.

### B. Sisi Host Controller Python (`Tes_IMCLab_naik_turun.ipynb`)
1. **Transmisi Berbatas Newline & Pembacaan Multi-Baris (`kirim_perintah`):**
   ```python
   ser.write((perintah + "\n").encode("utf-8"))
   ```
   Penambahan `"\n"` wajib dilakukan agar kondisi `if (c == '\n' || c == '\r')` pada ESP32 terpenuhi. Selain itu, pembacaan balasan menggunakan perulangan `while ser.in_waiting > 0:` sehingga apabila ESP32 mengirimkan beberapa baris teks sekaligus (seperti pesan inisialisasi awal), seluruh baris dapat tertangkap secara utuh.
2. **Sekuens Profil Kecepatan Otomatis (*Automated Ramping*):**
   Pada saat program dijalankan, Python mengeksekusi uji akselerasi dan deselerasi otomatis:
   * *Start:* Motor ON pada `duty = 200` (torsi awal).
   * *Step-Up (Akselerasi):* Perulangan `for _ in range(3)` mengirimkan `'+'` setiap 1 detik (`200` $\rightarrow$ `210` $\rightarrow$ `220` $\rightarrow$ `230`).
   * *Step-Down (Deselerasi):* Perulangan `for _ in range(2)` mengirimkan `'-'` setiap 1 detik (`230` $\rightarrow$ `220` $\rightarrow$ `210`).
   * *Direct Jump & Stop:* Mengatur kecepatan langsung ke `PWM:150` selama 2 detik, kemudian mematikan motor (`0`).
3. **Translasi Input Interaktif (`p<angka>` $\rightarrow$ `PWM:<angka>`):**
   Kondisi `elif cmd.lower().startswith("p") and cmd[1:].isdigit():` memudahkan pengguna mengetik perintah singkat seperti `p150` di terminal Jupyter, yang kemudian divalidasi oleh fungsi `max(0, min(255, int(duty)))` sebelum dikirim sebagai `"PWM:150\n"`.

---

## 4. Hasil Pengujian & Dokumentasi Output

### A. Log Eksekusi pada Jupyter Notebook
```text
>> Port ESP32 terpilih: COM9
Terhubung ke ESP32 di COM9 @ 115200 baud

--- Mulai urutan kontrol motor ---
>> Motor ON
ESP32: ESP32 Motor Controller siap.
ESP32: Perintah: 1=ON, 0=OFF, +=naik, -=turun, PWM:xxx=set
ESP32: Motor ON, duty = 200
>> Kecepatan +10
ESP32: Kecepatan NAIK, duty = 210
>> Kecepatan +10
ESP32: Kecepatan NAIK, duty = 220
>> Kecepatan +10
ESP32: Kecepatan NAIK, duty = 230
>> Kecepatan -10
ESP32: Kecepatan TURUN, duty = 220
>> Kecepatan -10
ESP32: Kecepatan TURUN, duty = 210
>> Set PWM = 150
ESP32: Set duty = 150
>> Motor OFF
ESP32: Motor OFF, duty = 0
--- Urutan kontrol selesai ---
```

### B. Dokumentasi Tangkapan Layar
*(Lampirkan screenshot hasil eksekusi Jupyter Notebook Anda di bawah ini)*

![Output Jupyter PWM Naik Turun](output_pwm_naik_turun.png)

---

## 5. Kesimpulan Analisis
1. Perubahan metode pembacaan serial dari karakter tunggal menjadi *buffer string* berbatas `\n` memungkinkan pengiriman instruksi kompleks yang memuat kode operasi sekaligus nilai parameter (seperti `PWM:150`).
2. Karakteristik fisik motor DC pada Kit iMCLab membutuhkan nilai *duty cycle* awal yang cukup tinggi (`duty = 200` atau ~78,4%) saat transisi dari kondisi diam ke bergerak guna melewati batas *dead-zone* dan gesekan statis, namun setelah berputar motor tetap dapat beroperasi secara stabil meskipun nilai PWM diturunkan ke level yang lebih rendah (seperti `PWM:100` atau `PWM:150`).
3. Kombinasi fungsi pembatas nilai (*clamping* `0–255`) di sisi Python maupun di sisi firmware ESP32 menciptakan validasi berlapis yang menjaga sistem kendali motor tetap aman dari kesalahan input pengguna.