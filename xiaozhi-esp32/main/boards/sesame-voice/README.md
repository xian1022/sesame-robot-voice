# sesame-voice

xiaozhi on an ESP32-S3 N16R8 that voice-controls a [Sesame robot](https://github.com/dorianborian/sesame-robot).
The robot itself (servos + OLED face) is a separate Lolin S2 Mini running the Sesame
Arduino firmware; this board talks to it over Wi-Fi with `POST /api/command`.

## Wiring (bread-compact-wifi pins, amplifier powered from 5V)

| Part | Pin | ESP32-S3 |
|---|---|---|
| INMP441 | WS / SCK / SD | GPIO 4 / 5 / 6 |
| INMP441 | VDD / GND, L/R | 3V3 / GND |
| MAX98357A | DIN / BCLK / LRC | GPIO 7 / 15 / 16 |
| MAX98357A | VIN | 5V pin |
| MAX98357A | SD / GND, GAIN | 3V3 / GND |
| Volume + / − | button to GND | GPIO 40 / 39 |
| Stop button | button to GND (internal pull-up) | GPIO 42 |
| Power | 5V pin | MP1584EN output through an SS34 Schottky diode (cathode at the board) |

The MAX98357A's VIN goes to 5V, not 3V3. The board's 3V3 LDO also feeds the ESP32-S3 and
the microphone, and loud playback can brown it out. The diode keeps USB 5V from flowing
back into the robot's power rail when you flash over USB. The full power layout is in
`hardware/bom/voice-control-bom.md`.

No display: the faces are shown on Sesame's own OLED.

## Buttons

- **Stop button (GPIO 42)**: sends `stop` to Sesame the moment it is pressed. This works even when speech recognition does not.
- **BOOT click**: start / stop a conversation (same as bread-compact-wifi).
- **BOOT long press**: also sends `stop`, as a fallback if the stop button is not fitted.

## Voice

- Wake word: 芝麻芝麻 (`zhi ma zhi ma`), MultiNet custom wake word.
- Offline commands, no wake word needed:
  - 停下 / 快停: `stop`, works in every state.
  - 前進 / 後退: `forward` / `backward` for 3 s.
  - 左轉 / 右轉: `left` / `right` for 2 s.
  - Movement words work only while idle. The robot's own speech must not make it walk:
    INMP441 + MAX98357A provide no echo-cancellation reference.
- After the wake word, the cloud LLM controls the robot through MCP tools:
  - `self.sesame.action` (19 actions, optional face, 1–10 s for movement)
  - `self.sesame.stop`
  - `self.sesame.face`
- While speaking, the robot shows `talk_happy`; it returns to `idle` afterwards.

## Configuration

`CONFIG_SESAME_HOST` defaults to `sesame-robot.local`. If mDNS does not resolve on
your network, build with the S2's IP address. `build.sh` regenerates the sdkconfig,
so set it this way rather than in menuconfig:

```bash
SESAME_HOST=192.168.1.50 bash xiaozhi-esp32/scripts/sesame/build.sh sesame-voice
```
The S2 must run the Sesame firmware with network mode enabled and the `duration_ms` / `hold`
API additions.

## Build (WSL)

From the repository root (`F:\sesame robot`):

```bash
bash xiaozhi-esp32/scripts/sesame/build.sh sesame-voice
```

ESP-IDF cannot build from a path with spaces. The script therefore mirrors `xiaozhi-esp32/`
to `~/sesame-xiaozhi-build` inside WSL and builds there. The firmware ends up in
`~/sesame-xiaozhi-build/build/`.

Field-test checklist: `docs/sesame-voice-spike.md`.
