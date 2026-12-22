# Laporan Riset Modul 5: Arsitektur Pemrograman Over-The-Air (OTA) Firmware Update pada ESP32 (Local UDP, SoftAP Web Server, & Cloud Blynk.Air)

**File Kode Sumber:** `basic_OTA.ino`, `AP_MODE_ESP2SOTA.ino`, `Blynk_OTA.ino`  
**Topik:** Komparasi Metode Pembaruan Firmware Nirkabel (OTA) dan Implementasi Manajemen Waktu Non-Blocking Berbasis IoT Cloud Blynk  

---

## 1. Tujuan Eksperimen (Goals)
1. Memahami konsep dan mekanisme pembaruan firmware secara nirkabel (*Over-The-Air* / OTA) pada mikrokontroler ESP32 tanpa ketergantungan pada koneksi kabel fisik USB-UART.
2. Mengimplementasikan dan membandingkan tiga topologi jaringan OTA yang berbeda:
   * **Local Network IDE OTA (`ArduinoOTA`):** Berbasis *Station Mode* (`WIFI_STA`) menggunakan protokol mDNS dan UDP.
   * **Standalone Web Server OTA (`ESP2SOTA`):** Berbasis *Access Point Mode* (`WIFI_AP`) dengan server HTTP lokal mandiri.
   * **Cloud-Managed IoT OTA (`Blynk.Air`):** Berbasis *HTTP Client Stream Pull* terintegrasi dengan dashboard kendali jarak jauh.
3. Menerapkan teknik pemrograman *non-blocking multitasking* menggunakan `millis()` untuk menjaga stabilitas komunikasi *cloud* sekaligus mengendalikan aktuator/indikator secara *real-time*.

---

## 2. Komparasi Arsitektur Ketiga Metode OTA

| Parameter Pembanding | 1. `basic_OTA.ino` (ArduinoOTA) | 2. `AP_MODE_ESP2SOTA.ino` (ESP2SOTA) | 3. `Blynk_OTA.ino` (Blynk.Air Cloud) |
| :--- | :--- | :--- | :--- |
| **Mode Wi-Fi ESP32** | `WIFI_STA` (Terhubung ke Router/Hotspot `"ayam goreng"`) | `WIFI_AP` (Memancarkan Wi-Fi sendiri `"ESP2SOTA"`) | `WIFI_STA` (Terhubung ke Router/Hotspot `"ayam goreng"` + Internet) |
| **Protokol & Port** | UDP & mDNS (Port `3232`) | HTTP Web Server (Port `80`, IP Statis `10.10.10.1`) | TCP/IP Blynk Cloud & HTTP GET Stream (`InternalPinOTA`) |
| **Media Pengunggah** | Langsung dari Arduino IDE (*Network Port*) | Web Browser (`http://10.10.10.1`) dengan file `.bin` | Dashboard Cloud **Blynk.Air** dengan file `.bin` |
| **Kebutuhan Internet** | Tidak perlu (Cukup 1 jaringan LAN/Wi-Fi lokal) | Tidak perlu router & tidak perlu internet sama sekali | Wajib terhubung ke internet |
| **Metode Timing LED (GPIO 2)** | *Blocking* (`delay(250)` — Kedip cepat) | *Blocking* (`delay(1250)` — Kedip lambat) | *Non-Blocking* (`millis()` — Dinamis `100–2000 ms` via Slider `V0`) |

---

## 3. Analisis Mendalam Fungsi Kode per Sub-Eksperimen

### A. Sub-Eksperimen 1: Local Network OTA (`basic_OTA.ino`)
1. **Inisialisasi Jaringan & Keamanan Autentikasi:**
   ESP32 beroperasi pada mode `WIFI_STA` dan terhubung ke SSID `"ayam goreng"`. Apabila koneksi gagal (`WiFi.waitForConnectResult() != WL_CONNECTED`), sistem otomatis melakukan *reboot* (`ESP.restart()`) setelah jeda 5 detik. Keamanan transmisi OTA dilindungi menggunakan `ArduinoOTA.setPassword("admin")` yang menerapkan *hashing* **PBKDF2-HMAC-SHA256** sebanyak 10.000 iterasi untuk mencegah injeksi firmware ilegal di jaringan lokal.
2. **Event-Driven Callback Handling:**
   Pustaka `ArduinoOTA` memantau siklus pembaruan melalui empat *callback*:
   * `onStart()`: Mengidentifikasi target partisi yang diperbarui, apakah kode program (`U_FLASH` / *"sketch"*) atau sistem berkas (`U_SPIFFS` / *"filesystem"*).
   * `onProgress()`: Menghitung persentase penerimaan paket data $\left(\frac{\text{progress}}{\text{total} / 100}\right)$ dan mencetaknya ke Serial Monitor setiap interval `500 ms`.
   * `onEnd()` & `onError()`: Menangani penyelesaian proses flashing maupun diagnosis 5 kode kegagalan (`OTA_AUTH_ERROR`, `OTA_BEGIN_ERROR`, `OTA_CONNECT_ERROR`, `OTA_RECEIVE_ERROR`, `OTA_END_ERROR`).
3. **Eksekusi Loop:**
   Fungsi `ArduinoOTA.handle()` wajib dipanggil secara terus-menerus di dalam `loop()` untuk mendengarkan paket *broadcast* UDP dari Arduino IDE sembari mengedipkan LED pada `GPIO 2` setiap `250 ms`.

### B. Sub-Eksperimen 2: Standalone Access Point Web OTA (`AP_MODE_ESP2SOTA.ino`)
1. **Konfigurasi SoftAP & IP Statis:**
   Metode ini dirancang untuk kondisi lapangan (*field deployment*) tanpa infrastruktur router Wi-Fi. ESP32 bertindak sebagai *Access Point* (`WIFI_AP`) dengan SSID `"ESP2SOTA"` dan password `"123456789abc"`. Konfigurasi jaringan ditetapkan secara statis melalui `WiFi.softAPConfig()` pada alamat IP **`10.10.10.1`** dengan *subnet mask* **`255.255.255.0`**.
2. **Layanan HTTP WebServer & Integrasi `ESP2SOTA`:**
   * Objek `WebServer server(80)` membuka layanan HTTP pada port 80.
   * Rute `/myurl` (`HTTP_GET`) disediakan sebagai *endpoint* uji konektivitas yang mengirimkan respon HTTP `200` bertipe `text/plain` berisi `"Hello there!"`.
   * Pemanggilan `ESP2SOTA.begin(&server)` menyuntikkan halaman antarmuka web OTA ke dalam server HTTP, sehingga pengguna cukup mengunggah hasil kompilasi biner (`.bin`) melalui *browser*.
3. **Verifikasi Visual Pasca-Update:**
   Perubahan periode kedip LED pada `GPIO 2` dari `250 ms` (pada `basic_OTA.ino`) menjadi `1250 ms` (pada `AP_MODE_ESP2SOTA.ino`) berfungsi sebagai bukti fisik instan bahwa partisi *flash* telah berhasil ditimpa oleh firmware baru.

### C. Sub-Eksperimen 3: Cloud-Managed OTA & Kontrol Real-Time (`Blynk_OTA.ino`)
1. **Manajemen Versi & Mekanisme `InternalPinOTA` (Blynk.Air):**
   * Makro `#define BLYNK_FIRMWARE_VERSION "0.1.1"` menjadi penanda identitas versi firmware. Saat pertama kali diunggah melalui kabel USB menggunakan versi `"0.1.0"`, pengguna dapat mengekspor file biner (*Sketch $\rightarrow$ Export Compiled Binary*) dengan versi `"0.1.1"` lalu mengunggahnya ke *dashboard* **Blynk.Air**.
   * Ketika *deployment* dimulai dari *cloud*, fungsi `BLYNK_WRITE(InternalPinOTA)` menangkap URL unduhan (`otaUrl = param.asString()`), mematikan LED indikator, dan memutus koneksi reguler Blynk (`Blynk.disconnect()`).
   * Pustaka `HTTPClient` melakukan permintaan `http.GET()` ke URL tersebut, lalu meneruskan *stream* data TCP (`WiFiClient& client = http.getStream()`) langsung ke modul partisi memori melalui `Update.begin(contentLength)` dan `Update.writeStream(client)`. Jika jumlah byte yang ditulis sesuai dengan `contentLength` dan `Update.isFinished()` bernilai *true*, ESP32 langsung melakukan `ESP.restart()` untuk memuat firmware versi `0.1.1`.
2. **Pengendalian Interval Kedip Non-Blocking (`V0` & `millis()`):**
   * Penggunaan `delay()` dihindari sepenuhnya pada `Blynk_OTA.ino` karena dapat menyebabkan *heartbeat timeout* pada koneksi Blynk.
   * Sebagai gantinya, digunakan dua *timer* berbasis `millis()`:
     1. **Timer Kedip LED (`lastBlinkTime`):** Membalik logika `ledState = !ledState` setiap kali selisih waktu mencapai `intervalBlink`. Nilai `intervalBlink` diatur secara dinamis melalui *Slider* pada Web Dashboard Blynk (`BLYNK_WRITE(V0)`) dengan pembatasan nilai `constrain(nilaiSlider, 100, 2000)` (rentang `100 ms` hingga `2000 ms`).
     2. **Timer Telemetri Serial (`lastPrintTime`):** Mencetak laporan status versi firmware, nilai interval aktif, dan kondisi logika LED setiap `1000 ms` (1 detik).

---

## 4. Hasil Pengujian & Dokumentasi Output

### A. Log Serial Monitor pada `Blynk_OTA.ino`
```text
Menghubungkan ke Wi-Fi 'ayam goreng' & Server Blynk...
[WEB DASHBOARD] Interval kedip diubah ke: 500 ms
Blynk Firmware Version: 0.1.0 | Interval Kedip: 500 ms | LED: NYALA
Blynk Firmware Version: 0.1.0 | Interval Kedip: 500 ms | LED: MATI

[OTA] Menerima pembaruan firmware dari Blynk.Air...
[OTA] Mengunduh dari: http://...
[OTA] Update 100% Berhasil! Me-restart ESP32...

Menghubungkan ke Wi-Fi 'ayam goreng' & Server Blynk...
Blynk Firmware Version: 0.1.1 | Interval Kedip: 500 ms | LED: NYALA
```

### B. Dokumentasi Pengujian
*(Lampirkan screenshot proses OTA Arduino IDE, halaman web 10.10.10.1 ESP2SOTA, dan dashboard pengiriman Blynk.Air Anda di bawah ini)*

![Output Basic ArduinoOTA](ota_basic_ide.png)
![Output AP Mode ESP2SOTA](ota_ap_esp2sota.png)
![Output Cloud Blynk.Air OTA](ota_blynk_air.png)

---

## 5. Kesimpulan Analisis
1. Pemilihan metode *Over-The-Air* (OTA) sangat bergantung pada skenario penempatan perangkat: **ArduinoOTA (`basic_OTA.ino`)** unggul untuk tahap *prototyping* cepat di jaringan lokal; **SoftAP (`AP_MODE_ESP2SOTA.ino`)** ideal untuk pemeliharaan perangkat mandiri di area tanpa akses internet; sedangkan **Blynk.Air (`Blynk_OTA.ino`)** merupakan solusi paling relevan untuk pembaruan masal jarak jauh (*IoT fleet management*) melalui internet.
2. Pada sistem IoT berbasis *cloud* seperti `Blynk_OTA.ino`, penggantian fungsi *blocking* `delay()` menjadi penjadwalan *non-blocking* berbasis `millis()` bersifat mutlak agar siklus `Blynk.run()` dapat terus dieksekusi tanpa terputus oleh beban pemrosesan indikator maupun aktuator.
3. Mekanisme validasi ukuran paket data (`written == contentLength`) pada pustaka `<Update.h>` memastikan integritas file biner yang diunduh melalui HTTP sebelum sistem diizinkan beralih ke partisi *boot* yang baru, sehingga mencegah terjadinya kegagalan sistem (*bricking*) akibat unduhan yang terputus di tengah jalan.