# Sesame 語音遙控設計（小智改版）

日期：2026-12-19
狀態：草稿，待使用者核准

## 1. 目的與動機

用聲音遙控 Sesame 四足機器人做事。重點是指令要聽得準、反應要快、動作要安全；聊天是次要的。

使用者要「混合」模式：

- **離線短指令**：例如「停下」「前進」，不需要喚醒詞，也不經過雲端，在機身上直接辨識、直接執行。
- **雲端口語指令**：先說喚醒詞，再講口語句子，例如「跟大家揮手打招呼」。由雲端 LLM 理解後挑選動作執行。

## 2. 目標、非目標、反目標

**目標**
- 機身上的 ESP32-S3 能離線辨識一小組中文短指令，並立刻讓機器人動作或停止。
- 說喚醒詞後，可以用口語讓 LLM 從 Sesame 現有動作中挑選執行，並搭配表情。
- 機器人說話時，OLED 換成說話表情（`talk_*`）。
- 任何經由語音觸發的移動都有時間上限，由 S2 自己計時停止。

**非目標**
- 不把步態移植到 S3（單板整合），也不改 Sesame 的步態與動作本身。
- 不自架小智伺服器。第一版使用官方 xiaozhi.me，之後有需要再評估。
- 不重新設計機身外殼。S3 和喇叭先外掛，空間問題另外處理。
- 不做英文語音。

**反目標**（技術上能動，仍算失敗的情況）
- 「停下」說了卻沒停，或要等雲端回應才停。
- S3 斷線、當機或網路中斷時，機器人繼續走下去。
- 改了 S2 韌體，卻讓既有的 Web UI、Serial CLI 或官方 Companion App 行為改變。

## 3. 限制條件

- **硬體尚未購買。**本輪只能驗證到「能編譯」，實機測試要等零件到貨。材料清單見既有 artifact「Sesame 語音版材料清單」。
- **兩塊板分工**：Lolin S2 Mini 跑 Sesame 官方 Arduino 韌體，負責步態與 OLED；ESP32-S3 N16R8 跑小智（ESP-IDF，6.0.1 以上），負責麥克風 INMP441、功放 MAX98357A 與 AI。
- 兩板經同一個 2.4 GHz Wi-Fi，以 HTTP 溝通。
- **小智的 MultiNet 離線辨識**只在 ESP32-S3/P4 加 PSRAM 上可用。中文指令詞必須寫成拼音、不能含數字，官方文件記載 S3 最多 200 個指令詞。
- **腳位**（取自材料清單，依小智 `bread-compact-wifi` 設定）：
  - INMP441：WS=4、SCK=5、SD=6
  - MAX98357A：DIN=7、BCLK=15、LRC=16

## 4. 考慮過的做法

| | 做法 | 取捨 |
|---|---|---|
| **A（選定）** | S3 跑小智的 fork：離線指令走 MultiNet 直接打 HTTP；口語句子走小智原本的雲端流程，透過 MCP tool 打 HTTP | 收音、喚醒、TTS、雲端連線都沿用小智，預估 5–8 天。代價是要維護 fork、合併上游，預設伺服器在中國 |
| B | 自己寫 S3 韌體：ESP-SR 加上自己串雲端 STT、LLM、TTS | 完全掌控，但預估 3–5 週，大部分時間在重做小智已有的功能 |
| C | 電腦端 Python 做混合辨識，再遙控機器人 | 不用等零件，但麥克風不在機身上，最後還是要搬到 S3 |

使用者選 A，理由是最接近「機器人自己聽、短指令馬上停、長句交給 AI」的目標，工時也最短。

## 5. 已決定的部分

### 5.1 S2 端（本 repo：`firmware/sesame-firmware-main.ino`）

現況（已讀原始碼確認）：
- `POST /api/command` 接受 `{"command":"wave","face":"happy"}`；只帶 `face` 時只換表情；`command:"stop"` 會清空 `currentCommand`。
- 動作迴圈在等待時會持續處理 HTTP（`pressingCheck`、`delayWithFace` 內有 `server.handleClient()`），並在 `currentCommand` 改變時中斷。所以「停」可以在步態途中生效，不必等一個循環跑完。
- 移動指令（`forward`、`backward`、`left`、`right`）會一直執行到收到 `stop`。
- 已有 mDNS（`sesame-robot.local`）與 `GET /api/status`。

變更：
- `POST /api/command` 新增選用欄位 `duration_ms`（整數）。有帶時，S2 記下截止時間，時間到就自動把 `currentCommand` 設為空字串，效果等同收到 `stop`，機器人回到站姿。
- 截止時間的檢查要放在 `pressingCheck` 這類動作中途的等待點，確保步態途中也能準時停下，不只在 `loop()` 檢查。
- **沒帶 `duration_ms` 時行為完全不變**，維持對 Web UI、Companion App 的相容性。安全上限由語音端保證每次都會帶這個欄位。
- 收到新指令或 `stop` 時，清除舊的截止時間。
- `duration_ms` 上限為 10000 ms，超過的值會被夾到 10000，避免語音端出錯時送出一個超長時間。
- **說話表情不被眨眼蓋掉**：現況是站姿/休息後 S2 會進入閒置動畫（`enterIdle()`），`updateIdleBlink()` 每 3–7 秒把表情換回 `idle`，而 face-only 請求不會離開閒置，所以 `talk_*` 幾秒內就會被蓋掉。變更：face-only 請求新增選用欄位 `"hold": true`，帶了就暫停閒置眨眼，直到下一個不帶 `hold` 的 face 請求或任何動作指令。沒帶時行為不變。*（實作者的決定，為了維持既有用戶端行為。）*
- 網路模式：照 README 設定 `ENABLE_NETWORK_MODE` 與 Wi-Fi 帳密，或使用既有的 Wi-Fi 設定頁。這只是設定，不是程式變更。

### 5.2 S3 端（小智 fork）

**位置**：fork 或 clone `78/xiaozhi-esp32` 到 `F:\sesame robot\xiaozhi-esp32`，獨立於本 repo，在自己的 branch 上開發。

**自訂 board**：以 `main/boards/bread-compact-wifi` 為基礎，新增 `main/boards/sesame-voice`，腳位與上一節相同；不接螢幕，表情交由 Sesame 的 OLED 顯示。

**Sesame HTTP client**（新模組）：
- 對 S2 發 `POST /api/command`，S2 位址由設定項提供，預設 `sesame-robot.local`。
- 非阻塞：不可卡住音訊或主任務。
- 失敗時記 log，不重試移動指令；`stop` 失敗時再重送一次。

**離線指令**（MultiNet）：

| 說法 | 拼音 | 送給 S2 |
|---|---|---|
| 停下 / 快停 | ting xia / kuai ting | `stop` |
| 前進 | qian jin | `forward`，3000 ms |
| 後退 | hou tui | `backward`，3000 ms |
| 左轉 / 右轉 | zuo zhuan / you zhuan | `left` / `right`，2000 ms |

- 喚醒詞為「芝麻芝麻」（zhi ma zhi ma）。
- 原始碼現況（已讀，main branch）：
  - `custom_wake_word.cc` 會把 `index.json` 裡所有 `commands` 註冊進 MultiNet，但只有 `action == "wake"` 會觸發 callback，其他 action 辨識到也不會有反應。
  - 命中一次後 `running_ = false`，必須重新 `Start()`。
  - `application.cc` 的喚醒處理一律會開啟雲端音訊通道。
- 變更：
  - 讓非 `wake` 的 action 也能通知外部。callback 要帶出 action 名稱與指令文字。
  - 在 `Application` 加分支：收到 Sesame 指令時，直接呼叫 Sesame HTTP client，不開雲端通道，並重新啟用偵測。
  - 繁重的工作要經 `Schedule()` 移出音訊執行緒。
- 指令表放在 `index.json`（assets 路徑）。若改用 Kconfig fallback 路徑，原本只支援單一喚醒詞，需要擴充。實際採用哪一條由實作者評估，見第 6 節。
- **何時能觸發**（使用者已決定）：
  - 「停下 / 快停」在任何狀態都有效：Idle、Listening、Speaking，以及動作執行中。
  - 「前進 / 後退 / 左轉 / 右轉」只在 Idle 狀態有效，其他狀態辨識到也忽略。理由是 INMP441 + MAX98357A 沒有回音消除參考訊號，機器人自己的 TTS 或旁人說話可能誤觸發移動。
  - 維持既定零件（INMP441 + MAX98357A），不改用帶 codec 的板子。
- **先做 spike**（使用者已決定）：S3 端的程式先把這部分做出來；零件到貨後，第一個實測項目就是驗證「在 Listening 與 Speaking 時，MultiNet 能辨識『停下』並送出 `stop`」。小智預設在聆聽中不做喚醒偵測（`WAKE_WORD_DETECTION_IN_LISTENING` 預設關閉）。spike 結果決定後續做法；若做不到，要記錄限制並告知使用者，再繼續其餘工作。
- **實體停止鍵**（使用者已決定）：S3 上有一顆按鍵，按下就送 `stop` 給 S2，作為不依賴語音的保險。優先使用開發板上既有的按鍵；若小智已把它當成對話鍵（例如 BOOT 鍵），則改用長按或另接一顆按鍵到空閒 GPIO，由實作者依小智現有按鍵用法決定。

**雲端 MCP tools**（依 `otto-robot/otto_controller.cc` 的寫法）：
- `self.sesame.action`：執行一個動作，參數為 `action`、`face`（選用）、`seconds`（選用）。
  - `action` 限定為 Sesame 現有指令：forward、backward、left、right、rest、stand、wave、dance、swim、point、pushup、bow、cute、freaky、worm、shake、shrug、dead、crab。
  - 移動類一律帶 `duration_ms`，預設 3 秒，上限 10 秒。
- `self.sesame.stop`：立即停止。
- `self.sesame.face`：只換表情。
- tool 描述用中文寫，讓 LLM 知道各動作的意思。

**說話表情同步**：小智進入 Speaking 時送 `{"face":"talk_happy","hold":true}`（或依情緒對應的 `talk_*`），回到 Idle 時送不帶 `hold` 的 `{"face":"idle"}`，讓 S2 恢復閒置眨眼。這個表情請求不可中斷正在進行的動作；S2 的 face-only 請求本來就不會中斷。

## 6. 留給實作者決定

- 離線指令表要走 `index.json` assets 路徑，還是擴充 Kconfig fallback 路徑：看哪一條在麵包板 board 上比較好建置與燒錄。
- mDNS `.local` 名稱在 ESP-IDF 端的解析方式：例如 `mdns` component 查詢，或改用固定 IP 設定。
- HTTP client 的具體實作：用 `esp_http_client` 搭配獨立 task 或 queue。
- MultiNet 門檻值的初始值：先用預設 20%，實機時再調。

## 7. 驗證方式

**本輪（無硬體）**
- S2 韌體能用 arduino-cli 編譯，板子設定為 Lolin S2 Mini，`ESP32Servo` 3.0.9。
- 小智 fork 能用 ESP-IDF 編譯出 `sesame-voice` board。若本機沒有 ESP-IDF，要先告知使用者安裝。
- S2 的 `duration_ms` 解析與截止邏輯能抽出純函式的部分，盡量做主機端的簡單測試。

**零件到貨後**
- 先跑 spike：Listening 與 Speaking 時喊「停下」各 10 次，記錄成功率。
- Speaking 時說「前進」，確認不會觸發移動。
- 按實體停止鍵，確認 S2 會停。
- 用 `curl` 測 S2：帶 `duration_ms` 能自動停；不帶時行為與原本相同；中途送 `stop` 能停。
- 麵包板上的小智能正常對話。
- 每個離線指令各試 10 次，記錄成功率；機器人走路時再測一次，觀察舵機噪音的影響。
- 拔掉 S3 電源，確認機器人在時限內自己停下。

## 8. 已知風險

- 舵機噪音可能讓辨識率下降（推論，要實測）。
- 改了 fork 的核心檔案（`application.cc`、`custom_wake_word.cc`），之後合併上游可能有衝突。
- 小智預設連中國伺服器，資料會傳到那裡。
