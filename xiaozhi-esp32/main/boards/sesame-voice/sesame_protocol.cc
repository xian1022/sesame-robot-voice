#include "sesame_protocol.h"

namespace sesame {

namespace {

constexpr const char* kActions[] = {
    "forward", "backward", "left", "right", "rest",  "stand",  "wave",
    "dance",   "swim",     "point", "pushup", "bow", "cute",   "freaky",
    "worm",    "shake",    "shrug", "dead",   "crab",
};

struct OfflineEntry {
    const char* action;
    const char* command;
    int duration_ms;
};

constexpr OfflineEntry kOfflineActions[] = {
    {"sesame_stop", "stop", 0},
    {"sesame_forward", "forward", 3000},
    {"sesame_backward", "backward", 3000},
    {"sesame_left", "left", 2000},
    {"sesame_right", "right", 2000},
};

// Values here are fixed identifiers (commands, face names); escape the two
// characters that could break the JSON anyway.
std::string JsonString(const std::string& s) {
    std::string out = "\"";
    for (char c : s) {
        if (c == '"' || c == '\\') out += '\\';
        out += c;
    }
    out += '"';
    return out;
}

}  // namespace

bool IsValidAction(const std::string& action) {
    for (const char* a : kActions) {
        if (action == a) return true;
    }
    return false;
}

bool IsMoveCommand(const std::string& command) {
    return command == "forward" || command == "backward" || command == "left" || command == "right";
}

int ClampDurationMs(int ms) {
    if (ms <= 0) return kDefaultMoveMs;
    if (ms > kMaxMoveMs) return kMaxMoveMs;
    return ms;
}

std::optional<S2Command> MapOfflineAction(const std::string& action) {
    for (const auto& e : kOfflineActions) {
        if (action == e.action) return S2Command{e.command, e.duration_ms};
    }
    return std::nullopt;
}

bool OfflineCommandAllowed(const std::string& action, VoiceState state, uint32_t ms_since_speech) {
    if (action == "sesame_stop") return true;
    if (!MapOfflineAction(action)) return false;
    return state == VoiceState::kIdle && ms_since_speech >= kSpeechQuietMs;
}

bool RequestQueue::Push(std::string body, bool is_stop) {
    if (is_stop) {
        items_.clear();
        items_.push_back({std::move(body), true});
        return true;
    }
    if (items_.size() >= capacity_) return false;
    items_.push_back({std::move(body), false});
    return true;
}

bool RequestQueue::Pop(std::string* body, bool* is_stop) {
    if (items_.empty()) return false;
    *body = std::move(items_.front().body);
    *is_stop = items_.front().is_stop;
    items_.pop_front();
    return true;
}

std::string BuildCommandBody(const std::string& command, int duration_ms, const std::string& face) {
    std::string body = "{\"command\":" + JsonString(command);
    if (duration_ms > 0) body += ",\"duration_ms\":" + std::to_string(duration_ms);
    if (!face.empty()) body += ",\"face\":" + JsonString(face);
    body += "}";
    return body;
}

std::string BuildFaceBody(const std::string& face, bool hold) {
    std::string body = "{\"face\":" + JsonString(face);
    if (hold) body += ",\"hold\":true";
    body += "}";
    return body;
}

}  // namespace sesame
