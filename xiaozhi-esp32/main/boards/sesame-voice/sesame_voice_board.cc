// Sesame voice module: xiaozhi on an ESP32-S3 that drives the Sesame quadruped
// (a separate Lolin S2 Mini running the Sesame Arduino firmware) over HTTP.
#include "wifi_board.h"
#include "codecs/no_audio_codec.h"
#include "display/display.h"
#include "application.h"
#include "button.h"
#include "config.h"
#include "mcp_server.h"
#include "led/single_led.h"
#include "assets/lang_config.h"

#include "sesame_client.h"
#include "sesame_protocol.h"

#include <esp_log.h>
#include <esp_timer.h>

#include <atomic>

#define TAG "SesameVoiceBoard"

namespace {

constexpr const char* kActionDescription =
    "让 Sesame 四足机器人执行一个动作。action 只能是下列之一："
    "forward(前进)、backward(后退)、left(左转)、right(右转)、rest(趴下休息)、stand(站好)、"
    "wave(挥手打招呼)、dance(跳舞)、swim(游泳动作)、point(指向前方)、pushup(做伏地挺身)、"
    "bow(鞠躬)、cute(卖萌)、freaky(怪异动作)、worm(蠕动)、shake(摇摆)、shrug(耸肩)、"
    "dead(装死)、crab(螃蟹步)。"
    "face 为可选表情：happy、sad、angry、surprised、sleepy、love、excited、confused、thinking。"
    "seconds 只对 forward/backward/left/right 有效，为移动秒数 1-10，时间到自动停止。";

}  // namespace

class SesameVoiceBoard : public WifiBoard {
private:
    // When the robot last stopped speaking (esp_timer us); 0 = never spoke.
    std::atomic<int64_t> last_speech_end_us_{0};
    Button boot_button_;
    Button stop_button_;
    Button volume_up_button_;
    Button volume_down_button_;

    void InitializeButtons() {
        boot_button_.OnClick([this]() {
            auto& app = Application::GetInstance();
            if (app.GetDeviceState() == kDeviceStateStarting) {
                EnterWifiConfigMode();
                return;
            }
            app.ToggleChatState();
        });
        // Physical stop: works even when speech recognition does not.
        // Dedicated button: fires on press, no hold needed.
        stop_button_.OnPressDown([]() {
            ESP_LOGI(TAG, "Stop button: stop Sesame");
            SesameClient::GetInstance().SendStop();
        });
        // Fallback without the dedicated button.
        boot_button_.OnLongPress([]() {
            ESP_LOGI(TAG, "BOOT long press: stop Sesame");
            SesameClient::GetInstance().SendStop();
        });

        volume_up_button_.OnClick([this]() {
            auto codec = GetAudioCodec();
            auto volume = codec->output_volume() + 10;
            if (volume > 100) {
                volume = 100;
            }
            codec->SetOutputVolume(volume);
        });
        volume_down_button_.OnClick([this]() {
            auto codec = GetAudioCodec();
            auto volume = codec->output_volume() - 10;
            if (volume < 0) {
                volume = 0;
            }
            codec->SetOutputVolume(volume);
        });
    }

    void InitializeTools() {
        auto& mcp_server = McpServer::GetInstance();

        mcp_server.AddTool("self.sesame.action", kActionDescription,
            PropertyList({
                Property("action", kPropertyTypeString),
                Property("face", kPropertyTypeString, std::string("")),
                Property("seconds", kPropertyTypeInteger, 3, 1, 10),
            }),
            [](const PropertyList& properties) -> ToolResult {
                auto action = properties["action"].value<std::string>();
                auto face = properties["face"].value<std::string>();
                int seconds = properties["seconds"].value<int>();
                if (!sesame::IsValidAction(action)) {
                    return std::unexpected("未知动作: " + action);
                }
                int duration_ms = sesame::IsMoveCommand(action) ? seconds * 1000 : 0;
                SesameClient::GetInstance().SendCommand(action, duration_ms, face);
                return true;
            });

        mcp_server.AddTool("self.sesame.stop", "立即停止 Sesame 机器人当前的动作。",
            PropertyList(),
            [](const PropertyList&) -> ToolResult {
                SesameClient::GetInstance().SendStop();
                return true;
            });

        mcp_server.AddTool("self.sesame.face",
            "只改变 Sesame 机器人屏幕上的表情，不做动作。face 可选：happy、sad、angry、surprised、"
            "sleepy、love、excited、confused、thinking、idle。",
            PropertyList({
                Property("face", kPropertyTypeString),
            }),
            [](const PropertyList& properties) -> ToolResult {
                SesameClient::GetInstance().SendFace(properties["face"].value<std::string>(), false);
                return true;
            });
    }

    // Talk face while speaking; back to the idle animation afterwards.
    void InitializeFaceSync() {
        Application::GetInstance().AddStateChangeListener(
            [this](DeviceState old_state, DeviceState new_state) {
                bool was_talking = old_state == kDeviceStateSpeaking || old_state == kDeviceStateNotifying;
                bool is_talking = new_state == kDeviceStateSpeaking || new_state == kDeviceStateNotifying;
                if (was_talking && !is_talking) {
                    last_speech_end_us_ = esp_timer_get_time();
                }
                if (new_state == kDeviceStateSpeaking) {
                    SesameClient::GetInstance().SendFace("talk_happy", true);
                } else if (new_state == kDeviceStateIdle && old_state != kDeviceStateIdle) {
                    SesameClient::GetInstance().SendFace("idle", false);
                }
            });
    }

public:
    SesameVoiceBoard() :
        boot_button_(BOOT_BUTTON_GPIO),
        stop_button_(SESAME_STOP_BUTTON_GPIO),
        volume_up_button_(VOLUME_UP_BUTTON_GPIO),
        volume_down_button_(VOLUME_DOWN_BUTTON_GPIO) {
        SesameClient::GetInstance().Start(CONFIG_SESAME_HOST);
        InitializeButtons();
        InitializeTools();
        InitializeFaceSync();
    }

    // Offline MultiNet commands (no wake word, no cloud). Called from the audio task;
    // everything here is non-blocking (atomic state read + queue push).
    virtual void OnOfflineCommand(const std::string& action) override {
        sesame::VoiceState voice_state;
        switch (Application::GetInstance().GetDeviceState()) {
            case kDeviceStateIdle: voice_state = sesame::VoiceState::kIdle; break;
            case kDeviceStateListening: voice_state = sesame::VoiceState::kListening; break;
            case kDeviceStateSpeaking: voice_state = sesame::VoiceState::kSpeaking; break;
            default: voice_state = sesame::VoiceState::kOther; break;
        }
        int64_t last = last_speech_end_us_.load();
        uint32_t ms_since_speech = UINT32_MAX;
        if (last != 0) {
            int64_t ms = (esp_timer_get_time() - last) / 1000;
            ms_since_speech = ms > UINT32_MAX ? UINT32_MAX : static_cast<uint32_t>(ms);
        }
        if (!sesame::OfflineCommandAllowed(action, voice_state, ms_since_speech)) {
            ESP_LOGI(TAG, "Ignoring offline command %s in state %d", action.c_str(), (int)voice_state);
            return;
        }
        auto command = sesame::MapOfflineAction(action);
        if (!command) {
            return;
        }
        if (command->command == "stop") {
            SesameClient::GetInstance().SendStop();
        } else {
            SesameClient::GetInstance().SendCommand(command->command, command->duration_ms);
        }
    }

    virtual Led* GetLed() override {
        static SingleLed led(BUILTIN_LED_GPIO);
        return &led;
    }

    virtual AudioCodec* GetAudioCodec() override {
        static NoAudioCodecSimplex audio_codec(AUDIO_INPUT_SAMPLE_RATE, AUDIO_OUTPUT_SAMPLE_RATE,
            AUDIO_I2S_SPK_GPIO_BCLK, AUDIO_I2S_SPK_GPIO_LRCK, AUDIO_I2S_SPK_GPIO_DOUT,
            AUDIO_I2S_MIC_GPIO_SCK, AUDIO_I2S_MIC_GPIO_WS, AUDIO_I2S_MIC_GPIO_DIN);
        return &audio_codec;
    }

    virtual Display* GetDisplay() override {
        static NoDisplay display;
        return &display;
    }
};

DECLARE_BOARD(SesameVoiceBoard);
