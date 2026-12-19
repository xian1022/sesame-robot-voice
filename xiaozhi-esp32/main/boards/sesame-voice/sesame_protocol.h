// Pure (ESP-IDF independent) helpers for talking to the Sesame robot's S2 board.
// Host-tested by tests/sesame/test_sesame_protocol.cc.
#ifndef SESAME_PROTOCOL_H
#define SESAME_PROTOCOL_H

#include <cstddef>
#include <cstdint>
#include <deque>
#include <optional>
#include <string>

namespace sesame {

enum class VoiceState { kIdle, kListening, kSpeaking, kOther };

// duration_ms == 0 means "do not send duration_ms".
struct S2Command {
    std::string command;
    int duration_ms;
};

constexpr int kDefaultMoveMs = 3000;
constexpr int kMaxMoveMs = 10000;
// Quiet time after the robot stops speaking before offline movement is accepted:
// the last TTS audio may still be playing after the state turns Idle.
constexpr uint32_t kSpeechQuietMs = 1500;

// One of the 19 Sesame actions the LLM may request (stop has its own tool).
bool IsValidAction(const std::string& action);

// forward / backward / left / right: they run until stopped, so they always get a duration.
bool IsMoveCommand(const std::string& command);

// <=0 -> kDefaultMoveMs; >kMaxMoveMs -> kMaxMoveMs.
int ClampDurationMs(int ms);

// Offline MultiNet action name (e.g. "sesame_forward") -> S2 command.
std::optional<S2Command> MapOfflineAction(const std::string& action);

// sesame_stop is allowed in every state; movement only while idle and at least
// kSpeechQuietMs after the robot last spoke, so its own speech (no echo cancellation
// on INMP441 + MAX98357A) cannot make it walk.
bool OfflineCommandAllowed(const std::string& action, VoiceState state, uint32_t ms_since_speech);

// JSON bodies for POST /api/command. Empty face / duration_ms <= 0 are omitted.
std::string BuildCommandBody(const std::string& command, int duration_ms, const std::string& face);
std::string BuildFaceBody(const std::string& face, bool hold);

// Pending HTTP requests for the S2 (not thread-safe: the caller holds a lock).
// A stop drops everything still pending, so no earlier move runs after it.
// When full, a new non-stop request is dropped; a stop is always accepted.
class RequestQueue {
public:
    explicit RequestQueue(size_t capacity) : capacity_(capacity) {}
    bool Push(std::string body, bool is_stop);
    bool Pop(std::string* body, bool* is_stop);
    size_t Size() const { return items_.size(); }

private:
    struct Item {
        std::string body;
        bool is_stop;
    };
    size_t capacity_;
    std::deque<Item> items_;
};

}  // namespace sesame

#endif  // SESAME_PROTOCOL_H
