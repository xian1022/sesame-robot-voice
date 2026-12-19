# sesame-voice spike: offline "stop" while listening and speaking

Base: xiaozhi-esp32 `main` @ `8b51b123` (2026-12-16), ESP-IDF v6.1.1 (`release/v6.1`).

## Question

Can the MultiNet offline command 「停下」 still be recognised, and still stop the robot,
while xiaozhi is in the **Listening** and **Speaking** states?
It must work while a cloud conversation is in progress.

## Findings (from reading the code, not yet measured on hardware)

### Where audio reaches MultiNet

- `AfeAudioEngine::ProcessingTask` fetches AFE output. When the `kWakeWordEnabled` bit is set,
  it calls `HandleWakeWordResult()`, which feeds MultiNet (`CustomWakeWord::FeedMono`).
- Voice processing, the cloud uplink (`kVoiceProcessingEnabled`), is a separate bit.
  Both bits can be set at the same time, so MultiNet can run during a conversation.
- `CustomWakeWord` itself also gates on `running_`, set by `Start()` / `Stop()`.
  `AfeAudioEngine::EnableWakeWordDetection` drives both the bit and `running_`.

### Which states enable detection (`Application::HandleStateChangedEvent`)

| State | Detection | Why |
|---|---|---|
| Idle | on | `EnableWakeWordDetection(true)` |
| Listening | off by default | `ConfigureWakeWordForListening()` turns it on only with `CONFIG_WAKE_WORD_DETECTION_IN_LISTENING=y` |
| Speaking (non-realtime) | on | `EnableWakeWordDetection(IsAfeWakeWord())`; in the AFE engine `IsAfeWakeWord()` returns `HasWakeWord()`, which is true for MultiNet |
| Speaking (realtime listening mode) | unchanged | inherits the Listening setting |
| Notifying | on | same as Speaking |

### Conclusion

- **No change to the audio pipeline is needed.**
  - Setting `CONFIG_WAKE_WORD_DETECTION_IN_LISTENING=y` in `boards/sesame-voice/config.json`
    covers Listening.
  - Speaking is already covered.
  - Both changes are limited to the sesame-voice board.
- Before this branch, `CustomWakeWord` stopped detecting after any hit (`running_ = false`)
  and reported only `wake` actions. Now non-wake actions:
  - go to `on_command_detected`, then `Board::OnOfflineCommand`;
  - keep `running_` true, so a second 「停下」 is heard too.
- A `wake` hit during Listening or Speaking keeps the stock behaviour:
  `HandleWakeWordDetectedEvent` aborts speaking and listens again. No change.
- `SesameVoiceBoard::OnOfflineCommand` gates movement to Idle only.
  It uses `sesame::OfflineCommandAllowed`, which is host-tested.

### Risks to check on hardware

- During Speaking there is no echo cancellation (INMP441 + MAX98357A have no reference channel).
  The robot's own voice goes straight into MultiNet. Two consequences:
  - The robot saying 「停下」 would stop itself. This is harmless.
  - Its own speech may lower recognition of a human 「停下」.
- Servo noise while walking.
- If Listening-state recognition proves unreliable, the physical stop button (GPIO 42) is the fallback; BOOT long press also works.

## Field-test checklist (after the parts arrive)

Log `SesameClient` and `CustomWakeWord` lines over serial while testing.

1. Idle, say 「前進」: the robot walks about 3 s, then stops on its own.
2. Say 「停下」 10 times during Listening and 10 times during Speaking. Record the success rate.
3. Say 「前進」 10 times during Speaking. Expect 0 movements (log: `Ignoring offline command`).
4. Say 「停下」 10 times while the robot is walking. Record the success rate.
5. Unplug the S2 or turn off its Wi-Fi, then say 「停下」.
   The S3 must not hang, and the log must show `Retrying stop once`.
6. Press the stop button (GPIO 42): the S2 stops at once. Long-press BOOT: the S2 also stops.
7. Say 「芝麻芝麻，跟大家揮手」. Expect all of:
   - the S2 performs `wave`;
   - the OLED shows the talk face while the robot speaks;
   - idle blinking resumes afterwards.

| # | Result | Notes |
|---|---|---|
| 1 | | |
| 2 | | |
| 3 | | |
| 4 | | |
| 5 | | |
| 6 | | |
| 7 | | |
