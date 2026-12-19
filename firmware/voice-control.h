#ifndef SESAME_VOICE_CONTROL_H
#define SESAME_VOICE_CONTROL_H

// Pure helpers for the voice-control additions to the JSON API.
// No Arduino dependencies, so they can be unit-tested on a host
// (see tests/test_voice_control.cpp).

#include <limits.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

const unsigned long VC_MAX_DURATION_MS = 10000;

enum VcDurationResult { VC_DURATION_ABSENT, VC_DURATION_OK, VC_DURATION_INVALID };

// Returns a pointer to the first non-space character of the value for "key",
// or nullptr when the key is absent.
inline const char* vcFindValue(const char* body, const char* key) {
  if (body == nullptr) return nullptr;
  char pattern[32];
  size_t keyLen = strlen(key);
  if (keyLen + 3 > sizeof(pattern)) return nullptr;
  pattern[0] = '"';
  memcpy(pattern + 1, key, keyLen);
  pattern[keyLen + 1] = '"';
  pattern[keyLen + 2] = '\0';

  const char* p = strstr(body, pattern);
  if (p == nullptr) return nullptr;
  p += keyLen + 2;
  while (*p == ' ' || *p == '\t') p++;
  if (*p != ':') return nullptr;
  p++;
  while (*p == ' ' || *p == '\t') p++;
  return p;
}

// Parses "duration_ms". The value must be a positive integer literal followed by
// ',' or '}' (whitespace allowed); anything else is INVALID. Values above
// VC_MAX_DURATION_MS are clamped.
inline VcDurationResult vcParseDurationField(const char* body, unsigned long* outMs) {
  const char* v = vcFindValue(body, "duration_ms");
  if (v == nullptr) {
    // Key present but malformed (e.g. no colon) is treated as absent only if the
    // key text itself is missing.
    return (body != nullptr && strstr(body, "\"duration_ms\"") != nullptr) ? VC_DURATION_INVALID
                                                                           : VC_DURATION_ABSENT;
  }
  if (*v < '0' || *v > '9') return VC_DURATION_INVALID;

  char* end = nullptr;
  long value = strtol(v, &end, 10);
  while (*end == ' ' || *end == '\t') end++;
  if (*end != ',' && *end != '}') return VC_DURATION_INVALID;
  if (value <= 0) return VC_DURATION_INVALID;

  unsigned long ms = (unsigned long)value;
  if (value == LONG_MAX || ms > VC_MAX_DURATION_MS) ms = VC_MAX_DURATION_MS;
  *outMs = ms;
  return VC_DURATION_OK;
}

// True only when "hold" is the literal true.
inline bool vcParseHoldField(const char* body) {
  const char* v = vcFindValue(body, "hold");
  return v != nullptr && strncmp(v, "true", 4) == 0;
}

// Wrap-safe check that `now` has reached `deadline` (millis() overflows ~49.7 days).
inline bool vcDeadlinePassed(unsigned long now, unsigned long deadline) {
  return (long)(now - deadline) >= 0;
}

// A deadline only stops the command that created it.
inline bool vcShouldAutoStop(bool active, unsigned long now, unsigned long deadline,
                             const char* currentCommand, const char* deadlineCommand) {
  if (!active) return false;
  if (!vcDeadlinePassed(now, deadline)) return false;
  return currentCommand != nullptr && deadlineCommand != nullptr &&
         strcmp(currentCommand, deadlineCommand) == 0;
}

// One deadline check step. Drops the deadline as soon as its command is no longer
// current (replaced or stopped by any client), and returns true exactly once when
// the owning command's time is up (the caller then stops it).
inline bool vcUpdateDeadline(bool* active, unsigned long now, unsigned long deadline,
                             const char* currentCommand, const char* deadlineCommand) {
  if (!*active) return false;
  if (currentCommand == nullptr || deadlineCommand == nullptr ||
      strcmp(currentCommand, deadlineCommand) != 0) {
    *active = false;
    return false;
  }
  if (!vcDeadlinePassed(now, deadline)) return false;
  *active = false;
  return true;
}

#endif  // SESAME_VOICE_CONTROL_H
