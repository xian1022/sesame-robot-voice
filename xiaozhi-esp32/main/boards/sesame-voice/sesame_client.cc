#include "sesame_client.h"

#include <esp_http_client.h>
#include <esp_log.h>
#include <esp_timer.h>
#include <lwip/inet.h>
#include <lwip/netdb.h>

#define TAG "SesameClient"

SesameClient& SesameClient::GetInstance() {
    static SesameClient instance;
    return instance;
}

void SesameClient::Start(const std::string& host) {
    if (task_ != nullptr) {
        ESP_LOGW(TAG, "Start called twice; ignoring");
        return;
    }
    host_ = host;
    xTaskCreate(WorkerTask, "sesame_http", kTaskStack, this, 3, &task_);
    ESP_LOGI(TAG, "Sesame S2 host: %s", host_.c_str());
}

void SesameClient::SendCommand(const std::string& command, int duration_ms, const std::string& face) {
    int ms = sesame::IsMoveCommand(command) ? sesame::ClampDurationMs(duration_ms) : 0;
    Enqueue(sesame::BuildCommandBody(command, ms, face), false);
}

void SesameClient::SendStop() {
    Enqueue(sesame::BuildCommandBody("stop", 0, ""), true);
}

void SesameClient::SendFace(const std::string& face, bool hold) {
    Enqueue(sesame::BuildFaceBody(face, hold), false);
}

void SesameClient::Enqueue(std::string body, bool is_stop) {
    {
        std::lock_guard<std::mutex> lock(mutex_);
        if (!queue_.Push(body, is_stop)) {
            ESP_LOGW(TAG, "Queue full; dropping %s", body.c_str());
            return;
        }
    }
    cv_.notify_one();
}

// getaddrinfo (lwIP, incl. mDNS for ".local") once, then reuse the IP for a while,
// so a request does not pay a name lookup every time.
std::string SesameClient::ResolveUrl() {
    int64_t now = esp_timer_get_time();
    if (cached_ip_.empty() || now - cached_at_us_ > kResolveCacheUs) {
        struct addrinfo hints = {};
        hints.ai_family = AF_INET;
        hints.ai_socktype = SOCK_STREAM;
        struct addrinfo* result = nullptr;
        if (getaddrinfo(host_.c_str(), "80", &hints, &result) == 0 && result != nullptr) {
            char ip[16] = {};
            auto* addr = reinterpret_cast<struct sockaddr_in*>(result->ai_addr);
            inet_ntoa_r(addr->sin_addr, ip, sizeof(ip));
            cached_ip_ = ip;
            cached_at_us_ = now;
            ESP_LOGI(TAG, "%s -> %s", host_.c_str(), ip);
        } else {
            ESP_LOGW(TAG, "Cannot resolve %s", host_.c_str());
            cached_ip_.clear();
        }
        if (result != nullptr) freeaddrinfo(result);
    }
    return cached_ip_.empty() ? std::string() : "http://" + cached_ip_ + "/api/command";
}

bool SesameClient::Post(const std::string& body) {
    std::string url = ResolveUrl();
    if (url.empty()) {
        ESP_LOGW(TAG, "POST %s skipped: host unresolved", body.c_str());
        return false;
    }

    esp_http_client_config_t config = {};
    config.url = url.c_str();
    config.method = HTTP_METHOD_POST;
    config.timeout_ms = kTimeoutMs;

    esp_http_client_handle_t client = esp_http_client_init(&config);
    if (client == nullptr) {
        ESP_LOGE(TAG, "esp_http_client_init failed");
        return false;
    }
    esp_http_client_set_header(client, "Content-Type", "application/json");
    esp_http_client_set_post_field(client, body.c_str(), body.size());

    esp_err_t err = esp_http_client_perform(client);
    int status = esp_http_client_get_status_code(client);
    esp_http_client_cleanup(client);

    if (err != ESP_OK || status != 200) {
        ESP_LOGW(TAG, "POST %s failed: %s, HTTP %d", body.c_str(), esp_err_to_name(err), status);
        cached_ip_.clear();  // the S2 may have a new address; look it up again next time
        return false;
    }
    ESP_LOGI(TAG, "POST %s -> 200", body.c_str());
    return true;
}

void SesameClient::WorkerTask(void* arg) {
    auto* self = static_cast<SesameClient*>(arg);
    while (true) {
        std::string body;
        bool is_stop = false;
        {
            std::unique_lock<std::mutex> lock(self->mutex_);
            self->cv_.wait(lock, [self]() { return self->queue_.Size() > 0; });
            self->queue_.Pop(&body, &is_stop);
        }
        if (!self->Post(body) && is_stop) {
            ESP_LOGW(TAG, "Retrying stop once");
            self->Post(body);
        }
    }
}
