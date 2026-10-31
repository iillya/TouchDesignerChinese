#pragma once
#include <windows.h>
#include <cstdint>

namespace tdch {
// One ordinary click is immediate. During a burst, refresh at most every
// 100 ms, or settle the final request after 40 ms without another input.
struct LanguageSwitchSchedule {
    uint64_t appliedAt{};
    bool applied{};
    static bool elapsed(uint64_t now, uint64_t then, uint64_t interval) {
        return now >= then && now - then >= interval;
    }
    bool due(uint64_t now, uint64_t requestedAt) const {
        return !applied || elapsed(now, appliedAt, 100) || elapsed(now, requestedAt, 40);
    }
    void complete(uint64_t now) { appliedAt = now; applied = true; }
};

// The module is pinned before controls are installed. This queue has process
// lifetime and never waits for file I/O on the SDK or Windows input thread.
class LanguagePreferenceQueue {
public:
    using Write = bool (*)(bool);
    explicit LanguagePreferenceQueue(Write write) : write_(write) {}
    LanguagePreferenceQueue(const LanguagePreferenceQueue&) = delete;
    LanguagePreferenceQueue& operator=(const LanguagePreferenceQueue&) = delete;
    void request(bool value, uint64_t now) {
        {
            Guard guard(lock_);
            if (!requested_ || value_ != value) { value_ = value; ++requested_; }
        }
        retry(now);
    }
    void retry(uint64_t now) {
        {
            Guard guard(lock_);
            if (queued_ || requested_ == written_ || now < retryAt_) return;
            queued_ = true;
        }
        if (!TrySubmitThreadpoolCallback(callback, this, nullptr)) {
            Guard guard(lock_);
            queued_ = false;
            retryAt_ = now + 1000;
        }
    }
    bool pending() {
        Guard guard(lock_);
        return queued_ || requested_ != written_;
    }
private:
    struct Guard {
        SRWLOCK& lock;
        explicit Guard(SRWLOCK& value) : lock(value) { AcquireSRWLockExclusive(&lock); }
        ~Guard() { ReleaseSRWLockExclusive(&lock); }
    };
    static void CALLBACK callback(PTP_CALLBACK_INSTANCE, void* context) {
        static_cast<LanguagePreferenceQueue*>(context)->drain();
    }
    void drain() {
        for (;;) {
            uint64_t version{};
            bool value{};
            {
                Guard guard(lock_);
                version = requested_;
                value = value_;
            }
            const bool saved = write_(value);
            {
                Guard guard(lock_);
                if (!saved) {
                    queued_ = false;
                    retryAt_ = GetTickCount64() + 1000;
                    return;
                }
                written_ = version;
                retryAt_ = 0;
                if (requested_ == version) { queued_ = false; return; }
            }
        }
    }
    SRWLOCK lock_ = SRWLOCK_INIT;
    const Write write_;
    uint64_t requested_{}, written_{}, retryAt_{};
    bool value_{}, queued_{};
};
}
