# Sesame 中文語音版

> **原作者聲明**
> 本專案改寫自 **[Dorian Todd](https://www.doriantodd.com/)** 的開源專案 **[Sesame Robot](https://github.com/dorianborian/sesame-robot)**（Apache-2.0）。機構設計、STL、Arduino 韌體、接線與組裝指南都出自原作者。語音模組的韌體則以 **[78/xiaozhi-esp32](https://github.com/78/xiaozhi-esp32)**（小智 AI，MIT）為基礎修改。
> 這份 README 是參考原作重寫的繁體中文版本，加入了我的語音控制擴充。英文原版 README 保留在 [README.en.md](README.en.md)。
> 兩個上游專案的授權檔仍保留，分別在 [LICENSE](LICENSE)（Apache-2.0）和 [xiaozhi-esp32/LICENSE](xiaozhi-esp32/LICENSE)（MIT）。

<img width="100%" alt="sesame-cover" src="docs/images/sesame-cover.gif" />

Sesame 是一隻用 ESP32 控制、靠 8 顆舵機走路的小型四足機器人，OLED 螢幕當臉，會依動作換表情。零件全部可以 3D 列印，電子材料約 US$50–60，需要基本焊接能力和 Arduino IDE 的使用經驗。

這個版本在原作上加了 **中文語音遙控**：對機器人說「停下」「前進」就會立刻動作。說「芝麻芝麻」喚醒後，可以用口語下指令，例如「跟大家揮手打招呼」，由雲端 AI 理解後決定要做的動作。

> **狀態：語音版尚未實機驗證。** 程式已完成單元測試，兩塊板的韌體也都能編譯，但還沒接上實際硬體測試。實測清單見[語音模組實測](#語音模組實測)。

---

## 這個版本多了什麼

| 項目 | 說明 |
|---|---|
| 雙板架構 | 機身維持原作的 **Lolin S2 Mini**，負責走路和表情。上蓋另加一個 **Voice Pod**，裡面是 ESP32-S3，負責收音、說話和 AI。兩塊板透過 Wi-Fi 溝通。 |
| 離線短指令 | 「停下 / 快停」「前進」「後退」「左轉」「右轉」。不用喚醒詞、不經過雲端，在 S3 本機辨識（ESP-SR MultiNet）。 |
| 雲端口語指令 | 說「芝麻芝麻」喚醒後講口語，雲端 LLM 透過 MCP tool 從 19 個原有動作中挑選，並搭配表情。 |
| 說話表情 | 機器人講話時 OLED 換成說話表情，講完恢復眨眼。 |
| 安全設計 | 語音觸發的移動一律有時間上限（最多 10 秒），由機身自己計時停下，S3 斷線也會停。「停下」在任何狀態都有效。移動指令只在機器人沒說話時接受，避免被自己的聲音觸發。另有實體停止鍵（GPIO 42），按下立刻停。 |
| 機身韌體 API | `POST /api/command` 新增 `duration_ms`（時間到自動停）和 `hold`（說話時暫停眨眼）。不帶這兩個欄位時，行為和原作完全相同。 |
| 中文文件 | 語音版零件表（含台灣通路價格）、中文接線圖、Voice Pod 外殼、設計文件。 |

---

## 專案結構

| 位置 | 內容 |
|---|---|
| [firmware/](firmware/README.md) | 機身（S2 Mini）的 Arduino 韌體，原作者的韌體加上語音 API 擴充 |
| [hardware/](hardware/README.md) | CAD、STL、PCB、零件表。語音版另有 [語音零件表](hardware/bom/voice-control-bom.md) 和 [Voice Pod 外殼](hardware/cad/voice-pod/README.md) |
| [docs/](docs/README.md) | 組裝與接線指南。中文接線圖：[雙板語音版](docs/wiring-guide/Sesame-voice-zh-TW.png)、[Distro Board V3.2](docs/wiring-guide/Sesame-V3.2-zh-TW.png)、[PDF](docs/wiring-guide/Sesame-circuit-zh-TW.pdf) |
| [xiaozhi-esp32/](xiaozhi-esp32/main/boards/sesame-voice/README.md) | 語音模組（ESP32-S3）的韌體，小智 AI 加上 `sesame-voice` 板子 |
| [docs/superpowers/](docs/superpowers/specs/2026-12-19-voice-control-design.md) | 語音版的設計文件與實作計畫 |
| [motor-testing/](motor-testing/README.md)、[software/](software/README.md) | 原作的舵機測試工具與周邊軟體介紹 |

---

## 原作功能

- **四足設計**：8 顆舵機，每隻腳 2 顆，共約 8 個自由度。
- **會變表情的臉**：128×64 OLED，表情會跟動作同步。
- **全部可列印**：為 PLA 設計，幾乎不需支撐。
- **網路控制**：可連 Wi-Fi，用網頁或 JSON API 遙控。
- **說話表情庫**：內建 `talk_*` 系列表情，本版的語音功能就是用這組表情。
- **Serial CLI 與網頁介面**：可以直接觸發動作、調整個別舵機。
- **內建動作**：走路、揮手、跳舞、指向、鞠躬、伏地挺身、休息等。

<img width="100%" alt="sesame-animations-gif" src="docs/images/sesame-animations.gif" />

---

## 開始製作

### 1. 準備零件

- **只做會走的機器人**：照原作的 [零件表](hardware/bom/README.md)。
  - 手焊版建議用 **Lolin S2 Mini**。
  - 不想手焊可以用 **[Sesame Distro Board V3.2](hardware/pcb/README.md)**。**只能選 V3.2**：V3.1、V3.0 無法正常使用，V2、V1 已淘汰。
  - 舵機要 8 顆 **180°** 的 MG90S（建議多買 2 顆備用）。
  - 電源用 2S 鋰電池（7.4V，持續放電 ≥ 3A）加降壓模組。原作用 Bambu Lab 14500 7.4V 800mAh，台灣買不到時的替代品見 [語音版零件表的電池替代品](hardware/bom/voice-control-bom.md#電池替代品)。
- **加語音**：再看 [語音版零件表](hardware/bom/voice-control-bom.md)，全部約 NT$3,000。
  - 建議先買「A. 語音模組」那一批，約 NT$800，在麵包板上確認能對話，再買機身零件。
  - **語音版目前只支援 S2 Mini 手焊版**。Distro Board V3.2 的 IO4–7 已經拿來接舵機，和語音模組的 I²S 腳位重疊。

### 2. 列印零件

照原作的 [列印指南](hardware/printing/README.md)：PLA、填充 8–10%、外牆 2 圈。語音版要另外印 Voice Pod 的 4 個零件，並換掉原本的上蓋，見 [Voice Pod 說明](hardware/cad/voice-pod/README.md)。

### 3. 組裝與接線

- 機身照原作的 [組裝指南](docs/build-guide/README.md) 和 [接線指南](docs/wiring-guide/README.md)。
- 語音版的整體接線看 [雙板語音版接線圖](docs/wiring-guide/Sesame-voice-zh-TW.png)。重點：
  - 兩路降壓模組各自供電：LM2596（A 路）**只給舵機**；MP1584EN（B 路）給 S2、OLED、S3 和功放。S2 不能接在 A 路，否則舵機一出力，電壓下降會讓它重開。**兩路正輸出不可並聯，GND 全部接在一起。**
  - B 路到 S2 VBUS、B 路到 S3 5V 腳，各串一顆 SS34 蕭特基二極體，防止 USB 的 5V 倒灌進電源線路和舵機。
  - MAX98357A 的 VIN 接 S3 的 5V 腳，不要接 3V3。INMP441 的 VDD 只能接 3V3。OLED 接 S2 的 3V3。
  - 降壓模組先不接負載，A 路調到 5.0–5.1V，B 路調到 5.2–5.3V（補二極體壓降），再接板子。
  - 接 USB 燒錄前仍建議先關電池開關。
  - 完整的電源架構和原因見 [語音版零件表的電源架構](hardware/bom/voice-control-bom.md#電源架構)。

### 4. 燒錄機身韌體（S2 Mini）

用 Arduino IDE 打開 [firmware/sesame-firmware-main.ino](firmware/sesame-firmware-main.ino)，細節見 [韌體說明](firmware/README.md)。

- 板子選 **LOLIN S2 Mini**，USB CDC On Boot 設為 Enabled。
- 函式庫：`ESP32Servo` **鎖定 3.0.9**（新版有多舵機互相干擾的 bug），以及 `Adafruit SSD1306`、`Adafruit GFX Library`。
- 語音版要讓機身連上 Wi-Fi：把 `ENABLE_NETWORK_MODE` 設為 `true` 並填入 2.4 GHz Wi-Fi，或用網頁介面的 Wi-Fi 設定。
- 也可以在 WSL 用 arduino-cli 編譯：`bash firmware/tools/build.sh`

### 5. 燒錄語音模組韌體（ESP32-S3）

需要 WSL 裡的 ESP-IDF 6.0.1 以上（目前用 `release/v6.1`）。在專案根目錄執行：

```bash
SESAME_HOST=<機身 S2 的 IP> bash xiaozhi-esp32/scripts/sesame/build.sh sesame-voice
```

- 不帶 `SESAME_HOST` 時，預設用 `sesame-robot.local`（mDNS）找機身。網路不支援 mDNS 時才需要填固定 IP。
- ESP-IDF 不能在有空格的路徑下編譯，所以腳本會先把 `xiaozhi-esp32/` 同步到 WSL 的 `~/sesame-xiaozhi-build`，韌體輸出在 `~/sesame-xiaozhi-build/build/`。
- 不要用小智原本的 `scripts/build.py` 編這塊板子：它會換掉自訂喚醒詞，離線指令就不會有作用。
- 第一次開機要讓 S3 連上 Wi-Fi，並到 [xiaozhi.me](https://xiaozhi.me) 綁定裝置（小智的標準流程）。細節見 [sesame-voice 板子說明](xiaozhi-esp32/main/boards/sesame-voice/README.md)。

### 6. 設計自己的動作（選用）

原作者的 **[Sesame Studio](https://github.com/dorianborian/sesame-studio)** 可以在 3D 畫面裡擺姿勢、排動作、畫 OLED 表情，再匯出成韌體程式碼。

---

## 語音操作

| 你說 | 機器人 | 什麼時候有效 |
|---|---|---|
| 停下 / 快停 | 立刻停止 | 任何時候，包括它正在講話或聽你講話 |
| 前進 / 後退 | 走約 3 秒後自己停 | 閒置，且它講完話滿 1.5 秒 |
| 左轉 / 右轉 | 轉約 2 秒後自己停 | 同上 |
| 芝麻芝麻 → 口語句子 | 雲端 AI 理解後做動作、回話 | 喚醒後 |

- **實體停止**：按一下 Voice Pod 上的停止鍵（接 S3 的 GPIO 42 與 GND），按下就送出停止。沒裝停止鍵時，也可以按住 BOOT 鍵約 1.5 秒；BOOT 短按是開始或結束對話。
- 雲端對話預設使用小智官方伺服器（位於中國）。介意的話可以自架開源伺服器（目前未設定）。
- 辨識率、舵機噪音的影響、語音觸發到動作的延遲，都還要等實機測試。

---

## 語音模組實測

零件到貨後，照這兩份清單逐項測試：

- 機身 API：[firmware/README.md 的 Voice-Control Field Tests](firmware/README.md)（用 `curl`）
- 語音模組：[xiaozhi-esp32/docs/sesame-voice-spike.md](xiaozhi-esp32/docs/sesame-voice-spike.md)，包括說話中喊停、說話中說「前進」不可觸發、S2 斷線、實體停止鍵等 7 項

---

## 已知限制

- 「停止」靠網路傳送，不會切斷舵機電源。
- 語音模組沒有回音消除，所以機器人說話時不接受移動指令。
- `hold` 沒有逾時：S3 在說話中途斷電時，機身會一直不眨眼，直到收到下一個指令。

---

## 原作相關專案

以下都是原作社群的專案，與本中文版無關，列出方便參考：

- **[Sesame Studio](https://github.com/dorianborian/sesame-studio)**：動作與表情編輯器，作者 Dorian Todd。
- **[Sesame Simulator](https://one-for-all.github.io/sesame-robot-sim/)**：瀏覽器裡的 3D 物理模擬，作者 Jay Li。
- **[Sesame ML Tools](https://github.com/lukehollis/sesame-ml)**：世界模型、策略評估與 RL 微調工具，作者 Luke Hollis。
- **[Sesame Companion App](https://github.com/dorianborian/sesame-companion-app)**：在電腦上跑的 Python 語音控制程式，作者 Dorian Todd。不想加硬體時，可以先用它試語音控制。
- 原作者的 [教學影片](https://www.youtube.com/watch?v=NIgoQVQF_Ng)、[發表影片](https://www.youtube.com/watch?v=1UDsWkcQZhc) 與 [Discord](https://discord.gg/XDXkhQd8bC)。

---

## 授權與致謝

- **Sesame Robot**：© Dorian Todd，[Apache License 2.0](LICENSE)。機構、STL、PCB、原始韌體、組裝與接線指南都來自原作。
- **xiaozhi-esp32**：© 78/xiaozhi-esp32 專案貢獻者，[MIT License](xiaozhi-esp32/LICENSE)。語音模組的收音、喚醒、雲端對話與 TTS 都是小智的功能。
- **本中文版的修改**：語音控制擴充（機身 API、`sesame-voice` 板子、離線指令、Voice Pod）、中文文件與接線圖。修改的部分依上游授權一併釋出。
- 依 Apache-2.0 第 4 條，修改過的檔案應註明有修改。本版修改過的原作檔案主要是 `firmware/sesame-firmware-main.ino`、`firmware/README.md` 以及這份 README。詳細變更見 [設計文件](docs/superpowers/specs/2026-12-19-voice-control-design.md)。
