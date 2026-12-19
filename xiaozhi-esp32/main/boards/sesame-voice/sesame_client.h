// Non-blocking HTTP client for the Sesame robot's S2 board (POST /api/command).
// Requests go through a lock-protected queue and a worker task, so callers on the
// audio or main task never wait on the network.
#ifndef SESAME_CLIENT_H
#define SESAME_CLIENT_H

#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

#include <condition_variable>
#include <cstdint>
#include <mutex>
#include <string>

#include "sesame_protocol.h"

class SesameClient {
public:
    static SesameClient& GetInstance();

    // Creates the worker task. Call once, before any Send*.
    void Start(const std::string& host);

    // Movement commands always get a clamped duration_ms (see sesame_protocol.h).
    void SendCommand(const std::string& command, int duration_ms, const std::string& face = "");
    // Drops every pending request (no earlier move may run after it), is sent next,
    // and is retried once on failure.
    void SendStop();
    void SendFace(const std::string& face, bool hold);

private:
    static constexpr size_t kQueueLength = 8;
    // esp_http_client applies this to connect as well as to the response.
    static constexpr int kTimeoutMs = 1500;
    // A resolved address is reused this long; a failed request forces a re-resolve.
    static constexpr int64_t kResolveCacheUs = 60LL * 1000 * 1000;
    static constexpr uint32_t kTaskStack = 6144;

    SesameClient() : queue_(kQueueLength) {}
    SesameClient(const SesameClient&) = delete;
    SesameClient& operator=(const SesameClient&) = delete;

    void Enqueue(std::string body, bool is_stop);
    bool Post(const std::string& body);
    std::string ResolveUrl();
    static void WorkerTask(void* arg);

    std::string host_;
    std::string cached_ip_;
    int64_t cached_at_us_ = 0;

    std::mutex mutex_;
    std::condition_variable cv_;
    sesame::RequestQueue queue_;
    TaskHandle_t task_ = nullptr;
};

#endif  // SESAME_CLIENT_H
