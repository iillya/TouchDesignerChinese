#include <windows.h>
#include <vector>
#include <thread>
#include <iostream>
#include <cstdlib>
namespace {
struct Work { PTP_SIMPLE_CALLBACK callback; void* context; };
std::vector<Work> jobs;
std::vector<bool> writes;
bool failSubmission{}, failWrite{}, updateDuringWrite{};
DWORD writerThread{};
int checks{};
BOOL WINAPI submit(PTP_SIMPLE_CALLBACK callback, void* context, PTP_CALLBACK_ENVIRON) {
    if (failSubmission) return FALSE;
    jobs.push_back({callback, context});
    return TRUE;
}
}
#define TrySubmitThreadpoolCallback submit
#include "../native/language_switch.h"
#undef TrySubmitThreadpoolCallback
namespace {
tdch::LanguagePreferenceQueue* saving{};
bool save(bool value) {
    writerThread = GetCurrentThreadId();
    if (failWrite) return false;
    writes.push_back(value);
    if (updateDuringWrite) {
        updateDuringWrite = false;
        saving->request(!value, GetTickCount64());
    }
    return true;
}
void check(bool value, const char* message) {
    ++checks;
    if (!value) { std::cerr << message << '\n'; std::exit(1); }
}
void runJob() {
    check(jobs.size() == 1, "only one preference writer is queued");
    const auto work = jobs.front(); jobs.clear();
    std::thread worker([work] { work.callback(nullptr, work.context); });
    worker.join();
}
}
int main() {
    tdch::LanguageSwitchSchedule schedule;
    check(schedule.due(1000, 1000), "first isolated click is immediate");
    schedule.complete(1000);
    check(!schedule.due(1010, 1010), "an active burst does not refresh every SDK poll");
    check(!schedule.due(1039, 1000), "quiet boundary is not rounded down");
    check(schedule.due(1040, 1000), "final input settles after forty milliseconds");
    check(!schedule.due(1099, 1099), "continuous burst waits for refresh interval");
    check(schedule.due(1100, 1099), "continuous input is served within one hundred milliseconds");
    check(!schedule.due(999, 990), "clock reversal cannot underflow the deadline");
    check(!schedule.due(1001, 1005), "future input timestamp is not mistaken for idle input");
    check(schedule.due(1300, 1300), "an ordinary later click remains immediate");
    tdch::LanguagePreferenceQueue queue(save); saving = &queue;
    const auto now = GetTickCount64();
    queue.request(false, now);
    check(queue.pending() && jobs.size() == 1 && writes.empty(), "request never executes file I/O inline");
    queue.request(true, now); queue.request(false, now);
    check(jobs.size() == 1 && writes.empty(), "pending settings coalesce to the latest value");
    runJob();
    check(writes.size() == 1 && !writes.back() && !queue.pending(), "latest value is saved once");
    check(writerThread != GetCurrentThreadId(), "writer runs outside the request thread");
    queue.request(false, now);
    check(jobs.empty(), "unchanged saved preference creates no work");
    updateDuringWrite = true; queue.request(true, now); runJob();
    check(writes.size() == 3 && writes[1] && !writes[2] && !queue.pending(), "request during write is serialized and saved last");
    check(jobs.empty(), "a running writer does not queue competing writers");
    failSubmission = true; queue.request(true, now);
    check(queue.pending() && jobs.empty(), "submission failure preserves unsaved state");
    failSubmission = false; queue.retry(now + 999);
    check(jobs.empty(), "submission failure is not retried on every frame");
    queue.retry(now + 1000); runJob();
    check(!queue.pending() && writes.back(), "failed submission retries without blocking the caller");
    failWrite = true; queue.request(false, GetTickCount64()); runJob();
    check(queue.pending() && jobs.empty(), "failed write stays pending without a busy loop");
    failWrite = false; queue.retry(GetTickCount64() + 1001); runJob();
    check(!queue.pending() && !writes.back(), "failed write recovers with the latest setting");
    std::cout << checks << " language scheduling/persistence checks passed; fake writer; no OS input\n";
}
