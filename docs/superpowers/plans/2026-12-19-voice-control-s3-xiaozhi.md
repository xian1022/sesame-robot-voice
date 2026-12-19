# Sesame 語音遙控：S3 端（小智 fork）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `78/xiaozhi-esp32` 的 fork 上新增 `sesame-voice` board，功能包括：離線中文指令（停下隨時有效、移動只在閒置時有效）、雲端 LLM 透過 MCP tools 控制 Sesame、說話表情同步，以及實體停止鍵。

**Architecture:**
- 不依賴 ESP-IDF 的純邏輯（指令對照、狀態閘門、JSON 組裝）放在 `sesame_protocol.{h,cc}`，用 WSL g++ 做 host 測試。
- `SesameClient` 以一個 FreeRTOS task 加 queue，非阻塞地發送 HTTP。
- 離線指令沿用小智既有的 MultiNet 管線：把「非 wake action」的事件從 `CustomWakeWord` 一路往上傳到 `Application`，再交給 board 處理。

**Tech Stack:** ESP-IDF 6.0.1 以上（WSL Ubuntu）、xiaozhi-esp32 main branch、ESP-SR MultiNet、`esp_http_client`、`mdns` component。

**Spec:** `F:\sesame robot\docs\superpowers\specs\2026-12-19-voice-control-design.md`（§5.2）

**依賴：** S2 端計畫的 Task 3（HTTP 合約：`duration_ms`、`hold`）。兩份計畫可以平行進行，因為本計畫只依賴該合約，不依賴 S2 的程式碼。

## Global Constraints

- fork 位置：`F:\sesame robot\xiaozhi-esp32`，branch `sesame-voice`。
- 腳位：INMP441 WS=4、SCK=5、SD=6；MAX98357A DIN=7、BCLK=15、LRC=16（與 `bread-compact-wifi` 相同，以它的 `config.h` 為準，若不同要停下回報）。
- 喚醒詞：「芝麻芝麻」`zhi ma zhi ma`。
- 離線指令（拼音 → action → S2 指令）：

| 拼音 | action | S2 |
|---|---|---|
| ting xia / kuai ting | `sesame_stop` | `stop` |
| qian jin | `sesame_forward` | `forward`，3000 ms |
| hou tui | `sesame_backward` | `backward`，3000 ms |
| zuo zhuan | `sesame_left` | `left`，2000 ms |
| you zhuan | `sesame_right` | `right`，2000 ms |

- `sesame_stop` 在任何狀態都有效；其他離線 action 只在 Idle 狀態有效。
- 移動類指令一律帶 `duration_ms`；預設 3000，上限 10000。
- MCP tools：`self.sesame.action`、`self.sesame.stop`、`self.sesame.face`，描述用中文。
- 可用動作只有這 19 個：`forward backward left right rest stand wave dance swim point pushup bow cute freaky worm shake shrug dead crab`。
- Speaking 時送 `{"face":"talk_happy","hold":true}`，回到 Idle 時送 `{"face":"idle"}`。
- S2 位址設定項 `CONFIG_SESAME_HOST`，預設值 `sesame-robot.local`。
- 第一版使用官方 xiaozhi.me 伺服器。
- 零件未到：本計畫的完成標準是 host 測試通過加上 `idf.py build` 成功。實機項目寫進 spike 文件，零件到貨後再驗證。

## Review Focus

1. **機器人自己 TTS 講出「前進」**：Speaking 狀態下辨識到 `sesame_forward` 必須忽略。（Task 2 `OfflineCommandAllowed` 測試；Task 6 確認實際傳入的是正確狀態）
2. **S2 離線（主機名稱解析不到、HTTP timeout）**：不可卡住音訊或主任務；`stop` 要重送一次，移動指令不重送。（Task 3 設計，並在 spike 文件的實測清單中列出）
3. **連續快速命中**（例如「前進」後立刻「停下」）：queue 必須依序送出，`stop` 不可被前一個請求的 timeout 擋太久。做法是 HTTP timeout 設 1500 ms，queue 長度 8，`stop` 用 `xQueueSendToFront` 插到最前面。（Task 3）
4. **LLM 給了不在清單內的動作或荒謬的秒數**：不在清單的動作回錯誤給 LLM、不送 S2；秒數依 MCP Property 範圍限制在 1–10。（Task 2 `IsValidAction` 測試；Task 4 的 Property 範圍）
5. **離線指令命中後，MultiNet 停止聆聽**：既有程式命中後會設 `running_ = false`。非 wake action 命中後必須繼續偵測，否則第二次「停下」會沒反應。（Task 5）

---

### Task 1: ESP-IDF 環境、fork 與基準編譯

**Files:**
- Create: `F:\sesame robot\xiaozhi-esp32`（clone）
- Create: `F:\sesame robot\xiaozhi-esp32\scripts\sesame\build.sh`

**Interfaces:**
- Produces: `bash scripts/sesame/build.sh <board-type>`：source ESP-IDF 後，以 `python scripts/release.py <board-type>` 或 `idf.py set-target esp32s3 && idf.py build` 編譯（採用小智 README 中目前的建置方式）；成功時 exit 0。

- [ ] **Step 1: 在 WSL 安裝 ESP-IDF**：版本以 xiaozhi README 的最低要求為準（6.0.1 以上），裝到 `~/esp/esp-idf`，`./install.sh esp32s3`。`. ~/esp/esp-idf/export.sh && idf.py --version` 能輸出版本。
- [ ] **Step 2: clone 並開 branch**：`git clone https://github.com/78/xiaozhi-esp32 "/mnt/f/sesame robot/xiaozhi-esp32" && git -C "/mnt/f/sesame robot/xiaozhi-esp32" checkout -b sesame-voice`。記下 base commit hash，寫進 Task 6 的 spike 文件。
- [ ] **Step 3: 寫 `scripts/sesame/build.sh`**，然後先編譯未修改的 `bread-compact-wifi`。
  - Run: `wsl -d Ubuntu bash "/mnt/f/sesame robot/xiaozhi-esp32"/scripts/sesame/build.sh bread-compact-wifi`
  - Expected: 產生 `build/xiaozhi.bin`，exit 0。失敗就停下回報。
  - 若在 `/mnt/f` 上編譯慢到不可接受（超過 30 分鐘），改成在 `~/xiaozhi-esp32` 編譯、用 rsync 從 `/mnt/f` 同步，並在 build.sh 註明。
- [ ] **Step 4: Commit** `git add scripts/sesame && git commit -m "build: add WSL build script for sesame-voice"`

---

### Task 2: 純邏輯 `sesame_protocol` 與 host 測試

**Files:**
- Create: `main/boards/sesame-voice/sesame_protocol.h`、`sesame_protocol.cc`（只用標準 C++17，不 include 任何 ESP-IDF header）
- Create: `tests/sesame/test_sesame_protocol.cc`、`tests/sesame/run.sh`

**Interfaces:**
- Produces（Task 3–6 使用）：

```cpp
namespace sesame {
enum class VoiceState { kIdle, kListening, kSpeaking, kOther };
struct S2Command { std::string command; int duration_ms; };  // duration_ms 為 0 代表不帶
constexpr int kDefaultMoveMs = 3000;
constexpr int kMaxMoveMs = 10000;

bool IsValidAction(const std::string& action);       // 19 個動作之一
bool IsMoveCommand(const std::string& command);      // forward/backward/left/right
int ClampDurationMs(int ms);                         // <=0 → kDefaultMoveMs；>kMaxMoveMs → kMaxMoveMs
std::optional<S2Command> MapOfflineAction(const std::string& action);  // 依 Global Constraints 的表
bool OfflineCommandAllowed(const std::string& action, VoiceState state);
// JSON body；face 空字串就不帶；duration_ms<=0 就不帶
std::string BuildCommandBody(const std::string& command, int duration_ms, const std::string& face);
std::string BuildFaceBody(const std::string& face, bool hold);
}
```

- [ ] **Step 1: 寫失敗的測試**（`assert`，最後印出 `ALL PASS`）：
  - `MapOfflineAction("sesame_forward")` → `{forward, 3000}`；`"sesame_left"` → `{left, 2000}`；`"sesame_stop"` → `{stop, 0}`；`"wake"`、`"xyz"` → `nullopt`
  - `OfflineCommandAllowed("sesame_stop", s)` 對四種狀態都是 true
  - `OfflineCommandAllowed("sesame_forward", kIdle)` → true；在 `kListening`、`kSpeaking`、`kOther` → false
  - `IsValidAction("wave")` → true；`"fly"`、`""`、`"stop"` → false（stop 有自己的 tool）
  - `ClampDurationMs(0)` → 3000；`(-1)` → 3000；`(20000)` → 10000；`(1500)` → 1500
  - `BuildCommandBody("forward", 3000, "")` == `{"command":"forward","duration_ms":3000}`
  - `BuildCommandBody("wave", 0, "happy")` == `{"command":"wave","face":"happy"}`
  - `BuildFaceBody("talk_happy", true)` == `{"face":"talk_happy","hold":true}`；`BuildFaceBody("idle", false)` == `{"face":"idle"}`
- [ ] **Step 2: `tests/sesame/run.sh`**：`g++ -std=c++17 -Wall -Werror -I../../main/boards/sesame-voice test_sesame_protocol.cc ../../main/boards/sesame-voice/sesame_protocol.cc -o /tmp/tsp && /tmp/tsp`
- [ ] **Step 3: 執行，確認失敗**（找不到 header）
- [ ] **Step 4: 實作 `sesame_protocol.cc`**
- [ ] **Step 5: 執行，Expected `ALL PASS`**
- [ ] **Step 6: Commit** `feat(sesame): add host-tested protocol helpers`

---

### Task 3: `SesameClient`（非阻塞 HTTP）

**Files:**
- Create: `main/boards/sesame-voice/sesame_client.h`、`sesame_client.cc`
- Modify: `main/Kconfig.projbuild`：在 board 相關區塊加入 `config SESAME_HOST`（string，預設 `"sesame-robot.local"`，`depends on BOARD_TYPE_SESAME_VOICE`；這個 symbol 在 Task 4 建立。若 Kconfig 對前向引用報錯，就把本步驟移到 Task 4 一起提交）
- Modify：如果 `main/idf_component.yml` 沒有 `espressif/mdns`，就加上

**Interfaces:**
- Consumes: Task 2 的 `BuildCommandBody`、`BuildFaceBody`、`ClampDurationMs`、`IsMoveCommand`
- Produces:

```cpp
class SesameClient {
 public:
  static SesameClient& GetInstance();
  void Start(const std::string& host);       // 建立 worker task 與 queue；只能呼叫一次
  void SendCommand(const std::string& command, int duration_ms, const std::string& face = "");
  void SendStop();                            // 插到 queue 最前面；失敗重送一次
  void SendFace(const std::string& face, bool hold);
};
```

- [ ] **Step 1: 實作**，要點如下：
  - queue 長度 8，元素為 `{std::string body}` 的指標；worker task stack 4096。
  - 若 `IsMoveCommand` 成立，`SendCommand` 會先用 `ClampDurationMs` 處理 duration。
  - `esp_http_client` 的 timeout 設為 1500 ms。
  - 若 host 以 `.local` 結尾，用 `mdns_query_a` 解析，結果快取 60 秒；解析失敗就記 log、丟棄該請求（`stop` 除外，`stop` 會重試一次）。
  - queue 滿時丟棄最舊的非 stop 請求。
  - 所有 public 方法都不阻塞呼叫端。
- [ ] **Step 2: 編譯驗證延到 Task 4**：這兩個檔案只有在 `sesame-voice` board 存在時才會被編譯。本 Task 只做程式碼自我審查，commit 訊息註明「compile-verified in Task 4」。
- [ ] **Step 3: Commit** `feat(sesame): add non-blocking HTTP client for Sesame S2`

---

### Task 4: `sesame-voice` board、MCP tools、表情同步、停止鍵

**Files:**
- Create: `main/boards/sesame-voice/`：從 `main/boards/bread-compact-wifi/` 複製 `config.h`、`config.json`，以及 board 的 `.cc`，改名為 `sesame_voice_board.cc`，class 名稱改為 `SesameVoiceBoard`；移除顯示器相關程式碼，改用 `NoDisplay`（或小智中無螢幕 board 的等效做法）。
- Create: `main/boards/sesame-voice/README.md`：接線、停止鍵、`CONFIG_SESAME_HOST` 說明。
- Modify: `main/Kconfig.projbuild`：在 board choice 中加入 `BOARD_TYPE_SESAME_VOICE`，寫法照 `BOARD_TYPE_BREAD_COMPACT_WIFI` 的那一筆。
- Modify: `main/CMakeLists.txt`：照 bread-compact-wifi 那一筆加入 `sesame-voice` 的對應。
- Modify（只在需要時）：`main/application.cc` 和 `main/boards/common/board.h`，見 Step 3。

**Interfaces:**
- Consumes: `SesameClient`（Task 3）、`IsValidAction`、`ClampDurationMs`（Task 2）
- Produces: MCP tools

| name | 參數 | 行為 |
|---|---|---|
| `self.sesame.action` | `action` string（必填）、`face` string（預設空字串）、`seconds` integer（預設 3，範圍 1–10） | 先檢查 `IsValidAction`，不合法就回錯誤字串。移動類送 `seconds*1000` 作為 `duration_ms`，非移動類不帶 |
| `self.sesame.stop` | 無 | `SendStop()` |
| `self.sesame.face` | `face` string | `SendFace(face, false)` |

  `self.sesame.action` 的描述要用中文列出 19 個動作與意思。face 可用值以 Sesame firmware `face-bitmaps.h` 的表情名稱為準，例如 happy、sad、angry、surprised、sleepy、love、excited、confused、thinking；實作時要讀該檔確認。

- [ ] **Step 1: 建立 board 並註冊到 Kconfig 和 CMake**，在建構子呼叫 `SesameClient::GetInstance().Start(CONFIG_SESAME_HOST)`。
- [ ] **Step 2: 註冊三個 MCP tools**，寫法照 `main/boards/otto-robot/otto_controller.cc` 的 `AddTool(name, description, PropertyList, callback)`。
- [ ] **Step 3: 表情同步**：
  - 若小智已有裝置狀態變更的訂閱機制（先搜尋 `DeviceStateEventManager` 或類似名稱），就訂閱它：進入 Speaking 時 `SendFace("talk_happy", true)`，回到 Idle 時 `SendFace("idle", false)`。
  - 若沒有，就在 `Board` 基底類別加 `virtual void OnDeviceStateChanged(DeviceState previous, DeviceState current) {}`，由 `Application::SetDeviceState` 呼叫，`SesameVoiceBoard` override 它。
- [ ] **Step 4: 實體停止鍵**：
  - 讀 bread-compact-wifi 對 BOOT 鍵的用法。若 `OnLongPress` 沒被使用，就讓 BOOT 長按觸發 `SendStop()`。
  - 若已被使用，就在 `config.h` 新增 `SESAME_STOP_BUTTON_GPIO`。要選 `config.h` 與 S3 開發板保留腳位都沒用到的 GPIO：不可用 strapping pin 0/3/45/46，也不可用 N16R8 Octal PSRAM 佔用的 35–37。用小智的 `Button` class，`OnClick` 觸發 `SendStop()`。
  - 選擇結果寫進 board README。
- [ ] **Step 5: 編譯** → `bash scripts/sesame/build.sh sesame-voice`，Expected: exit 0；Task 2 的 host 測試仍然 `ALL PASS`。
- [ ] **Step 6: Commit** `feat(sesame): add sesame-voice board with MCP tools, talk-face sync and stop button`

---

### Task 5: 離線指令：非 wake action 一路傳到 Application

**Files:**
- Modify: `main/audio/wake_words/custom_wake_word.h/.cc`
- Modify: 從 `CustomWakeWord` 到 `AudioService` 中間轉送 `OnWakeWordDetected` 的每一層，依實際程式碼為準（已知經過 `audio_engine_`，例如 `main/audio/engines/afe_audio_engine.*`），以及 `main/audio/audio_service.h/.cc`
- Modify: `main/application.h/.cc`
- Create: board 的離線指令設定，格式見 Step 4

**Interfaces:**
- Consumes: `MapOfflineAction`、`OfflineCommandAllowed`、`VoiceState`（Task 2）；`SesameClient`（Task 3）
- Produces:
  - `CustomWakeWord::OnCommandDetected(std::function<void(const std::string& action, const std::string& text)>)`
  - 每一層都照 wake word 的模式加一個對應的 callback，最後是 `AudioServiceCallbacks::on_command_detected`。
  - `Application` 收到後 `Schedule()` 到主任務處理：把目前的 `DeviceState` 對應到 `sesame::VoiceState`（Idle、Listening、Speaking，其他狀態一律 `kOther`）。若 `OfflineCommandAllowed` 成立，就 `MapOfflineAction` 後呼叫 `SesameClient`；不成立就記 log 後忽略。不開雲端通道。

- [ ] **Step 1: `custom_wake_word.cc` 的 `FeedSamples()`**：`action != "wake"` 時呼叫新的 callback，**不設 `running_ = false`**，並清除 MultiNet 的狀態，讓下一句可以繼續辨識（用 ESP-SR 對應的 clean/reset API，以實際版本的 header 為準）。`action == "wake"` 的原本行為完全不變。
- [ ] **Step 2: 一路轉送到 `AudioService`，再到 `Application`**（見上方 Interfaces）。
- [ ] **Step 3: `Application` 處理函式**：`void HandleOfflineCommand(const std::string& action)`，用 Task 2 的函式決定要不要執行。
- [ ] **Step 4: 指令表**：
  - 讀 `ParseWakenetModelConfig()` 和小智 assets 的產生方式。若 sesame-voice 可以在 build 時帶入自訂 `index.json`，就把 Global Constraints 的表格加上 wake 指令寫成 `multinet_model.commands`。
  - 若 assets 路徑在 build 時無法客製，就擴充 `models_list == nullptr` 的 fallback 路徑：當 `CONFIG_BOARD_TYPE_SESAME_VOICE` 時，從一個 C++ 常數陣列載入同一份表。
  - 不論走哪一條，表的內容都要和 Global Constraints 完全一致，`language` 為 `cn`。
- [ ] **Step 5: 編譯** `sesame-voice` 和 `bread-compact-wifi` 兩個 board 都要 exit 0，確認沒有破壞既有 board。
- [ ] **Step 6: Commit** `feat(sesame): route non-wake MultiNet commands to Sesame offline actions`

---

### Task 6: 聆聽中與說話中也能喊停（spike 程式與紀錄）

**Files:**
- Modify: `main/boards/sesame-voice/config.json`：sdkconfig 追加 `CONFIG_WAKE_WORD_DETECTION_IN_LISTENING=y`，以及讓 Speaking 時也偵測所需的設定
- Modify（若需要）：`main/application.cc` 中依狀態開關 wake word 偵測的地方
- Create: `docs/sesame-voice-spike.md`

**Interfaces:**
- Consumes: Task 5 的 `HandleOfflineCommand`
- Produces: 在 sesame-voice 上，Listening 與 Speaking 狀態仍會把音訊送進 MultiNet。

- [ ] **Step 1: 讀 `application.cc` 和 `audio_service.cc`**：找出每個 `DeviceState` 下 wake word 偵測與 AFE 送樣本的開關位置，把結果寫進 spike 文件。
- [ ] **Step 2: 只對 sesame-voice 啟用**：Listening 與 Speaking 時都繼續偵測。改動限定在 `#ifdef CONFIG_BOARD_TYPE_SESAME_VOICE` 或 board 的 sdkconfig 中，其他 board 行為不變。
  - 若架構上做不到，例如 Speaking 時麥克風路徑被關閉、要大改 audio pipeline，就不要硬改。在 spike 文件中寫明原因和替代方案（實體停止鍵已經存在），並回報給使用者。
- [ ] **Step 3: 確認 Listening 與 Speaking 時辨識到 `wake` 的行為和原本相同**，也就是打斷並重新聆聽。這只需要讀程式碼確認，不需要改。
- [ ] **Step 4: 編譯** 兩個 board 都要 exit 0。
- [ ] **Step 5: 在 spike 文件中寫入零件到貨後的實測清單**：
  1. Idle 狀態說「前進」：機器人走約 3 秒後自停。
  2. Listening 和 Speaking 時各喊「停下」10 次，記錄成功率。
  3. Speaking 時說「前進」10 次，結果必須是 0 次移動。
  4. 機器人走路時喊「停下」10 次，記錄成功率（舵機噪音的影響）。
  5. 拔掉 S2 網路：喊「停下」，S3 不卡住，log 有重試紀錄。
  6. 按實體停止鍵：S2 停止。
  7. 說「芝麻芝麻，跟大家揮手」：S2 執行 wave，說話時 OLED 顯示 talk 表情，結束後恢復眨眼。
- [ ] **Step 6: Commit** `feat(sesame): keep offline stop active while listening and speaking (spike)`
