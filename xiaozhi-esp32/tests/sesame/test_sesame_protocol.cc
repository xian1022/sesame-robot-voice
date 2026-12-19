// Host-side unit tests for main/boards/sesame-voice/sesame_protocol.{h,cc}.
// Run: bash tests/sesame/run.sh (inside WSL/Linux)
#include <cassert>
#include <cstdio>
#include <cstdint>

#include "sesame_protocol.h"

using namespace sesame;

constexpr uint32_t kQuiet = 60000;  // long after any speech

static void test_map_offline_action() {
  auto fwd = MapOfflineAction("sesame_forward");
  assert(fwd && fwd->command == "forward" && fwd->duration_ms == 3000);
  auto back = MapOfflineAction("sesame_backward");
  assert(back && back->command == "backward" && back->duration_ms == 3000);
  auto left = MapOfflineAction("sesame_left");
  assert(left && left->command == "left" && left->duration_ms == 2000);
  auto right = MapOfflineAction("sesame_right");
  assert(right && right->command == "right" && right->duration_ms == 2000);
  auto stop = MapOfflineAction("sesame_stop");
  assert(stop && stop->command == "stop" && stop->duration_ms == 0);
  assert(!MapOfflineAction("wake"));
  assert(!MapOfflineAction("xyz"));
}

static void test_stop_allowed_in_every_state() {
  for (auto s : {VoiceState::kIdle, VoiceState::kListening, VoiceState::kSpeaking, VoiceState::kOther}) {
    assert(OfflineCommandAllowed("sesame_stop", s, kQuiet));
  }
}

static void test_move_allowed_only_when_idle() {
  for (const char* a : {"sesame_forward", "sesame_backward", "sesame_left", "sesame_right"}) {
    assert(OfflineCommandAllowed(a, VoiceState::kIdle, kQuiet));
    assert(!OfflineCommandAllowed(a, VoiceState::kListening, kQuiet));
    assert(!OfflineCommandAllowed(a, VoiceState::kSpeaking, kQuiet));
    assert(!OfflineCommandAllowed(a, VoiceState::kOther, kQuiet));
  }
  assert(!OfflineCommandAllowed("xyz", VoiceState::kIdle, kQuiet));
}

static void test_is_valid_action() {
  for (const char* a : {"forward", "backward", "left", "right", "rest", "stand", "wave", "dance",
                        "swim", "point", "pushup", "bow", "cute", "freaky", "worm", "shake",
                        "shrug", "dead", "crab"}) {
    assert(IsValidAction(a));
  }
  assert(!IsValidAction("fly"));
  assert(!IsValidAction(""));
  assert(!IsValidAction("stop"));
}

static void test_is_move_command() {
  assert(IsMoveCommand("forward") && IsMoveCommand("backward") && IsMoveCommand("left") &&
         IsMoveCommand("right"));
  assert(!IsMoveCommand("wave"));
  assert(!IsMoveCommand("stop"));
}

static void test_clamp_duration() {
  assert(ClampDurationMs(0) == 3000);
  assert(ClampDurationMs(-1) == 3000);
  assert(ClampDurationMs(20000) == 10000);
  assert(ClampDurationMs(1500) == 1500);
}

static void test_build_bodies() {
  assert(BuildCommandBody("forward", 3000, "") == "{\"command\":\"forward\",\"duration_ms\":3000}");
  assert(BuildCommandBody("wave", 0, "happy") == "{\"command\":\"wave\",\"face\":\"happy\"}");
  assert(BuildCommandBody("stop", 0, "") == "{\"command\":\"stop\"}");
  assert(BuildFaceBody("talk_happy", true) == "{\"face\":\"talk_happy\",\"hold\":true}");
  assert(BuildFaceBody("idle", false) == "{\"face\":\"idle\"}");
}

// Reviewer finding: the robot's own TTS tail can still be playing right after the
// state turns Idle, so movement needs a quiet window; stop never does.
static void test_move_needs_quiet_window_after_speech() {
  assert(!OfflineCommandAllowed("sesame_forward", VoiceState::kIdle, 0));
  assert(!OfflineCommandAllowed("sesame_forward", VoiceState::kIdle, kSpeechQuietMs - 1));
  assert(OfflineCommandAllowed("sesame_forward", VoiceState::kIdle, kSpeechQuietMs));
  assert(kSpeechQuietMs == 1500);
  assert(OfflineCommandAllowed("sesame_stop", VoiceState::kIdle, 0));
  assert(OfflineCommandAllowed("sesame_stop", VoiceState::kSpeaking, 0));
}

// Reviewer finding: a stop that jumps the queue must not leave earlier moves behind it.
static void test_queue_stop_clears_pending() {
  RequestQueue q(8);
  assert(q.Push("move1", false));
  assert(q.Push("face", false));
  assert(q.Push("stop", true));
  assert(q.Size() == 1);
  std::string body;
  bool is_stop = false;
  assert(q.Pop(&body, &is_stop) && body == "stop" && is_stop);
  assert(!q.Pop(&body, &is_stop));
}

static void test_queue_fifo_and_full() {
  RequestQueue q(2);
  assert(q.Push("a", false));
  assert(q.Push("b", false));
  assert(!q.Push("c", false));  // full: the new non-stop request is dropped
  assert(q.Push("stop", true)); // stop is always accepted
  std::string body;
  bool is_stop = false;
  assert(q.Pop(&body, &is_stop) && body == "stop");
  RequestQueue r(4);
  r.Push("x", false);
  r.Push("y", false);
  assert(r.Pop(&body, &is_stop) && body == "x" && !is_stop);
  assert(r.Pop(&body, &is_stop) && body == "y");
}

int main() {
  test_move_needs_quiet_window_after_speech();
  test_queue_stop_clears_pending();
  test_queue_fifo_and_full();
  test_map_offline_action();
  test_stop_allowed_in_every_state();
  test_move_allowed_only_when_idle();
  test_is_valid_action();
  test_is_move_command();
  test_clamp_duration();
  test_build_bodies();
  std::printf("ALL PASS\n");
  return 0;
}
