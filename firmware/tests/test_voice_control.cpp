// Host-side unit tests for firmware/voice-control.h.
// Run: bash firmware/tests/run_host_tests.sh (inside WSL/Linux)
#include <assert.h>
#include <limits.h>
#include <stdio.h>

#include "voice-control.h"

static void test_duration_absent() {
  unsigned long ms = 123;
  assert(vcParseDurationField("{\"command\":\"forward\"}", &ms) == VC_DURATION_ABSENT);
}

static void test_duration_ok() {
  unsigned long ms = 0;
  assert(vcParseDurationField("{\"command\":\"forward\",\"duration_ms\":3000}", &ms) == VC_DURATION_OK);
  assert(ms == 3000);
  assert(vcParseDurationField("{\"command\":\"forward\", \"duration_ms\": 2500 }", &ms) == VC_DURATION_OK);
  assert(ms == 2500);
}

static void test_duration_clamped() {
  unsigned long ms = 0;
  assert(vcParseDurationField("{\"command\":\"forward\",\"duration_ms\":60000}", &ms) == VC_DURATION_OK);
  assert(ms == VC_MAX_DURATION_MS);
  assert(ms == 10000);
}

static void test_duration_invalid() {
  unsigned long ms = 0;
  assert(vcParseDurationField("{\"command\":\"forward\",\"duration_ms\":0}", &ms) == VC_DURATION_INVALID);
  assert(vcParseDurationField("{\"command\":\"forward\",\"duration_ms\":-5}", &ms) == VC_DURATION_INVALID);
  assert(vcParseDurationField("{\"command\":\"forward\",\"duration_ms\":\"abc\"}", &ms) == VC_DURATION_INVALID);
  assert(vcParseDurationField("{\"command\":\"forward\",\"duration_ms\":3.5}", &ms) == VC_DURATION_INVALID);
  assert(vcParseDurationField("{\"command\":\"forward\",\"duration_ms\":}", &ms) == VC_DURATION_INVALID);
}

static void test_hold() {
  assert(vcParseHoldField("{\"face\":\"talk_happy\",\"hold\":true}"));
  assert(vcParseHoldField("{\"face\":\"talk_happy\",\"hold\": true}"));
  assert(!vcParseHoldField("{\"face\":\"talk_happy\",\"hold\":false}"));
  assert(!vcParseHoldField("{\"face\":\"talk_happy\"}"));
}

static void test_deadline_wrap() {
  assert(vcDeadlinePassed(5, ULONG_MAX - 10));
  assert(!vcDeadlinePassed(ULONG_MAX - 20, 5));
  assert(vcDeadlinePassed(3000, 3000));
}

static void test_auto_stop_owner() {
  assert(vcShouldAutoStop(true, 4000, 3000, "forward", "forward"));
  assert(!vcShouldAutoStop(true, 4000, 3000, "dance", "forward"));
  assert(!vcShouldAutoStop(false, 4000, 3000, "forward", "forward"));
  assert(!vcShouldAutoStop(true, 2000, 3000, "forward", "forward"));
}

// Reviewer finding: a deadline whose command was replaced (e.g. web UI stop) must be
// dropped, so a later command with the same name is not cut off by the stale timer.
static void test_stale_deadline_dropped_on_ownership_loss() {
  bool active = true;
  // owner "forward" replaced by "" (stop) before the deadline -> dropped, no stop
  assert(!vcUpdateDeadline(&active, 1000, 3000, "", "forward"));
  assert(!active);
  // much later the same command comes back from another client: must not auto-stop
  assert(!vcUpdateDeadline(&active, 3600000, 3000, "forward", "forward"));
  assert(!active);
}

static void test_update_deadline_fires_once_for_owner() {
  bool active = true;
  assert(!vcUpdateDeadline(&active, 2000, 3000, "forward", "forward"));
  assert(active);
  assert(vcUpdateDeadline(&active, 3000, 3000, "forward", "forward"));
  assert(!active);
  assert(!vcUpdateDeadline(&active, 4000, 3000, "forward", "forward"));
}

int main() {
  test_stale_deadline_dropped_on_ownership_loss();
  test_update_deadline_fires_once_for_owner();
  test_duration_absent();
  test_duration_ok();
  test_duration_clamped();
  test_duration_invalid();
  test_hold();
  test_deadline_wrap();
  test_auto_stop_owner();
  printf("ALL PASS\n");
  return 0;
}
