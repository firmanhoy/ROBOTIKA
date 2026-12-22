# Laporan Riset Modul 3: Sistem Telemetri RPM & Pengendalian PWM Berbasis IoT Cloud Blynk pada Kit iMCLab

**Tanggal Eksperimen:** 17 September 2026  
**File Kode Sumber:** `imclab_Blynk_kelas.ino`  
**Topik:** Akuisisi Sensor Kecepatan Putar (Encoder RPM) dengan Hardware Interrupt (`IRAM_ATTR`) dan Sinkronisasi Dua Arah (Serial & Blynk IoT)  

---

## 1. Tujuan Eksperimen (Goals)
1. Mengimplementasikan pembacaan sensor kecepatan putar motor DC (*optocoupler/rotary encoder*) menggunakan mekanisme *Hardware External Interrupt* pada ESP32.
2. Menerapkan teknik *software debouncing* pada level mikrodetik untuk mengeliminasi *noise* sinyal pulsa sensor.
3. Mengintegrasikan Kit iMCLab dengan platform *cloud* **Blynk IoT** untuk pemantauan RPM secara *real-time* dan pengendalian siklus kerja PWM dari jarak jauh (*remote control*).
4. Merancang sinkronisasi status (*state synchronization*) dua arah antara kontrol lokal (UART Serial Monitor) dan kontrol *cloud* (Virtual Pin Blynk).

---

## 2. Arsitektur Perangkat Keras & Pemetaan Virtual Pin Blynk

### A. Konfigurasi Pin Fisik ESP32
| Komponen / Fungsi | Pin GPIO ESP32 | Mode / Konfigurasi | Keterangan Teknis |
| :--- | :---: | :---: | :--- |
| **LED Indikator (`ledPin`)** | GPIO 2 | `OUTPUT` | Menyala saat `dutyCycle > 0` |
| **Input Driver Motor (`motor1Pin1`, `motor1Pin2`)** | GPIO 27, GPIO 26 | `OUTPUT` | Konfigurasi `HIGH` dan `LOW` (putar maju) |
| **Enable PWM (`enable1Pin`)** | GPIO 12 | `OUTPUT` (PWM Ch. 0) | Frekuensi 30 kHz, resolusi 8-bit (`0–255`) |
| **Sensor Encoder RPM (`pin_rpm`)** | GPIO 13 | `INPUT_PULLUP` | Mode Interrupt `FALLING`, piringan 2 lubang (`HOLES = 2`) |

### B. Pemetaan Datastream (Virtual Pin) Blynk
| Virtual Pin | Arah Data | Fungsi / Widget pada Blynk | Rentang Nilai |
| :---: | :---: | :--- | :---: |
| **`V0`** | ESP32 $\rightarrow$ Blynk | Menampilkan nilai **RPM** motor secara *real-time* | Float (`0.0 - max RPM`) |
| **`V1`** | ESP32 $\rightarrow$ Blynk | Indikator pembacaan nilai **PWM (Duty Cycle)** aktif | Integer (`0 - 255`) |
| **`V2`** | Dua Arah (Sync) | **Slider Kontrol PWM** untuk mengatur kecepatan dari Blynk | Integer (`0 - 255`) |
| **`V3`** | Dua Arah (Sync) | **Switch/Button ON-OFF** untuk menyalakan/mematikan motor | Boolean (`0` atau `1`) |

---

## 3. Analisis Mendalam Fungsi Kode

### A. Akuisisi Pulsa Encoder dengan Interrupt (`IRAM_ATTR isr()`)
Pembacaan putaran motor tidak dilakukan dengan teknik *polling* di dalam `loop()` agar tidak kehilangan pulsa saat ESP32 sibuk berkomunikasi dengan server WiFi/Blynk. Sebagai solusinya, digunakan *Interrupt Service Routine* (ISR) yang disimpan langsung di dalam *Internal RAM* (`IRAM_ATTR`) agar waktu eksekusinya sangat cepat:
```cpp
void IRAM_ATTR isr() {
  unsigned long now = micros();
  if (now - lastPulseTime > DEBOUNCE_US) {
    rev++;
    lastPulseTime = now;
  }
}
```
* **Pemicu (`FALLING`):** Interrupt dipicu setiap kali sinyal pada `GPIO 13` turun dari `HIGH` ke `LOW` akibat celah piringan encoder melewati sensor optik.
* **Filter Debounce (`DEBOUNCE_US = 500`):** Jika selisih waktu antar-pulsa kurang dari $500\ \mu\text{s}$ ($0,5\ \text{ms}$), pulsa tersebut diabaikan sebagai *electrical noise* atau pantulan sinyal.

### B. Algoritma Perhitungan Kecepatan Putar (`hitungRPM()`)
Perhitungan dilakukan setiap interval $\Delta t = 1000\ \text{ms}$ ($1\ \text{detik}$) menggunakan fungsi non-blocking `millis()`:
1. Interrupt dinonaktifkan sementara (`detachInterrupt`) untuk mencegah kondisi *race condition* saat variabel `rev` dibaca dan di-reset.
2. Karena piringan encoder memiliki 2 lubang (`HOLES = 2`), maka dalam 1 putaran penuh menghasilkan 2 pulsa interrupt. Jumlah putaran per detik (*rotations per second*) dan nilai RPM dihitung dengan persamaan:
   $$\text{RPS} = \frac{\text{rev}}{\text{HOLES}} = \frac{\text{rev}}{2}$$
   $$\text{RPM} = \text{RPS} \times 60 = \left(\frac{\text{rev}}{2}\right) \times 60$$
3. Variabel `rev` dikembalikan ke `0`, dan interrupt diaktifkan kembali (`attachInterrupt`).

### C. Mekanisme Telemetri & Sinkronisasi Blynk
* **Pengiriman Terjadwal (`BlynkTimer`):** Fungsi `kirimKeBlynk()` dijalankan otomatis setiap `1000 ms` melalui `timer.setInterval(1000L, kirimKeBlynk)` untuk memperbarui grafik RPM (`V0`) dan status PWM (`V1`, `V2`, `V3`) tanpa memblokir proses utama di `loop()`.
* **Sinkronisasi Saat Reconnect (`BLYNK_CONNECTED()`):** Memanggil `Blynk.syncVirtual(V2)` dan `Blynk.syncVirtual(V3)` agar ESP32 langsung mengambil posisi terakhir Slider dan Tombol dari *cloud* apabila koneksi WiFi sempat terputus.
* **Kontrol Jarak Jauh (`BLYNK_WRITE(V2)` & `BLYNK_WRITE(V3)`):**
  * Saat pengguna menggeser Slider `V2`, nilai parameter dibatasi menggunakan `constrain(param.asInt(), 0, 255)` dan langsung diterapkan ke motor melalui `applyMotor()`.
  * Saat tombol `V3` ditekan ke posisi ON sementara `dutyCycle` bernilai `0`, sistem otomatis memberikan nilai awal `dutyCycle = 200` agar motor langsung berputar.

### D. Parser Perintah Serial Multi-Instruksi
Selain melalui Blynk, fungsi `loop()` mengumpulkan karakter serial ke dalam buffer `inputString` hingga mendeteksi karakter *newline* (`\n` atau `\r`), yang mendukung 6 instruksi lokal:
* `'1'` : Menyalakan motor (default PWM 200 jika sebelumnya 0).
* `'0'` : Mematikan motor (PWM = 0).
* `'+'` : Menaikkan nilai PWM sebesar `DUTY_STEP` (+10) hingga batas maksimum 255.
* `'-'` : Menurunkan nilai PWM sebesar `DUTY_STEP` (-10) hingga batas minimum 0.
* `'PWM:xxx'` : Mengatur nilai PWM secara spesifik (mengambil angka mulai indeks ke-4 melalui `inputString.substring(4).toInt()`).
* `'R'` / `'r'` : Menampilkan laporan nilai RPM dan PWM saat itu juga ke Serial Monitor.

Setiap perubahan yang dilakukan lewat Serial Monitor akan memanggil `applyMotor()` yang di dalamnya terdapat `Blynk.virtualWrite(V1, V2, V3)`, sehingga tampilan di aplikasi Blynk ikut berubah secara sinkron.

---

## 4. Hasil Pengujian & Dokumentasi Output

### A. Log Output Serial Monitor
```text
================================
iMCLab + Blynk Ready
================================
1 = ON
0 = OFF
+ = PWM naik
- = PWM turun
PWM:200
R = lihat RPM
Motor ON | PWM=200 | RPM=0.0
PWM NAIK | PWM=210 | RPM=...
Set PWM | PWM=150 | RPM=...
RPM = ... | PWM = 150
Motor OFF
```

### B. Dokumentasi Pengujian (Serial Monitor & Dashboard Blynk)
*(Lampirkan screenshot Serial Monitor dan tampilan Dashboard Blynk Anda di bawah ini)*

![Output Serial Monitor Blynk](serial_blynk_rpm.png)
![Dashboard Blynk iMCLab](dashboard_blynk.png)

---

## 5. Kesimpulan Analisis
1. Penggunaan *hardware interrupt* (`IRAM_ATTR`) yang dikombinasikan dengan penjadwalan non-blocking (`millis()` dan `BlynkTimer`) memungkinkan ESP32 menghitung frekuensi pulsa encoder secara akurat sembari menjaga koneksi jaringan TCP/IP ke server Blynk tetap stabil.
2. Penerapan *software debounce* sebesar $500\ \mu\text{s}$ sangat penting pada sensor optik/encoder motor DC untuk mencegah lonjakan pembacaan RPM palsu akibat getaran mekanis maupun *switching noise* dari sinyal PWM 30 kHz.
3. Arsitektur *dual-control* (Serial UART dan Cloud Blynk) berhasil disinkronkan dengan memusatkan seluruh perubahan aktuator pada satu fungsi tunggal (`applyMotor()`), sehingga tidak terjadi konflik status antara pengendali lokal dan pengendali jarak jauh.