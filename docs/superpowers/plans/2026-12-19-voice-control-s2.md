# Sesame 語音遙控：S2 端（Sesame 韌體）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 讓 Sesame 的 `POST /api/command` 支援 `duration_ms`（到時自動停止）和 face-only 的 `hold`（暫停閒置眨眼），且不改變既有用戶端行為。

**Architecture:** 可在主機上測試的純邏輯放進新檔 `firmware/voice-control.h`（不依賴 Arduino，只用 C 字串），以 WSL g++ 做單元測試。`sesame-firmware-main.ino` 只負責接線：解析欄位、記錄截止時間、在動作等待點檢查截止時間、在閒置眨眼前檢查 hold。

**Tech Stack:** Arduino（arduino-esp32 core）、ESP32Servo 3.0.9、Adafruit SSD1306/GFX；WSL Ubuntu 的 g++ 13 與 arduino-cli。

**Spec:** `docs/superpowers/specs/2026-12-19-voice-control-design.md`（§5.1）

## Global Constraints

- `duration_ms` 是選用欄位；**沒帶時行為完全不變**。
- `duration_ms` 上限 10000 ms，超過的夾到 10000。
- 收到新指令或 `stop` 時清除舊的截止時間。
- 截止時間要在動作途中的等待點檢查（`pressingCheck`、`delayWithFace`），不只在 `loop()`。
- face-only 請求帶 `"hold": true` 才暫停閒置眨眼；沒帶時行為不變。
- `ESP32Servo` 鎖 3.0.9；板子是 Lolin S2 Mini（FQBN `esp32:esp32:lolin_s2_mini`），程式中的 S2 Mini 腳位本來就是預設值。
- 不改 Web UI（`/cmd`）、Serial CLI 和任何步態。

## Review Focus

1. `duration_ms` 不是正整數（`0`、`-5`、`"abc"`、`3.5`）→ 回 400，不執行指令；絕不能變成「沒有期限、一直走」。（Task 2 的 `vcParseDurationField` 測試、Task 3 的 curl 對照表）
2. 舊截止時間誤殺新指令：API `forward` 帶 3000 ms，2 秒後 Web UI 改成 `dance` → 1 秒後 `dance` 不可被停止。截止時間只對它所屬的那個指令有效。（Task 2 `vcShouldAutoStop` 測試）
3. `millis()` 約 49.7 天溢位時，截止判斷仍正確。（Task 2 測試）
4. 帶 `hold` 的說話表情之後送了移動指令 → hold 解除，動作結束回站姿後恢復眨眼。（Task 3 手動驗證清單）
5. body 裡有 `"duration_ms"` 但 `command` 是 `stop` 或只有 face → 忽略 duration，不建立截止時間。（Task 3）

---

### Task 1: WSL 工具鏈與基準編譯

**Files:**
- Create: `firmware/tools/build.sh`
- Create: `firmware/tests/run_host_tests.sh`（先放一個只會 `echo "no tests yet"` 的版本，Task 2 再補）

**Interfaces:**
- Produces: `bash firmware/tools/build.sh` → 以 `esp32:esp32:lolin_s2_mini` 編譯整個 sketch，成功時 exit 0。`bash firmware/tests/run_host_tests.sh` → 編譯並執行 host 測試。

- [ ] **Step 1: 在 WSL Ubuntu 安裝 arduino-cli 到 `~/.local/bin`**（官方 install.sh），`arduino-cli version` 能輸出版本。
- [ ] **Step 2: 安裝 core 與函式庫**

```bash
arduino-cli config init --overwrite
arduino-cli config add board_manager.additional_urls https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
arduino-cli core update-index && arduino-cli core install esp32:esp32
arduino-cli lib install "ESP32Servo@3.0.9" "Adafruit SSD1306" "Adafruit GFX Library"
```

- [ ] **Step 3: 寫 `firmware/tools/build.sh`**：Arduino 要求資料夾名稱和 `.ino` 同名，所以腳本把 `firmware/` 根目錄的 `*.ino *.h` 複製到 `/tmp/sesame-build/sesame-firmware-main/`，再執行 `arduino-cli compile --fqbn esp32:esp32:lolin_s2_mini` 編譯該資料夾。`set -euo pipefail`，路徑以腳本自身位置推算，所以從 Windows 端 `wsl bash firmware/tools/build.sh` 也能跑。
- [ ] **Step 4: 基準編譯**
  - Run: `wsl -d Ubuntu bash "/mnt/f/sesame robot/firmware/tools/build.sh"`
  - Expected: 結尾出現 `Sketch uses ... bytes`，exit 0。未修改的韌體必須先能編譯，失敗就停下來回報，不要改韌體去遷就。
- [ ] **Step 5: Commit**（在 branch `voice-control` 上）

```bash
git checkout -b voice-control
git add firmware/tools/build.sh firmware/tests/run_host_tests.sh
git commit -m "build: add WSL arduino-cli build script for S2 Mini"
```

---

### Task 2: 純邏輯 `voice-control.h` 與 host 測試

**Files:**
- Create: `firmware/voice-control.h`（只能 include `<stdlib.h>`、`<string.h>`、`<stdbool.h>`、`<limits.h>`，函式全為 `inline`）
- Create: `firmware/tests/test_voice_control.cpp`
- Modify: `firmware/tests/run_host_tests.sh`

**Interfaces:**
- Produces（Task 3 使用）：

```cpp
const unsigned long VC_MAX_DURATION_MS = 10000;

enum VcDurationResult { VC_DURATION_ABSENT, VC_DURATION_OK, VC_DURATION_INVALID };
// 在 JSON body 中找 "duration_ms"（冒號後可有空白）。值須為正整數字面值；
// 0、負數、小數、字串、缺值 → INVALID。成功時 *outMs = min(值, VC_MAX_DURATION_MS)。
VcDurationResult vcParseDurationField(const char* body, unsigned long* outMs);

// 找 "hold"（冒號後可有空白），值為字面值 true 才回 true。
bool vcParseHoldField(const char* body);

// 溢位安全：(long)(now - deadline) >= 0
bool vcDeadlinePassed(unsigned long now, unsigned long deadline);

// active 且時間到，且目前指令仍是建立截止時間的那個指令，才回 true。
bool vcShouldAutoStop(bool active, unsigned long now, unsigned long deadline,
                      const char* currentCommand, const char* deadlineCommand);
```

- [ ] **Step 1: 寫失敗的測試** `firmware/tests/test_voice_control.cpp`（用 `assert`，`main` 印出 `ALL PASS`）：
  - `test_duration_absent`：`{"command":"forward"}` → `VC_DURATION_ABSENT`
  - `test_duration_ok`：`{"command":"forward","duration_ms":3000}` → OK, 3000；`"duration_ms": 2500`（有空白）→ OK, 2500
  - `test_duration_clamped`：`60000` → OK, 10000
  - `test_duration_invalid`：`0`、`-5`、`"abc"`、`3.5`、`"duration_ms":}` → 皆 `VC_DURATION_INVALID`
  - `test_hold`：`{"face":"talk_happy","hold":true}` → true；`"hold": true` → true；`"hold":false` → false；沒有 hold → false
  - `test_deadline_wrap`：`vcDeadlinePassed(5, ULONG_MAX - 10)` → true；`vcDeadlinePassed(ULONG_MAX - 20, 5)` → false；`now == deadline` → true
  - `test_auto_stop_owner`：`vcShouldAutoStop(true, 4000, 3000, "forward", "forward")` → true；`(true, 4000, 3000, "dance", "forward")` → false；`(false, 4000, 3000, "forward", "forward")` → false；`(true, 2000, 3000, "forward", "forward")` → false
- [ ] **Step 2: 更新 `run_host_tests.sh`**：`g++ -std=c++17 -Wall -Werror -I.. test_voice_control.cpp -o /tmp/test_vc && /tmp/test_vc`
- [ ] **Step 3: 跑測試確認失敗**
  - Run: `wsl -d Ubuntu bash "/mnt/f/sesame robot/firmware/tests/run_host_tests.sh"`
  - Expected: 編譯失敗，`voice-control.h: No such file`
- [ ] **Step 4: 實作 `firmware/voice-control.h`**：用 `strstr` 找鍵名，`strtol` 解析數字；解析後的下一個非空白字元必須是 `,` 或 `}`，否則視為 INVALID（擋掉 `3.5`）。
- [ ] **Step 5: 跑測試確認通過** → 同上指令，Expected: `ALL PASS`
- [ ] **Step 6: Commit**

```bash
git add firmware/voice-control.h firmware/tests/
git commit -m "feat(firmware): add host-tested parsing and deadline helpers for voice control"
```

---

### Task 3: 接進韌體：`duration_ms`、自動停止、`hold`

**Files:**
- Modify: `firmware/sesame-firmware-main.ino`
  - include 區（第 1–11 行）
  - 全域變數區（`currentCommand` 附近，第 52 行）
  - `handleApiCommand()`（第 305–386 行）
  - `delayWithFace()`（約第 997 行）、`pressingCheck()`（約第 1061 行）、`loop()`
  - `updateIdleBlink()`（約第 1026 行）
- Modify: `firmware/README.md`（API Reference 的 JSON API 段落）

**Interfaces:**
- Consumes: Task 2 的四個函式與 `VcDurationResult`。
- Produces（S3 端依賴的 HTTP 合約）：
  - `POST /api/command {"command":"forward","duration_ms":3000}` → 200；3 秒後自動停止並回站姿。
  - `duration_ms` 無效 → 400 `{"error":"Invalid duration_ms"}`，不改變 `currentCommand`。
  - `POST /api/command {"face":"talk_happy","hold":true}` → 200；暫停閒置眨眼。
  - 回應格式與現有完全相同（成功時 `{"status":"ok",...}`）。

- [ ] **Step 1: 新增全域狀態與 `void checkCommandDeadline()`**：
  - 全域：`bool cmdDeadlineActive = false; unsigned long cmdDeadlineMs = 0; String cmdDeadlineCommand = ""; bool faceHold = false;`
  - `checkCommandDeadline()`：若 `vcShouldAutoStop(cmdDeadlineActive, millis(), cmdDeadlineMs, currentCommand.c_str(), cmdDeadlineCommand.c_str())` 成立，就清除 active、設 `currentCommand = ""`，並 `Serial.println(F("AUTO STOP (duration_ms)"))`。
- [ ] **Step 2: 在 `delayWithFace()`、`pressingCheck()` 的 while 迴圈內，以及 `loop()` 開頭呼叫 `checkCommandDeadline()`。**`pressingCheck` 會發現 `currentCommand` 已改變，自然回站姿，不需要另外呼叫 `runStandPose`。
- [ ] **Step 3: 修改 `handleApiCommand()`**：
  - 移動指令路徑（非 face-only）：先呼叫 `vcParseDurationField(body.c_str(), &ms)`。
    - `stop`：清除 `cmdDeadlineActive`，忽略 duration（Review Focus 5）。
    - INVALID：回 400，不碰 `currentCommand`。
    - OK：設定 `cmdDeadlineActive=true; cmdDeadlineMs=millis()+ms; cmdDeadlineCommand=command;`
    - ABSENT：清除 `cmdDeadlineActive`。
  - 任何非 face-only 指令都要設 `faceHold = false`。
  - face-only 路徑：`faceHold = vcParseHoldField(body.c_str());`，忽略 duration。
- [ ] **Step 4: `updateIdleBlink()` 第一行改為 `if (!idleActive || faceHold) return;`。**另外，`enterIdle()` 會在動作結束時呼叫，它開頭要設 `faceHold = false`，這樣動作後一定恢復眨眼（Review Focus 4）。
- [ ] **Step 5: 編譯** → `wsl -d Ubuntu bash "/mnt/f/sesame robot/firmware/tools/build.sh"`，Expected: exit 0、沒有新的 warning；再跑 host 測試，Expected: `ALL PASS`。
- [ ] **Step 6: 更新 `firmware/README.md` 的 JSON API 段落**：加入 `duration_ms`（選用、1–10000、無效回 400、只對該指令有效）和 `hold`（只用於 face-only）的說明與 curl 範例。
- [ ] **Step 7: 把零件到貨後的手動驗證清單寫進 README 同一段落**（用 curl）：
  1. `forward` 帶 3000 → 約 3 秒後自停
  2. `forward` 不帶 → 持續走，直到送 `stop`（行為不變）
  3. `forward` 帶 5000，第 1 秒送 `stop` → 立刻停
  4. `duration_ms` 為 `0`、`"abc"` → 400，機器人不動
  5. API `forward` 帶 3000，2 秒後從 Web UI 按 dance → dance 不被打斷
  6. `{"face":"talk_happy","hold":true}` → 10 秒內不眨眼；接著送 `{"face":"idle"}` → 恢復眨眼
- [ ] **Step 8: Commit**

```bash
git add firmware/sesame-firmware-main.ino firmware/README.md
git commit -m "feat(firmware): add duration_ms auto-stop and face hold to JSON API"
```
