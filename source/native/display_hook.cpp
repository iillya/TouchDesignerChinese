#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <tuple>
#include <vector>
#include "translation_matching.h"
#include "translation_dictionary.h"
#include "translation_templates.h"
#include "signature_search.h"
#include "host_image.h"
#include "instruction_graph.h"
#include "interface_profile.h"

// No work under the loader lock. Initialize and switch on the host UI thread.
namespace {
using Byte = unsigned char;
using GetText = void* (__fastcall*)(void*, void*);
using Assign = void (__fastcall*)(void*, const char*, int64_t, int64_t);
using StringMethod = void (__fastcall*)(void*);
using CookOutput = int (__fastcall*)(void*);
using InitPanel = void (__fastcall*)(void*, void*, unsigned char);
using MeasureView = void (__fastcall*)(void*, float*, float*);
using LayoutView = void (__fastcall*)(void*);
using DrawView = void (__fastcall*)(void*, void*, float, float);
using DeleteView = void* (__fastcall*)(void*, unsigned);
using NodePath = void* (__fastcall*)(void*, void*);
using SetDisplayText = void (__fastcall*)(void*, void*);
using GetParagraph = void* (__fastcall*)(void*, void*, int64_t);
using GetParagraphRecord = void* (__fastcall*)(void*, int64_t);
using DrawAscii = void (__fastcall*)(void*, void*, const char*, int, int);
using DrawUtf8 = void (__fastcall*)(void*, void*, void*, int);
using DrawCachedText = void (__fastcall*)(void*, void*, void*, float, float, float);
using DrawString = void (__fastcall*)(void*, void*, void*);
using ShapeText = void* (__fastcall*)(void*, void*, int64_t);
using GlyphWidth = float (__fastcall*)(void*, void*, int, int);
using DrawLook = void (__fastcall*)(void*, void*, float, float, float, float, void*);
using GetFont = void* (__fastcall*)(void*);
using GetDefaultFont = void* (__fastcall*)();
using CopyFontParameters = void (__fastcall*)(void*, void*);
using LookupFontFace = void* (__fastcall*)(void*, void*, int);
using DrawFontGlyphs = void (__fastcall*)(void*, void*, void*, int, int, int);
using GetParameterList = void* (__fastcall*)(void*);
using CopyParameterText = void (__fastcall*)(void*, int, void*);
using SetWindowTitle = void (__fastcall*)(void*, void*);
using GetTooltip = void (__fastcall*)(void*, void*, void*, void*);
using UpdatePanelHelp = void (__fastcall*)(void*);
using RefreshUI = void (__fastcall*)(void*);
using AcquireScriptLock = int (__cdecl*)();
using ReleaseScriptLock = void (__cdecl*)(int);
using ScriptRuntimeReady = int (__cdecl*)();
struct Region { Byte* begin{}; size_t size{}; };
struct Image {
    Byte* base{};
    size_t size{};
    Region code{}, data{}, rdata{};
    bool contains(const void* p, size_t n) const {
        auto v = reinterpret_cast<uintptr_t>(p), b = reinterpret_cast<uintptr_t>(base);
        return v >= b && n <= size && v - b <= size - n;
    }
    bool read() {
        *this = {};
        base = reinterpret_cast<Byte*>(GetModuleHandleW(L"libTD.dll"));
        if (!base) return false;
        MEMORY_BASIC_INFORMATION memory{};
        if (!VirtualQuery(base, &memory, sizeof(memory)) || memory.AllocationBase != base ||
            memory.Type != MEM_IMAGE || memory.State != MEM_COMMIT) return false;
        const auto headerSize = (std::min)(memory.RegionSize, size_t{1048576});
        std::vector<Byte> header(headerSize);
        TDImage::Layout layout{};
        if (!ReadProcessMemory(GetCurrentProcess(), base, header.data(), header.size(), nullptr) ||
            !TDImage::parse(header.data(), header.size(), layout)) return false;
        size = layout.size;
        code = {base + layout.code.offset, layout.code.size};
        data = {base + layout.data.offset, layout.data.size};
        rdata = {base + layout.rdata.offset, layout.rdata.size};
        for (const auto& region : {code, data, rdata}) {
            auto cursor = reinterpret_cast<uintptr_t>(region.begin);
            const auto end = cursor + region.size;
            if (end < cursor) return false;
            while (cursor < end) {
                if (!VirtualQuery(reinterpret_cast<void*>(cursor), &memory, sizeof(memory)) ||
                    memory.AllocationBase != base || memory.Type != MEM_IMAGE || memory.State != MEM_COMMIT ||
                    (memory.Protect & (PAGE_GUARD | PAGE_NOACCESS))) return false;
                const auto next = reinterpret_cast<uintptr_t>(memory.BaseAddress) + memory.RegionSize;
                if (next <= cursor) return false;
                cursor = next;
            }
        }
        return true;
    }
};
Image image;
std::atomic<DWORD> displayThread{0};
void** refreshController{};
RefreshUI nativeRefreshUI{};
AcquireScriptLock acquireScriptLock{};
ReleaseScriptLock releaseScriptLock{};
ScriptRuntimeReady scriptRuntimeReady{};
HMODULE menuScriptRuntime{};
size_t refreshBindingOffset{};
bool displayPainted = false;
bool refreshingUI = false;
GetText original{};
Assign assignUtf8{};
StringMethod constructString{}, destroyString{};
CookOutput originalOutputCook{};
thread_local unsigned outputDepth = 0;
thread_local unsigned topOutputDepth = 0;
thread_local unsigned panelDrawDepth = 0;
struct OutputScope {
    bool active;
    explicit OutputScope(bool value = true) : active(value) { if (active) ++outputDepth; }
    ~OutputScope() { if (active) --outputDepth; }
};
InitPanel originalPanelInit{};
MeasureView originalPanelMeasure{};
LayoutView originalPanelLayout{};
DrawView originalPanelDraw{};
DeleteView originalPanelDelete{};
DeleteView originalPanelOwnerDelete{};
InitPanel originalTableInit{};
DrawView originalTableDraw{};
MeasureView originalTableMeasure{};
LayoutView originalTableLayout{};
NodePath nativeNodePath{};
SetDisplayText originalHelpText{};
DrawView originalHelpDraw{};
GetParagraph nativeParagraph{};
GetParagraphRecord nativeParagraphRecord{};
DeleteView originalHelpDelete{};
InitPanel originalHelpOwnerInit{};
DeleteView originalHelpOwnerDelete{};
DeleteView originalHelpTokenDelete{};
SetDisplayText originalLabelText{};
DrawView originalLabelDraw{};
GetParagraph nativeLabelParagraph{};
DeleteView originalLabelDelete{}, originalLabelTokenDelete{};
DrawAscii originalToggleDraw{};
DrawUtf8 nativeUtf8Draw{};
Byte* toggleRelay{};
Byte* choiceRelay{};
DrawView originalChoiceDraw{};
DrawCachedText originalCachedText{};
DrawView originalNodeCaptionDraw{};
DrawString originalNodeCaptionString{};
Byte* nodeCaptionRelay{};
Byte* tabMetricsRelay{};
Byte* tabFontRelay{};
GetFont originalLookFont{};
GetDefaultFont originalDefaultFont{};
StringMethod nativeFontConstruct{}, nativeFontDestroy{}, nativeFontUpdate{};
CopyFontParameters nativeFontParameters{}, nativeFontFace{};
DrawFontGlyphs nativeFontGlyphDraw{};
void** fontTable{};
size_t fontObjectSize{}, fontMethodCount{}, fontGlyphSlot{};
void* uiFontRegularFace{}, *uiFontBoldFace{};
// Use the UI Slug mode and preserve positions set between native getter calls.
// Glyph pixel and coordinate checks cover the legacy look/font paths; other
// native text engines still retain their own fonts until separately verified.
bool uiFontOverrideEnabled = true;
#if defined(TDCH_FONT_PIXEL_PROBE)
// Compiled only into an explicitly requested diagnostic build. The probe
// borrows the font path for its own output render, while text/data protection
// remains active. Normal launcher/installer builds do not export this mode.
thread_local bool diagnosticFontPixels = false;
#endif
struct UIFontCopy {
    std::unique_ptr<Byte[]> storage;
    Byte* object;
    std::vector<void*> methods;
    Byte parameters[0xc0]{};
    explicit UIFontCopy(size_t size, size_t count) : storage(std::make_unique<Byte[]>(size + 15)),
        object(reinterpret_cast<Byte*>((reinterpret_cast<uintptr_t>(storage.get()) + 15) & ~uintptr_t{15})), methods(count + 1) {}
};
std::mutex fontMutex;
std::map<std::pair<DWORD, void*>, std::unique_ptr<UIFontCopy>> uiFonts;
std::set<void*> ownedUIFontAddresses;
void* displayFont(void* font, const char* role);
void __fastcall drawUIFontGlyphs(void* font, void* renderer, void* glyphs, int first, int count, int flags);
struct FontRecord {
    uintptr_t source{}, display{};
    std::string sourceFamily, displayFamily, role;
    bool output{}, chinese{};
    uint64_t count{};
};
std::map<std::tuple<uintptr_t, uintptr_t, std::string, bool, bool>, FontRecord> fontRecords;
ShapeText originalShapeText{};
GlyphWidth nativeGlyphWidth{};
LayoutView originalTabsLayout{};
DrawView originalTabsDraw{};
DeleteView originalTabsDelete{};
DrawLook originalThumbDraw{};
DrawLook originalCachedLabelDraw{};
MeasureView originalCachedLabelMeasure{};
MeasureView originalParameterLabelMeasure{};
DrawLook originalParameterTextDraw{};
void** parameterLabelLookTable{};
Byte* parameterTextTrampoline{};
MeasureView originalSelectorMeasure{};
MeasureView originalLabeledMeasure{};
void** labeledLookTable{};
thread_local void* defaultMeasureLook = nullptr;
thread_local void* defaultMeasureFont = nullptr;
thread_local bool defaultMeasureChinese = false;
std::map<void*, std::pair<bool, bool>> tabLanguages;
struct ToggleBounds { bool active{}; float left{}, width{}; void* look{}; };
thread_local ToggleBounds toggleBounds;
void** nodeInfoTable{};
thread_local Byte* nodeCaptionSubject = nullptr;
DrawView originalNodeViewerDraw{};
std::set<void**> nodeTileTables;
thread_local Byte* nodeIconSubject = nullptr;
GetParameterList nativeParameterList{};
CopyParameterText nativeParameterKey{}, nativeParameterLabel{};
DrawView originalParameterLabelDraw{};
thread_local bool factoryTextScope = false;
thread_local std::string builtinLabelKey;
void** choiceVectorTable{}, **choiceDialogTable{}, **selectorLookTable{};
void** callbackMenuTable{}, **selectorValueTable{};
void** popupLookTable{}, **popupStripTable{}, **popupButtonTable{};
MeasureView originalPopupMeasure{};
DrawLook originalPopupDraw{};
enum class SelectorScope { unknown, builtin, factory, custom };
struct ParameterLabelContext {
    void* look{};
    std::string source, key;
    SelectorScope scope = SelectorScope::unknown;
    bool factory{};
};
thread_local const ParameterLabelContext* parameterLabelContext = nullptr;
struct ParameterLabelContextScope {
    const ParameterLabelContext* previous = parameterLabelContext;
    explicit ParameterLabelContextScope(const ParameterLabelContext& context) { parameterLabelContext = &context; }
    ~ParameterLabelContextScope() { parameterLabelContext = previous; }
};
thread_local void* popupActiveLook = nullptr;
thread_local SelectorScope popupActiveScope = SelectorScope::unknown;
thread_local std::string popupActiveKey;
// Reuse qualification only during one synchronous measure/draw call. Never
// retain native owners or schema results across widget lifetimes or frames.
struct PopupContext {
    void* previousLook;
    SelectorScope previousScope;
    std::string previousKey;
    PopupContext(void* look, SelectorScope scope, const std::string& key) :
        previousLook(popupActiveLook), previousScope(popupActiveScope), previousKey(std::move(popupActiveKey)) {
        popupActiveLook = look; popupActiveScope = scope; popupActiveKey = key;
    }
    ~PopupContext() {
        popupActiveLook = previousLook; popupActiveScope = previousScope; popupActiveKey = std::move(previousKey);
    }
};
SelectorScope selectorScope(void* look, std::string& key);
SelectorScope popupScope(void* look, std::string& key);
std::string selectorDisplay(std::string_view value, SelectorScope scope, const std::string& key);
SelectorScope qualifyParameterLabel(void* look, std::string_view source, bool& factory, std::string& key);
thread_local void* choiceLook = nullptr;
thread_local bool choiceActive = false;
thread_local bool choiceFactory = false;
thread_local std::string choiceMenuKey;
SetWindowTitle originalWindowTitle{};
void** windowTitleTable{}, **windowNodeTable{};
constexpr wchar_t captionProperty[] = L"TDChinese.DisplayCaption.6F806C85-47CF-4C41-B7DC-465090689C0B";
struct Caption { void* context; DWORD thread; std::wstring english, chinese; };
std::mutex captionMutex;
std::map<HWND, Caption> captions;
struct CallPatch { volatile LONG64* word; LONG64 original, replacement; };
struct WideCallPatch {
    volatile LONG64* word{};
    LONG64 original[2]{}, replacement[2]{};
};
std::vector<WideCallPatch> tooltipCalls;
Byte* tooltipGetRelay{}, *tooltipEndRelay{};
void** parameterLabelTable{}, **tooltipPrimaryLook{}, **tooltipSecondaryLook{}, **tooltipOwner{};
UpdatePanelHelp originalPanelHelpUpdate{}, originalPanelHelpNotify{};
DeleteView originalPanelHelpDelete{};
struct PanelHelpSource { void* panel; bool user; };
std::mutex tooltipSourceMutex;
std::map<void*, PanelHelpSource> panelTooltipSources;
std::map<void*, void*> panelTooltipOwners;
struct TooltipContext {
    void* owner{};
    bool active{}, parameter{}, builtin{}, help{};
    bool editable{}, userPanel{}, unknown{};
    std::string primary;
};
thread_local TooltipContext tooltipContext;
void** panelTooltipTable{};
std::vector<CallPatch> toggleCalls;
std::mutex helpMutex;
std::map<void*, std::string> helpSources;
std::map<void*, std::string> labelSources;
std::map<std::string, std::map<std::pair<std::string, std::string>, uint64_t>> helpTexts;
thread_local bool tableScope = false, systemTableScope = false, paletteTableScope = false,
    paletteHeadingScope = false, mainMenuTableScope = false;
thread_local bool operatorCaptionScope = false;
std::mutex rootsMutex;
std::set<void*> userPanelRoots;
std::map<void*, void*> userPanelOwners;
std::atomic<uint64_t> tableTextCalls{0}, tableReplacements{0};
std::atomic<uint64_t> tableDraws{0}, tableInitializations{0};
std::atomic<uint64_t> userPanelDraws{0};
std::atomic<uint64_t> directPanelDraws{0};
std::atomic<uint64_t> panelOwnerDeletes{0}, panelRootDeletes{0};
struct BoundaryPatch { void** slot; void* original; void* replacement; };
std::vector<BoundaryPatch> boundaries;
std::map<std::string, std::string, std::less<>> dictionary;
TDMatching::Catalog matchingCatalog;
TDTemplates::Catalog templateCatalog;
std::atomic<uint64_t> displayCatalogGeneration{0};
std::string lookupDisplay(std::string_view value);
std::map<std::string, std::string, std::less<>> paletteDictionary;
std::map<std::string, std::string, std::less<>> factoryTextDictionary;
std::map<std::string, std::string, std::less<>> operatorCaptionDictionary;
std::map<std::string, std::string, std::less<>> builtinLabelDictionary;
std::map<std::string, std::string, std::less<>> menuDictionary;
std::set<std::string, std::less<>> builtinLabelSources;
std::set<std::string, std::less<>> factorySchemas;
struct NodeAlias { std::string prefix, display; };
std::map<std::string, std::vector<NodeAlias>, std::less<>> nodeDictionary;
std::map<std::string, std::map<std::string, std::string, std::less<>>, std::less<>> nodeIconDictionary;
std::vector<void**> slots;
std::atomic<bool> enabled{false};
std::atomic<uint64_t> calls{0}, replacements{0};
std::atomic<uint64_t> excluded{0};
std::mutex recordMutex;
std::map<std::string, uint64_t, std::less<>> observed;
std::map<std::string, uint64_t> stacks;
std::map<std::string, uint64_t, std::less<>> directPanelText;
std::vector<std::string> panelLifecycle;
std::map<std::string, std::map<std::pair<std::string, std::string>, uint64_t>> tableTexts;
std::map<std::tuple<std::string, std::string, std::string, bool, bool>, uint64_t> systemLabelPaint;
std::wstring failure = L"Not initialized";
bool diagnostic = false;
enum class InitializationState { idle, ready, rollbackFailed };
std::atomic<InitializationState> initializationState{InitializationState::idle};
std::mutex initializationMutex;
struct TableLocation { void** table; uint32_t offset; };
std::map<std::string, std::vector<TableLocation>, std::less<>> tableIndex;
std::map<std::vector<int>, Byte*> signatureCache;
std::map<const Byte*, TDCode::Graph> codeGraphs;
std::map<std::string, uint64_t> resolutionAudit;
size_t profileSignatureCount{};

void recordPanelEvent(const char* event, void* owner, void* root, void* context = nullptr) {
    if (!diagnostic) return;
    void* frames[24]{};
    const auto count = CaptureStackBackTrace(1, 24, frames, nullptr);
    std::ostringstream trace;
    trace << event << '\t' << owner << '\t' << root << '\t' << context;
    for (USHORT i = 0; i < count; ++i)
        if (image.contains(frames[i], 1))
            trace << ' ' << std::hex << (reinterpret_cast<uintptr_t>(frames[i]) - reinterpret_cast<uintptr_t>(image.base));
    std::lock_guard<std::mutex> guard(recordMutex);
    if (panelLifecycle.size() < 256) panelLifecycle.push_back(trace.str());
}

template<class T> T read(const void* p) { T v; std::memcpy(&v, p, sizeof(v)); return v; }
std::string_view text(void* value);
void* localizeTemporary(void* output, void* result);
bool factoryParameterList(void* dialog, Byte* list);
void recordDirectPanelText(std::string_view value) {
    if (!diagnostic || !outputDepth || !panelDrawDepth || topOutputDepth || value.empty()) return;
    std::lock_guard<std::mutex> guard(recordMutex);
    if (directPanelText.size() < 2000 || directPanelText.find(value) != directPanelText.end())
        ++directPanelText[std::string(value)];
}
using TDSignatures::pattern;
bool matches(const Byte* p, const std::vector<int>& sig) {
    if (sig.empty() || !image.contains(p, sig.size())) return false;
    for (size_t i = 0; i < sig.size(); ++i)
        if (sig[i] >= 0 && p[i] != sig[i]) return false;
    return true;
}
Byte* uniqueSignature(const std::vector<int>& sig) {
    const auto cached = signatureCache.find(sig);
    if (cached != signatureCache.end()) return cached->second;
    auto found = const_cast<Byte*>(TDSignatures::unique(image.code.begin, image.code.size, sig));
    signatureCache.emplace(sig, found);
    return found;
}
void indexTables() {
    // The host image is immutable until installation. Index its RTTI once,
    // rather than scanning .data/.rdata again for every method signature.
    tableIndex.clear();
    std::map<Byte*, std::pair<std::string, uint32_t>> locators;
    for (size_t c = 0; c + 24 <= image.rdata.size; c += 4) {
        auto col = image.rdata.begin + c;
        if (read<uint32_t>(col) != 1 ||
            read<uint32_t>(col + 20) != static_cast<uint32_t>(col - image.base)) continue;
        const auto descriptor = read<uint32_t>(col + 12);
        const auto dataRva = static_cast<size_t>(image.data.begin - image.base);
        if (descriptor < dataRva || descriptor - dataRva + 17 > image.data.size) continue;
        auto name = image.base + descriptor + 16;
        const auto available = image.data.size - static_cast<size_t>(name - image.data.begin);
        const auto end = static_cast<Byte*>(std::memchr(name, 0, available));
        if (!end) continue;
        locators.emplace(col, std::make_pair(std::string(reinterpret_cast<char*>(name), end - name), read<uint32_t>(col + 4)));
    }
    for (size_t v = 0; v + 24 <= image.rdata.size; v += 8) {
        const auto found = locators.find(read<Byte*>(image.rdata.begin + v));
        if (found != locators.end())
            tableIndex[found->second.first].push_back({reinterpret_cast<void**>(image.rdata.begin + v + 8), found->second.second});
    }
}
std::vector<void**> tables(const std::string& type, size_t methodCount = 26, uint32_t thisOffset = 0) {
    std::vector<void**> result;
    const auto found = tableIndex.find(type);
    if (found == tableIndex.end()) return result;
    const auto codeMethod = [](void* value) {
        auto function = reinterpret_cast<Byte*>(value);
        return function >= image.code.begin && function < image.code.begin + image.code.size;
    };
    for (const auto& location : found->second) {
        if (thisOffset != UINT32_MAX && location.offset != thisOffset) continue;
        auto table = location.table;
        const size_t required = methodCount ? methodCount + 1 : 2;
        if (reinterpret_cast<Byte*>(table) + required * sizeof(void*) > image.rdata.begin + image.rdata.size) continue;
        if (!methodCount) {
            size_t length = 0;
            while (length < 1024 && image.contains(table + length, sizeof(void*)) && codeMethod(table[length])) ++length;
            if (length > 0 && length < 1024) result.push_back(table);
        } else {
            bool valid = !codeMethod(table[methodCount]);
            for (size_t s = 0; s < methodCount && valid; ++s) valid = codeMethod(table[s]);
            if (valid) result.push_back(table);
        }
    }
    return result;
}
size_t tableLength(void** table) {
    if (!table || reinterpret_cast<Byte*>(table) < image.rdata.begin) return 0;
    size_t count{};
    while (count < 1024 && TDCode::contains(image.rdata.begin, image.rdata.size,
            reinterpret_cast<Byte*>(table + count), sizeof(void*)) &&
            TDCode::contains(image.code.begin, image.code.size, static_cast<Byte*>(table[count]))) ++count;
    return count && count < 1024 ? count : 0;
}
bool primaryBase(void** table, const char* type) {
    if (!TDCode::contains(image.rdata.begin, image.rdata.size, reinterpret_cast<Byte*>(table) - 8, 8)) return false;
    auto col = static_cast<Byte*>(table[-1]);
    if (!TDCode::contains(image.rdata.begin, image.rdata.size, col, 24) || read<uint32_t>(col) != 1) return false;
    auto hierarchy = image.base + read<uint32_t>(col + 16);
    if (!TDCode::contains(image.rdata.begin, image.rdata.size, hierarchy, 16)) return false;
    const auto count = read<uint32_t>(hierarchy + 8);
    auto array = image.base + read<uint32_t>(hierarchy + 12);
    if (!count || count > 256 || !TDCode::contains(image.rdata.begin, image.rdata.size, array, count * 4)) return false;
    for (uint32_t i = 0; i < count; ++i) {
        auto descriptor = image.base + read<uint32_t>(array + i * 4);
        if (!TDCode::contains(image.rdata.begin, image.rdata.size, descriptor, 28)) return false;
        if (read<int32_t>(descriptor + 8) != 0 || read<int32_t>(descriptor + 12) != -1 || read<int32_t>(descriptor + 16) != 0) continue;
        auto name = image.base + read<uint32_t>(descriptor) + 16;
        if (TDCode::contains(image.data.begin, image.data.size, name, std::strlen(type) + 1) &&
            !std::memcmp(name, type, std::strlen(type) + 1)) return true;
    }
    return false;
}
int __fastcall unchangedOutputCook(void* node) {
    OutputScope scope;
    struct TopScope {
        TopScope() { ++topOutputDepth; }
        ~TopScope() { --topOutputDepth; }
    } top;
    return originalOutputCook(node);
}
bool userRoot(void* view) {
    std::lock_guard<std::mutex> guard(rootsMutex);
    return userPanelRoots.find(view) != userPanelRoots.end();
}
void __fastcall initializeUserPanel(void* panel, void* context, unsigned char option) {
    // Initial layout occurs inside initialization, before the root exists.
    OutputScope scope;
    originalPanelInit(panel, context, option);
    // This field is verified by the complete initialization signature.
    if (auto root = read<void*>(static_cast<Byte*>(panel) + 0x30)) {
        recordPanelEvent("initialize", panel, root, context);
        std::lock_guard<std::mutex> guard(rootsMutex);
        // The host reuses the same panel owner with a different render context.
        // Its old view can be released without invoking the scalar destructor.
        const auto old = userPanelOwners.find(panel);
        if (old != userPanelOwners.end() && old->second != root) {
            recordPanelEvent("retarget", panel, old->second, root);
            userPanelRoots.erase(old->second);
        }
        userPanelOwners[panel] = root;
        userPanelRoots.insert(root);
    }
}
void __fastcall measureUserPanel(void* view, float* width, float* height) {
    OutputScope scope(userRoot(view));
    originalPanelMeasure(view, width, height);
}
void __fastcall layoutUserPanel(void* view) {
    OutputScope scope(userRoot(view));
    originalPanelLayout(view);
}
void __fastcall drawUserPanel(void* view, void* renderer, float x, float y) {
    const bool excludedRoot = userRoot(view);
    OutputScope scope(excludedRoot);
    struct PaintScope {
        bool active;
        explicit PaintScope(bool value) : active(value) { if (active) ++panelDrawDepth; }
        ~PaintScope() { if (active) --panelDrawDepth; }
    } paint(excludedRoot);
    if (excludedRoot) {
        if (diagnostic) {
            userPanelDraws.fetch_add(1, std::memory_order_relaxed);
            if (!topOutputDepth) directPanelDraws.fetch_add(1, std::memory_order_relaxed);
        }
    }
    originalPanelDraw(view, renderer, x, y);
}
void* __fastcall deletePanelView(void* view, unsigned flags) {
    {
        std::lock_guard<std::mutex> guard(rootsMutex);
        if (userPanelRoots.erase(view)) {
            recordPanelEvent("root_delete", nullptr, view);
            if (diagnostic) panelRootDeletes.fetch_add(1, std::memory_order_relaxed);
            for (auto item = userPanelOwners.begin(); item != userPanelOwners.end(); )
                if (item->second == view) item = userPanelOwners.erase(item);
                else ++item;
        }
    }
    return originalPanelDelete(view, flags);
}
void* __fastcall deletePanelOwner(void* panel, unsigned flags) {
    // The owner may release the renderer before deleting its view. Remove the
    // root before either destruction path can reset the root's vtable.
    const auto root = read<void*>(static_cast<Byte*>(panel) + 0x30);
    recordPanelEvent("owner_delete", panel, root);
    {
        std::lock_guard<std::mutex> guard(rootsMutex);
        const auto owner = userPanelOwners.find(panel);
        if (owner != userPanelOwners.end()) {
            userPanelRoots.erase(owner->second);
            userPanelOwners.erase(owner);
        }
        userPanelRoots.erase(root);
    }
    if (diagnostic) panelOwnerDeletes.fetch_add(1, std::memory_order_relaxed);
    return originalPanelOwnerDelete(panel, flags);
}
struct TableScope {
    bool previousTable = tableScope, previousSystem = systemTableScope, previousPalette = paletteTableScope,
        previousHeading = paletteHeadingScope, previousMainMenu = mainMenuTableScope,
        previousOperatorCaption = operatorCaptionScope;
    explicit TableScope(Byte* node) {
        const auto path = node ? text(nativeNodePath(node + 0x508, node)) : std::string_view{};
        tableScope = true;
        systemTableScope = path.size() > 12 && path.substr(0, 12) == "/ui/dialogs/";
        paletteTableScope = path == "/ui/dialogs/palette/palette/list/components/tree/table";
        paletteHeadingScope = path == "/ui/dialogs/palette/palette/list/treebrowser/tree/table";
        mainMenuTableScope = path == "/ui/dialogs/mainmenu/menu/dropdown/list/list";
        operatorCaptionScope = path == "/ui/dialogs/menu_op/nodetable";
    }
    ~TableScope() {
        tableScope = previousTable; systemTableScope = previousSystem;
        paletteTableScope = previousPalette; paletteHeadingScope = previousHeading; mainMenuTableScope = previousMainMenu;
        operatorCaptionScope = previousOperatorCaption;
    }
};
void __fastcall initializeTable(void* panel, void* context, unsigned char option) {
    if (diagnostic) tableInitializations.fetch_add(1, std::memory_order_relaxed);
    // The owner field and view construction are verified before installing hooks.
    TableScope scope(read<Byte*>(static_cast<Byte*>(panel) + 0x20));
    OutputScope output(!systemTableScope);
    originalTableInit(panel, context, option);
}
void __fastcall drawTable(void* view, void* renderer, float x, float y) {
    if (diagnostic) tableDraws.fetch_add(1, std::memory_order_relaxed);
    TableScope scope(read<Byte*>(static_cast<Byte*>(view) + 0x1a0));
    OutputScope output(!systemTableScope);
    originalTableDraw(view, renderer, x, y);
}
void __fastcall measureTable(void* view, float* width, float* height) {
    TableScope scope(read<Byte*>(static_cast<Byte*>(view) + 0x1a0));
    OutputScope output(!systemTableScope);
    originalTableMeasure(view, width, height);
}
void __fastcall layoutTable(void* view) {
    TableScope scope(read<Byte*>(static_cast<Byte*>(view) + 0x1a0));
    OutputScope output(!systemTableScope);
    originalTableLayout(view);
}
void** uniqueMethodSlot(const char* type, const std::string& signature) {
    const auto candidates = tables(type, 0);
    const auto methodSignature = pattern(signature);
    if (candidates.size() != 1 || methodSignature.size() < 32 || methodSignature.front() < 0) return nullptr;
    void** found = nullptr;
    for (size_t i = 0; i < 1024 && image.contains(candidates.front() + i, sizeof(void*)); ++i) {
        auto function = reinterpret_cast<Byte*>(candidates.front()[i]);
        if (function < image.code.begin || function >= image.code.begin + image.code.size) break;
        // Destructors of unrelated classes can have identical machine code.
        // Require exactly one matching method in the exact RTTI class instead.
        if (matches(function, methodSignature)) {
            if (found) return nullptr;
            found = candidates.front() + i;
        }
    }
    return found;
}
Byte* directCall(Byte* instruction) {
    if (!image.contains(instruction, 5) || *instruction != 0xe8) return nullptr;
    auto target = instruction + 5 + read<int32_t>(instruction + 1);
    return target >= image.code.begin && target < image.code.begin + image.code.size ? target : nullptr;
}
const TDCode::Graph& codeGraph(const Byte* entry) {
    const auto found = codeGraphs.find(entry);
    if (found != codeGraphs.end()) return found->second;
    TDCode::Graph graph;
    if (TDCode::contains(image.code.begin, image.code.size, entry)) {
        size_t available = (std::min)(size_t{512}, image.code.size - static_cast<size_t>(entry - image.code.begin));
        DWORD64 base{};
        auto unwind = RtlLookupFunctionEntry(reinterpret_cast<DWORD64>(entry), &base, nullptr);
        if (unwind && base == reinterpret_cast<DWORD64>(image.base) && image.base + unwind->BeginAddress == entry &&
            unwind->EndAddress > unwind->BeginAddress &&
            TDCode::contains(image.code.begin, image.code.size, entry, unwind->EndAddress - unwind->BeginAddress))
            available = unwind->EndAddress - unwind->BeginAddress;
        graph = TDCode::decode(entry, available);
    }
    return codeGraphs.emplace(entry, std::move(graph)).first->second;
}
Byte* callTo(Byte* entry, Byte* target, const char* role) {
    const auto& graph = codeGraph(entry);
    auto site = const_cast<Byte*>(graph.oneCallTo(target));
    if (diagnostic && role) {
        resolutionAudit[std::string(role) + "-graph-complete"] = graph.complete;
        resolutionAudit[std::string(role) + "-call-count"] = graph.callsTo(target).size();
    }
    if (site && role) resolutionAudit[role] = static_cast<uint64_t>(site - image.base);
    return site;
}
void** slotFor(void** table, const void* function) {
    if (!table || !function) return nullptr;
    void** found = nullptr;
    for (size_t i = 0; i < 1024 && image.contains(table + i, sizeof(void*)); ++i) {
        const auto method = static_cast<Byte*>(table[i]);
        if (!TDCode::contains(image.code.begin, image.code.size, method)) break;
        if (method == function) { if (found) return nullptr; found = table + i; }
    }
    return found;
}
bool interfaceAssertion(const std::string& definition, const void* function) {
    return function && (definition == "@derive-v1" || matches(static_cast<const Byte*>(function), pattern(definition)));
}
void** feelOverride(const char* type, void** baseSlot, const char* baseType = ".?AVPAN_TextureFeel@@") {
    const auto base = tables(baseType, 0), common = tables(".?AVUI_Feel@@", 0), derived = tables(type, 0);
    if (base.size() != 1 || common.size() != 1 || derived.size() != 1 || !baseSlot ||
        !primaryBase(base.front(), ".?AVUI_Feel@@") || !primaryBase(derived.front(), ".?AVUI_Feel@@")) return nullptr;
    const auto first = reinterpret_cast<uintptr_t>(base.front()), value = reinterpret_cast<uintptr_t>(baseSlot);
    if (value < first || (value - first) % sizeof(void*)) return nullptr;
    const auto index = (value - first) / sizeof(void*);
    if (index >= tableLength(base.front()) || index >= tableLength(common.front()) || index >= tableLength(derived.front())) return nullptr;
    auto candidate = derived.front() + index;
    return slotFor(derived.front(), *candidate) == candidate ? candidate : nullptr;
}
std::vector<void**> memberMethods(const char* type, const std::vector<std::vector<int64_t>>& required, uint32_t offset = 0) {
    std::vector<void**> found;
    if (required.empty()) return found;
    for (auto table : tables(type, 0, offset)) {
        const auto count = tableLength(table);
        for (size_t i = 0; i < count; ++i) {
            const auto reads = TDCode::memberReads(codeGraph(static_cast<Byte*>(table[i])));
            if (!reads.complete || !std::all_of(required.begin(), required.end(), [&](const auto& path) { return reads.paths.count(path) != 0; })) continue;
            found.push_back(table + i);
        }
    }
    return found;
}
void** memberMethod(const char* type, const std::vector<std::vector<int64_t>>& required, uint32_t offset = 0) {
    const auto found = memberMethods(type, required, offset);
    return found.size() == 1 ? found.front() : nullptr;
}
const TDCode::Instruction* literalCall(Byte* entry, const char* literal) {
    const auto& graph = codeGraph(entry);
    const TDCode::Instruction* found = nullptr;
    for (size_t index = 0; graph.complete && index < graph.instructions.size(); ++index) {
        const auto& call = graph.instructions[index];
        if (call.value.mnemonic != ZYDIS_MNEMONIC_CALL || !call.relativeTarget()) continue;
        auto next = call.address;
        for (size_t i = index; i > 0; --i) {
            const auto& instruction = graph.instructions[i - 1];
            if (!graph.linearPredecessor(instruction, next) || instruction.value.meta.category == ZYDIS_CATEGORY_CALL ||
                instruction.value.meta.category == ZYDIS_CATEGORY_UNCOND_BR || instruction.value.meta.category == ZYDIS_CATEGORY_COND_BR) break;
            next = instruction.address;
            if (!TDCode::writes(instruction, ZYDIS_REGISTER_R8)) continue;
            const auto target = instruction.ripTarget(1);
            if (instruction.value.mnemonic == ZYDIS_MNEMONIC_LEA && target &&
                image.contains(target, std::strlen(literal) + 1) && !std::memcmp(target, literal, std::strlen(literal) + 1)) {
                if (found) return nullptr;
                found = &call;
            }
            break;
        }
    }
    return found;
}
void** virtualTarget(void** table, const Byte* entry) {
    if (!TDCode::contains(image.code.begin, image.code.size, entry)) return nullptr;
    const auto graph = TDCode::entryCall(entry, (std::min)(size_t{512}, image.code.size - static_cast<size_t>(entry - image.code.begin)));
    const auto index = graph.incomingVirtualSlot();
    if (!table || index < 0 || !image.contains(table, (static_cast<size_t>(index) + 1) * sizeof(void*))) return nullptr;
    auto slot = table + index;
    return TDCode::contains(image.code.begin, image.code.size, static_cast<Byte*>(*slot)) ? slot : nullptr;
}
Byte* fontGetterFrom(void** table, Byte* defaultFont) {
    Byte* found = nullptr;
    for (size_t index = 0; index < 1024 && image.contains(table + index, sizeof(void*)); ++index) {
        auto method = static_cast<Byte*>(table[index]);
        if (!TDCode::contains(image.code.begin, image.code.size, method)) break;
        const auto& graph = codeGraph(method);
        if (!graph.complete || graph.callees().size() != 1 || !graph.oneCallTo(defaultFont)) continue;
        size_t loads{}, stores{}; int64_t member = -1; ZydisRegister saved = ZYDIS_REGISTER_NONE;
        bool valid = true;
        for (const auto& instruction : graph.instructions) {
            const auto& op = instruction.operands;
            if (instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV && instruction.value.operand_count_visible == 2) {
                if (TDCode::reg(op[1], ZYDIS_REGISTER_RCX) && op[0].type == ZYDIS_OPERAND_TYPE_REGISTER &&
                    (op[0].reg.value == ZYDIS_REGISTER_RBX || op[0].reg.value == ZYDIS_REGISTER_RDI || op[0].reg.value == ZYDIS_REGISTER_RSI ||
                     op[0].reg.value == ZYDIS_REGISTER_RBP || (op[0].reg.value >= ZYDIS_REGISTER_R12 && op[0].reg.value <= ZYDIS_REGISTER_R15))) saved = op[0].reg.value;
                if (TDCode::reg(op[0], ZYDIS_REGISTER_RAX) && TDCode::memory(op[1], ZYDIS_REGISTER_RCX)) {
                    member = op[1].mem.disp.value; ++loads;
                }
                if (TDCode::memory(op[0], saved) && TDCode::reg(op[1], ZYDIS_REGISTER_RAX) && op[0].mem.disp.value == member) ++stores;
            }
            switch (instruction.value.mnemonic) {
            case ZYDIS_MNEMONIC_MOV: case ZYDIS_MNEMONIC_PUSH: case ZYDIS_MNEMONIC_POP:
            case ZYDIS_MNEMONIC_SUB: case ZYDIS_MNEMONIC_ADD: case ZYDIS_MNEMONIC_TEST:
            case ZYDIS_MNEMONIC_JZ: case ZYDIS_MNEMONIC_JNZ: case ZYDIS_MNEMONIC_RET:
            case ZYDIS_MNEMONIC_CALL: case ZYDIS_MNEMONIC_NOP: break;
            default: valid = false;
            }
            for (unsigned operand = 0; operand < instruction.value.operand_count_visible; ++operand) {
                const auto usesExtraInput = [](ZydisRegister value) {
                    const auto reg = ZydisRegisterGetLargestEnclosing(ZYDIS_MACHINE_MODE_LONG_64, value);
                    return reg == ZYDIS_REGISTER_RDX || reg == ZYDIS_REGISTER_R8 || reg == ZYDIS_REGISTER_R9;
                };
                if ((op[operand].type == ZYDIS_OPERAND_TYPE_REGISTER && usesExtraInput(op[operand].reg.value)) ||
                    (op[operand].type == ZYDIS_OPERAND_TYPE_MEMORY &&
                     (usesExtraInput(op[operand].mem.base) || usesExtraInput(op[operand].mem.index)))) valid = false;
                if (op[operand].type == ZYDIS_OPERAND_TYPE_MEMORY && (op[operand].actions & ZYDIS_OPERAND_ACTION_MASK_WRITE) &&
                    op[operand].mem.base != ZYDIS_REGISTER_RSP && op[operand].mem.base != ZYDIS_REGISTER_RBP &&
                    !(TDCode::memory(op[operand], saved) && op[operand].mem.disp.value == member &&
                      instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV && TDCode::reg(op[1], ZYDIS_REGISTER_RAX))) valid = false;
            }
        }
        if (valid && loads == 1 && stores == 1 && member > 0 && member < 1048576 && member % 8 == 0) {
            if (found && found != method) return nullptr;
            found = method;
        }
    }
    return found;
}
Byte* uniqueMethodCalling(void** table, Byte* target) {
    Byte* found = nullptr;
    for (size_t index = 0; index < 1024 && image.contains(table + index, sizeof(void*)); ++index) {
        auto method = static_cast<Byte*>(table[index]);
        if (!TDCode::contains(image.code.begin, image.code.size, method)) break;
        if (!codeGraph(method).oneCallTo(target)) continue;
        if (found && found != method) return nullptr;
        found = method;
    }
    return found;
}
Byte* uniqueEntryCallTo(void** table, Byte* target) {
    Byte* found = nullptr;
    for (size_t index = 0; index < 1024 && image.contains(table + index, sizeof(void*)); ++index) {
        auto method = static_cast<Byte*>(table[index]);
        if (!TDCode::contains(image.code.begin, image.code.size, method)) break;
        const auto prefix = TDCode::entryCall(method, (std::min)(size_t{512}, image.code.size - static_cast<size_t>(method - image.code.begin)));
        auto call = const_cast<Byte*>(prefix.oneCallTo(target));
        if (call) { if (found) return nullptr; found = call; }
    }
    return found;
}
void** calledSlot(Byte* entry, void** table) {
    void** found = nullptr;
    for (const auto target : codeGraph(entry).callees()) {
        const auto slot = slotFor(table, target);
        if (slot) { if (found && found != slot) return nullptr; found = slot; }
    }
    return found;
}
bool references(Byte* entry, const void* target) {
    const auto& graph = codeGraph(entry);
    size_t count{};
    for (const auto& instruction : graph.instructions)
        if (instruction.value.mnemonic == ZYDIS_MNEMONIC_LEA && instruction.ripTarget(1) == target) ++count;
    return graph.complete && count == 1;
}
Byte* ripArgument(Byte* entry, Byte* call, ZydisRegister argument) {
    if (!entry || !call) return nullptr;
    const auto& graph = codeGraph(entry);
    const Byte* next = call;
    for (auto iterator = graph.instructions.rbegin(); graph.complete && iterator != graph.instructions.rend(); ++iterator) {
        const auto& instruction = *iterator;
        if (instruction.address >= call) continue;
        if (!graph.linearPredecessor(instruction, next) || instruction.value.meta.category == ZYDIS_CATEGORY_CALL ||
            instruction.value.meta.category == ZYDIS_CATEGORY_UNCOND_BR || instruction.value.meta.category == ZYDIS_CATEGORY_COND_BR) return nullptr;
        next = instruction.address;
        if (TDCode::writes(instruction, argument)) {
            return instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV ? const_cast<Byte*>(instruction.ripTarget(1)) : nullptr;
        }
    }
    return nullptr;
}
struct FontAllocation { size_t size{}; Byte* constructor{}; };
FontAllocation fontAllocation(Byte* entry, void** methods) {
    const auto& graph = codeGraph(entry);
    FontAllocation result;
    if (!graph.complete) return result;
    for (size_t i = 1; i < graph.instructions.size(); ++i) {
        const auto& call = graph.instructions[i]; const auto& argument = graph.instructions[i - 1];
        if (call.value.mnemonic != ZYDIS_MNEMONIC_CALL || !call.relativeTarget() ||
            !graph.linearPredecessor(argument, call.address) || argument.value.mnemonic != ZYDIS_MNEMONIC_MOV ||
            !TDCode::reg(argument.operands[0], ZYDIS_REGISTER_ECX) || argument.operands[1].type != ZYDIS_OPERAND_TYPE_IMMEDIATE) continue;
        const auto size = argument.operands[1].imm.value.u;
        if (size < 0x108 || size > 65536 || size % 8) continue;
        bool forwarded = false;
        for (size_t j = i + 1; j < graph.instructions.size(); ++j) {
            const auto& instruction = graph.instructions[j];
            if (!graph.linearPredecessor(graph.instructions[j - 1], instruction.address) ||
                instruction.value.meta.category == ZYDIS_CATEGORY_COND_BR || instruction.value.meta.category == ZYDIS_CATEGORY_UNCOND_BR) break;
            if (instruction.value.mnemonic == ZYDIS_MNEMONIC_CALL) {
                auto target = const_cast<Byte*>(instruction.relativeTarget());
                if (forwarded && target && references(target, methods)) {
                    if (result.size) return {};
                    result = {static_cast<size_t>(size), target};
                }
                break;
            }
            if (TDCode::writes(instruction, ZYDIS_REGISTER_RAX)) break;
            if (TDCode::writes(instruction, ZYDIS_REGISTER_RCX))
                forwarded = instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV &&
                    TDCode::reg(instruction.operands[0], ZYDIS_REGISTER_RCX) && TDCode::reg(instruction.operands[1], ZYDIS_REGISTER_RAX);
        }
    }
    return result;
}
Byte* defaultFontFrom(void** textMethods, void** fontMethods, Byte* family, Byte* face) {
    std::set<Byte*> checked;
    Byte* found = nullptr;
    for (size_t i = 0; i < tableLength(textMethods); ++i) for (const auto target : codeGraph(static_cast<Byte*>(textMethods[i])).callees()) {
        auto candidate = const_cast<Byte*>(target);
        if (!checked.insert(candidate).second || !fontAllocation(candidate, fontMethods).size ||
            !codeGraph(candidate).oneCallTo(family) || !codeGraph(candidate).oneCallTo(face) || !fontGetterFrom(textMethods, candidate)) continue;
        if (found) return nullptr;
        found = candidate;
    }
    return found;
}
Byte* fontDestructorFrom(void** methods) {
    Byte* found = nullptr;
    for (size_t i = 0; i < tableLength(methods); ++i) {
        auto entry = static_cast<Byte*>(methods[i]);
        const auto prefix = TDCode::entryCall(entry, (std::min)(size_t{512}, image.code.size - static_cast<size_t>(entry - image.code.begin)));
        const auto callees = prefix.callees();
        if (callees.size() != 1) continue;
        auto candidate = const_cast<Byte*>(callees.front());
        const auto reads = TDCode::memberReads(codeGraph(candidate));
        if (!references(candidate, methods) || !reads.complete || !reads.has({8}) || !reads.has({0x10})) continue;
        if (found) return nullptr;
        found = candidate;
    }
    return found;
}
bool fontLayoutCompatible(Byte* factory, Byte* constructor, void** methods, Byte* face) {
    if (!TDCode::fontHeader(codeGraph(constructor), methods)) return false;
    const auto& graph = codeGraph(factory);
    const auto construct = graph.oneCallTo(constructor), setFace = graph.oneCallTo(face);
    if (!construct || !setFace) return false;
    const Byte* cache = nullptr;
    for (size_t i = 0; i < graph.instructions.size(); ++i) if (graph.instructions[i].address == construct) {
        for (size_t j = i + 1; j < graph.instructions.size(); ++j) {
            const auto& instruction = graph.instructions[j];
            if (!graph.linearPredecessor(graph.instructions[j - 1], instruction.address) ||
                instruction.value.meta.category == ZYDIS_CATEGORY_CALL || TDCode::writes(instruction, ZYDIS_REGISTER_RAX)) break;
            if (instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV && TDCode::reg(instruction.operands[1], ZYDIS_REGISTER_RAX)) {
                cache = instruction.ripTarget(0);
                if (cache) break;
            }
        }
    }
    if (!TDCode::contains(image.data.begin, image.data.size, cache, sizeof(void*)) || reinterpret_cast<uintptr_t>(cache) % 8) return false;
    // Prove that the face setter receives cache+0x38, through a register loaded
    // from this exact factory cache. No instruction offset or register is fixed.
    bool facePlacement = false;
    auto next = setFace;
    ZydisRegister owner = ZYDIS_REGISTER_NONE;
    for (auto it = graph.instructions.rbegin(); it != graph.instructions.rend(); ++it) {
        const auto& instruction = *it;
        if (instruction.address >= setFace) continue;
        if (!graph.linearPredecessor(instruction, next) || instruction.value.meta.category == ZYDIS_CATEGORY_CALL) break;
        next = instruction.address;
        if (owner == ZYDIS_REGISTER_NONE && TDCode::writes(instruction, ZYDIS_REGISTER_RCX)) {
            if (instruction.value.mnemonic != ZYDIS_MNEMONIC_LEA || !TDCode::reg(instruction.operands[0], ZYDIS_REGISTER_RCX) ||
                instruction.operands[1].type != ZYDIS_OPERAND_TYPE_MEMORY || instruction.operands[1].mem.index != ZYDIS_REGISTER_NONE ||
                instruction.operands[1].mem.disp.value != 0x38) break;
            owner = instruction.operands[1].mem.base;
        } else if (owner != ZYDIS_REGISTER_NONE && TDCode::writes(instruction, owner)) {
            facePlacement = instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV &&
                TDCode::reg(instruction.operands[0], owner) && instruction.ripTarget(1) == cache;
            break;
        }
    }
    if (!facePlacement) return false;
    std::set<int64_t> fields;
    for (size_t i = 0; i < graph.instructions.size(); ++i) {
        const auto& load = graph.instructions[i];
        if (load.value.mnemonic != ZYDIS_MNEMONIC_MOV || load.ripTarget(1) != cache ||
            load.operands[0].type != ZYDIS_OPERAND_TYPE_REGISTER || load.operands[0].size != 64) continue;
        const auto reg = load.operands[0].reg.value;
        for (size_t j = i + 1; j < graph.instructions.size(); ++j) {
            const auto& instruction = graph.instructions[j]; const auto& op = instruction.operands;
            if (!graph.linearPredecessor(graph.instructions[j - 1], instruction.address) ||
                instruction.value.meta.category == ZYDIS_CATEGORY_CALL || TDCode::writes(instruction, reg)) break;
            if (instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV && TDCode::memory(op[0], reg) && op[0].size == 32 &&
                op[1].type == ZYDIS_OPERAND_TYPE_IMMEDIATE && (op[0].mem.disp.value != 0x18 || op[1].imm.value.u == 3)) fields.insert(op[0].mem.disp.value);
        }
    }
    return fields.count(0x18) && fields.count(0x2c) && fields.count(0xd0) && fields.count(0xd4) && fields.count(0xe4);
}
std::string_view text(void* value) {
    if (!value) return {};
    auto data = read<Byte*>(value);
    if (!data) return {};
    auto chars = read<const char*>(data + 0x18);
    auto bytes = read<int64_t>(data + 0x30);
    if (!chars || bytes <= 0 || bytes > 16384 || chars[bytes - 1] != 0) return {};
    return {chars, static_cast<size_t>(bytes - 1)};
}
void recordHelpText(const char* scope, std::string_view input, std::string_view display);
void* localizeTemporary(void* output, void* result) {
    if (diagnostic) calls.fetch_add(1, std::memory_order_relaxed);
    if (outputDepth) {
        if (diagnostic) excluded.fetch_add(1, std::memory_order_relaxed);
        if (diagnostic && panelDrawDepth && !topOutputDepth) recordDirectPanelText(text(output));
        return result;
    }
    const auto value = text(output);
    if (value.empty()) return result;
    // Diagnostic collection is bounded and enabled only in a dedicated test.
    if (diagnostic) {
        std::lock_guard<std::mutex> guard(recordMutex);
        if (observed.size() < 2000 || observed.find(value) != observed.end()) ++observed[std::string(value)];
        if ((value == "Name" || value == "Common") && stacks.size() < 100) {
            void* frames[32]{};
            auto count = CaptureStackBackTrace(0, 32, frames, nullptr);
            std::ostringstream trace;
            trace << value;
            for (USHORT i = 0; i < count; ++i) {
                if (image.contains(frames[i], 1)) {
                    DWORD64 moduleBase = 0;
                    const auto pc = reinterpret_cast<DWORD64>(frames[i]);
                    auto entry = RtlLookupFunctionEntry(pc, &moduleBase, nullptr);
                    trace << ' ' << std::hex << (entry ? entry->BeginAddress : pc - reinterpret_cast<DWORD64>(image.base));
                }
            }
            ++stacks[trace.str()];
        }
    }
    if (!enabled.load(std::memory_order_relaxed)) {
        recordHelpText("ui-getter", value, value);
        return result;
    }
    if (operatorCaptionScope) {
        const auto caption = operatorCaptionDictionary.find(value);
        if (caption != operatorCaptionDictionary.end()) {
            const auto input = diagnostic ? std::string(value) : std::string{};
            assignUtf8(output, caption->second.c_str(), static_cast<int64_t>(caption->second.size()), -1);
            if (diagnostic) replacements.fetch_add(1, std::memory_order_relaxed);
            recordHelpText("operator-caption", input, caption->second);
            recordHelpText("ui-getter", input, caption->second);
            return result;
        }
    }
    // Factory Palette component captions are names elsewhere. Resolve their
    // display aliases only in the actual component-browser table. The official
    // Derivative heading belongs to the separate Palette folder tree; other
    // component-name aliases must never be applied to folder names there.
    if (paletteTableScope || (paletteHeadingScope && value == "Derivative")) {
        auto palette = paletteDictionary.find(value);
        if (palette != paletteDictionary.end()) {
            const auto input = diagnostic ? std::string(value) : std::string{};
            assignUtf8(output, palette->second.c_str(), static_cast<int64_t>(palette->second.size()), -1);
            if (diagnostic) replacements.fetch_add(1, std::memory_order_relaxed);
            recordHelpText("palette-caption", input, palette->second);
            recordHelpText("ui-getter", input, palette->second);
            return result;
        }
    }
    if (!builtinLabelKey.empty()) {
        const auto scoped = builtinLabelDictionary.find(builtinLabelKey + "|" + std::string(value));
        if (scoped != builtinLabelDictionary.end()) {
            const auto input = diagnostic ? std::string(value) : std::string{};
            assignUtf8(output, scoped->second.c_str(), static_cast<int64_t>(scoped->second.size()), -1);
            if (diagnostic) replacements.fetch_add(1, std::memory_order_relaxed);
            recordHelpText("builtin-label-getter", input, scoped->second);
            recordHelpText("ui-getter", input, scoped->second);
            return result;
        }
    }
    if (factoryTextScope) {
        const auto factory = factoryTextDictionary.find(value);
        if (factory != factoryTextDictionary.end()) {
            const auto input = diagnostic ? std::string(value) : std::string{};
            assignUtf8(output, factory->second.c_str(), static_cast<int64_t>(factory->second.size()), -1);
            if (diagnostic) replacements.fetch_add(1, std::memory_order_relaxed);
            recordHelpText("factory-ui-getter", input, factory->second);
            recordHelpText("ui-getter", input, factory->second);
            return result;
        }
    }
    auto item = dictionary.find(value);
    std::string suffix;
    if (item == dictionary.end()) {
        // Menus append their original shortcut after a tab. Keep it byte-for-byte.
        const auto tab = value.find('\t');
        if (tab != std::string_view::npos) {
            item = dictionary.find(value.substr(0, tab));
            if (item != dictionary.end()) suffix = value.substr(tab);
        }
    }
    if (item == dictionary.end() && mainMenuTableScope) {
        // This menu appends an action description to Undo/Redo. Translate only
        // the command prefix in its own display table; preserve the action and
        // whitespace, including the empty-action rows supplied by the model.
        for (const std::string_view prefix : {std::string_view("Undo"), std::string_view("Redo")}) {
            if (value.size() > prefix.size() && value.substr(0, prefix.size()) == prefix && value[prefix.size()] == ' ') {
                item = dictionary.find(prefix);
                if (item != dictionary.end()) suffix = value.substr(prefix.size());
                break;
            }
        }
    }
    const auto translated = item != dictionary.end() ? item->second + suffix : lookupDisplay(value);
    if (!translated.empty()) {
        const auto input = diagnostic ? std::string(value) : std::string{};
        // The host performs copy-on-write on this temporary. Never assign to look.
        assignUtf8(output, translated.c_str(), static_cast<int64_t>(translated.size()), -1);
        if (diagnostic) replacements.fetch_add(1, std::memory_order_relaxed);
        recordHelpText("ui-getter", input, translated);
    } else {
        recordHelpText("ui-getter", value, value);
    }
    return result;
}
enum class TooltipClass { unknown, generic, editable };
TooltipClass tooltipClass(void** table) {
    // MSVC x64 RTTI describes class inheritance independently of TouchDesigner
    // widget-member layouts. Do not treat editable-field documentation/value
    // hints as built-in UI text, including new subclasses of the same base.
    const auto tableAddress = reinterpret_cast<Byte*>(table);
    if (tableAddress < image.rdata.begin + sizeof(void*) ||
        tableAddress + 132 * sizeof(void*) > image.rdata.begin + image.rdata.size)
        return TooltipClass::unknown;
    auto col = read<Byte*>(table - 1);
    if (col < image.rdata.begin || col + 24 > image.rdata.begin + image.rdata.size ||
        read<uint32_t>(col) != 1 ||
        image.base + read<uint32_t>(col + 20) != col) return TooltipClass::unknown;
    auto hierarchy = image.base + read<uint32_t>(col + 16);
    if (hierarchy < image.rdata.begin || hierarchy + 16 > image.rdata.begin + image.rdata.size)
        return TooltipClass::unknown;
    const auto count = read<uint32_t>(hierarchy + 8);
    if (!count || count > 256) return TooltipClass::unknown;
    auto array = image.base + read<uint32_t>(hierarchy + 12);
    if (array < image.rdata.begin || array + count * sizeof(uint32_t) > image.rdata.begin + image.rdata.size)
        return TooltipClass::unknown;
    bool helpFeel = false;
    for (uint32_t i = 0; i < count; ++i) {
        auto descriptor = image.base + read<uint32_t>(array + i * sizeof(uint32_t));
        if (descriptor < image.rdata.begin || descriptor + 28 > image.rdata.begin + image.rdata.size)
            return TooltipClass::unknown;
        auto type = image.base + read<uint32_t>(descriptor);
        if (type < image.data.begin || type + 16 > image.data.begin + image.data.size)
            return TooltipClass::unknown;
        auto name = type + 16;
        const auto named = [&](const char* value) {
            const auto size = std::strlen(value) + 1;
            return name + size <= image.data.begin + image.data.size && !std::memcmp(name, value, size);
        };
        if (named(".?AVUI_InputField@@") || named(".?AVUI_InputFieldSlug@@") ||
            named(".?AVSI_ParmField@@")) return TooltipClass::editable;
        helpFeel = helpFeel || named(".?AVUI_HelpFeel@@");
    }
    return helpFeel ? TooltipClass::generic : TooltipClass::unknown;
}
struct PanelTooltipBinding { void** table{}; size_t methods{}; };
PanelTooltipBinding panelTooltipBindingFrom(const std::string& definition) {
    PanelTooltipBinding result;
    for (auto table : tables(".?AVPAN_Top@@", 0, UINT32_MAX)) {
        if (tooltipClass(table) != TooltipClass::generic) continue;
        std::set<Byte*> methods;
        size_t assertions{};
        for (size_t i = 0; i < tableLength(table); ++i) {
            auto entry = static_cast<Byte*>(table[i]);
            const auto reads = TDCode::memberReads(codeGraph(entry));
            if (!reads.complete || !reads.has({0x118, 0xc0}) || !reads.has({0xd0})) continue;
            if (methods.insert(entry).second && definition != "@derive-v1" && interfaceAssertion(definition, entry)) ++assertions;
        }
        // Event handlers provide independent evidence for the same layout.
        // Their addresses are not hook targets: select the uniquely proven
        // owning table, rather than guessing between valid event methods.
        if (methods.size() < 2 || (definition != "@derive-v1" && assertions != 1)) continue;
        if (result.table) return {};
        result = {table, methods.size()};
    }
    return result;
}
void forgetPanelHelp(void* panel) {
    std::lock_guard<std::mutex> guard(tooltipSourceMutex);
    const auto owner = panelTooltipOwners.find(panel);
    if (owner == panelTooltipOwners.end()) return;
    const auto source = panelTooltipSources.find(owner->second);
    if (source != panelTooltipSources.end() && source->second.panel == panel)
        panelTooltipSources.erase(source);
    panelTooltipOwners.erase(owner);
}
void rememberPanelHelp(void* panel) {
    // Both fields are validated by PAN_Help's update/notification signatures.
    // PAN_Help is bound to its source Text DAT, not to the visual button.
    auto node = read<Byte*>(static_cast<Byte*>(panel) + 0x18);
    auto widget = read<void*>(static_cast<Byte*>(panel) + 0x1f8);
    const auto path = node ? text(nativeNodePath(node + 0x508, node)) : std::string_view{};
    const bool user = path.substr(0, 4) != "/ui/";
    forgetPanelHelp(panel);
    if (!widget) return;
    std::lock_guard<std::mutex> guard(tooltipSourceMutex);
    panelTooltipOwners[panel] = widget;
    panelTooltipSources[widget] = {panel, user};
}
void __fastcall updatePanelHelp(void* panel) {
    rememberPanelHelp(panel);
    // Native update can cook a DAT and release its last controller reference.
    // Its source/widget links are already established before the call. Never
    // read the controller again after native destruction cleared its records.
    originalPanelHelpUpdate(panel);
}
void __fastcall notifyPanelHelp(void* panel) {
    rememberPanelHelp(panel);
    originalPanelHelpNotify(panel);
}
void* __fastcall deletePanelHelp(void* panel, unsigned flags) {
    forgetPanelHelp(panel);
    return originalPanelHelpDelete(panel, flags);
}
void __fastcall getTooltip(void* owner, void* primary, void* secondary, void* event) {
    // Keep the native help/model strings intact. Only the later display getter
    // receives a translated temporary, including during initial measurement.
    tooltipContext = {};
    const bool extendedHelp = event && (read<Byte>(static_cast<Byte*>(event) + 0x68) & 3);
    auto method = reinterpret_cast<GetTooltip>(read<void**>(owner)[131]);
    method(owner, primary, secondary, event);
    // Evaluating native help may run Python and re-enter UI callbacks.
    // Build the outer context afresh after the original getter returns.
    tooltipContext = {};
    tooltipContext.owner = owner;
    tooltipContext.active = true;
    tooltipContext.primary = text(primary);
    tooltipContext.parameter = read<void**>(owner) == parameterLabelTable;
    if (!tooltipContext.parameter) {
        const auto kind = tooltipClass(read<void**>(owner));
        tooltipContext.editable = kind == TooltipClass::editable;
        tooltipContext.unknown = kind == TooltipClass::unknown;
        {
            std::lock_guard<std::mutex> guard(tooltipSourceMutex);
            const auto source = panelTooltipSources.find(owner);
            tooltipContext.userPanel = source != panelTooltipSources.end() && source->second.user;
        }
        if (read<void**>(owner) == panelTooltipTable) {
            // PAN_Top's help feel is a secondary base. Its event method verifies
            // both links to the panel's displayed node, independently of the
            // source Help DAT. A user's panel can reference a system Help DAT.
            auto variables = read<Byte*>(static_cast<Byte*>(owner) + 0x118);
            auto node = variables ? read<Byte*>(variables + 0xc0) : nullptr;
            const auto path = node ? text(nativeNodePath(node + 0x508, node)) : std::string_view{};
            tooltipContext.userPanel = tooltipContext.userPanel || path.substr(0, 4) != "/ui/";
        }
    }
    if (!tooltipContext.parameter) return;
    auto vector = read<Byte*>(static_cast<Byte*>(owner) + 0x100);
    if (vector && read<void**>(vector) == choiceVectorTable) {
        auto dialog = read<Byte*>(vector + 0xd0);
        const auto index = read<int32_t>(vector + 0xd8);
        if (dialog && read<void**>(dialog) == choiceDialogTable && index >= 0) {
            auto list = static_cast<Byte*>(nativeParameterList(dialog));
            if (list && index < read<int32_t>(list + 0x2c)) {
                auto entries = read<Byte*>(list + 0x20);
                tooltipContext.builtin = entries &&
                    !(read<uint32_t>(entries + static_cast<size_t>(index) * 0x50 + 8) & 0x500000);
                if (entries && !tooltipContext.builtin && !outputDepth)
                    tooltipContext.builtin = factoryParameterList(dialog, list);
            }
        }
    }
    tooltipContext.help = extendedHelp && text(secondary).empty();
}
void __fastcall endTooltip(void* secondary) {
    tooltipContext.active = false;
    destroyString(secondary);
}
void* __fastcall translatedText(void* look, void* output) {
    void* result = original(look, output);
    const bool primaryTooltip = tooltipPrimaryLook && look == *tooltipPrimaryLook;
    const bool secondaryTooltip = tooltipSecondaryLook && look == *tooltipSecondaryLook;
    if (primaryTooltip || secondaryTooltip) {
        // Compare owner identity only; never dereference a cached owner after
        // a parameter dialog closes or a widget is recycled. Each native Show
        // overwrites this context before measuring either tooltip label.
        const bool current = tooltipContext.active ||
            (tooltipContext.owner && tooltipOwner && *tooltipOwner == tooltipContext.owner);
        const bool parameter = current && tooltipContext.parameter;
        const bool allowed = current && !tooltipContext.editable && !tooltipContext.userPanel &&
            !tooltipContext.unknown && (!parameter ||
            (primaryTooltip && tooltipContext.builtin && tooltipContext.help));
        const auto input = std::string(text(output));
        OutputScope scope(!allowed);
        result = localizeTemporary(output, result);
        // Native Show limits long English help before copying it to UI_Label.
        // Match that exact native prefix to the full, unchanged help we just
        // observed. Apply the same character budget to a separate Chinese copy.
        if (allowed && parameter && primaryTooltip && tooltipContext.help &&
            !outputDepth && enabled.load() && input.size() > 3 &&
            input.substr(input.size() - 3) == "...") {
            const auto prefix = std::string_view(input).substr(0, input.size() - 3);
            const auto full = std::string_view(tooltipContext.primary);
            const auto translated = lookupDisplay(full);
            if (full.size() > prefix.size() && full.substr(0, prefix.size()) == prefix && !translated.empty()) {
                size_t limit = 0;
                for (const auto byte : prefix) if ((static_cast<Byte>(byte) & 0xc0) != 0x80) ++limit;
                size_t characters = 0, end = translated.size();
                for (size_t i = 0; i < translated.size(); ++i) {
                    if ((static_cast<Byte>(translated[i]) & 0xc0) != 0x80 && ++characters > limit) { end = i; break; }
                }
                auto display = translated.substr(0, end);
                if (end != translated.size()) display += "...";
                assignUtf8(output, display.c_str(), static_cast<int64_t>(display.size()), -1);
                if (diagnostic) replacements.fetch_add(1, std::memory_order_relaxed);
            }
        }
        recordHelpText(!current ? "tooltip-unknown" : tooltipContext.editable ? "tooltip-editable" :
                       tooltipContext.userPanel ? "tooltip-user-panel" : tooltipContext.unknown ? "tooltip-unknown-source" :
                       !parameter ? "tooltip-generic" :
                       secondaryTooltip ? "tooltip-parameter-value" : !tooltipContext.builtin ? "tooltip-custom" :
                       tooltipContext.help ? "tooltip-builtin-help" : "tooltip-parameter-key", input, text(output));
        return result;
    }
    const auto source = diagnostic && tableScope ? std::string(text(output)) : std::string{};
    if (popupLookTable && read<void**>(look) == popupLookTable) {
        if (!diagnostic && (outputDepth || !enabled.load())) return result;
        const auto input = std::string(text(output));
        std::string menuKey;
        const auto scope = outputDepth ? SelectorScope::custom : popupScope(look, menuKey);
        const auto display = !outputDepth && enabled.load() ? selectorDisplay(input, scope, menuKey) : std::string{};
        if (scope != SelectorScope::unknown && !display.empty())
            assignUtf8(output, display.c_str(), static_cast<int64_t>(display.size()), -1);
        recordHelpText(outputDepth ? "popup-getter-output" : scope == SelectorScope::factory ?
            "popup-getter-factory" : scope == SelectorScope::builtin ? "popup-getter-builtin" :
            scope == SelectorScope::custom ? "popup-getter-custom" : "popup-getter-unknown", input, text(output));
        return result;
    }
    const bool parameterLabel = !outputDepth && enabled.load() && parameterLabelLookTable &&
        read<void**>(look) == parameterLabelLookTable;
    if (parameterLabel) {
        const auto previousFactory = factoryTextScope;
        auto previousKey = std::move(builtinLabelKey);
        factoryTextScope = false;
        builtinLabelKey.clear();
        const auto scope = qualifyParameterLabel(look, text(output), factoryTextScope, builtinLabelKey);
        if (scope == SelectorScope::builtin || scope == SelectorScope::factory) result = localizeTemporary(output, result);
        else recordHelpText(scope == SelectorScope::custom ? "parameter-label-custom-getter" :
                            "parameter-label-unknown-getter", text(output), text(output));
        factoryTextScope = previousFactory;
        builtinLabelKey = std::move(previousKey);
    } else result = localizeTemporary(output, result);
    if (diagnostic && tableScope) {
        tableTextCalls.fetch_add(1, std::memory_order_relaxed);
        if (source != text(output)) tableReplacements.fetch_add(1, std::memory_order_relaxed);
        if (diagnostic && !source.empty()) {
            std::lock_guard<std::mutex> guard(recordMutex);
            auto& group = tableTexts[topOutputDepth ? "output" : paletteTableScope ? "palette-component" :
                paletteHeadingScope ? "palette-heading" : systemTableScope ? "system" : "user"];
            auto key = std::make_pair(source, std::string(text(output)));
            if (group.size() < 1000 || group.find(key) != group.end()) ++group[key];
        }
    }
    return result;
}
void* __fastcall translatedCellText(void* look, void* output) {
    OutputScope scope(!tableScope || !systemTableScope);
    return translatedText(look, output);
}
void* __fastcall translatedSelectorText(void* look, void* output) {
    auto result = original(look, output);
    if (!diagnostic && (outputDepth || !enabled.load(std::memory_order_relaxed))) return result;
    const auto value = std::string(text(output));
    std::string menuKey;
    const auto scope = outputDepth ? SelectorScope::custom : selectorScope(look, menuKey);
    const auto display = !outputDepth && enabled.load() ? selectorDisplay(value, scope, menuKey) : std::string{};
    if (!display.empty()) assignUtf8(output, display.c_str(), static_cast<int64_t>(display.size()), -1);
    recordHelpText(outputDepth ? "selector-getter-output" : scope == SelectorScope::factory ?
                   "selector-getter-factory" : scope == SelectorScope::custom ? "selector-getter-custom" :
                   "selector-getter-system", value, text(output));
    return result;
}
bool isHelpView(void* view) {
    auto node = read<Byte*>(static_cast<Byte*>(view) + 0x848);
    const auto path = node ? text(nativeNodePath(node + 0x508, node)) : std::string_view{};
    constexpr std::string_view helpPrefix = "/ui/dialogs/menu_op/helptext/";
    if (path.size() > helpPrefix.size() && path.substr(0, helpPrefix.size()) == helpPrefix) return true;
    constexpr std::string_view systemPrefix = "/ui/dialogs/";
    return node && read<int32_t>(node + 0x1f8c) == 0 && path.size() > systemPrefix.size() &&
           path.substr(0, systemPrefix.size()) == systemPrefix;
}
void recordHelpText(const char* scope, std::string_view input, std::string_view display) {
    if (!diagnostic || input.empty()) return;
    std::lock_guard<std::mutex> guard(recordMutex);
    auto& group = helpTexts[scope];
    auto key = std::make_pair(std::string(input), std::string(display));
    if (group.size() < 1000 || group.find(key) != group.end()) ++group[key];
}
std::wstring wide(std::string_view value) {
    const auto length = static_cast<int>(value.size());
    const int size = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, value.data(), length, nullptr, 0);
    std::wstring result(static_cast<size_t>(size), L'\0');
    if (size) MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, value.data(), length, result.data(), size);
    return result;
}
std::string utf8(std::wstring_view value) {
    const auto length = static_cast<int>(value.size());
    const int size = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, value.data(), length, nullptr, 0, nullptr, nullptr);
    std::string result(static_cast<size_t>(size), '\0');
    if (size) WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, value.data(), length, result.data(), size, nullptr, nullptr);
    return result;
}
std::string lookupDisplayUncached(std::string_view value) {
    if (value.empty() || value.size() > 4096) return {};
    const auto tab = value.find('\t');
    if (tab != value.npos) {
        // Preserve the shortcut and its separator exactly, including case.
        const auto label = lookupDisplay(value.substr(0, tab));
        return label.empty() ? std::string{} : label + std::string(value.substr(tab));
    }
    auto key = wide(value);
    if (key.empty()) return {};
    size_t begin = 0, end = key.size();
    while (begin < end && TDMatching::space(key[begin])) ++begin;
    while (end > begin && TDMatching::space(key[end - 1])) --end;
    const auto prefix = key.substr(0, begin), trailing = key.substr(end);
    key = key.substr(begin, end - begin);
    if (key.empty()) return {};
    const auto trimmed = dictionary.find(utf8(key));
    if (trimmed != dictionary.end()) return utf8(prefix) + trimmed->second + utf8(trailing);
    auto translated = templateCatalog.translate(key);
    if (!translated.empty()) return utf8(prefix + translated + trailing);
    std::wstring stateSuffix, ellipsis;
    if (key.back() == L'*') { key.pop_back(); stateSuffix = L"*"; }
    key.erase(std::remove(key.begin(), key.end(), L'&'), key.end());
    const auto mnemonic = dictionary.find(utf8(key));
    if (mnemonic != dictionary.end()) return utf8(prefix) + mnemonic->second + utf8(stateSuffix + trailing);
    translated = templateCatalog.translate(key);
    if (!translated.empty()) return utf8(prefix + translated + stateSuffix + trailing);
    if (!key.empty() && key.back() == 0x2026) { key.pop_back(); ellipsis = L"\u2026"; }
    else if (key.size() >= 3 && key.substr(key.size() - 3) == L"...") { key.resize(key.size() - 3); ellipsis = L"..."; }
    // Keep native indentation, state marks and ellipses around the display copy.
    const auto equivalent = matchingCatalog.equivalent(key);
    if (equivalent.decided) return equivalent.translation.empty() ? std::string{} :
        utf8(prefix + equivalent.translation + ellipsis + stateSuffix + trailing);
    translated = matchingCatalog.fuzzy(key);
    return translated.empty() ? std::string{} : utf8(prefix + translated + ellipsis + stateSuffix + trailing);
}
std::string lookupDisplay(std::string_view value) {
    if (value.empty() || value.size() > 4096) return {};
    // Qualified aliases precede the global cache. Caching them only by text
    // would leak a factory caption into a same-word user tab or another owner.
    if (factoryTextScope) {
        const auto scoped = factoryTextDictionary.find(value);
        if (scoped != factoryTextDictionary.end()) return scoped->second;
    }
    const auto exact = dictionary.find(value);
    if (exact != dictionary.end()) return exact->second;
    thread_local uint64_t generation = 0;
    using DisplayCache = std::map<std::string, std::string, std::less<>>;
    thread_local DisplayCache caches[2];
    const auto current = displayCatalogGeneration.load();
    if (generation != current) { for (auto& cache : caches) cache.clear(); generation = current; }
    // A shortcut suffix recursively resolves its label. Include factory scope
    // in the cache boundary so that result cannot leak into another owner.
    auto& cache = caches[factoryTextScope ? 1 : 0];
    const auto known = cache.find(value);
    if (known != cache.end()) return known->second;
    auto result = lookupDisplayUncached(value);
    if (cache.size() >= 2048) cache.clear();
    cache.emplace(std::string(value), result);
    return result;
}
std::wstring windowCaption(HWND window) {
    const int size = GetWindowTextLengthW(window);
    if (size <= 0 || size > 4096) return {};
    std::wstring result(static_cast<size_t>(size) + 1, L'\0');
    result.resize(static_cast<size_t>(GetWindowTextW(window, result.data(), size + 1)));
    return result;
}
bool ownsCaption(HWND window, const Caption& caption) {
    DWORD process = 0;
    return IsWindow(window) && GetPropW(window, captionProperty) == caption.context &&
           GetWindowThreadProcessId(window, &process) == caption.thread && process == GetCurrentProcessId();
}
void paintCaption(HWND window, const Caption& caption) {
    // A property disappears when HWND is destroyed. It also prevents a reused
    // handle from receiving the former window's caption during a language switch.
    if (!ownsCaption(window, caption)) return;
    const auto current = windowCaption(window);
    if (current != caption.english && current != caption.chinese) return;
    const auto& display = enabled.load() ? caption.chinese : caption.english;
    if (current != display) SetWindowTextW(window, display.c_str());
    recordHelpText("window-title-system", utf8(caption.english), utf8(display));
}
void refreshCaptions() {
    std::vector<std::pair<HWND, Caption>> pending;
    {
        std::lock_guard<std::mutex> guard(captionMutex);
        for (auto i = captions.begin(); i != captions.end();) {
            if (!ownsCaption(i->first, i->second)) i = captions.erase(i);
            else { pending.push_back(*i); ++i; }
        }
    }
    // SetWindowText sends messages synchronously; do not hold a cache mutex.
    for (const auto& entry : pending)
        if (entry.second.thread == GetCurrentThreadId()) paintCaption(entry.first, entry.second);
}
void __fastcall translatedWindowTitle(void* context, void* source) {
    // This is objWindow's GX_NTWindow base at +0xf0. Its native method consumes
    // source and retains the original string at context+0x2f8. Always let it do
    // that unchanged, then paint a separate caption through our own USER32 import.
    const bool object = read<void**>(context) == windowTitleTable;
    auto node = object ? read<Byte*>(static_cast<Byte*>(context) + 0x9f0) : nullptr;
    bool system = false;
    if (node && read<void**>(node) == windowNodeTable) {
        // NodePath's cache is 24 bytes: a version header followed by a 16-byte
        // native string. Use a private cache, never the node's path cache.
        alignas(8) Byte cache[24]{};
        constructString(cache + 8);
        const auto path = text(nativeNodePath(cache, node));
        constexpr std::string_view prefix = "/ui/dialogs/";
        system = path.size() > prefix.size() && path.substr(0, prefix.size()) == prefix;
        destroyString(cache + 8);
    }
    originalWindowTitle(context, source);
    auto window = read<HWND>(static_cast<Byte*>(context) + 0x3c0);
    if (!window || !IsWindow(window)) return;
    const auto english = windowCaption(window);
    const auto originalText = utf8(english);
    const auto item = dictionary.find(originalText);
    if (!system || item == dictionary.end()) {
        {
            std::lock_guard<std::mutex> guard(captionMutex);
            captions.erase(window);
        }
        if (GetPropW(window, captionProperty) == context) RemovePropW(window, captionProperty);
        recordHelpText(system ? "window-title-system" : "window-title-user", originalText, originalText);
        return;
    }
    Caption caption{context, GetCurrentThreadId(), english, wide(item->second)};
    if (!SetPropW(window, captionProperty, context)) return;
    {
        std::lock_guard<std::mutex> guard(captionMutex);
        for (auto i = captions.begin(); i != captions.end();)
            if (!ownsCaption(i->first, i->second)) i = captions.erase(i);
            else ++i;
        captions[window] = caption;
    }
    paintCaption(window, caption);
}
struct DisplayMetric {
    std::string kind, source, display;
    float required{}, allocated{}, start{};
    bool chinese{}, output{};
};
std::map<std::pair<uintptr_t, size_t>, DisplayMetric> displayMetrics;
void* displayFont(void* font, const char* role) {
    if (!font) return font;
#if defined(TDCH_FONT_PIXEL_PROBE)
    const bool chinese = (!outputDepth || diagnosticFontPixels) &&
                         (enabled.load() || std::string_view(role) == "label-measure");
#else
    const bool chinese = !outputDepth && (enabled.load() || std::string_view(role) == "label-measure");
#endif
    if (!diagnostic && (!uiFontOverrideEnabled || !chinese)) return font;
    void* result = font;
    std::string sourceFamily, displayFamily;
    {
        std::lock_guard<std::mutex> guard(fontMutex);
        const bool owned = ownedUIFontAddresses.find(font) != ownedUIFontAddresses.end();
        if (!diagnostic && owned) return font;
        if (!owned && read<void**>(font) != fontTable) return font;
        auto source = static_cast<Byte*>(font);
        if (diagnostic) {
            sourceFamily = std::string(text(source + 0x58));
            displayFamily = sourceFamily;
        }
        if (uiFontOverrideEnabled && chinese && !owned) {
            auto key = std::make_pair(GetCurrentThreadId(), font);
            auto found = uiFonts.find(key);
            const bool parametersChanged = found == uiFonts.end() ||
                std::memcmp(found->second->parameters, source + 0x18, sizeof(found->second->parameters)) != 0;
            bool symbols = false;
            if (parametersChanged) {
                std::string family(text(source + 0x58));
                std::transform(family.begin(), family.end(), family.begin(), [](unsigned char c) {
                    return static_cast<char>(c >= 'A' && c <= 'Z' ? c + ('a' - 'A') : c);
                });
                symbols = family.find("icon") != std::string::npos || family.find("symbol") != std::string::npos ||
                          family.find("wingding") != std::string::npos || family.find("dingbat") != std::string::npos;
                if (!symbols && found == uiFonts.end() && uiFonts.size() < 4096) {
                    found = uiFonts.emplace(key, std::make_unique<UIFontCopy>(fontObjectSize, fontMethodCount)).first;
                    nativeFontConstruct(found->second->object);
                    auto& copy = *found->second;
                    copy.methods[0] = fontTable[-1]; // retain native MSVC RTTI
                    for (size_t i = 0; i < fontMethodCount; ++i) copy.methods[i + 1] = fontTable[i];
                    copy.methods[fontGlyphSlot + 1] = reinterpret_cast<void*>(drawUIFontGlyphs);
                    auto privateMethods = copy.methods.data() + 1;
                    std::memcpy(copy.object, &privateMethods, sizeof(privateMethods));
                    ownedUIFontAddresses.insert(found->second->object);
                }
            }
            if (!symbols && found != uiFonts.end()) {
                auto& copy = *found->second;
                if (!read<void*>(copy.object + 8) || parametersChanged) {
                    // Use native COW assignment for every owned parameter. The
                    // source font, its face and its render state remain intact.
                    nativeFontParameters(copy.object + 0x18, source + 0x18);
                    // Keep the native Slug UI rendering mode with the installed
                    // Windows face. Mode 2 produces outlines without UI pixels.
                    const int uiSlugBackend = 3;
                    std::memcpy(copy.object + 0x18, &uiSlugBackend, sizeof(uiSlugBackend));
                    const auto style = text(source + 0x68);
                    const bool bold = style.find("Bold") != std::string_view::npos ||
                                      style.find("bold") != std::string_view::npos;
                    nativeFontFace(copy.object + 0x38, bold ? uiFontBoldFace : uiFontRegularFace);
                    std::memcpy(copy.object + 0xd0, source + 0xd0, 0x38);
                    const int dirty = 1;
                    std::memcpy(copy.object + 0x10, &dirty, sizeof(dirty));
                    nativeFontUpdate(copy.object);
                    std::memcpy(copy.parameters, source + 0x18, sizeof(copy.parameters));
                }
                // Native look/tab callers position their returned font, then
                // may fetch it again in the same draw. Preserve that private
                // cursor instead of overwriting it with the source's old end
                // position. Direct draw relays receive already positioned state.
                if (std::string_view(role) == "look-font" || std::string_view(role) == "tab-font") {
                    std::memcpy(copy.object + 0xd0, source + 0xd0, 0x18);
                    std::memcpy(copy.object + 0xf0, source + 0xf0, 0x18);
                } else {
                    std::memcpy(copy.object + 0xd0, source + 0xd0, 0x38);
                }
                result = copy.object;
                if (diagnostic) displayFamily = std::string(text(copy.object + 0x58));
            }
        }
    }
    if (diagnostic) {
        std::lock_guard<std::mutex> guard(recordMutex);
        auto key = std::make_tuple(reinterpret_cast<uintptr_t>(font), reinterpret_cast<uintptr_t>(result),
                                   std::string(role), outputDepth != 0, chinese);
        auto found = fontRecords.find(key);
        if (found == fontRecords.end() && fontRecords.size() < 4096)
            found = fontRecords.emplace(key, FontRecord{reinterpret_cast<uintptr_t>(font), reinterpret_cast<uintptr_t>(result),
                 sourceFamily, displayFamily, role, outputDepth != 0, chinese, 0}).first;
        if (found != fontRecords.end()) ++found->second.count;
    }
    return result;
}
void __fastcall drawUIFontGlyphs(void* font, void* renderer, void* glyphs, int first, int count, int flags) {
    if (diagnostic && count > 0) displayFont(font, "glyph-draw");
    nativeFontGlyphDraw(font, renderer, glyphs, first, count, flags);
}
void* __fastcall lookFont(void* look) {
    if (look == defaultMeasureLook && defaultMeasureFont) return defaultMeasureFont;
    return displayFont(originalLookFont(look), "look-font");
}
void* __fastcall tabFont() {
    return displayFont(originalDefaultFont(), "tab-font");
}
float measuredTextWidth(void* font, const std::string& value) {
    if (!font || value.empty()) return 0;
    const char* iterator[3] = {value.data(), value.data(), value.data() + value.size()};
    auto shaped = originalShapeText(font, iterator, -1);
    return shaped ? nativeGlyphWidth(font, shaped, 0, -1) : 0;
}
void __fastcall measureCachedLabel(void* look, float* width, float* height) {
    if (outputDepth) {
        originalCachedLabelMeasure(look, width, height);
        return;
    }
    // Reserve both display modes during native layout. Some parameter headers
    // keep this size across language changes; a Chinese-only cached width
    // would leave the restored English title overlapping the editable name.
    {
        OutputScope english;
        originalCachedLabelMeasure(look, width, height);
    }
    alignas(8) Byte source[16]{};
    original(look, source);
    const auto value = std::string(text(source));
    destroyString(source);
    if (value.empty()) return;
    auto display = lookupDisplay(value);
    if (display.empty()) display = value;
    auto nativeFont = originalLookFont(look);
    const auto englishWidth = measuredTextWidth(nativeFont, value);
    const auto chineseWidth = measuredTextWidth(displayFont(nativeFont, "label-measure"), display);
    if (chineseWidth > englishWidth) *width += chineseWidth - englishWidth;
}
void __fastcall measureSelector(void* look, float* width, float* height) {
    if (outputDepth) { originalSelectorMeasure(look, width, height); return; }
    float englishWidth{}, englishHeight{};
    {
        OutputScope english;
        originalSelectorMeasure(look, &englishWidth, &englishHeight);
    }
    // Native sizing consumes the same private getter as its paint path. Reserve
    // both languages because the owner can retain this size across F12 changes.
    originalSelectorMeasure(look, width, height);
    *width = (std::max)(*width, englishWidth);
    *height = (std::max)(*height, englishHeight);
}
void __fastcall measureParameterLabel(void* look, float* width, float* height) {
    if (outputDepth) { originalParameterLabelMeasure(look, width, height); return; }
    float englishWidth{}, englishHeight{};
    {
        OutputScope english;
        originalParameterLabelMeasure(look, &englishWidth, &englishHeight);
    }
    // The label getter now resolves its live parameter binding during layout,
    // as well as paint. Preserve both modes when the dialog caches this size.
    originalParameterLabelMeasure(look, width, height);
    *width = (std::max)(*width, englishWidth);
    *height = (std::max)(*height, englishHeight);
}
void __fastcall drawParameterText(void* look, void* renderer, float x, float y,
                                 float width, float height, void* source) {
    if (read<void**>(look) != parameterLabelLookTable ||
        (!diagnostic && (outputDepth || !enabled.load()))) {
        originalParameterTextDraw(look, renderer, x, y, width, height, source);
        return;
    }
    alignas(8) Byte raw[16]{}, display[16]{};
    std::string input;
    if (!source) {
        original(look, raw);
        input = text(raw);
        destroyString(raw);
    } else input = text(source);
    constructString(display);
    assignUtf8(display, input.c_str(), static_cast<int64_t>(input.size()), -1);
    const auto previousFactory = factoryTextScope;
    auto previousKey = std::move(builtinLabelKey);
    factoryTextScope = false;
    builtinLabelKey.clear();
    const auto scope = outputDepth ? SelectorScope::unknown :
        qualifyParameterLabel(look, input, factoryTextScope, builtinLabelKey);
    if (scope == SelectorScope::builtin || scope == SelectorScope::factory) localizeTemporary(display, display);
    // A constant label has no subscription for layout outside its owner's
    // draw call. Its verified draw context may supply a scoped alias only if
    // the existing allocation fits it; never clip an unmeasured longer alias.
    if (parameterLabelContext && parameterLabelContext->look == look &&
        parameterLabelContext->source == input && width > 0 &&
        measuredTextWidth(lookFont(look), std::string(text(display))) > width + 0.05f)
        assignUtf8(display, input.c_str(), static_cast<int64_t>(input.size()), -1);
    factoryTextScope = previousFactory;
    builtinLabelKey = std::move(previousKey);
    const std::string painted(text(display));
    originalParameterTextDraw(look, renderer, x, y, width, height, display);
    destroyString(display);
    if (!diagnostic || width <= 0 || height <= 0 || input.empty() || painted.empty()) return;
    // This explicit UI_Text draw bypasses the getter recorded above. Attribute
    // its actual private paint argument to the current direct user panel only.
    recordDirectPanelText(painted);
    recordHelpText(outputDepth ? "parameter-label-output" : scope == SelectorScope::custom ?
                   "parameter-label-custom" : "parameter-label-paint", input, painted);
    const auto required = measuredTextWidth(lookFont(look), painted);
    std::lock_guard<std::mutex> guard(recordMutex);
    const auto key = std::make_pair(reinterpret_cast<uintptr_t>(look), size_t{16384});
    if (displayMetrics.size() < 2048 || displayMetrics.find(key) != displayMetrics.end())
        displayMetrics[key] = {"parameter-label", input, painted, required, width, x,
                               !outputDepth && enabled.load(), outputDepth != 0};
}
void __fastcall drawCachedLabel(void* look, void* renderer, float x, float y,
                               float width, float height, void* source) {
    if (!outputDepth) displayPainted = true;
    if (!diagnostic && (outputDepth || !enabled.load(std::memory_order_relaxed))) {
        originalCachedLabelDraw(look, renderer, x, y, width, height, source);
        return;
    }
    // UI_Label can receive an explicit string from its owner. That branch
    // skips the display getter used by its layout, so translate the private
    // draw argument as well. Never replace the owner's original string.
    alignas(8) Byte originalText[16]{};
    alignas(8) Byte displayText[16]{};
    std::string value;
    if (!source) {
        if (diagnostic) {
            original(look, originalText);
            value = std::string(text(originalText));
            destroyString(originalText);
        }
        translatedText(look, displayText);
    } else {
        value = std::string(text(source));
        constructString(displayText);
        assignUtf8(displayText, value.c_str(), static_cast<int64_t>(value.size()), -1);
        localizeTemporary(displayText, displayText);
    }
    const auto display = diagnostic ? std::string(text(displayText)) : std::string{};
    recordHelpText(outputDepth ? "cached-label-output" : "cached-label-paint", value, display);
    if (diagnostic && !value.empty()) {
        const auto required = measuredTextWidth(lookFont(look), display);
        std::lock_guard<std::mutex> guard(recordMutex);
        if (displayMetrics.size() < 2048 || displayMetrics.find({reinterpret_cast<uintptr_t>(look), 0}) != displayMetrics.end())
            displayMetrics[{reinterpret_cast<uintptr_t>(look), 0}] =
                {"cached-label", value, display, required, width, x, !outputDepth && enabled.load(), outputDepth != 0};
    }
    originalCachedLabelDraw(look, renderer, x, y, width, height, displayText);
    destroyString(displayText);
}
void* __fastcall shapeTabText(void* font, void* input, int64_t length) {
    // This relay belongs only to SI_SuperTabs' verified size calculation.
    // Shape the same display string the folder look later paints. The native
    // shaper consumes the UTF-8 iterator immediately into its own glyph buffer.
    const auto begin = read<const char*>(static_cast<Byte*>(input) + 8);
    const auto end = read<const char*>(static_cast<Byte*>(input) + 16);
    const auto size = reinterpret_cast<uintptr_t>(end) - reinterpret_cast<uintptr_t>(begin);
    if (outputDepth || !enabled.load() || !begin || size > 4096)
        return originalShapeText(font, input, length);
    font = displayFont(font, "tab-shape");
    const std::string source(begin, size);
    const auto display = lookupDisplay(source);
    if (display.empty()) return originalShapeText(font, input, length);
    const char* iterator[3] = {display.data(), display.data(), display.data() + display.size()};
    recordHelpText("tab-measure", source, display);
    return originalShapeText(font, iterator, -1);
}
bool factoryTabs(void* owner) {
    if (outputDepth || !enabled.load()) return false;
    auto vector = read<Byte*>(static_cast<Byte*>(owner) + 0x80);
    alignas(8) Byte binding[0xdc]{};
    if (!vector || !ReadProcessMemory(GetCurrentProcess(), vector, binding, sizeof(binding), nullptr) ||
        read<void**>(binding) != choiceVectorTable) return false;
    auto dialog = read<Byte*>(binding + 0xd0);
    if (!dialog || read<void**>(dialog) != choiceDialogTable) return false;
    return factoryParameterList(dialog, static_cast<Byte*>(nativeParameterList(dialog)));
}
struct FactoryTextScope {
    bool previous;
    explicit FactoryTextScope(bool active) : previous(factoryTextScope) { factoryTextScope = active; }
    ~FactoryTextScope() { factoryTextScope = previous; }
};
void layoutTabsQualified(void* owner, bool factory) {
    FactoryTextScope scope(factory);
    originalTabsLayout(owner);
    const bool chinese = !outputDepth && enabled.load();
    tabLanguages[owner] = {chinese, factory};
    if (!diagnostic) return;
    auto entries = read<Byte*>(static_cast<Byte*>(owner) + 0x110);
    const auto count = read<int64_t>(static_cast<Byte*>(owner) + 0x120);
    if (!entries || count < 0 || count > 4096) return;
    std::lock_guard<std::mutex> guard(recordMutex);
    for (int64_t i = 0; i < count; ++i) {
        auto entry = entries + static_cast<size_t>(i) * 0x20;
        const std::string source(text(entry));
        const auto translated = chinese ? lookupDisplay(source) : std::string{};
        const auto display = translated.empty() ? source : translated;
        if (displayMetrics.size() < 2048 || displayMetrics.find({reinterpret_cast<uintptr_t>(owner), static_cast<size_t>(i)}) != displayMetrics.end())
            displayMetrics[{reinterpret_cast<uintptr_t>(owner), static_cast<size_t>(i)}] =
                {"tab", source, display, read<float>(entry + 0x14), read<float>(entry + 0x18), read<float>(entry + 0x1c), chinese, outputDepth != 0};
    }
}
void __fastcall layoutTabs(void* owner) {
    layoutTabsQualified(owner, factoryTabs(owner));
}
void __fastcall drawTabs(void* owner, void* renderer, float x, float y) {
    const bool chinese = !outputDepth && enabled.load();
    const bool factory = factoryTabs(owner);
    FactoryTextScope scope(factory);
    const auto previous = tabLanguages.find(owner);
    if (previous == tabLanguages.end() || previous->second != std::make_pair(chinese, factory)) layoutTabsQualified(owner, factory);
    originalTabsDraw(owner, renderer, x, y);
}
void* __fastcall deleteTabs(void* owner, unsigned flags) {
    tabLanguages.erase(owner);
    if (diagnostic) {
        std::lock_guard<std::mutex> guard(recordMutex);
        for (auto i = displayMetrics.begin(); i != displayMetrics.end();)
            if (i->first.first == reinterpret_cast<uintptr_t>(owner)) i = displayMetrics.erase(i);
            else ++i;
    }
    return originalTabsDelete(owner, flags);
}
void __fastcall drawThumb(void* look, void* renderer, float x, float y, float width, float height, void* value) {
    const auto previous = toggleBounds;
    toggleBounds = {true, x, width, look};
    originalThumbDraw(look, renderer, x, y, width, height, value);
    toggleBounds = previous;
}
void __fastcall drawToggle(void* state, void* renderer, const char* source, int length, int flags) {
    // Only the two structurally verified literal calls in the built-in toggle
    // thumb reach this relay. All other native text and all parameter data stay
    // on their original path. Its ASCII helper would reinterpret UTF-8 bytes;
    // send a separate native UTF-8 string to the verified downstream renderer.
    const std::string_view value = source ? std::string_view(source) : std::string_view{};
    const auto item = dictionary.find(value);
    const bool replace = !outputDepth && enabled.load() && item != dictionary.end();
    recordHelpText(outputDepth ? "toggle-output" : "toggle-system", value,
                   replace ? std::string_view(item->second) : value);
    if (!replace) { originalToggleDraw(state, renderer, source, length, flags); return; }
    state = displayFont(state, "toggle-font");
    alignas(8) Byte temporary[16]{};
    constructString(temporary);
    assignUtf8(temporary, item->second.c_str(), static_cast<int64_t>(item->second.size()), -1);
    const auto oldX = read<float>(static_cast<Byte*>(state) + 0xe8);
    const auto width = measuredTextWidth(state, item->second);
    const auto x = toggleBounds.active ? toggleBounds.left + (toggleBounds.width - width) * 0.5f : oldX;
    if (toggleBounds.active) std::memcpy(static_cast<Byte*>(state) + 0xe8, &x, sizeof(x));
    nativeUtf8Draw(state, renderer, temporary, flags);
    std::memcpy(static_cast<Byte*>(state) + 0xe8, &oldX, sizeof(oldX));
    if (diagnostic && toggleBounds.active) {
        std::lock_guard<std::mutex> guard(recordMutex);
        if (displayMetrics.size() < 2048 || displayMetrics.find({reinterpret_cast<uintptr_t>(toggleBounds.look), value == "On" ? 4096 : 4097}) != displayMetrics.end())
            displayMetrics[{reinterpret_cast<uintptr_t>(toggleBounds.look), value == "On" ? 4096 : 4097}] =
                {"toggle", std::string(value), item->second, width, toggleBounds.width, x - toggleBounds.left, true};
    }
    destroyString(temporary);
}
bool factoryParameterList(void* dialog, Byte* list) {
    if (!list || factorySchemas.empty() || !nativeParameterKey || !nativeParameterLabel) return false;
    const auto count = read<int32_t>(list + 0x2c);
    auto entries = read<Byte*>(list + 0x20);
    if (!entries || count <= 0 || count > 4096) return false;
    // Compare complete original tuple definitions, independently of node name,
    // path or current menu text. Never cache a pointer across native lifetimes.
    std::vector<std::pair<std::string, std::string>> tuples;
    alignas(8) Byte temporary[16]{};
    constructString(temporary);
    bool valid = true;
    for (int index = 0; index < count && valid; ++index) {
        const auto flags = read<uint32_t>(entries + static_cast<size_t>(index) * 0x50 + 8);
        if (!(flags & 0x100000)) continue;
        if (flags & 0x400000) { valid = false; break; }
        nativeParameterKey(dialog, index, temporary);
        std::string key(text(temporary));
        nativeParameterLabel(dialog, index, temporary);
        std::string label(text(temporary));
        if (key.empty() || key.size() > 1024 || label.size() > 4096) { valid = false; break; }
        tuples.emplace_back(std::move(key), std::move(label));
    }
    destroyString(temporary);
    if (!valid || tuples.empty()) return false;
    std::sort(tuples.begin(), tuples.end());
    std::string schema;
    for (const auto& tuple : tuples) {
        schema += std::to_string(tuple.first.size()) + ":" + tuple.first;
        schema += std::to_string(tuple.second.size()) + ":" + tuple.second;
        if (schema.size() > 65536) return false;
    }
    return factorySchemas.find(schema) != factorySchemas.end();
}
SelectorScope qualifyParameterLabel(void* look, std::string_view source, bool& factory, std::string& key) {
    if (source.empty()) return SelectorScope::unknown;
    // Constant labels (for example Curve POP's Segment) can omit the UI_Value
    // subscription. The already hooked parent draw supplies the exact live
    // look and native key/label pair for this single synchronous call only.
    if (parameterLabelContext && parameterLabelContext->look == look &&
        parameterLabelContext->source == source) {
        factory = parameterLabelContext->factory;
        key = parameterLabelContext->key;
        return parameterLabelContext->scope;
    }
    const bool scoped = builtinLabelSources.find(source) != builtinLabelSources.end();
    const bool ambiguous = factoryTextDictionary.find(source) != factoryTextDictionary.end();
    // SI_ParmLabelLook keeps its parameter subscription at +0xa8, separately
    // from the base UI_Text's cached display string. Its verified draw method
    // reads this field, and the subscriber must return to this exact look.
    auto value = read<Byte*>(static_cast<Byte*>(look) + 0xa8);
    alignas(8) Byte header[0x20]{};
    if (!value || !ReadProcessMemory(GetCurrentProcess(), value, header, sizeof(header), nullptr) ||
        read<void**>(header) != selectorValueTable) return SelectorScope::unknown;
    auto subscribers = read<Byte*>(header + 8);
    const auto count = read<uint32_t>(header + 0x1c);
    Byte* owners[64]{};
    if (!subscribers || !count || count > 64 ||
        !ReadProcessMemory(GetCurrentProcess(), subscribers, owners, count * sizeof(void*), nullptr)) return SelectorScope::unknown;
    for (uint32_t i = 0; i < count; ++i) {
        alignas(8) Byte owner[0x108]{}, binding[0xdc]{};
        if (!owners[i] || !ReadProcessMemory(GetCurrentProcess(), owners[i], owner, sizeof(owner), nullptr) ||
            read<void**>(owner) != parameterLabelTable || read<void*>(owner + 0x78) != look ||
            read<void*>(owner + 0x80) != value) continue;
        auto vector = read<Byte*>(owner + 0x100);
        if (!vector || !ReadProcessMemory(GetCurrentProcess(), vector, binding, sizeof(binding), nullptr) ||
            read<void**>(binding) != choiceVectorTable) return SelectorScope::unknown;
        auto dialog = read<Byte*>(binding + 0xd0);
        const auto index = read<int32_t>(binding + 0xd8);
        if (!dialog || read<void**>(dialog) != choiceDialogTable || index < 0) return SelectorScope::unknown;
        auto list = static_cast<Byte*>(nativeParameterList(dialog));
        const auto total = list ? read<int32_t>(list + 0x2c) : 0;
        auto entries = list ? read<Byte*>(list + 0x20) : nullptr;
        if (!entries || total <= 0 || total > 4096 || index >= total) return SelectorScope::unknown;
        alignas(8) Byte label[16]{};
        constructString(label);
        nativeParameterLabel(dialog, index, label);
        const bool same = text(label) == source;
        const bool builtin = !(read<uint32_t>(entries + static_cast<size_t>(index) * 0x50 + 8) & 0x500000);
        const bool qualified = same && (builtin || factoryParameterList(dialog, list));
        factory = ambiguous && qualified && !builtin;
        if (scoped && qualified) {
            nativeParameterKey(dialog, index, label);
            const std::string candidate(text(label));
            if (builtinLabelDictionary.find(candidate + "|" + std::string(source)) != builtinLabelDictionary.end())
                key = candidate;
        }
        destroyString(label);
        return !same ? SelectorScope::unknown : !qualified ? SelectorScope::custom :
            builtin ? SelectorScope::builtin : SelectorScope::factory;
    }
    return SelectorScope::unknown;
}
// Copy a parameter key only after the live menu passed the built-in/factory
// guard. No native owner or qualification result survives a synchronous call.
std::string qualifiedMenuKey(void* dialog, int32_t index) {
    if (menuDictionary.empty()) return {};
    alignas(8) Byte temporary[16]{};
    constructString(temporary);
    nativeParameterKey(dialog, index, temporary);
    std::string key(text(temporary));
    destroyString(temporary);
    return key;
}
SelectorScope selectorScope(void* look, std::string& key) {
    key.clear();
    if (choiceActive && choiceLook == look) {
        key = choiceMenuKey;
        return choiceFactory ? SelectorScope::factory : SelectorScope::builtin;
    }
    if (!look || read<void**>(look) != selectorLookTable) return SelectorScope::unknown;
    // UI_Widget's verified subscription method links the live owner into its
    // UI_Value's array at +8. Read a bounded snapshot, and require both return
    // links before following the existing parameter-vector boundary. No owner
    // pointer survives a call or a widget's lifetime.
    auto value = read<Byte*>(static_cast<Byte*>(look) + 0x80);
    alignas(8) Byte header[0x20]{};
    if (!value || !ReadProcessMemory(GetCurrentProcess(), value, header, sizeof(header), nullptr) ||
        read<void**>(header) != selectorValueTable) return SelectorScope::unknown;
    auto subscribers = read<Byte*>(header + 8);
    const auto count = read<uint32_t>(header + 0x1c);
    if (!subscribers || !count || count > 64) return SelectorScope::unknown;
    Byte* owners[64]{};
    if (!ReadProcessMemory(GetCurrentProcess(), subscribers, owners, count * sizeof(void*), nullptr))
        return SelectorScope::unknown;
    for (uint32_t i = 0; i < count; ++i) {
        alignas(8) Byte owner[0x328]{};
        if (!owners[i] || !ReadProcessMemory(GetCurrentProcess(), owners[i], owner, sizeof(owner), nullptr) ||
            read<void**>(owner) != callbackMenuTable || read<void*>(owner + 0x78) != look ||
            read<void*>(owner + 0x80) != value) continue;
        auto vector = read<Byte*>(owner + 0x320);
        alignas(8) Byte binding[0xdc]{};
        if (!vector || !ReadProcessMemory(GetCurrentProcess(), vector, binding, sizeof(binding), nullptr) ||
            read<void**>(binding) != choiceVectorTable) return SelectorScope::custom;
        auto dialog = read<Byte*>(binding + 0xd0);
        const auto index = read<int32_t>(binding + 0xd8);
        if (!dialog || read<void**>(dialog) != choiceDialogTable || index < 0) return SelectorScope::custom;
        auto list = static_cast<Byte*>(nativeParameterList(dialog));
        const auto total = list ? read<int32_t>(list + 0x2c) : 0;
        auto entries = list ? read<Byte*>(list + 0x20) : nullptr;
        if (!entries || total <= 0 || total > 4096 || index >= total) return SelectorScope::custom;
        const auto scope = !(read<uint32_t>(entries + static_cast<size_t>(index) * 0x50 + 8) & 0x500000) ?
            SelectorScope::builtin : factoryParameterList(dialog, list) ? SelectorScope::factory : SelectorScope::custom;
        if (scope == SelectorScope::builtin || scope == SelectorScope::factory) key = qualifiedMenuKey(dialog, index);
        return scope;
    }
    return SelectorScope::unknown;
}
SelectorScope popupScope(void* look, std::string& key) {
    key.clear();
    if (look && look == popupActiveLook) { key = popupActiveKey; return popupActiveScope; }
    if (!look || read<void**>(look) != popupLookTable) return SelectorScope::unknown;
    auto owner = read<Byte*>(static_cast<Byte*>(look) + 0xa8);
    alignas(8) Byte menu[0x328]{};
    if (!owner || !ReadProcessMemory(GetCurrentProcess(), owner, menu, sizeof(menu), nullptr) ||
        read<void**>(menu) != callbackMenuTable) return SelectorScope::unknown;
    auto strip = read<Byte*>(menu + 0x2e8);
    alignas(8) Byte collection[0x88]{};
    if (!strip || !ReadProcessMemory(GetCurrentProcess(), strip, collection, sizeof(collection), nullptr) ||
        read<void**>(collection) != popupStripTable ||
        read<void*>(collection + 0x80) != read<void*>(menu + 0x2f0)) return SelectorScope::unknown;
    const auto count = read<uint32_t>(collection + 0x1c);
    auto entries = read<Byte*>(collection + 8);
    if (!entries || !count || count > 4096) return SelectorScope::unknown;
    bool member = false;
    for (uint32_t index = 0; index < count; ++index) {
        Byte* button{};
        alignas(8) Byte child[0x80]{};
        if (!ReadProcessMemory(GetCurrentProcess(), entries + static_cast<size_t>(index) * 8,
                               &button, sizeof(button), nullptr) || !button ||
            !ReadProcessMemory(GetCurrentProcess(), button, child, sizeof(child), nullptr)) return SelectorScope::unknown;
        if (read<void**>(child) == popupButtonTable && read<void*>(child + 0x20) == strip &&
            read<void*>(child + 0x78) == look) { member = true; break; }
    }
    if (!member) return SelectorScope::unknown;
    auto vector = read<Byte*>(menu + 0x320);
    alignas(8) Byte binding[0xdc]{};
    if (!vector || !ReadProcessMemory(GetCurrentProcess(), vector, binding, sizeof(binding), nullptr) ||
        read<void**>(binding) != choiceVectorTable) return SelectorScope::unknown;
    auto dialog = read<Byte*>(binding + 0xd0);
    const auto index = read<int32_t>(binding + 0xd8);
    if (!dialog || read<void**>(dialog) != choiceDialogTable || index < 0) return SelectorScope::unknown;
    auto list = static_cast<Byte*>(nativeParameterList(dialog));
    const auto total = list ? read<int32_t>(list + 0x2c) : 0;
    auto parameters = list ? read<Byte*>(list + 0x20) : nullptr;
    if (!parameters || total <= 0 || total > 4096 || index >= total) return SelectorScope::unknown;
    const auto scope = !(read<uint32_t>(parameters + static_cast<size_t>(index) * 0x50 + 8) & 0x500000) ?
        SelectorScope::builtin : factoryParameterList(dialog, list) ? SelectorScope::factory : SelectorScope::custom;
    if (scope == SelectorScope::builtin || scope == SelectorScope::factory) key = qualifiedMenuKey(dialog, index);
    return scope;
}
void __fastcall measurePopup(void* look, float* width, float* height) {
    if (outputDepth || !enabled.load()) { originalPopupMeasure(look, width, height); return; }
    std::string menuKey;
    const auto scope = outputDepth ? SelectorScope::custom : popupScope(look, menuKey);
    PopupContext context(look, scope, menuKey);
    OutputScope protect(scope == SelectorScope::unknown || scope == SelectorScope::custom);
    float englishWidth{}, englishHeight{};
    {
        OutputScope english;
        originalPopupMeasure(look, &englishWidth, &englishHeight);
    }
    originalPopupMeasure(look, width, height);
    *width = (std::max)(*width, englishWidth);
    *height = (std::max)(*height, englishHeight);
}
void __fastcall drawPopup(void* look, void* renderer, float x, float y,
                         float width, float height, void* source) {
    if (!diagnostic && (outputDepth || !enabled.load())) {
        originalPopupDraw(look, renderer, x, y, width, height, source); return;
    }
    std::string menuKey;
    const auto scope = outputDepth ? SelectorScope::custom : popupScope(look, menuKey);
    PopupContext context(look, scope, menuKey);
    const bool protectedText = outputDepth || scope == SelectorScope::custom || scope == SelectorScope::unknown;
    OutputScope protect(protectedText);
    alignas(8) Byte temporary[16]{};
    std::string input;
    if (source) {
        input = text(source);
        constructString(temporary);
        const auto display = !protectedText && enabled.load() ? selectorDisplay(input, scope, menuKey) : std::string{};
        const auto& value = display.empty() ? input : display;
        assignUtf8(temporary, value.c_str(), static_cast<int64_t>(value.size()), -1);
    } else {
        alignas(8) Byte raw[16]{};
        original(look, raw);
        input = text(raw);
        destroyString(raw);
        translatedText(look, temporary);
    }
    const std::string display(text(temporary));
    originalPopupDraw(look, renderer, x, y, width, height, temporary);
    destroyString(temporary);
    if (!diagnostic || input.empty() || width <= 0 || height <= 0) return;
    recordHelpText(scope == SelectorScope::factory && !protectedText ? "popup-paint-factory" :
        scope == SelectorScope::builtin && !protectedText ? "popup-paint-builtin" : "popup-paint-protected", input, display);
    const auto required = measuredTextWidth(lookFont(look), display);
    std::lock_guard<std::mutex> guard(recordMutex);
    const auto key = std::make_pair(reinterpret_cast<uintptr_t>(look), size_t{32768});
    if (displayMetrics.size() < 2048 || displayMetrics.find(key) != displayMetrics.end())
        displayMetrics[key] = {"popup", input, display, required, width, x,
                               !protectedText && enabled.load(), protectedText};
}
std::string selectorDisplay(std::string_view value, SelectorScope scope, const std::string& key) {
    if (scope == SelectorScope::custom || scope == SelectorScope::unknown) return {};
    if ((scope == SelectorScope::builtin || scope == SelectorScope::factory) && !key.empty()) {
        const auto found = menuDictionary.find(key + "|" + std::string(value));
        if (found != menuDictionary.end()) return found->second;
    }
    if (scope == SelectorScope::factory) {
        const auto found = factoryTextDictionary.find(value);
        if (found != factoryTextDictionary.end()) return found->second;
    }
    return lookupDisplay(value);
}
std::string selectorPaintDisplay(std::string_view value, SelectorScope scope,
                                 const std::string& key, bool& cascade) {
    cascade = scope == SelectorScope::unknown && !choiceActive && !tableScope;
    if (outputDepth || !enabled.load(std::memory_order_relaxed)) return {};
    // Static MENUBUTTON titles have no parameter binding. Their native paint
    // context already identifies a cascade; do not pass that context back to
    // selectorDisplay as unknown, which intentionally rejects unknown values.
    return selectorDisplay(value, cascade ? SelectorScope::builtin : scope, key);
}
void __fastcall drawParameterLabel(void* owner, void* renderer, float x, float y) {
    ParameterLabelContext context;
    ParameterLabelContextScope contextScope(context);
    const auto previous = factoryTextScope;
    auto previousKey = std::move(builtinLabelKey);
    builtinLabelKey.clear();
    factoryTextScope = false;
    if (!outputDepth && enabled.load()) {
        auto vector = read<Byte*>(static_cast<Byte*>(owner) + 0x100);
        if (vector && read<void**>(vector) == choiceVectorTable) {
            auto dialog = read<Byte*>(vector + 0xd0);
            const auto index = read<int32_t>(vector + 0xd8);
            if (dialog && read<void**>(dialog) == choiceDialogTable && index >= 0) {
                auto list = static_cast<Byte*>(nativeParameterList(dialog));
                const auto count = list ? read<int32_t>(list + 0x2c) : 0;
                auto entries = list ? read<Byte*>(list + 0x20) : nullptr;
                if (entries && count > 0 && count <= 4096 && index < count) {
                    // Read model metadata through the verified label accessor.
                    // Evaluating a look early can consume its native dirty state.
                    alignas(8) Byte source[16]{};
                    constructString(source);
                    nativeParameterLabel(dialog, index, source);
                    const bool ambiguous = factoryTextDictionary.find(text(source)) != factoryTextDictionary.end();
                    const bool builtin = !(read<uint32_t>(entries + static_cast<size_t>(index) * 0x50 + 8) & 0x500000);
                    const bool scopedLabel = builtinLabelSources.find(text(source)) != builtinLabelSources.end();
                    const bool factory = !builtin && (ambiguous || scopedLabel) && factoryParameterList(dialog, list);
                    // A factory parameter can share a caption with a brand or
                    // another control. Its exact key/label pair is eligible
                    // only after the complete original factory schema matches.
                    if (scopedLabel && (builtin || factory)) {
                        const std::string label(text(source));
                        nativeParameterKey(dialog, index, source);
                        const std::string key(text(source));
                        if (builtinLabelDictionary.find(key + "|" + label) != builtinLabelDictionary.end()) {
                            builtinLabelKey = key;
                            auto look = read<Byte*>(static_cast<Byte*>(owner) + 0x78);
                            if (look && read<void**>(look) == parameterLabelLookTable && !read<void*>(look + 0xa8)) {
                                context.look = look; context.source = label; context.key = key;
                                context.scope = builtin ? SelectorScope::builtin : SelectorScope::factory;
                                context.factory = ambiguous && factory;
                            }
                        }
                    }
                    destroyString(source);
                    factoryTextScope = ambiguous && factory;
                }
            }
        }
    }
    originalParameterLabelDraw(owner, renderer, x, y);
    factoryTextScope = previous;
    builtinLabelKey = std::move(previousKey);
}
void __fastcall drawChoice(void* owner, void* renderer, float x, float y) {
    // PSI2_CallbackMenu is the actual derived widget used by current parameter
    // dialogs. SI_ParmTextChoice's separate vtable does not own these instances.
    auto vector = read<Byte*>(static_cast<Byte*>(owner) + 0x320);
    bool builtin = false, factory = false;
    std::string menuKey;
    if (vector && read<void**>(vector) == choiceVectorTable) {
        auto dialog = read<Byte*>(vector + 0xd0);
        const auto index = read<int32_t>(vector + 0xd8);
        if (dialog && read<void**>(dialog) == choiceDialogTable && index >= 0) {
            auto list = static_cast<Byte*>(nativeParameterList(dialog));
            if (list && index < read<int32_t>(list + 0x2c)) {
                auto entries = read<Byte*>(list + 0x20);
                // Parameter templates are 0x50 bytes. Custom choices require
                // the complete factory definition, not a familiar display word.
                if (entries) builtin = !(read<uint32_t>(entries + static_cast<size_t>(index) * 0x50 + 8) & 0x500000);
                if (entries && !builtin && !outputDepth) factory = factoryParameterList(dialog, list);
                if (!outputDepth && (builtin || factory)) menuKey = qualifiedMenuKey(dialog, index);
            }
        }
    }
    auto look = read<void*>(static_cast<Byte*>(owner) + 0x78);
    builtin = (builtin || factory) && look && read<void**>(look) == selectorLookTable;
    const auto previousLook = choiceLook;
    const auto previousActive = choiceActive;
    const auto previousFactory = choiceFactory;
    auto previousKey = std::move(choiceMenuKey);
    choiceMenuKey = builtin ? std::move(menuKey) : std::string{};
    choiceLook = builtin ? look : nullptr;
    choiceActive = true;
    choiceFactory = factory;
    originalChoiceDraw(owner, renderer, x, y);
    choiceLook = previousLook;
    choiceActive = previousActive;
    choiceFactory = previousFactory;
    choiceMenuKey = std::move(previousKey);
}
std::string defaultButtonDisplay(std::string_view value) {
    // This look also paints unrelated labels; preserve all but the known action.
    return value == "Save & Quit" ? lookupDisplay(value) : std::string{};
}
void* __fastcall translatedDefaultButtonText(void* look, void* output) {
    auto result = original(look, output);
    if (outputDepth) return result;
    const auto display = defaultButtonDisplay(text(output));
    const bool chinese = look == defaultMeasureLook ? defaultMeasureChinese : enabled.load();
    if (chinese && !display.empty())
        assignUtf8(output, display.c_str(), static_cast<int64_t>(display.size()), -1);
    return result;
}
void __fastcall measureDefaultButton(void* look, float* width, float* height) {
    if (outputDepth) { originalLabeledMeasure(look, width, height); return; }
    alignas(8) Byte raw[16]{};
    original(look, raw);
    const std::string input(text(raw));
    destroyString(raw);
    const auto display = defaultButtonDisplay(input);
    if (display.empty()) { originalLabeledMeasure(look, width, height); return; }
    auto englishFont = originalLookFont(look);
    const auto english = measuredTextWidth(englishFont, input);
    auto chineseFont = displayFont(englishFont, "label-measure");
    const auto chinese = measuredTextWidth(chineseFont, display);
    struct Scope {
        void* look = defaultMeasureLook;
        void* font = defaultMeasureFont;
        bool chinese = defaultMeasureChinese;
        ~Scope() {
            defaultMeasureLook = look; defaultMeasureFont = font;
            defaultMeasureChinese = chinese;
        }
    } scope;
    defaultMeasureLook = look;
    defaultMeasureChinese = chinese > english;
    defaultMeasureFont = defaultMeasureChinese ? chineseFont : englishFont;
    // Let the original method lay out its icon and text from the larger private
    // display copy. No width delta is added to a previous or cached maximum.
    originalLabeledMeasure(look, width, height);
}

void __fastcall drawCachedChoice(void* look, void* renderer, void* source, float x, float y, float width) {
    if (read<void**>(look) == labeledLookTable) {
        std::string input(text(source));
        const auto knownDisplay = defaultButtonDisplay("Save & Quit");
        // Layout may have supplied a translated private copy. Only attribute
        // it to this action when the live original getter confirms its source.
        if (!knownDisplay.empty() && input == knownDisplay) {
            alignas(8) Byte raw[16]{};
            original(look, raw);
            if (text(raw) == "Save & Quit") input = text(raw);
            destroyString(raw);
        }
        const auto display = !outputDepth && enabled.load() ? defaultButtonDisplay(input) : std::string{};
        const auto& painted = display.empty() ? input : display;
        if (painted == text(source)) originalCachedText(look, renderer, source, x, y, width);
        else {
            alignas(8) Byte temporary[16]{};
            constructString(temporary);
            assignUtf8(temporary, painted.c_str(), static_cast<int64_t>(painted.size()), -1);
            originalCachedText(look, renderer, temporary, x, y, width);
            destroyString(temporary);
        }
        if (input == "Save & Quit") {
            recordHelpText(outputDepth ? "default-button-output" : "default-button-paint", input, painted);
            if (diagnostic) {
                const auto required = measuredTextWidth(lookFont(look), painted);
                std::lock_guard<std::mutex> guard(recordMutex);
                if (displayMetrics.size() < 2048 || displayMetrics.find({reinterpret_cast<uintptr_t>(look), 24576}) != displayMetrics.end())
                    displayMetrics[{reinterpret_cast<uintptr_t>(look), 24576}] =
                        {"default-button", input, painted, required, width, x,
                         !outputDepth && enabled.load(), outputDepth != 0};
            }
        }
        return;
    }
    if (read<void**>(look) != selectorLookTable ||
        (!diagnostic && (outputDepth || !enabled.load(std::memory_order_relaxed)))) {
        originalCachedText(look, renderer, source, x, y, width); return;
    }
    const auto value = text(source);
    std::string menuKey;
    const auto scope = selectorScope(look, menuKey);
    bool cascade = false;
    const auto display = selectorPaintDisplay(value, scope, menuKey, cascade);
    const std::string* translation = display.empty() ? nullptr : &display;
    // Cascading native menu rows use this same SelectorLook renderer without
    // entering PSI2_CallbackMenu. Parameter menus still require their original
    // binding or a complete factory definition. User-panel/output scopes stay English.
    const bool system = cascade || scope == SelectorScope::builtin || scope == SelectorScope::factory;
    const bool replace = system && !outputDepth && enabled.load() && translation;
    std::string recordedSource = diagnostic ? std::string(value) : std::string{};
    if (diagnostic && system) {
        // Sizing/getter can already supply its translated private string to
        // this renderer. Attribute that actual paint to the original caption,
        // only when the current live getter proves the exact correspondence.
        alignas(8) Byte current[16]{};
        original(look, current);
        const std::string raw(text(current));
        bool rawCascade = false;
        if (!raw.empty() && selectorPaintDisplay(raw, scope, menuKey, rawCascade) == value) recordedSource = raw;
        destroyString(current);
    }
    if (diagnostic && !value.empty()) {
        const auto painted = replace ? std::string_view(*translation) : value;
        const auto required = measuredTextWidth(lookFont(look), std::string(painted));
        std::lock_guard<std::mutex> guard(recordMutex);
        if (displayMetrics.size() < 2048 || displayMetrics.find({reinterpret_cast<uintptr_t>(look), 8192}) != displayMetrics.end())
            displayMetrics[{reinterpret_cast<uintptr_t>(look), 8192}] =
                {"selector", recordedSource, std::string(painted), required, width, x,
                 !outputDepth && enabled.load(), outputDepth != 0};
    }
    recordHelpText(outputDepth ? "choice-paint-output" : cascade ? "cascade-paint" : system ?
                   scope == SelectorScope::factory ? "choice-paint-factory" : "choice-paint-system" : "choice-paint-custom",
                    recordedSource, replace ? std::string_view(*translation) : value);
    if (!replace) { originalCachedText(look, renderer, source, x, y, width); return; }
    alignas(8) Byte temporary[16]{};
    constructString(temporary);
    assignUtf8(temporary, translation->c_str(), static_cast<int64_t>(translation->size()), -1);
    originalCachedText(look, renderer, temporary, x, y, width);
    destroyString(temporary);
}
std::string_view nativeClass(void* object) {
    if (!object) return {};
    void** table{};
    if (!ReadProcessMemory(GetCurrentProcess(), object, &table, sizeof(table), nullptr) ||
        !image.contains(table - 1, sizeof(void*) * 2)) return {};
    auto col = read<Byte*>(table - 1);
    if (!image.contains(col, 24) || read<uint32_t>(col) != 1 ||
        image.base + read<uint32_t>(col + 20) != col || read<uint32_t>(col + 4) != 0) return {};
    auto descriptor = image.base + read<uint32_t>(col + 12);
    if (!image.contains(descriptor, 17)) return {};
    const auto name = reinterpret_cast<const char*>(descriptor + 16);
    for (size_t size = 0; size < 512 && image.contains(name + size, 1); ++size)
        if (!name[size]) return std::string_view(name, size);
    return {};
}
void __fastcall drawNodeCaption(void* view, void* renderer, float x, float y) {
    const auto previous = nodeCaptionSubject;
    nodeCaptionSubject = nullptr;
    if (!outputDepth && !(read<Byte>(static_cast<Byte*>(view) + 0x70) & 8)) {
        // The structural owner signature proves the embedded UI_Value and
        // OPUI_OpInfo relationship. Also require the live self-pointer, exact
        // OpInfo vtable and duplicated node pointer; unrelated floaters fail shut.
        auto binding = read<Byte*>(static_cast<Byte*>(view) + 0x80);
        alignas(8) Byte owner[0x4c0]{};
        if (binding && ReadProcessMemory(GetCurrentProcess(), binding, owner, sizeof(owner), nullptr) &&
            read<void**>(owner + 0x190) == nodeInfoTable && read<void*>(owner + 0x2a8) == view &&
            read<Byte*>(owner + 0x258) == read<Byte*>(owner + 0x4b8))
            nodeCaptionSubject = read<Byte*>(owner + 0x258);
    }
    originalNodeCaptionDraw(view, renderer, x, y);
    nodeCaptionSubject = previous;
}
void __fastcall drawNodeCaptionString(void* font, void* renderer, void* source) {
    const auto value = text(source);
    std::string display(value);
    if (nodeCaptionSubject && !outputDepth && enabled.load()) {
        const auto item = nodeDictionary.find(nativeClass(nodeCaptionSubject));
        if (item != nodeDictionary.end()) {
            const auto path = text(nativeNodePath(nodeCaptionSubject + 0x508, nodeCaptionSubject));
            const auto slash = path.find_last_of('/');
            if (slash != std::string_view::npos && path.substr(slash + 1) == value) {
                const NodeAlias* chosen = item->second.size() == 1 ? &item->second.front() : nullptr;
                for (const auto& candidate : item->second) {
                    const auto rest = value.substr(std::min(value.size(), candidate.prefix.size()));
                    if (value.substr(0, candidate.prefix.size()) == candidate.prefix && !rest.empty() &&
                        rest.find_first_not_of("0123456789") == std::string_view::npos)
                        chosen = &candidate;
                }
                // A renamed node whose C++ class implements several different
                // operator types cannot be identified by its original prefix.
                // Preserve its name instead of guessing the wrong type.
                if (!chosen) { originalNodeCaptionString(font, renderer, source); return; }
                const auto& alias = *chosen;
                const auto suffix = value.substr(std::min(value.size(), alias.prefix.size()));
                const bool standard = value.substr(0, alias.prefix.size()) == alias.prefix && !suffix.empty() &&
                    suffix.find_first_not_of("0123456789") == std::string_view::npos;
                display = standard ? alias.display + std::string(suffix) : alias.display + " · " + std::string(value);
            }
        }
    }
    recordHelpText(outputDepth ? "node-caption-output" : nodeCaptionSubject ? "node-caption" : "floater-caption",
                   value, display);
    if (nodeCaptionSubject && !outputDepth)
        font = displayFont(font, "node-caption-font");
    if (display == value) { originalNodeCaptionString(font, renderer, source); return; }
    alignas(8) Byte temporary[16]{};
    constructString(temporary);
    assignUtf8(temporary, display.c_str(), static_cast<int64_t>(display.size()), -1);
    originalNodeCaptionString(font, renderer, temporary);
    destroyString(temporary);
}
void __fastcall drawNodeViewer(void* view, void* renderer, float x, float y) {
    const auto previous = nodeIconSubject;
    nodeIconSubject = nullptr;
    // The locator's draw signature verifies its tile binding at +0x100.
    // Every accepted tile vtable shares the separately verified +0x4a8
    // node-access method. Read live objects only; no pointer cache survives paint.
    auto tile = read<Byte*>(static_cast<Byte*>(view) + 0x100);
    alignas(8) Byte owner[0x4b0]{};
    if (!outputDepth && tile && ReadProcessMemory(GetCurrentProcess(), tile, owner, sizeof(owner), nullptr) &&
        nodeTileTables.find(read<void**>(owner)) != nodeTileTables.end())
        nodeIconSubject = read<Byte*>(owner + 0x4a8);
    originalNodeViewerDraw(view, renderer, x, y);
    nodeIconSubject = previous;
}
void* __fastcall translatedNodeIcon(void* look, void* output) {
    auto result = original(look, output);
    const auto value = text(result);
    std::string display(value);
    if (nodeIconSubject && !outputDepth && enabled.load()) {
        const auto type = nodeIconDictionary.find(nativeClass(nodeIconSubject));
        if (type != nodeIconDictionary.end()) {
            const auto icon = type->second.find(value);
            if (icon != type->second.end()) display = icon->second;
        }
    }
    recordHelpText(outputDepth ? "node-icon-output" : nodeIconSubject ? "node-icon" : "unbound-icon",
                   value, display);
    // This getter returns a native temporary; assignment detaches shared backing.
    // The look's abbreviation and the operator's model remain untouched.
    if (display != value) assignUtf8(result, display.c_str(), static_cast<int64_t>(display.size()), -1);
    return result;
}
_Ret_writes_bytes_maybenull_(30) Byte* allocateRelay(Byte* call, void* target) {
    SYSTEM_INFO system{};
    GetSystemInfo(&system);
    const uintptr_t step = system.dwAllocationGranularity;
    if (!step || (step & (step - 1))) return nullptr;
    constexpr size_t relayBytes = 30; // Entry trampoline: 16-byte prologue + 14-byte jump.
    const uintptr_t center = reinterpret_cast<uintptr_t>(call) & ~(step - 1);
    // A relative CALL must reach its relay within signed 32-bit displacement.
    // Allocate a private page near the host; never overwrite a code cave.
    for (uintptr_t distance = step; distance < 0x70000000; distance += step) {
        for (const auto address : {center + distance, center > distance ? center - distance : uintptr_t{0}}) {
            if (!address) continue;
            MEMORY_BASIC_INFORMATION region{};
            if (!VirtualQuery(reinterpret_cast<void*>(address), &region, sizeof(region)) ||
                region.State != MEM_FREE || region.RegionSize < relayBytes) continue;
            auto relay = static_cast<Byte*>(VirtualAlloc(reinterpret_cast<void*>(address), relayBytes,
                                                         MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE));
            if (!relay) continue;
            // JMP [RIP+0], followed by the 64-bit destination; preserves registers.
            const Byte jump[] = {0xff, 0x25, 0, 0, 0, 0};
            std::memcpy(relay, jump, sizeof(jump));
            std::memcpy(relay + sizeof(jump), &target, sizeof(target));
            DWORD previous = 0;
            if (VirtualProtect(relay, relayBytes, PAGE_EXECUTE_READ, &previous)) {
                FlushInstructionCache(GetCurrentProcess(), relay, 14);
                return relay;
            }
            VirtualFree(relay, 0, MEM_RELEASE);
        }
    }
    return nullptr;
}
bool prepareParameterTextEntry(Byte* function, WideCallPatch& patch) {
    // UI_Label and the three verified parameter-label draw calls all resolve
    // to this exact UI_Text method. Require 16 whole, non-relative prologue
    // bytes before building the original-method trampoline.
    constexpr Byte prologue[] = {0x48,0x8b,0xc4,0x48,0x89,0x58,0x08,0x48,
                                0x89,0x70,0x10,0x48,0x89,0x78,0x18,0x55};
    if (reinterpret_cast<uintptr_t>(function) % 16 || !image.contains(function, 16) ||
        std::memcmp(function, prologue, 16) || !IsProcessorFeaturePresent(PF_COMPARE_EXCHANGE128)) return false;
    parameterTextTrampoline = allocateRelay(function, function + 16);
    if (!parameterTextTrampoline) return false;
    DWORD previous{}, ignored{};
    if (!VirtualProtect(parameterTextTrampoline, 30, PAGE_READWRITE, &previous)) return false;
    std::memmove(parameterTextTrampoline + 16, parameterTextTrampoline, 14);
    std::memcpy(parameterTextTrampoline, prologue, 16);
    if (!VirtualProtect(parameterTextTrampoline, 30, previous, &ignored)) return false;
    FlushInstructionCache(GetCurrentProcess(), parameterTextTrampoline, 30);
    patch.word = reinterpret_cast<volatile LONG64*>(function);
    std::memcpy(patch.original, function, 16);
    const Byte jump[] = {0xff,0x25,0,0,0,0};
    auto bytes = reinterpret_cast<Byte*>(patch.replacement);
    std::memcpy(bytes, jump, sizeof(jump));
    const auto target = reinterpret_cast<void*>(drawParameterText);
    std::memcpy(bytes + 6, &target, sizeof(target));
    bytes[14] = bytes[15] = 0x90;
    return true;
}
bool prepareCall(Byte* call, Byte* relay, CallPatch& patch) {
    if (!call || *call != 0xe8) return false;
    const auto displacement = reinterpret_cast<intptr_t>(relay) - reinterpret_cast<intptr_t>(call + 5);
    if (displacement < std::numeric_limits<int32_t>::min() || displacement > std::numeric_limits<int32_t>::max())
        return false;
    // Change only the displacement in one aligned atomic word. The opcode and
    // surrounding instructions are preserved, including across the CALL boundary.
    auto word = reinterpret_cast<Byte*>(reinterpret_cast<uintptr_t>(call + 1) & ~uintptr_t{7});
    const auto offset = static_cast<size_t>(call + 1 - word);
    if (offset + sizeof(int32_t) > sizeof(LONG64) || !image.contains(word, sizeof(LONG64))) return false;
    patch.word = reinterpret_cast<volatile LONG64*>(word);
    std::memcpy(&patch.original, word, sizeof(LONG64));
    patch.replacement = patch.original;
    const auto relative = static_cast<int32_t>(displacement);
    std::memcpy(reinterpret_cast<Byte*>(&patch.replacement) + offset, &relative, sizeof(relative));
    return true;
}
bool applyCall(const CallPatch& patch, bool install) {
    auto address = const_cast<LONG64*>(patch.word);
    DWORD previous = 0;
    if (!VirtualProtect(address, sizeof(LONG64), PAGE_EXECUTE_READWRITE, &previous)) return false;
    const auto expected = install ? patch.original : patch.replacement;
    const auto desired = install ? patch.replacement : patch.original;
    const auto prior = InterlockedCompareExchange64(patch.word, desired, expected);
    const bool changed = prior == expected || (!install && prior == desired);
    DWORD ignored = 0;
    const bool protectedAgain = VirtualProtect(address, sizeof(LONG64), previous, &ignored) != 0;
    FlushInstructionCache(GetCurrentProcess(), address, sizeof(LONG64));
    return changed && protectedAgain;
}
bool prepareWideCall(Byte* call, Byte* relay, size_t length, WideCallPatch& patch) {
    if (!call || (length != 5 && length != 6) ||
        (length == 5 && *call != 0xe8) || !IsProcessorFeaturePresent(PF_COMPARE_EXCHANGE128)) return false;
    const auto displacement = reinterpret_cast<intptr_t>(relay) - reinterpret_cast<intptr_t>(call + 5);
    if (displacement < std::numeric_limits<int32_t>::min() || displacement > std::numeric_limits<int32_t>::max()) return false;
    auto word = reinterpret_cast<Byte*>(reinterpret_cast<uintptr_t>(call) & ~uintptr_t{15});
    const auto offset = static_cast<size_t>(call - word);
    if (offset + length > 16 || !image.contains(word, 16)) return false;
    patch.word = reinterpret_cast<volatile LONG64*>(word);
    std::memcpy(patch.original, word, 16);
    std::memcpy(patch.replacement, word, 16);
    auto bytes = reinterpret_cast<Byte*>(patch.replacement) + offset;
    bytes[0] = 0xe8;
    const auto relative = static_cast<int32_t>(displacement);
    std::memcpy(bytes + 1, &relative, 4);
    if (length == 6) bytes[5] = 0x90;
    return true;
}
bool applyWideCall(const WideCallPatch& patch, bool install) {
    auto address = const_cast<LONG64*>(patch.word);
    DWORD previous = 0;
    if (!VirtualProtect(address, 16, PAGE_EXECUTE_READWRITE, &previous)) return false;
    alignas(16) LONG64 expected[2]{};
    const auto wanted = install ? patch.original : patch.replacement;
    const auto desired = install ? patch.replacement : patch.original;
    std::memcpy(expected, wanted, 16);
    const bool changed = InterlockedCompareExchange128(patch.word, desired[1], desired[0], expected) != 0 ||
                         (!install && !std::memcmp(expected, desired, 16));
    DWORD ignored = 0;
    const bool protectedAgain = VirtualProtect(address, 16, previous, &ignored) != 0;
    FlushInstructionCache(GetCurrentProcess(), address, 16);
    return changed && protectedAgain;
}
std::string normalizeLines(std::string_view source) {
    std::string result;
    result.reserve(source.size());
    for (size_t i = 0; i < source.size(); ++i) {
        if (source[i] != '\r') result.push_back(source[i]);
        else {
            result.push_back('\n');
            if (i + 1 < source.size() && source[i + 1] == '\n') ++i;
        }
    }
    return result;
}
std::string helpParagraphs(void* view) {
    std::string result;
    // The structurally verified record getter returns null out of range and
    // distinguishes an empty paragraph from the end of the paragraph array.
    for (int64_t index = 0; index <= 4096; ++index) {
        if (!nativeParagraphRecord(view, index)) return result;
        alignas(8) Byte paragraph[16]{};
        nativeParagraph(view, paragraph, index);
        if (index) result.push_back('\n');
        result.append(text(paragraph));
        destroyString(paragraph);
        if (result.size() > 16384) return {};
    }
    return {};
}
void __fastcall drawHelpText(void* view, void* renderer, float x, float y) {
    const bool systemHelp = isHelpView(view);
    OutputScope scope(!systemHelp);
    {
        std::string source;
        {
            std::lock_guard<std::mutex> guard(helpMutex);
            auto item = helpSources.find(view);
            if (item != helpSources.end()) source = item->second;
        }
        if (systemHelp && source.empty()) {
            source = helpParagraphs(view);
            if (!source.empty()) {
                std::lock_guard<std::mutex> guard(helpMutex);
                helpSources[view] = source;
            }
        }
        const auto translation = lookupDisplay(source);
        if (!source.empty() && !translation.empty()) {
            const auto& desired = systemHelp && !outputDepth && enabled.load() ? translation : source;
            const auto current = helpParagraphs(view);
            const bool rebuild = systemHelp ? current != normalizeLines(desired) : current == normalizeLines(translation);
            if (rebuild) {
                alignas(8) Byte temporary[16]{};
                constructString(temporary);
                assignUtf8(temporary, desired.c_str(), static_cast<int64_t>(desired.size()), -1);
                originalHelpText(view, temporary);
                destroyString(temporary);
            }
        }
        if (!systemHelp) {
            std::lock_guard<std::mutex> guard(helpMutex);
            helpSources.erase(view);
        }
    }
    originalHelpDraw(view, renderer, x, y);
    if (diagnostic) {
        // Inspect the native paragraph actually built for this painted view.
        // This getter constructs a new string; it never edits the paragraph.
        const auto value = helpParagraphs(view);
        recordHelpText(topOutputDepth ? "paint-output" : systemHelp ? "paint-system" : "paint-user", value, value);
    }
}
void* __fastcall deleteHelpText(void* view, unsigned flags) {
    {
        std::lock_guard<std::mutex> guard(helpMutex);
        helpSources.erase(view);
    }
    return originalHelpDelete(view, flags);
}
void* __fastcall deleteHelpToken(void* token, unsigned flags) {
    // The ref-counted secondary interface jumps directly to the native
    // destructor, bypassing its primary vtable slot. Validate the adjustment
    // and jump target before installing this separate boundary.
    {
        std::lock_guard<std::mutex> guard(helpMutex);
        helpSources.erase(static_cast<Byte*>(token) - 0x838);
    }
    return originalHelpTokenDelete(token, flags);
}
bool isSystemLabel(void* view) {
    auto node = read<Byte*>(static_cast<Byte*>(view) + 0x7f0);
    if (!node || read<int32_t>(node + 0x1f8c) != 0) return false;
    const auto path = text(nativeNodePath(node + 0x508, node));
    constexpr std::string_view prefix = "/ui/dialogs/";
    return path.size() > prefix.size() && path.substr(0, prefix.size()) == prefix;
}
std::string labelParagraph(void* view) {
    // An empty input field has no native string backing its variant. Its
    // paragraph getter requires a populated string variant.
    auto bytes = static_cast<Byte*>(view);
    if (read<int32_t>(bytes + 0x378) != 3 || !read<void*>(bytes + 0x358)) return {};
    alignas(8) Byte temporary[16]{};
    nativeLabelParagraph(view, temporary, 0);
    const auto result = std::string(text(temporary));
    destroyString(temporary);
    return result;
}
void rebuildLabel(void* view, const std::string& value) {
    alignas(8) Byte temporary[16]{};
    constructString(temporary);
    assignUtf8(temporary, value.c_str(), static_cast<int64_t>(value.size()), -1);
    // This setter copies into the view's private string variant. Never call
    // its edit/commit setter, which can notify the bound parameter.
    originalLabelText(view, temporary);
    destroyString(temporary);
}
void __fastcall translatedLabelText(void* view, void* source) {
    const bool system = isSystemLabel(view);
    const auto input = text(source);
    {
        std::lock_guard<std::mutex> guard(helpMutex);
        if (system) labelSources[view] = std::string(input);
        else labelSources.erase(view);
    }
    const bool allowed = system && !outputDepth && enabled.load(std::memory_order_relaxed);
    const auto translated = allowed ? lookupDisplay(input) : std::string{};
    const bool replace = !translated.empty();
    recordHelpText(topOutputDepth ? "label-output" : system ? "label-system" : "label-user", input,
                   replace ? std::string_view(translated) : input);
    if (replace) rebuildLabel(view, translated);
    else originalLabelText(view, source);
}
void __fastcall drawLabel(void* view, void* renderer, float x, float y) {
    const bool system = isSystemLabel(view);
    OutputScope scope(!system);
    std::string source;
    {
        std::lock_guard<std::mutex> guard(helpMutex);
        auto item = labelSources.find(view);
        if (item != labelSources.end()) source = item->second;
    }
    if (system && source.empty()) {
        source = labelParagraph(view);
        if (!source.empty()) {
            std::lock_guard<std::mutex> guard(helpMutex);
            labelSources[view] = source;
        }
    }
    if (!source.empty()) {
        const auto translated = lookupDisplay(source);
        const auto& desired = system && !outputDepth && enabled.load() && !translated.empty()
            ? translated : source;
        const auto current = labelParagraph(view);
        if (system && current != desired) rebuildLabel(view, desired);
        else if (!system && !translated.empty() && current == translated)
            rebuildLabel(view, source);
    }
    if (!system) {
        // A formerly locked label may become editable in the same view. Clear
        // its display cache without replacing a newly entered field value.
        std::lock_guard<std::mutex> guard(helpMutex);
        labelSources.erase(view);
        source.clear();
    }
    originalLabelDraw(view, renderer, x, y);
    if (diagnostic) {
        const auto actual = labelParagraph(view);
        recordHelpText(topOutputDepth ? "label-paint-output" : system ? "label-paint-system" : "label-paint-user",
                       source.empty() ? std::string_view(actual) : std::string_view(source), actual);
        if (system && !actual.empty()) {
            auto node = read<Byte*>(static_cast<Byte*>(view) + 0x7f0);
            alignas(8) Byte cache[24]{};
            constructString(cache + 8);
            const std::string path(text(nativeNodePath(cache, node)));
            destroyString(cache + 8);
            const auto key = std::make_tuple(path, source.empty() ? actual : source, actual,
                                             outputDepth != 0, enabled.load());
            std::lock_guard<std::mutex> guard(recordMutex);
            if (systemLabelPaint.size() < 8192 || systemLabelPaint.find(key) != systemLabelPaint.end())
                ++systemLabelPaint[key];
        }
    }
}
void* __fastcall deleteLabel(void* view, unsigned flags) {
    {
        std::lock_guard<std::mutex> guard(helpMutex);
        labelSources.erase(view);
    }
    return originalLabelDelete(view, flags);
}
void* __fastcall deleteLabelToken(void* token, unsigned flags) {
    {
        std::lock_guard<std::mutex> guard(helpMutex);
        labelSources.erase(static_cast<Byte*>(token) - 0x7e0);
    }
    return originalLabelTokenDelete(token, flags);
}
void __fastcall initializeHelpOwner(void* owner, void* context, unsigned char option) {
    // This owner can replace its view without running the view's scalar
    // destructor. Its verified initializer stores the current view at +0x30.
    const auto previous = read<void*>(static_cast<Byte*>(owner) + 0x30);
    originalHelpOwnerInit(owner, context, option);
    const auto current = read<void*>(static_cast<Byte*>(owner) + 0x30);
    if (previous != current) {
        std::lock_guard<std::mutex> guard(helpMutex);
        helpSources.erase(previous);
        labelSources.erase(previous);
    }
}
void* __fastcall deleteHelpOwner(void* owner, unsigned flags) {
    {
        std::lock_guard<std::mutex> guard(helpMutex);
        helpSources.erase(read<void*>(static_cast<Byte*>(owner) + 0x30));
        labelSources.erase(read<void*>(static_cast<Byte*>(owner) + 0x30));
    }
    return originalHelpOwnerDelete(owner, flags);
}
void __fastcall translatedHelpText(void* view, void* source) {
    // The exact TextView draw/layout signatures verify this owner field. The
    // source is read-only; construct a separate native string for the view's
    // paragraph builder, which takes its own copy. Fonts and DATs are untouched.
    const bool systemHelp = isHelpView(view);
    const auto input = text(source);
    {
        std::lock_guard<std::mutex> guard(helpMutex);
        if (systemHelp) helpSources[view] = std::string(input);
        else helpSources.erase(view);
    }
    const auto translated = lookupDisplay(input);
    const bool replace = systemHelp && !outputDepth && enabled.load() && !translated.empty();
    recordHelpText(topOutputDepth ? "output" : systemHelp ? "system" : "user", input,
                   replace ? std::string_view(translated) : input);
    if (!replace) { originalHelpText(view, source); return; }
    alignas(8) Byte temporary[16]{};
    constructString(temporary);
    assignUtf8(temporary, translated.c_str(), static_cast<int64_t>(translated.size()), -1);
    originalHelpText(view, temporary);
    destroyString(temporary);
}
bool patch(void** slot, void* expected, void* replacement) {
    DWORD protection;
    if (!VirtualProtect(slot, sizeof(void*), PAGE_READWRITE, &protection)) return false;
    auto prior = InterlockedCompareExchangePointer(slot, replacement, expected);
    DWORD ignored;
    const bool restored = VirtualProtect(slot, sizeof(void*), protection, &ignored) != 0;
    if (!restored && prior == expected) {
        InterlockedCompareExchangePointer(slot, expected, replacement);
        VirtualProtect(slot, sizeof(void*), protection, &ignored);
    }
    return prior == expected && restored;
}
void discardRelays() {
    for (auto pointer : {&toggleRelay, &choiceRelay, &nodeCaptionRelay, &tabMetricsRelay,
                         &tabFontRelay, &tooltipGetRelay, &tooltipEndRelay, &parameterTextTrampoline}) {
        if (*pointer) VirtualFree(*pointer, 0, MEM_RELEASE);
        *pointer = nullptr;
    }
}
bool rejectInstallation(const wchar_t* reason) {
    enabled = false;
    bool restored = true;
    for (auto prior = tooltipCalls.rbegin(); prior != tooltipCalls.rend(); ++prior)
        if (!applyWideCall(*prior, false)) restored = false;
    for (auto prior = toggleCalls.rbegin(); prior != toggleCalls.rend(); ++prior)
        if (!applyCall(*prior, false)) restored = false;
    for (auto prior = slots.rbegin(); prior != slots.rend(); ++prior)
        if (**prior != reinterpret_cast<void*>(original) &&
            !patch(*prior, reinterpret_cast<void*>(translatedText), reinterpret_cast<void*>(original))) restored = false;
    for (auto prior = boundaries.rbegin(); prior != boundaries.rend(); ++prior)
        if (*prior->slot != prior->original && !patch(prior->slot, prior->replacement, prior->original)) restored = false;
    failure = reason;
    if (restored) {
        tooltipCalls.clear(); toggleCalls.clear(); slots.clear(); boundaries.clear();
        original = nullptr;
        discardRelays();
    } else {
        // A failed rollback may leave a host callback referencing a relay.
        // Keep every target and original function alive, and refuse re-entry.
        initializationState = InitializationState::rollbackFailed;
        failure += L"; rollback incomplete, retained callback memory and disabled translation";
    }
    return false;
}
bool boundedResource(const std::filesystem::path& path, uintmax_t maximum) {
    std::error_code error;
    const auto size = std::filesystem::file_size(path, error);
    return !error && size && size <= maximum;
}
bool loadFactorySchemas(const std::filesystem::path& path) {
    if (!boundedResource(path, 16 * 1024 * 1024)) return false;
    std::ifstream input(path, std::ios::binary);
    std::string line;
    if (!std::getline(input, line) || line != "TDCH_FACTORY_UI_V1") return false;
    while (std::getline(input, line)) {
        if (line.empty() || line.size() > 131072 || line.size() % 2 || factorySchemas.size() >= 4096) return false;
        std::string schema;
        schema.reserve(line.size() / 2);
        for (size_t index = 0; index < line.size(); index += 2) {
            unsigned value = 0;
            for (size_t digit = index; digit < index + 2; ++digit) {
                const char ch = line[digit];
                if (!((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f'))) return false;
                value = value * 16 + static_cast<unsigned>(ch <= '9' ? ch - '0' : ch - 'a' + 10);
            }
            schema.push_back(static_cast<char>(value));
        }
        size_t offset = 0, fields = 0;
        std::string previousKey;
        while (offset < schema.size()) {
            size_t length = 0, digits = 0;
            while (offset < schema.size() && schema[offset] >= '0' && schema[offset] <= '9') {
                length = length * 10 + static_cast<size_t>(schema[offset++] - '0');
                if (++digits > 5 || length > 4096) return false;
            }
            if (!digits || offset == schema.size() || schema[offset++] != ':' || length > schema.size() - offset ||
                (!(fields % 2) && length > 1024) || fields >= 8192)
                return false;
            const auto field = schema.substr(offset, length);
            if (field.find('\0') != std::string::npos || (!length && !(fields % 2)) ||
                (length && !MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, field.c_str(),
                                               static_cast<int>(length), nullptr, 0))) return false;
            if (!(fields % 2)) {
                if (!previousKey.empty() && field <= previousKey) return false;
                previousKey = field;
            }
            ++fields;
            offset += length;
        }
        if (!fields || fields % 2 || !factorySchemas.emplace(std::move(schema)).second) return false;
    }
    return !input.bad() && !factorySchemas.empty();
}
bool loadDictionary(const wchar_t* path) {
    std::error_code error;
    const auto size = std::filesystem::file_size(path, error);
    if (error || !size || size > 16 * 1024 * 1024) return false;
    std::ifstream in{std::filesystem::path(path), std::ios::binary};
    if (!in) return false;
    // Read one byte beyond the validated snapshot size to reject growth or
    // truncation without allowing a changing file to allocate unbounded memory.
    std::string json(static_cast<size_t>(size) + 1, '\0');
    in.read(json.data(), static_cast<std::streamsize>(json.size()));
    if (in.bad() || in.gcount() != static_cast<std::streamsize>(size)) return false;
    json.resize(static_cast<size_t>(size));
    std::map<std::string, std::string, std::less<>> entries;
    if (in.bad() || !TDCHDictionary::Parse(json, entries)) return false;
    for (auto& entry : entries) {
        auto source = entry.first;
        auto target = std::move(entry.second);
        constexpr std::string_view palettePrefix = "@tdch-palette-v1:";
        const bool palette = source.compare(0, palettePrefix.size(), palettePrefix) == 0;
        if (palette) source.erase(0, palettePrefix.size());
        constexpr std::string_view factoryPrefix = "@tdch-factory-text-v1:";
        const bool factory = source.compare(0, factoryPrefix.size(), factoryPrefix) == 0;
        if (factory) source.erase(0, factoryPrefix.size());
        constexpr std::string_view operatorCaptionPrefix = "@tdch-op-caption-v1:";
        const bool operatorCaption = source.compare(0, operatorCaptionPrefix.size(), operatorCaptionPrefix) == 0;
        if (operatorCaption) source.erase(0, operatorCaptionPrefix.size());
        constexpr std::string_view builtinLabelPrefix = "@tdch-builtin-label-v1:";
        const bool builtinLabel = source.compare(0, builtinLabelPrefix.size(), builtinLabelPrefix) == 0;
        if (builtinLabel) source.erase(0, builtinLabelPrefix.size());
        constexpr std::string_view menuPrefix = "@tdch-menu-v1:";
        const bool menu = source.compare(0, menuPrefix.size(), menuPrefix) == 0;
        if (menu) source.erase(0, menuPrefix.size());
        constexpr std::string_view nodePrefix = "@tdch-node-v1:";
        const bool node = source.compare(0, nodePrefix.size(), nodePrefix) == 0;
        if (node) source.erase(0, nodePrefix.size());
        constexpr std::string_view iconPrefix = "@tdch-node-icon-v1:";
        const bool nodeIcon = source.compare(0, iconPrefix.size(), iconPrefix) == 0;
        if (nodeIcon) source.erase(0, iconPrefix.size());
        if (static_cast<int>(palette) + static_cast<int>(factory) + static_cast<int>(builtinLabel) +
            static_cast<int>(node) + static_cast<int>(nodeIcon) + static_cast<int>(operatorCaption) + static_cast<int>(menu) > 1) return false;
        if (source.empty() || source.compare(0, 6, "@tdch-") == 0) return false;
        if (builtinLabel || menu) {
            const auto separator = source.find('|');
            if (palette || factory || node || nodeIcon || separator == std::string::npos ||
                separator == 0 || separator > 128 || separator + 1 == source.size() ||
                source.find('|', separator + 1) != std::string::npos ||
                source.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789", 0) != separator ||
                (source.front() >= '0' && source.front() <= '9')) return false;
            if (!(menu ? menuDictionary : builtinLabelDictionary).emplace(source, std::move(target)).second) return false;
            if (builtinLabel) builtinLabelSources.emplace(source.substr(separator + 1));
        } else if (node || nodeIcon) {
            const auto separator = source.find('|');
            if (separator == std::string::npos || separator == 0 || separator + 1 == source.size() ||
                source.find('|', separator + 1) != std::string::npos ||
                (node && source[separator + 1] >= '0' && source[separator + 1] <= '9') ||
                source.substr(separator + 1).find_first_not_of(node ?
                    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789" :
                    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789+/-") != std::string::npos ||
                source.substr(0, separator).compare(0, 4, ".?AV") != 0 ||
                source.substr(0, separator).size() < 6 || source.substr(separator - 2, 2) != "@@")
                return false;
            if (nodeIcon) {
                if (!nodeIconDictionary[source.substr(0, separator)].emplace(source.substr(separator + 1), std::move(target)).second)
                    return false;
                continue;
            }
            auto& aliases = nodeDictionary[source.substr(0, separator)];
            const auto prefix = source.substr(separator + 1);
            if (std::any_of(aliases.begin(), aliases.end(), [&](const NodeAlias& alias) { return alias.prefix == prefix; }))
                return false;
            aliases.push_back({prefix, std::move(target)});
        } else if (!(palette ? paletteDictionary : factory ? factoryTextDictionary :
                     operatorCaption ? operatorCaptionDictionary : dictionary).emplace(std::move(source), std::move(target)).second)
            return false;
    }
    return !dictionary.empty() || !paletteDictionary.empty();
}
}

extern "C" __declspec(dllexport) const wchar_t* TDCH_Error() { return failure.c_str(); }
#if defined(TDCH_FONT_PIXEL_PROBE)
extern "C" __declspec(dllexport) int TDCH_DiagnosticFontPixels(int value) {
    if (!diagnostic || (value && !uiFontOverrideEnabled)) return 0;
    diagnosticFontPixels = value != 0;
    return 1;
}
#endif
extern "C" __declspec(dllexport) int TDCH_Initialize(const wchar_t* dictionaryPath, const wchar_t* profilePath) {
    std::lock_guard<std::mutex> initializationGuard(initializationMutex);
    if (initializationState == InitializationState::ready) return static_cast<int>(slots.size() + 1);
    if (initializationState == InitializationState::rollbackFailed) return 0;
    if (!dictionaryPath || !profilePath) { failure = L"Missing resource path"; return 0; }
    if (!image.read()) { failure = L"Unsupported host image"; return 0; }
    signatureCache.clear();
    codeGraphs.clear();
    resolutionAudit.clear();
    profileSignatureCount = 0;
    dictionary.clear();
    matchingCatalog.clear();
    templateCatalog.clear();
    displayCatalogGeneration.fetch_add(1);
    paletteDictionary.clear();
    nodeDictionary.clear();
    nodeIconDictionary.clear();
    nodeTileTables.clear();
    factorySchemas.clear();
    factoryTextDictionary.clear();
    operatorCaptionDictionary.clear();
    builtinLabelDictionary.clear();
    menuDictionary.clear();
    builtinLabelSources.clear();
    diagnostic = GetEnvironmentVariableW(L"TDCH_TEST_ROOT", nullptr, 0) != 0;
    wchar_t hostFontOverride[2]{};
    // A diagnostic host can explicitly exercise the original-font fallback.
    uiFontOverrideEnabled = !(diagnostic &&
        GetEnvironmentVariableW(L"TDCH_TEST_HOST_FONTS", hostFontOverride, 2) == 1 &&
        hostFontOverride[0] == L'1');
    if (!loadDictionary(dictionaryPath)) { failure = L"Invalid sp-translation-v1 JSON dictionary"; return 0; }
    for (const auto& pair : dictionary) {
        matchingCatalog.add(wide(pair.first), wide(pair.second));
        templateCatalog.add(wide(pair.first), wide(pair.second));
    }
    matchingCatalog.finalize();
    if (!loadFactorySchemas(std::filesystem::path(profilePath).parent_path() / "palette-ui-v1.templates")) {
        failure = L"Invalid factory parameter definitions"; return 0;
    }
    // Current resources have one complete interface contract. Older truncated
    // profiles and trailing fields are rejected instead of silently accepted.
    if (!boundedResource(profilePath, 256 * 1024)) { failure = L"Invalid native interface profile size"; return 0; }
    std::ifstream profileFile{std::filesystem::path(profilePath)};
    std::string profileText, profileLine, captionAnchorDefinition;
    size_t interfaceCount = 0;
    while (std::getline(profileFile, profileLine)) {
        if (!profileLine.empty() && profileLine.back() == '\r') profileLine.pop_back();
        const auto signature = pattern(profileLine);
        const bool automatic = TDInterfaces::structural(interfaceCount) && profileLine == "@derive-v1";
        if (++interfaceCount > TDInterfaces::count || profileLine.size() > 32768 ||
            (!automatic && (signature.size() < 32 || signature.front() < 0))) {
            failure = L"Native interface profile is incomplete or invalid"; return 0;
        }
        if (!automatic) ++profileSignatureCount;
        if (interfaceCount == 50) captionAnchorDefinition = profileLine;
        profileText += profileLine + '\n';
    }
    if (profileFile.bad() || interfaceCount != TDInterfaces::count) {
        failure = L"Native interface profile is incomplete or invalid"; return 0;
    }
    std::istringstream profile(profileText);
    indexTables();
    std::string getPattern, assignPattern, outputPattern;
    std::getline(profile, getPattern); std::getline(profile, assignPattern); std::getline(profile, outputPattern);
    auto getSig = pattern(getPattern), assignSig = pattern(assignPattern);
    auto getter = uniqueSignature(getSig), assigner = uniqueSignature(assignSig);
    if (!getter || !assigner) { failure = L"Native string ABI signature is unknown or ambiguous"; return 0; }
    auto constructor = directCall(getter + 0x25), destructor = directCall(getter + 0x83);
    if (!constructor || !destructor) { failure = L"Native temporary string lifetime is unknown"; return 0; }
    auto outputTables = tables(".?AVTOP_OpViewer@@", 0);
    auto outputSignature = pattern(outputPattern);
    auto outputCook = uniqueSignature(outputSignature);
    void** candidateCookSlot = nullptr;
    if (outputTables.size() == 1 && outputCook) {
        for (size_t i = 0; i < 1024 && image.contains(outputTables.front() + i, sizeof(void*)); ++i) {
            auto method = reinterpret_cast<Byte*>(outputTables.front()[i]);
            if (method < image.code.begin || method >= image.code.begin + image.code.size) break;
            if (method == outputCook) {
                if (candidateCookSlot) { candidateCookSlot = nullptr; break; }
                candidateCookSlot = outputTables.front() + i;
            }
        }
    }
    if (!candidateCookSlot) {
        failure = L"User output rendering boundary is unknown"; return 0;
    }
    std::string initPattern, measurePattern, layoutPattern, drawPattern, deletePattern, ownerDeletePattern;
    std::getline(profile, initPattern); std::getline(profile, measurePattern);
    std::getline(profile, layoutPattern); std::getline(profile, drawPattern); std::getline(profile, deletePattern);
    std::getline(profile, ownerDeletePattern);
    auto initSlot = uniqueMethodSlot(".?AVPAN_ParameterCustom@@", initPattern);
    auto measureSlot = uniqueMethodSlot(".?AVPAN_TextureFeel@@", measurePattern);
    auto layoutSlot = uniqueMethodSlot(".?AVPAN_TextureFeel@@", layoutPattern);
    auto drawSlot = uniqueMethodSlot(".?AVPAN_TextureFeel@@", drawPattern);
    auto deleteSlot = uniqueMethodSlot(".?AVPAN_TextureFeel@@", deletePattern);
    auto ownerDeleteSlot = uniqueMethodSlot(".?AVPAN_ParameterCustom@@", ownerDeletePattern);
    if (!initSlot || !measureSlot || !layoutSlot || !drawSlot || !deleteSlot || !ownerDeleteSlot) {
        failure = L"User panel display boundary is unknown"; return 0;
    }
    std::string pathPattern, tableDrawPattern, tableInitPattern, tableOwnerPattern, tableLayoutPattern;
    std::getline(profile, pathPattern); std::getline(profile, tableDrawPattern);
    std::getline(profile, tableInitPattern); std::getline(profile, tableOwnerPattern);
    std::getline(profile, tableLayoutPattern);
    auto cellSlot = uniqueMethodSlot(".?AVpanCellLook@@", getPattern);
    auto pathFunction = uniqueSignature(pattern(pathPattern));
    auto tableDrawSlot = uniqueMethodSlot(".?AVPAN_TableFeel@@", tableDrawPattern);
    auto tableInitSlot = uniqueMethodSlot(".?AVPAN_Table@@", tableInitPattern);
    auto tableOwnerSlot = uniqueMethodSlot(".?AVOBJ_Table@@", tableOwnerPattern);
    auto tableMeasureSlot = uniqueMethodSlot(".?AVPAN_TableFeel@@", measurePattern);
    auto tableLayoutSlot = feelOverride(".?AVPAN_TableFeel@@", layoutSlot);
    if (!cellSlot || !pathFunction || !tableDrawSlot || !tableInitSlot || !tableOwnerSlot || !tableMeasureSlot || !tableLayoutSlot) {
        failure = L"System table display boundary is unknown"; return 0;
    }
    if (!interfaceAssertion(tableLayoutPattern, *tableLayoutSlot)) { failure = L"System table layout assertion failed"; return 0; }
    resolutionAudit["derived-table-layout"] = static_cast<Byte*>(*tableLayoutSlot) - image.base;
    std::string helpSourcePattern, helpDrawPattern, helpLayoutPattern, paragraphPattern, helpDeletePattern;
    std::getline(profile, helpSourcePattern); std::getline(profile, helpDrawPattern);
    std::getline(profile, helpLayoutPattern);
    std::getline(profile, paragraphPattern);
    std::getline(profile, helpDeletePattern);
    constexpr const char* helpType = ".?AV?$TextView@VUI_TextMultiSlugView@@@@";
    auto helpSourceSlot = uniqueMethodSlot(helpType, helpSourcePattern);
    auto helpDrawSlot = uniqueMethodSlot(helpType, helpDrawPattern);
    auto helpLayoutSlot = uniqueMethodSlot(helpType, helpLayoutPattern);
    auto paragraphSlot = uniqueMethodSlot(helpType, paragraphPattern);
    auto helpDeleteSlot = uniqueMethodSlot(helpType, helpDeletePattern);
    if (!helpSourceSlot || !helpDrawSlot || !helpLayoutSlot || !paragraphSlot || !helpDeleteSlot) {
        failure = L"System help text display boundary is unknown"; return 0;
    }
    std::string helpOwnerInitPattern, helpOwnerDeletePattern;
    std::getline(profile, helpOwnerInitPattern); std::getline(profile, helpOwnerDeletePattern);
    auto helpOwnerInitSlot = uniqueMethodSlot(".?AVPAN_TextCustom@@", helpOwnerInitPattern);
    auto helpOwnerDeleteSlot = uniqueMethodSlot(".?AVPAN_TextCustom@@", helpOwnerDeletePattern);
    auto helpTokens = tables(helpType, 2, 0x838);
    void** helpTokenDeleteSlot = nullptr;
    if (helpTokens.size() == 1) {
        const auto thunk = reinterpret_cast<Byte*>(helpTokens.front()[0]);
        constexpr Byte adjustment[] = {0x48, 0x81, 0xe9, 0x38, 0x08, 0x00, 0x00};
        if (image.contains(thunk, 12) && !std::memcmp(thunk, adjustment, sizeof(adjustment)) &&
            thunk[7] == 0xe9 && thunk + 12 + read<int32_t>(thunk + 8) == *helpDeleteSlot)
            helpTokenDeleteSlot = helpTokens.front();
    }
    if (!helpOwnerInitSlot || !helpOwnerDeleteSlot || !helpTokenDeleteSlot) {
        failure = L"System help view lifecycle is unknown"; return 0;
    }
    std::string labelSourcePattern, labelDrawPattern, labelParagraphPattern, labelDeletePattern, labelEditPattern;
    std::getline(profile, labelSourcePattern); std::getline(profile, labelDrawPattern);
    std::getline(profile, labelParagraphPattern); std::getline(profile, labelDeletePattern);
    std::getline(profile, labelEditPattern);
    constexpr const char* labelType = ".?AV?$TextView@VUI_InputFieldSlugView@@@@";
    auto labelSourceSlot = uniqueMethodSlot(labelType, labelSourcePattern);
    auto labelDrawSlot = uniqueMethodSlot(labelType, labelDrawPattern);
    auto labelParagraphSlot = uniqueMethodSlot(labelType, labelParagraphPattern);
    auto labelDeleteSlot = uniqueMethodSlot(labelType, labelDeletePattern);
    auto labelEditConfig = uniqueSignature(pattern(labelEditPattern));
    if (!labelSourceSlot || !labelDrawSlot || !labelParagraphSlot || !labelDeleteSlot || !labelEditConfig) {
        failure = L"System read-only label display boundary is unknown"; return 0;
    }
    auto labelTokens = tables(labelType, 2, 0x7e0);
    void** labelTokenDeleteSlot = nullptr;
    if (labelTokens.size() == 1) {
        const auto thunk = reinterpret_cast<Byte*>(labelTokens.front()[0]);
        constexpr Byte adjustment[] = {0x48, 0x81, 0xe9, 0xe0, 0x07, 0x00, 0x00};
        if (image.contains(thunk, 12) && !std::memcmp(thunk, adjustment, sizeof(adjustment)) &&
            thunk[7] == 0xe9 && thunk + 12 + read<int32_t>(thunk + 8) == *labelDeleteSlot)
            labelTokenDeleteSlot = labelTokens.front();
    }
    if (!labelTokenDeleteSlot) { failure = L"System label view lifecycle is unknown"; return 0; }
    std::string togglePattern, asciiDrawPattern, utf8DrawPattern;
    std::getline(profile, togglePattern); std::getline(profile, asciiDrawPattern);
    std::getline(profile, utf8DrawPattern);
    auto toggleSlot = uniqueMethodSlot(".?AVUI_ParmToggleThumbLook@@", togglePattern);
    auto utf8Draw = uniqueSignature(pattern(utf8DrawPattern));
    auto toggleDraw = toggleSlot ? static_cast<Byte*>(*toggleSlot) : nullptr;
    const auto offCall = literalCall(toggleDraw, "Off"), onCall = literalCall(toggleDraw, "On");
    auto asciiDraw = offCall ? const_cast<Byte*>(offCall->relativeTarget()) : nullptr;
    auto toggleOffCall = offCall ? const_cast<Byte*>(offCall->address) : nullptr;
    auto toggleOnCall = onCall ? const_cast<Byte*>(onCall->address) : nullptr;
    if (!toggleDraw || !asciiDraw || !utf8Draw || !onCall || onCall->relativeTarget() != asciiDraw ||
        !callTo(asciiDraw, utf8Draw, "ascii-to-utf8") ||
        (asciiDrawPattern != "@derive-v1" && !matches(asciiDraw, pattern(asciiDrawPattern)))) {
        failure = L"Built-in toggle text rendering boundary is unknown"; return 0;
    }
    resolutionAudit["toggle-off-call"] = toggleOffCall - image.base;
    resolutionAudit["toggle-on-call"] = toggleOnCall - image.base;
    std::string choiceDrawPattern, choiceBindingPattern, choiceVectorPattern, choiceTypePattern;
    std::string choiceListPattern, cachedTextPattern, choiceRenderPattern;
    std::getline(profile, choiceDrawPattern); std::getline(profile, choiceBindingPattern);
    std::getline(profile, choiceVectorPattern); std::getline(profile, choiceTypePattern);
    std::getline(profile, choiceListPattern); std::getline(profile, cachedTextPattern);
    std::getline(profile, choiceRenderPattern);
    auto captionDrawAnchor = uniqueMethodSlot(".?AVUI_FloaterInputField@@", captionAnchorDefinition);
    auto choiceDrawSlot = feelOverride(".?AVPSI2_CallbackMenu@@", captionDrawAnchor, ".?AVUI_FloaterInputField@@");
    auto choiceBindingSlot = memberMethod(".?AVPSI2_CallbackMenu@@", {{0x2e8, 0x1c}, {0x320, 0xd0}, {0x320, 0xd8}});
    auto choiceVectorSlot = uniqueMethodSlot(".?AVPSI2_Vector@@", choiceVectorPattern);
    auto choiceTypeSlot = uniqueMethodSlot(".?AVPSI2_DialogPRM@@", choiceTypePattern);
    auto choiceListSlot = uniqueMethodSlot(".?AVPSI2_DialogPRM@@", choiceListPattern);
    auto cachedText = uniqueSignature(pattern(cachedTextPattern));
    auto choiceRender = uniqueSignature(pattern(choiceRenderPattern));
    auto choiceRenderCall = const_cast<Byte*>(codeGraph(cachedText).forwardedCallTo(choiceRender, ZYDIS_REGISTER_R8));
    if (choiceRenderCall) resolutionAudit["choice-render-call"] = choiceRenderCall - image.base;
    const auto vectorTables = tables(".?AVPSI2_Vector@@", 26);
    const auto dialogTables = tables(".?AVPSI2_DialogPRM@@", 40);
    const auto selectorTables = tables(".?AVUI_SelectorLook@@", 26);
    if (!choiceDrawSlot || !choiceBindingSlot || !choiceVectorSlot || !choiceTypeSlot || !choiceListSlot ||
        !cachedText || !choiceRender || !choiceRenderCall ||
        !interfaceAssertion(choiceDrawPattern, *choiceDrawSlot) || !interfaceAssertion(choiceBindingPattern, *choiceBindingSlot) ||
        vectorTables.size() != 1 || dialogTables.size() != 1 || selectorTables.size() != 1 ||
        slotFor(vectorTables.front(), *choiceVectorSlot) != choiceVectorSlot || slotFor(dialogTables.front(), *choiceTypeSlot) != choiceTypeSlot ||
        slotFor(dialogTables.front(), *choiceListSlot) != choiceListSlot || !slotFor(selectorTables.front(), getter)) {
        failure = L"Built-in parameter choice rendering boundary is unknown"; return 0;
    }
    resolutionAudit["derived-choice-draw"] = static_cast<Byte*>(*choiceDrawSlot) - image.base;
    resolutionAudit["derived-choice-binding"] = static_cast<Byte*>(*choiceBindingSlot) - image.base;
    std::string captionPattern, windowOwnerPattern;
    std::getline(profile, captionPattern); std::getline(profile, windowOwnerPattern);
    auto captionFunction = uniqueSignature(pattern(captionPattern));
    auto windowOwner = uniqueSignature(pattern(windowOwnerPattern));
    const auto captionTables = tables(".?AVobjWindow@@", 39, 0xf0);
    const auto nodeTables = tables(".?AVOBJ_Window@@", 0);
    const auto windowTables = tables(".?AVobjWindow@@", 145);
    // The constructor stores OBJ_Window at objWindow+0xae0, equal to the
    // GX_NTWindow context+0x9f0. Check both vtable references and the store.
    constexpr Byte ownerStore[] = {0x48, 0x89, 0xb7, 0xe0, 0x0a, 0x00, 0x00};
    constexpr Byte titleStore[] = {0x48, 0x81, 0xc1, 0xf8, 0x02, 0x00, 0x00};
    constexpr Byte hwndRead[] = {0x48, 0x8b, 0x8d, 0xc0, 0x03, 0x00, 0x00};
    auto ownerTableReference = windowOwner ? windowOwner + 0x4e : nullptr;
    auto captionTableReference = windowOwner ? windowOwner + 0x71 : nullptr;
    if (!captionFunction || !windowOwner || captionTables.size() != 1 || nodeTables.size() != 1 ||
        windowTables.size() != 1 || !slotFor(captionTables.front(), captionFunction) ||
        !image.contains(windowOwner + 0x8f, sizeof(ownerStore)) ||
        std::memcmp(windowOwner + 0x8f, ownerStore, sizeof(ownerStore)) ||
        ownerTableReference + 7 + read<int32_t>(ownerTableReference + 3) != reinterpret_cast<Byte*>(windowTables.front()) ||
        captionTableReference + 7 + read<int32_t>(captionTableReference + 3) != reinterpret_cast<Byte*>(captionTables.front()) ||
        std::memcmp(captionFunction + 0x1f, titleStore, sizeof(titleStore)) ||
        std::memcmp(captionFunction + 0xd9, hwndRead, sizeof(hwndRead))) {
        failure = L"System native window caption boundary is unknown"; return 0;
    }
    std::string paragraphRecordPattern;
    std::getline(profile, paragraphRecordPattern);
    // Const and mutable record getters share machine code at slots 166/167.
    // The verified string getter at 170 explicitly calls 166, so validate that
    // exact relationship rather than treating the two aliases as ambiguity.
    const auto helpTables = tables(helpType, 0);
    if (diagnostic) {
        const auto paragraphGraph = TDCode::entryCall(static_cast<Byte*>(*paragraphSlot), 64);
        resolutionAudit["paragraph-graph-complete"] = paragraphGraph.complete;
        resolutionAudit["paragraph-table-count"] = helpTables.size();
        resolutionAudit["paragraph-dispatch-index-plus-one"] = paragraphGraph.incomingVirtualSlot() + 1;
    }
    auto paragraphRecordSlot = helpTables.size() == 1 ? virtualTarget(helpTables.front(), static_cast<Byte*>(*paragraphSlot)) : nullptr;
    const auto paragraphRecordSignature = pattern(paragraphRecordPattern);
    if (!paragraphRecordSlot ||
        (paragraphRecordPattern != "@derive-v1" && !matches(static_cast<Byte*>(*paragraphRecordSlot), paragraphRecordSignature))) {
        failure = L"System multiline paragraph boundary is unknown"; return 0;
    }
    resolutionAudit["paragraph-record-slot"] = static_cast<uint64_t>(paragraphRecordSlot - helpTables.front());
    std::string tooltipShowPattern, tooltipPrimaryPattern, tooltipSecondaryPattern, tooltipEndPattern, parameterHelpPattern;
    std::string vectorHelpPattern;
    std::getline(profile, tooltipShowPattern); std::getline(profile, tooltipPrimaryPattern);
    std::getline(profile, tooltipSecondaryPattern); std::getline(profile, tooltipEndPattern);
    std::getline(profile, parameterHelpPattern);
    std::getline(profile, vectorHelpPattern);
    auto tooltipShow = uniqueSignature(pattern(tooltipShowPattern));
    auto tooltipPrimary = uniqueSignature(pattern(tooltipPrimaryPattern));
    auto tooltipSecondary = uniqueSignature(pattern(tooltipSecondaryPattern));
    auto tooltipEnd = uniqueSignature(pattern(tooltipEndPattern));
    auto parameterHelpSlot = uniqueMethodSlot(".?AVSI_ParmLabel@@", parameterHelpPattern);
    auto vectorHelpSlot = uniqueMethodSlot(".?AVPSI2_Vector@@", vectorHelpPattern);
    const auto parameterLabels = tables(".?AVSI_ParmLabel@@", 138);
    const auto labelLooks = tables(".?AVUI_Label@@", 26);
    auto sameTooltipFunction = [&](Byte* address) {
        DWORD64 moduleBase = 0;
        auto entry = address ? RtlLookupFunctionEntry(reinterpret_cast<DWORD64>(address), &moduleBase, nullptr) : nullptr;
        return entry && moduleBase == reinterpret_cast<DWORD64>(image.base) &&
            image.base + entry->BeginAddress == tooltipShow;
    };
    auto dataPointer = [&](Byte* instruction, size_t size, const std::vector<Byte>& opcode) -> void** {
        if (!instruction || std::memcmp(instruction, opcode.data(), opcode.size())) return nullptr;
        auto target = instruction + size + read<int32_t>(instruction + 3);
        if (target < image.data.begin || target + sizeof(void*) > image.data.begin + image.data.size ||
            reinterpret_cast<uintptr_t>(target) % alignof(void*)) return nullptr;
        return reinterpret_cast<void**>(target);
    };
    auto primaryTooltipPointer = tooltipPrimary ? dataPointer(tooltipPrimary + 0x13, 8, {0x48, 0x83, 0x3d}) : nullptr;
    auto secondaryTooltipPointer = dataPointer(tooltipSecondary, 7, {0x48, 0x8b, 0x3d});
    auto tooltipOwnerPointer = tooltipEnd ? dataPointer(tooltipEnd + 0xf, 7, {0x4c, 0x89, 0x35}) : nullptr;
    constexpr Byte tooltipGetCall[] = {0xff, 0x90, 0x18, 0x04, 0x00, 0x00};
    constexpr Byte parameterHelpBinding[] = {0x48, 0x8b, 0x89, 0x00, 0x01, 0x00, 0x00};
    if (!tooltipShow || !sameTooltipFunction(tooltipPrimary) || !sameTooltipFunction(tooltipSecondary) ||
        !sameTooltipFunction(tooltipEnd) || !primaryTooltipPointer || !secondaryTooltipPointer || !tooltipOwnerPointer ||
        primaryTooltipPointer == secondaryTooltipPointer || primaryTooltipPointer == tooltipOwnerPointer ||
        secondaryTooltipPointer == tooltipOwnerPointer || parameterLabels.size() != 1 || labelLooks.size() != 1 ||
        parameterHelpSlot != parameterLabels.front() + 131 || vectorHelpSlot != vectorTables.front() + 20 ||
        !slotFor(labelLooks.front(), getter) ||
        std::memcmp(tooltipShow + 0x74, tooltipGetCall, sizeof(tooltipGetCall)) ||
        !parameterHelpSlot || std::memcmp(*parameterHelpSlot, parameterHelpBinding, sizeof(parameterHelpBinding)) ||
        directCall(tooltipEnd + 0x3f) != destructor || directCall(tooltipEnd + 0x49) != destructor) {
        failure = L"Native parameter tooltip display boundary is unknown"; return 0;
    }
    std::string panelHelpUpdatePattern, panelHelpNotifyPattern, panelHelpDeletePattern;
    std::getline(profile, panelHelpUpdatePattern); std::getline(profile, panelHelpNotifyPattern);
    std::getline(profile, panelHelpDeletePattern);
    auto panelHelpUpdateSlot = uniqueMethodSlot(".?AVPAN_Help@@", panelHelpUpdatePattern);
    auto panelHelpNotifySlot = uniqueMethodSlot(".?AVPAN_Help@@", panelHelpNotifyPattern);
    auto panelHelpDeleteSlot = uniqueMethodSlot(".?AVPAN_Help@@", panelHelpDeletePattern);
    const auto panelHelpTables = tables(".?AVPAN_Help@@", 35);
    constexpr Byte panelHelpNodeRead[] = {0x48, 0x8b, 0x79, 0x18};
    constexpr Byte panelHelpWidgetRead[] = {0x4d, 0x8b, 0xae, 0xf8, 0x01, 0x00, 0x00};
    constexpr Byte panelHelpNotifyRead[] = {0x48, 0x8b, 0x89, 0xf8, 0x01, 0x00, 0x00};
    auto panelHelpUpdateFunction = panelHelpUpdateSlot ? static_cast<Byte*>(*panelHelpUpdateSlot) : nullptr;
    auto panelHelpNotifyFunction = panelHelpNotifySlot ? static_cast<Byte*>(*panelHelpNotifySlot) : nullptr;
    if (panelHelpTables.size() != 1 || !panelHelpUpdateSlot || !panelHelpNotifySlot || !panelHelpDeleteSlot ||
        panelHelpUpdateSlot != panelHelpTables.front() + 30 ||
        panelHelpNotifySlot != panelHelpTables.front() + 29 || panelHelpDeleteSlot != panelHelpTables.front() ||
        !image.contains(panelHelpUpdateFunction, 0x113) || !image.contains(panelHelpNotifyFunction, 32) ||
        std::memcmp(panelHelpUpdateFunction + 0x2e, panelHelpNodeRead, sizeof(panelHelpNodeRead)) ||
        std::memcmp(panelHelpUpdateFunction + 0xfa, panelHelpWidgetRead, sizeof(panelHelpWidgetRead)) ||
        std::memcmp(panelHelpNotifyFunction + 0xa, panelHelpNotifyRead, sizeof(panelHelpNotifyRead)) ||
        panelHelpNotifyFunction[0x18] != 0xe9 ||
        panelHelpNotifyFunction + 0x1d + read<int32_t>(panelHelpNotifyFunction + 0x19) != tooltipShow) {
        failure = L"Native panel help source boundary is unknown"; return 0;
    }
    std::string panelTooltipBindingPattern;
    std::getline(profile, panelTooltipBindingPattern);
    const auto panelTooltipBinding = panelTooltipBindingFrom(panelTooltipBindingPattern);
    auto candidatePanelTooltipTable = panelTooltipBinding.table;
    if (!candidatePanelTooltipTable) {
        failure = L"Native panel tooltip display source is unknown"; return 0;
    }
    resolutionAudit["derived-panel-tooltip-table"] = reinterpret_cast<Byte*>(candidatePanelTooltipTable) - image.base;
    resolutionAudit["panel-tooltip-binding-method-count"] = panelTooltipBinding.methods;
    std::string nodeDrawPattern, nodeOwnerPattern, nodeInfoPattern, nodeStringPattern;
    std::getline(profile, nodeDrawPattern); std::getline(profile, nodeOwnerPattern);
    std::getline(profile, nodeInfoPattern); std::getline(profile, nodeStringPattern);
    auto nodeDrawSlot = uniqueMethodSlot(".?AVUI_FloaterInputField@@", nodeDrawPattern);
    auto nodeOwner = uniqueSignature(pattern(nodeOwnerPattern));
    auto nodeInfoSlot = uniqueMethodSlot(".?AVOPUI_OpInfo@@", nodeInfoPattern);
    auto nodeString = uniqueSignature(pattern(nodeStringPattern));
    auto nodeStringCall = callTo(nodeDrawSlot ? static_cast<Byte*>(*nodeDrawSlot) : nullptr, nodeString, "node-string-call");
    const auto infoTables = tables(".?AVOPUI_OpInfo@@", 26);
    constexpr Byte bindingMember[] = {0x49, 0x8d, 0xaf, 0x30, 0x10, 0x00, 0x00};
    constexpr Byte infoMember[] = {0x49, 0x8d, 0x8f, 0xc0, 0x11, 0x00, 0x00};
    if (!nodeDrawSlot || !nodeOwner || !nodeInfoSlot || !nodeString || infoTables.size() != 1 ||
        slotFor(infoTables.front(), *nodeInfoSlot) != nodeInfoSlot ||
        !nodeStringCall ||
        std::memcmp(nodeOwner + 0x257, bindingMember, sizeof(bindingMember)) ||
        std::memcmp(nodeOwner + 0x2ac, infoMember, sizeof(infoMember))) {
        failure = L"Network node caption display boundary is unknown"; return 0;
    }
    std::string nodeViewerPattern, tileNodePattern;
    std::getline(profile, nodeViewerPattern); std::getline(profile, tileNodePattern);
    auto nodeViewerSlot = feelOverride(".?AVfuse_viewerLocator@@", captionDrawAnchor, ".?AVUI_FloaterInputField@@");
    auto tileNodeSlot = uniqueMethodSlot(".?AVFUSE_Tile@@", tileNodePattern);
    const auto iconTables = tables(".?AVOPUI_IconLook@@", 26);
    if (!nodeViewerSlot || !tileNodeSlot || iconTables.size() != 1 || !slotFor(iconTables.front(), getter) ||
        !interfaceAssertion(nodeViewerPattern, *nodeViewerSlot) || !TDCode::memberReads(codeGraph(static_cast<Byte*>(*nodeViewerSlot))).has({0x100})) {
        failure = L"Network node icon display boundary is unknown"; return 0;
    }
    resolutionAudit["derived-node-viewer-draw"] = static_cast<Byte*>(*nodeViewerSlot) - image.base;
    for (const auto name : {"ObjTile", "TopTile", "ChopTile", "DatTile", "MatTile", "SopTile", "PopTile"}) {
        const auto tileTables = tables(std::string(".?AVFUSE_") + name + "@@", 0);
        if (tileTables.size() != 1 || !slotFor(tileTables.front(), *tileNodeSlot)) {
            failure = L"Network node tile binding is unknown"; return 0;
        }
        nodeTileTables.insert(tileTables.front());
    }
    std::string parameterLabelPattern, parameterKeyPattern, parameterTemplatePattern;
    std::getline(profile, parameterLabelPattern); std::getline(profile, parameterKeyPattern);
    std::getline(profile, parameterTemplatePattern);
    auto parameterLabelSlot = uniqueMethodSlot(".?AVPSI2_DialogPRM@@", parameterLabelPattern);
    auto parameterKeySlot = uniqueMethodSlot(".?AVPSI2_DialogPRM@@", parameterKeyPattern);
    auto parameterTemplateSlot = uniqueMethodSlot(".?AVPSI2_DialogPRM@@", parameterTemplatePattern);
    auto parameterOwnerDrawSlot = choiceDrawSlot && parameterLabels.size() == 1 ?
        calledSlot(static_cast<Byte*>(*choiceDrawSlot), parameterLabels.front()) : nullptr;
    if (!parameterLabelSlot || !parameterKeySlot || !parameterTemplateSlot ||
        slotFor(dialogTables.front(), *parameterLabelSlot) != parameterLabelSlot || slotFor(dialogTables.front(), *parameterKeySlot) != parameterKeySlot ||
        slotFor(dialogTables.front(), *parameterTemplateSlot) != parameterTemplateSlot || !parameterOwnerDrawSlot) {
        failure = L"Factory parameter definition boundary is unknown"; return 0;
    }
    std::string tabsLayoutPattern, tabsDrawPattern, tabsDeletePattern, shapeTextPattern, glyphWidthPattern;
    std::getline(profile, tabsLayoutPattern); std::getline(profile, tabsDrawPattern);
    std::getline(profile, tabsDeletePattern); std::getline(profile, shapeTextPattern); std::getline(profile, glyphWidthPattern);
    auto tabsLayoutSlot = uniqueMethodSlot(".?AVSI_SuperTabs@@", tabsLayoutPattern);
    auto tabsDrawSlot = uniqueMethodSlot(".?AVSI_SuperTabs@@", tabsDrawPattern);
    auto tabsDeleteSlot = uniqueMethodSlot(".?AVSI_SuperTabs@@", tabsDeletePattern);
    auto shapeText = uniqueSignature(pattern(shapeTextPattern));
    auto glyphWidth = uniqueSignature(pattern(glyphWidthPattern));
    auto tabShapeCall = callTo(tabsLayoutSlot ? static_cast<Byte*>(*tabsLayoutSlot) : nullptr, shapeText, "tab-shape-call");
    const auto tabsTables = tables(".?AVSI_SuperTabs@@", 140);
    const auto thumbTables = tables(".?AVUI_ParmToggleThumbLook@@", 25);
    constexpr Byte tabsLayoutBindingRead[] = {0x49, 0x8b, 0x8d, 0x80, 0x00, 0x00, 0x00};
    constexpr Byte tabsDrawBindingRead[] = {0x48, 0x8b, 0x8e, 0x80, 0x00, 0x00, 0x00};
    if (!tabsLayoutSlot || !tabsDrawSlot || !tabsDeleteSlot || !shapeText || !glyphWidth || tabsTables.size() != 1 || thumbTables.size() != 1 ||
        slotFor(tabsTables.front(), *tabsLayoutSlot) != tabsLayoutSlot || slotFor(tabsTables.front(), *tabsDrawSlot) != tabsDrawSlot ||
        slotFor(tabsTables.front(), *tabsDeleteSlot) != tabsDeleteSlot ||
        !tabShapeCall ||
        !callTo(static_cast<Byte*>(*tabsLayoutSlot), glyphWidth, "tab-glyph-width-call") ||
        !image.contains(static_cast<Byte*>(*tabsLayoutSlot) + 0xc4, sizeof(tabsLayoutBindingRead)) ||
        !image.contains(static_cast<Byte*>(*tabsDrawSlot) + 0xda, sizeof(tabsDrawBindingRead)) ||
        std::memcmp(static_cast<Byte*>(*tabsLayoutSlot) + 0xc4, tabsLayoutBindingRead, sizeof(tabsLayoutBindingRead)) ||
        std::memcmp(static_cast<Byte*>(*tabsDrawSlot) + 0xda, tabsDrawBindingRead, sizeof(tabsDrawBindingRead)) ||
        slotFor(thumbTables.front(), *toggleSlot) != toggleSlot) {
        failure = L"Display text measurement boundary is unknown"; return 0;
    }
    std::string fontGetterPattern, defaultFontPattern, fontConstructorPattern, fontDestructorPattern;
    std::string fontFamilyPattern, fontFacePattern, fontParametersPattern, fontUpdatePattern, fontGlyphPattern;
    std::getline(profile, fontGetterPattern); std::getline(profile, defaultFontPattern);
    std::getline(profile, fontConstructorPattern); std::getline(profile, fontDestructorPattern);
    std::getline(profile, fontFamilyPattern); std::getline(profile, fontFacePattern);
    std::getline(profile, fontParametersPattern); std::getline(profile, fontUpdatePattern);
    std::getline(profile, fontGlyphPattern);
    const auto getterTables = tables(".?AVUI_Text@@", 0);
    auto fontFamily = uniqueSignature(pattern(fontFamilyPattern));
    auto fontFace = uniqueSignature(pattern(fontFacePattern));
    auto fontParameters = uniqueSignature(pattern(fontParametersPattern));
    auto fontGlyphDraw = uniqueSignature(pattern(fontGlyphPattern));
    const auto fontTables = tables(".?AVGX_Font@@", 0);
    auto defaultFont = getterTables.size() == 1 && fontTables.size() == 1 ?
        defaultFontFrom(getterTables.front(), fontTables.front(), fontFamily, fontFace) : nullptr;
    auto fontGetter = defaultFont ? fontGetterFrom(getterTables.front(), defaultFont) : nullptr;
    const auto fontAllocationInfo = defaultFont ? fontAllocation(defaultFont, fontTables.front()) : FontAllocation{};
    auto fontConstructor = fontAllocationInfo.constructor;
    auto fontDestructor = fontTables.size() == 1 ? fontDestructorFrom(fontTables.front()) : nullptr;
    auto fontUpdate = fontTables.size() == 1 ? uniqueMethodCalling(fontTables.front(), fontParameters) : nullptr;
    auto defaultFontCall = callTo(fontGetter, defaultFont, "font-default-call");
    auto tabDefaultFontCall = callTo(static_cast<Byte*>(*tabsLayoutSlot), defaultFont, "tab-font-call");
    auto fontDeleteCall = fontTables.size() == 1 ? uniqueEntryCallTo(fontTables.front(), fontDestructor) : nullptr;
    if (fontDeleteCall) resolutionAudit["font-destructor-call"] = fontDeleteCall - image.base;
    if (diagnostic) {
        resolutionAudit["font-allocation-size-verified"] = fontAllocationInfo.size != 0;
        resolutionAudit["font-constructor-vtable-verified"] = fontTables.size() == 1 && references(fontConstructor, fontTables.front());
    }
    if (!fontGetter || !defaultFont || !fontConstructor || !fontDestructor || !fontFamily || !fontFace ||
        !fontParameters || !fontUpdate || !fontGlyphDraw || fontTables.size() != 1 || !slotFor(fontTables.front(), fontUpdate) ||
        !slotFor(fontTables.front(), fontGlyphDraw) ||
        !defaultFontCall || !tabDefaultFontCall ||
        !callTo(defaultFont, fontConstructor, "font-constructor-call") ||
        !callTo(defaultFont, fontFamily, "font-family-call") || !callTo(defaultFont, fontFace, "font-face-call") ||
        !callTo(fontUpdate, fontParameters, "font-parameters-call") ||
        !fontDeleteCall ||
        (fontGetterPattern != "@derive-v1" && !matches(fontGetter, pattern(fontGetterPattern))) ||
        (fontUpdatePattern != "@derive-v1" && !matches(fontUpdate, pattern(fontUpdatePattern))) ||
        !interfaceAssertion(defaultFontPattern, defaultFont) || !interfaceAssertion(fontConstructorPattern, fontConstructor) ||
        !interfaceAssertion(fontDestructorPattern, fontDestructor) || !fontAllocationInfo.size || !references(fontConstructor, fontTables.front()) ||
        !fontLayoutCompatible(defaultFont, fontConstructor, fontTables.front(), fontFace)) {
        failure = L"UI font object and ownership boundary is unknown"; return 0;
    }
    fontObjectSize = fontAllocationInfo.size;
    fontMethodCount = tableLength(fontTables.front());
    fontGlyphSlot = static_cast<size_t>(slotFor(fontTables.front(), fontGlyphDraw) - fontTables.front());
    resolutionAudit["font-object-size"] = fontObjectSize;
    resolutionAudit["font-method-count"] = fontMethodCount;
    resolutionAudit["font-glyph-slot"] = fontGlyphSlot;
    resolutionAudit["font-cow-layout-verified"] = 1;
    resolutionAudit["derived-default-font"] = defaultFont - image.base;
    resolutionAudit["derived-font-constructor"] = fontConstructor - image.base;
    resolutionAudit["derived-font-destructor"] = fontDestructor - image.base;
    auto managerAddress = ripArgument(defaultFont, callTo(defaultFont, fontFamily, nullptr), ZYDIS_REGISTER_RCX);
    if (!image.contains(managerAddress, sizeof(void*)) || !read<void*>(managerAddress)) {
        failure = L"Native UI font catalog is unavailable"; return 0;
    }
    alignas(16) Byte fontFamilyName[16]{};
    reinterpret_cast<StringMethod>(constructor)(fontFamilyName);
    reinterpret_cast<Assign>(assigner)(fontFamilyName, "Microsoft YaHei UI", 18, -1);
    auto regularFace = reinterpret_cast<LookupFontFace>(fontFamily)(read<void*>(managerAddress), fontFamilyName, 0);
    auto boldFace = reinterpret_cast<LookupFontFace>(fontFamily)(read<void*>(managerAddress), fontFamilyName, 1);
    reinterpret_cast<StringMethod>(destructor)(fontFamilyName);
    if (!regularFace || !boldFace || text(static_cast<Byte*>(regularFace) + 0x20) != "Microsoft YaHei UI" ||
        text(static_cast<Byte*>(boldFace) + 0x20) != "Microsoft YaHei UI") {
        failure = L"Microsoft YaHei UI is not available through the native font catalog"; return 0;
    }
    std::string cachedLabelPattern;
    std::getline(profile, cachedLabelPattern);
    std::string cachedLabelMeasurePattern;
    std::getline(profile, cachedLabelMeasurePattern);
    auto cachedLabelSlot = uniqueMethodSlot(".?AVUI_Label@@", cachedLabelPattern);
    auto cachedLabelMeasureSlot = uniqueMethodSlot(".?AVUI_Label@@", cachedLabelMeasurePattern);
    const auto cachedLabelTables = tables(".?AVUI_Label@@", 0);
    const auto plainTextTables = tables(".?AVUI_Text@@", 0);
    auto plainMeasureSlot = cachedLabelMeasureSlot && plainTextTables.size() == 1 ? calledSlot(static_cast<Byte*>(*cachedLabelMeasureSlot), plainTextTables.front()) : nullptr;
    auto plainDrawSlot = cachedLabelSlot && plainTextTables.size() == 1 ? calledSlot(static_cast<Byte*>(*cachedLabelSlot), plainTextTables.front()) : nullptr;
    if (!cachedLabelSlot || !cachedLabelMeasureSlot || cachedLabelTables.size() != 1 || plainTextTables.size() != 1 ||
        !plainMeasureSlot || !plainDrawSlot ||
        !callTo(static_cast<Byte*>(*cachedLabelMeasureSlot), static_cast<Byte*>(*plainMeasureSlot), "cached-label-measure-call") ||
        !callTo(static_cast<Byte*>(*cachedLabelSlot), static_cast<Byte*>(*plainDrawSlot), "cached-label-draw-call")) {
        failure = L"Cached UI label drawing boundary is unknown"; return 0;
    }
    std::string selectorMeasurePattern, selectorBindingPattern, selectorSubscribersPattern;
    std::getline(profile, selectorMeasurePattern); std::getline(profile, selectorBindingPattern);
    std::getline(profile, selectorSubscribersPattern);
    auto selectorMeasureSlot = uniqueMethodSlot(".?AVUI_SelectorLook@@", selectorMeasurePattern);
    auto selectorBindingSlot = uniqueMethodSlot(".?AVPSI2_CallbackMenu@@", selectorBindingPattern);
    const auto callbackTables = tables(".?AVPSI2_CallbackMenu@@", 151);
    const auto valueTables = tables(".?AVUI_Value@@", 24);
    auto subscribersRemove = uniqueSignature(pattern(selectorSubscribersPattern));
    if (!selectorMeasureSlot || !selectorBindingSlot || !subscribersRemove ||
        callbackTables.size() != 1 || valueTables.size() != 1 ||
        slotFor(selectorTables.front(), *selectorMeasureSlot) != selectorMeasureSlot || slotFor(callbackTables.front(), *selectorBindingSlot) != selectorBindingSlot ||
        !callTo(static_cast<Byte*>(*selectorBindingSlot), subscribersRemove, "selector-unsubscribe-call") ||
        !callTo(static_cast<Byte*>(*selectorMeasureSlot), static_cast<Byte*>(*plainMeasureSlot), "selector-measure-call")) {
        failure = L"Selector text sizing and live subscription boundary is unknown"; return 0;
    }
    std::string parameterLabelMeasurePattern;
    std::getline(profile, parameterLabelMeasurePattern);
    auto parameterLabelMeasureSlot = uniqueMethodSlot(".?AVSI_ParmLabelLook@@", parameterLabelMeasurePattern);
    const auto parameterLabelLooks = tables(".?AVSI_ParmLabelLook@@", 26);
    std::string parameterLabelDrawPattern;
    std::getline(profile, parameterLabelDrawPattern);
    auto parameterLabelDrawSlot = uniqueMethodSlot(".?AVSI_ParmLabelLook@@", parameterLabelDrawPattern);
    if (!parameterLabelMeasureSlot || parameterLabelLooks.size() != 1 ||
        slotFor(parameterLabelLooks.front(), *parameterLabelMeasureSlot) != parameterLabelMeasureSlot ||
        !slotFor(parameterLabelLooks.front(), *plainDrawSlot) ||
        !slotFor(parameterLabelLooks.front(), getter) ||
        parameterLabels.front()[15] != *selectorBindingSlot ||
        !callTo(static_cast<Byte*>(*parameterLabelMeasureSlot), static_cast<Byte*>(*plainMeasureSlot), "parameter-label-measure-call")) {
        failure = L"Parameter label sizing and live subscription boundary is unknown"; return 0;
    }
    const Byte parameterValueRead[] = {0x48,0x8b,0x8f,0xa8,0,0,0};
    auto parameterDraw = parameterLabelDrawSlot ? static_cast<Byte*>(*parameterLabelDrawSlot) : nullptr;
    if (!parameterDraw || slotFor(parameterLabelLooks.front(), *parameterLabelDrawSlot) != parameterLabelDrawSlot ||
        !image.contains(parameterDraw + 0x1dd, sizeof(parameterValueRead)) ||
        std::memcmp(parameterDraw + 0x1dd, parameterValueRead, sizeof(parameterValueRead)) ||
        codeGraph(parameterDraw).callsTo(static_cast<Byte*>(*plainDrawSlot)).size() != 3) {
        failure = L"Parameter label cached text drawing boundary is unknown"; return 0;
    }
    std::string popupMeasurePattern, popupDrawPattern;
    std::getline(profile, popupMeasurePattern); std::getline(profile, popupDrawPattern);
    auto popupMeasureSlot = uniqueMethodSlot(".?AVsi_parmtextchoicelook@@", popupMeasurePattern);
    auto popupDrawSlot = uniqueMethodSlot(".?AVsi_parmtextchoicelook@@", popupDrawPattern);
    const auto popupLooks = tables(".?AVsi_parmtextchoicelook@@", 26);
    const auto popupStrips = tables(".?AVSI_MultiColumnStrip@@", 133);
    const auto popupButtons = tables(".?AVUI_Button@@", 143);
    constexpr Byte popupOwnerRead[] = {0x48,0x8b,0x89,0xa8,0,0,0};
    if (!popupMeasureSlot || !popupDrawSlot || popupLooks.size() != 1 ||
        popupStrips.size() != 1 || popupButtons.size() != 1 ||
        slotFor(popupLooks.front(), *popupMeasureSlot) != popupMeasureSlot || slotFor(popupLooks.front(), *popupDrawSlot) != popupDrawSlot ||
        !slotFor(popupLooks.front(), getter) || !slotFor(popupLooks.front(), fontGetter) ||
        !callTo(static_cast<Byte*>(*popupMeasureSlot), static_cast<Byte*>(*plainMeasureSlot), "popup-measure-call") ||
        !image.contains(static_cast<Byte*>(*popupDrawSlot) + 0x5d, sizeof(popupOwnerRead)) ||
        std::memcmp(static_cast<Byte*>(*popupDrawSlot) + 0x5d, popupOwnerRead, sizeof(popupOwnerRead))) {
        failure = L"Expanded parameter menu drawing boundary is unknown"; return 0;
    }
    std::string labeledMeasurePattern;
    std::getline(profile, labeledMeasurePattern);
    auto labeledMeasureSlot = uniqueMethodSlot(".?AVUI_LabeledLook@@", labeledMeasurePattern);
    const auto labeledLooks = tables(".?AVUI_LabeledLook@@", 26);
    if (!labeledMeasureSlot || labeledLooks.size() != 1 ||
        slotFor(labeledLooks.front(), *labeledMeasureSlot) != labeledMeasureSlot ||
        !slotFor(labeledLooks.front(), getter) || !slotFor(labeledLooks.front(), fontGetter) ||
        !callTo(static_cast<Byte*>(*labeledMeasureSlot), static_cast<Byte*>(*plainMeasureSlot), "default-button-measure-call")) {
        failure = L"Default icon button label measurement boundary is unknown"; return 0;
    }
    std::string refreshWrapperPattern, refreshCallbackPattern;
    std::getline(profile, refreshWrapperPattern); std::getline(profile, refreshCallbackPattern);
    auto refreshWrapper = uniqueSignature(pattern(refreshWrapperPattern));
    auto refreshCallback = uniqueSignature(pattern(refreshCallbackPattern));
    if (!refreshWrapper || !refreshCallback) {
        failure = L"Native UI refresh boundary is unknown or ambiguous"; return 0;
    }
    // The verified SDK wrapper loads this controller and invokes only its
    // refresh callback. Use the native callback, without importing Python or
    // changing project operators, parameter values, preferences, or selection.
    const auto refreshLayout = TDCode::refreshBinding(codeGraph(refreshWrapper));
    auto controllerSlot = const_cast<Byte*>(refreshLayout.controllerSlot);
    if (!controllerSlot || controllerSlot < image.data.begin ||
        controllerSlot > image.data.begin + image.data.size - sizeof(void*)) {
        failure = L"Native UI refresh controller is outside host data"; return 0;
    }
    auto controller = read<Byte*>(controllerSlot);
    void* refreshBinding[2]{};
    if (!controller || !ReadProcessMemory(GetCurrentProcess(), controller + refreshLayout.member,
            refreshBinding, sizeof(refreshBinding), nullptr) ||
        refreshBinding[0] != refreshCallback || !refreshBinding[1]) {
        failure = L"Native UI refresh callback is not ready"; return 0;
    }
    auto noneSlot = refreshLayout.noneSlot;
    HMODULE scriptModule{};
    if (!noneSlot || !image.contains(noneSlot, sizeof(void*)) ||
        !GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
            reinterpret_cast<LPCWSTR>(read<void*>(noneSlot)), &scriptModule)) {
        failure = L"Native UI refresh script runtime is unknown"; return 0;
    }
    auto acquire = reinterpret_cast<AcquireScriptLock>(GetProcAddress(scriptModule, "PyGILState_Ensure"));
    auto release = reinterpret_cast<ReleaseScriptLock>(GetProcAddress(scriptModule, "PyGILState_Release"));
    auto ready = reinterpret_cast<ScriptRuntimeReady>(GetProcAddress(scriptModule, "Py_IsInitialized"));
    if (!acquire || !release || !ready || !ready()) {
        failure = L"Native UI refresh script lock is unavailable"; return 0;
    }
    refreshController = reinterpret_cast<void**>(controllerSlot);
    refreshBindingOffset = refreshLayout.member;
    resolutionAudit["refresh-binding-member"] = refreshBindingOffset;
    nativeRefreshUI = reinterpret_cast<RefreshUI>(refreshCallback);
    acquireScriptLock = acquire; releaseScriptLock = release; scriptRuntimeReady = ready;
    menuScriptRuntime = scriptModule;
    resolutionAudit["derived-font-getter"] = fontGetter - image.base;
    resolutionAudit["derived-font-update"] = fontUpdate - image.base;
    resolutionAudit["derived-ascii-draw"] = asciiDraw - image.base;
    resolutionAudit["derived-paragraph-record"] = static_cast<Byte*>(*paragraphRecordSlot) - image.base;
    std::vector<void**> fontSlots;
    std::vector<void**> candidates;
    for (const char* name : {"UI_Text", "UI_Label", "UI_FolderText", "UI_CheckText", "UI_FloaterText", "UI_RadioText", "UI_IconText",
                             "SI_ParmLabelLook", "UI_ParmButtonTextLook", "si_parmtextchoicelook"}) {
        auto matches = tables(std::string(".?AV") + name + "@@", 0);
        auto textSlot = matches.size() == 1 ? slotFor(matches.front(), getter) : nullptr;
        auto fontSlot = matches.size() == 1 ? slotFor(matches.front(), fontGetter) : nullptr;
        if (!textSlot || !fontSlot) {
            failure = L"Display vtable layout is unknown or ambiguous"; return 0;
        }
        candidates.push_back(textSlot);
        fontSlots.push_back(fontSlot);
    }
    fontSlots.push_back(slotFor(labeledLooks.front(), fontGetter));
    const auto cellFontTables = tables(".?AVpanCellLook@@", 26);
    if (cellFontTables.size() != 1 || slotFor(cellFontTables.front(), getter) != cellSlot) {
        failure = L"Native table font boundary is unknown"; return 0;
    }
    for (auto table : {selectorTables.front(), iconTables.front(), cellFontTables.front()}) {
        auto slot = slotFor(table, fontGetter);
        if (!slot) { failure = L"UI selector font boundary is unknown"; return 0; }
        if (std::find(fontSlots.begin(), fontSlots.end(), slot) == fontSlots.end()) fontSlots.push_back(slot);
    }
    toggleRelay = allocateRelay(toggleOffCall, reinterpret_cast<void*>(drawToggle));
    choiceRelay = allocateRelay(choiceRenderCall, reinterpret_cast<void*>(drawCachedChoice));
    nodeCaptionRelay = allocateRelay(nodeStringCall, reinterpret_cast<void*>(drawNodeCaptionString));
    tabMetricsRelay = allocateRelay(tabShapeCall, reinterpret_cast<void*>(shapeTabText));
    tabFontRelay = allocateRelay(tabDefaultFontCall, reinterpret_cast<void*>(tabFont));
    CallPatch pendingToggleCalls[5]{};
    if (!toggleRelay || !prepareCall(toggleOffCall, toggleRelay, pendingToggleCalls[0]) ||
        !prepareCall(toggleOnCall, toggleRelay, pendingToggleCalls[1]) ||
        !choiceRelay || !prepareCall(choiceRenderCall, choiceRelay, pendingToggleCalls[2]) ||
        !nodeCaptionRelay || !prepareCall(nodeStringCall, nodeCaptionRelay, pendingToggleCalls[3]) ||
        !tabMetricsRelay || !prepareCall(tabShapeCall, tabMetricsRelay, pendingToggleCalls[4]) || !tabFontRelay) {
        discardRelays();
        failure = L"Built-in toggle rendering relay could not be prepared"; return 0;
    }
    tooltipGetRelay = allocateRelay(tooltipShow + 0x74, reinterpret_cast<void*>(getTooltip));
    tooltipEndRelay = allocateRelay(tooltipEnd + 0x3f, reinterpret_cast<void*>(endTooltip));
    WideCallPatch pendingTooltipCalls[4]{};
    if (!tooltipGetRelay || !tooltipEndRelay ||
        !prepareWideCall(tooltipShow + 0x74, tooltipGetRelay, 6, pendingTooltipCalls[0]) ||
        !prepareWideCall(tooltipEnd + 0x3f, tooltipEndRelay, 5, pendingTooltipCalls[1]) ||
        !prepareWideCall(tabDefaultFontCall, tabFontRelay, 5, pendingTooltipCalls[2]) ||
        !prepareParameterTextEntry(static_cast<Byte*>(*plainDrawSlot), pendingTooltipCalls[3])) {
        discardRelays();
        failure = L"Native parameter tooltip relays could not be prepared"; return 0;
    }
    originalTabsLayout = reinterpret_cast<LayoutView>(*tabsLayoutSlot);
    originalLookFont = reinterpret_cast<GetFont>(fontGetter);
    originalDefaultFont = reinterpret_cast<GetDefaultFont>(defaultFont);
    originalCachedLabelDraw = reinterpret_cast<DrawLook>(*cachedLabelSlot);
    originalCachedLabelMeasure = reinterpret_cast<MeasureView>(*cachedLabelMeasureSlot);
    originalSelectorMeasure = reinterpret_cast<MeasureView>(*selectorMeasureSlot);
    nativeFontConstruct = reinterpret_cast<StringMethod>(fontConstructor);
    nativeFontDestroy = reinterpret_cast<StringMethod>(fontDestructor);
    nativeFontUpdate = reinterpret_cast<StringMethod>(fontUpdate);
    nativeFontParameters = reinterpret_cast<CopyFontParameters>(fontParameters);
    nativeFontFace = reinterpret_cast<CopyFontParameters>(fontFace);
    nativeFontGlyphDraw = reinterpret_cast<DrawFontGlyphs>(fontGlyphDraw);
    fontTable = fontTables.front();
    uiFontRegularFace = regularFace; uiFontBoldFace = boldFace;
    originalTabsDraw = reinterpret_cast<DrawView>(*tabsDrawSlot);
    originalTabsDelete = reinterpret_cast<DeleteView>(*tabsDeleteSlot);
    originalShapeText = reinterpret_cast<ShapeText>(shapeText);
    nativeGlyphWidth = reinterpret_cast<GlyphWidth>(glyphWidth);
    originalThumbDraw = reinterpret_cast<DrawLook>(*toggleSlot);
    original = reinterpret_cast<GetText>(getter);
    assignUtf8 = reinterpret_cast<Assign>(assigner);
    constructString = reinterpret_cast<StringMethod>(constructor);
    destroyString = reinterpret_cast<StringMethod>(destructor);
    originalOutputCook = reinterpret_cast<CookOutput>(*candidateCookSlot);
    originalPanelInit = reinterpret_cast<InitPanel>(*initSlot);
    panelTooltipTable = candidatePanelTooltipTable;
    originalPanelMeasure = reinterpret_cast<MeasureView>(*measureSlot);
    originalPanelLayout = reinterpret_cast<LayoutView>(*layoutSlot);
    originalPanelDraw = reinterpret_cast<DrawView>(*drawSlot);
    originalPanelDelete = reinterpret_cast<DeleteView>(*deleteSlot);
    originalPanelOwnerDelete = reinterpret_cast<DeleteView>(*ownerDeleteSlot);
    nativeNodePath = reinterpret_cast<NodePath>(pathFunction);
    originalTableInit = reinterpret_cast<InitPanel>(*tableInitSlot);
    originalTableDraw = reinterpret_cast<DrawView>(*tableDrawSlot);
    originalTableMeasure = reinterpret_cast<MeasureView>(*tableMeasureSlot);
    originalTableLayout = reinterpret_cast<LayoutView>(*tableLayoutSlot);
    originalHelpText = reinterpret_cast<SetDisplayText>(*helpSourceSlot);
    originalHelpDraw = reinterpret_cast<DrawView>(*helpDrawSlot);
    nativeParagraph = reinterpret_cast<GetParagraph>(*paragraphSlot);
    nativeParagraphRecord = reinterpret_cast<GetParagraphRecord>(*paragraphRecordSlot);
    originalHelpDelete = reinterpret_cast<DeleteView>(*helpDeleteSlot);
    originalHelpOwnerInit = reinterpret_cast<InitPanel>(*helpOwnerInitSlot);
    originalHelpOwnerDelete = reinterpret_cast<DeleteView>(*helpOwnerDeleteSlot);
    originalHelpTokenDelete = reinterpret_cast<DeleteView>(*helpTokenDeleteSlot);
    originalLabelText = reinterpret_cast<SetDisplayText>(*labelSourceSlot);
    originalLabelDraw = reinterpret_cast<DrawView>(*labelDrawSlot);
    nativeLabelParagraph = reinterpret_cast<GetParagraph>(*labelParagraphSlot);
    originalLabelDelete = reinterpret_cast<DeleteView>(*labelDeleteSlot);
    originalLabelTokenDelete = reinterpret_cast<DeleteView>(*labelTokenDeleteSlot);
    originalToggleDraw = reinterpret_cast<DrawAscii>(asciiDraw);
    nativeUtf8Draw = reinterpret_cast<DrawUtf8>(utf8Draw);
    originalChoiceDraw = reinterpret_cast<DrawView>(*choiceDrawSlot);
    originalCachedText = reinterpret_cast<DrawCachedText>(choiceRender);
    originalNodeCaptionDraw = reinterpret_cast<DrawView>(*nodeDrawSlot);
    originalNodeCaptionString = reinterpret_cast<DrawString>(nodeString);
    nodeInfoTable = infoTables.front();
    originalNodeViewerDraw = reinterpret_cast<DrawView>(*nodeViewerSlot);
    nativeParameterList = reinterpret_cast<GetParameterList>(*choiceListSlot);
    nativeParameterKey = reinterpret_cast<CopyParameterText>(*parameterKeySlot);
    nativeParameterLabel = reinterpret_cast<CopyParameterText>(*parameterLabelSlot);
    originalParameterLabelDraw = reinterpret_cast<DrawView>(*parameterOwnerDrawSlot);
    choiceVectorTable = vectorTables.front(); choiceDialogTable = dialogTables.front();
    selectorLookTable = selectorTables.front();
    labeledLookTable = labeledLooks.front();
    originalLabeledMeasure = reinterpret_cast<MeasureView>(*labeledMeasureSlot);
    callbackMenuTable = callbackTables.front(); selectorValueTable = valueTables.front();
    parameterLabelLookTable = parameterLabelLooks.front();
    popupLookTable = popupLooks.front(); popupStripTable = popupStrips.front();
    popupButtonTable = popupButtons.front();
    originalPopupMeasure = reinterpret_cast<MeasureView>(*popupMeasureSlot);
    originalPopupDraw = reinterpret_cast<DrawLook>(*popupDrawSlot);
    originalParameterLabelMeasure = reinterpret_cast<MeasureView>(*parameterLabelMeasureSlot);
    originalParameterTextDraw = reinterpret_cast<DrawLook>(parameterTextTrampoline);
    originalWindowTitle = reinterpret_cast<SetWindowTitle>(captionFunction);
    windowTitleTable = captionTables.front(); windowNodeTable = nodeTables.front();
    parameterLabelTable = parameterLabels.front();
    tooltipPrimaryLook = primaryTooltipPointer; tooltipSecondaryLook = secondaryTooltipPointer;
    tooltipOwner = tooltipOwnerPointer;
    originalPanelHelpUpdate = reinterpret_cast<UpdatePanelHelp>(*panelHelpUpdateSlot);
    originalPanelHelpNotify = reinterpret_cast<UpdatePanelHelp>(*panelHelpNotifySlot);
    originalPanelHelpDelete = reinterpret_cast<DeleteView>(*panelHelpDeleteSlot);
    const BoundaryPatch exclusions[] = {
        {candidateCookSlot, *candidateCookSlot, reinterpret_cast<void*>(unchangedOutputCook)},
        {initSlot, *initSlot, reinterpret_cast<void*>(initializeUserPanel)},
        {measureSlot, *measureSlot, reinterpret_cast<void*>(measureUserPanel)},
        {layoutSlot, *layoutSlot, reinterpret_cast<void*>(layoutUserPanel)},
        {drawSlot, *drawSlot, reinterpret_cast<void*>(drawUserPanel)},
        {deleteSlot, *deleteSlot, reinterpret_cast<void*>(deletePanelView)},
        {ownerDeleteSlot, *ownerDeleteSlot, reinterpret_cast<void*>(deletePanelOwner)},
        {cellSlot, *cellSlot, reinterpret_cast<void*>(translatedCellText)},
        {tableInitSlot, *tableInitSlot, reinterpret_cast<void*>(initializeTable)},
        {tableDrawSlot, *tableDrawSlot, reinterpret_cast<void*>(drawTable)},
        {tableMeasureSlot, *tableMeasureSlot, reinterpret_cast<void*>(measureTable)},
        {tableLayoutSlot, *tableLayoutSlot, reinterpret_cast<void*>(layoutTable)},
        {helpSourceSlot, *helpSourceSlot, reinterpret_cast<void*>(translatedHelpText)},
        {helpDrawSlot, *helpDrawSlot, reinterpret_cast<void*>(drawHelpText)},
        {helpDeleteSlot, *helpDeleteSlot, reinterpret_cast<void*>(deleteHelpText)},
        {helpOwnerInitSlot, *helpOwnerInitSlot, reinterpret_cast<void*>(initializeHelpOwner)},
        {helpOwnerDeleteSlot, *helpOwnerDeleteSlot, reinterpret_cast<void*>(deleteHelpOwner)},
        {helpTokenDeleteSlot, *helpTokenDeleteSlot, reinterpret_cast<void*>(deleteHelpToken)},
        {labelSourceSlot, *labelSourceSlot, reinterpret_cast<void*>(translatedLabelText)},
        {labelDrawSlot, *labelDrawSlot, reinterpret_cast<void*>(drawLabel)},
        {labelDeleteSlot, *labelDeleteSlot, reinterpret_cast<void*>(deleteLabel)},
        {labelTokenDeleteSlot, *labelTokenDeleteSlot, reinterpret_cast<void*>(deleteLabelToken)},
        {choiceDrawSlot, *choiceDrawSlot, reinterpret_cast<void*>(drawChoice)},
        {tabsLayoutSlot, *tabsLayoutSlot, reinterpret_cast<void*>(layoutTabs)},
        {tabsDrawSlot, *tabsDrawSlot, reinterpret_cast<void*>(drawTabs)},
        {tabsDeleteSlot, *tabsDeleteSlot, reinterpret_cast<void*>(deleteTabs)},
        {toggleSlot, *toggleSlot, reinterpret_cast<void*>(drawThumb)},
        {parameterOwnerDrawSlot, *parameterOwnerDrawSlot, reinterpret_cast<void*>(drawParameterLabel)},
        {nodeDrawSlot, *nodeDrawSlot, reinterpret_cast<void*>(drawNodeCaption)},
        {nodeViewerSlot, *nodeViewerSlot, reinterpret_cast<void*>(drawNodeViewer)},
        {slotFor(iconTables.front(), getter), getter, reinterpret_cast<void*>(translatedNodeIcon)},
        {slotFor(captionTables.front(), captionFunction), captionFunction, reinterpret_cast<void*>(translatedWindowTitle)},
        {panelHelpUpdateSlot, *panelHelpUpdateSlot, reinterpret_cast<void*>(updatePanelHelp)},
        {panelHelpNotifySlot, *panelHelpNotifySlot, reinterpret_cast<void*>(notifyPanelHelp)},
        {panelHelpDeleteSlot, *panelHelpDeleteSlot, reinterpret_cast<void*>(deletePanelHelp)},
        {cachedLabelSlot, *cachedLabelSlot, reinterpret_cast<void*>(drawCachedLabel)},
        {slotFor(labeledLooks.front(), getter), getter, reinterpret_cast<void*>(translatedDefaultButtonText)},
        {labeledMeasureSlot, *labeledMeasureSlot, reinterpret_cast<void*>(measureDefaultButton)},
        {cachedLabelMeasureSlot, *cachedLabelMeasureSlot, reinterpret_cast<void*>(measureCachedLabel)},
        {selectorMeasureSlot, *selectorMeasureSlot, reinterpret_cast<void*>(measureSelector)},
        {parameterLabelMeasureSlot, *parameterLabelMeasureSlot, reinterpret_cast<void*>(measureParameterLabel)},
        {popupMeasureSlot, *popupMeasureSlot, reinterpret_cast<void*>(measurePopup)},
        {popupDrawSlot, *popupDrawSlot, reinterpret_cast<void*>(drawPopup)},
        {slotFor(selectorTables.front(), getter), getter, reinterpret_cast<void*>(translatedSelectorText)}
    };
    std::vector<BoundaryPatch> pendingBoundaries(std::begin(exclusions), std::end(exclusions));
    for (auto slot : fontSlots) pendingBoundaries.push_back({slot, *slot, reinterpret_cast<void*>(lookFont)});
    // Allocate bookkeeping before changing the first native callback.
    boundaries.reserve(pendingBoundaries.size());
    slots.reserve(candidates.size());
    toggleCalls.reserve(std::size(pendingToggleCalls));
    tooltipCalls.reserve(std::size(pendingTooltipCalls));
    wchar_t fault[16]{};
    const unsigned faultAfter = diagnostic && GetEnvironmentVariableW(L"TDCH_TEST_FAIL_INSTALL_AFTER", fault, 16) < 16
        ? static_cast<unsigned>(wcstoul(fault, nullptr, 10)) : 0;
    unsigned installedCount = 0;
    for (const auto& boundary : pendingBoundaries) {
        boundaries.push_back(boundary);
        if (!patch(boundary.slot, boundary.original, boundary.replacement))
            return rejectInstallation(L"User display exclusions could not be installed");
        if (faultAfter == ++installedCount) return rejectInstallation(L"Diagnostic installation fault");
    }
    for (auto slot : candidates) {
        slots.push_back(slot);
        if (!patch(slot, getter, reinterpret_cast<void*>(translatedText)))
            return rejectInstallation(L"Display vtable could not be patched");
        if (faultAfter == ++installedCount) return rejectInstallation(L"Diagnostic installation fault");
    }
    for (const auto& call : pendingToggleCalls) {
        toggleCalls.push_back(call);
        if (!applyCall(call, true)) return rejectInstallation(L"Display text calls could not be installed");
        if (faultAfter == ++installedCount) return rejectInstallation(L"Diagnostic installation fault");
    }
    for (const auto& call : pendingTooltipCalls) {
        tooltipCalls.push_back(call);
        if (!applyWideCall(call, true)) return rejectInstallation(L"Tooltip and font calls could not be installed");
        if (faultAfter == ++installedCount) return rejectInstallation(L"Diagnostic installation fault");
    }
    displayThread = GetCurrentThreadId();
    enabled = true;
    initializationState = InitializationState::ready;
    // Runtime callbacks use the resolved native pointers, not scan indexes.
    tableIndex.clear();
    signatureCache.clear();
    codeGraphs.clear();
    failure.clear();
    return static_cast<int>(slots.size() + 1);
}
extern "C" int TDCH_RunMenuSource(const char* source) {
    if (!source || strlen(source) > 65536 || !menuScriptRuntime || !acquireScriptLock ||
        !releaseScriptLock || !scriptRuntimeReady || !scriptRuntimeReady()) return 0;
    using RunSource = int (__cdecl*)(const char*);
    auto run = reinterpret_cast<RunSource>(GetProcAddress(menuScriptRuntime, "PyRun_SimpleString"));
    if (!run) return 0;
    const int state = acquireScriptLock();
    const int result = run(source);
    releaseScriptLock(state);
    return result == 0;
}
extern "C" __declspec(dllexport) int TDCH_WriteCompatibilityReport(const wchar_t* path) {
    std::lock_guard<std::mutex> guard(initializationMutex);
    if (!path || (!diagnostic && initializationState != InitializationState::ready) ||
        (initializationState == InitializationState::ready && GetCurrentThreadId() != displayThread)) return 0;
    std::ofstream out{std::filesystem::path(path)};
    out << "{\n  \"interfaceDefinitions\":" << TDInterfaces::count << ",\n  \"machineSignatures\":" << profileSignatureCount
        << ",\n  \"structuralInterfaces\":" << TDInterfaces::structuralCount << ",\n  \"resolved\":{\n";
    size_t index{};
    for (const auto& item : resolutionAudit) {
        if (index++) out << ",\n";
        out << "    \"" << item.first << "\":" << item.second;
    }
    out << "\n  }\n}\n";
    return out.good();
}

extern "C" __declspec(dllexport) void TDCH_SetEnabled(int value) {
    if (initializationState != InitializationState::ready) { enabled = false; return; }
    // Private native display objects belong to the initialization/UI thread.
    // The language control posts to that thread instead of mutating from its worker.
    if (GetCurrentThreadId() != displayThread.load()) return;
    const bool next = value != 0;
    if (enabled.exchange(next) == next) return;
    refreshCaptions();
    // Native panel textures can remain cached after a Windows repaint. Refresh
    // only the already tracked, locked system label views through their private
    // display setter so the host invalidates those textures as well. Original
    // text parameters and edit/commit setters are never touched.
    std::vector<std::pair<void*, std::string>> labels;
    {
        std::lock_guard<std::mutex> guard(helpMutex);
        labels.assign(labelSources.begin(), labelSources.end());
    }
    for (const auto& label : labels) {
        // A native setter may synchronously release or retarget another view
        // queued above. Recheck its live registration before dereferencing it.
        {
            std::lock_guard<std::mutex> guard(helpMutex);
            const auto current = labelSources.find(label.first);
            if (current == labelSources.end() || current->second != label.second) continue;
        }
        if (!isSystemLabel(label.first)) continue;
        const auto translated = next && !outputDepth ? lookupDisplay(label.second) : std::string{};
        const auto& desired = translated.empty() ? label.second : translated;
        if (labelParagraph(label.first) != desired) rebuildLabel(label.first, desired);
    }
    EnumThreadWindows(GetCurrentThreadId(), [](HWND window, LPARAM) -> BOOL {
        if (IsWindowVisible(window))
            RedrawWindow(window, nullptr, nullptr, RDW_INVALIDATE | RDW_ALLCHILDREN);
        return TRUE;
    }, 0);
    // Cached floating parameter windows need a host refresh, not only WM_PAINT.
    // The controller is not safe during project onStart before the first UI
    // paint. The next initial paint already consumes the selected language.
    // Refresh synchronously on the owner thread; deferring it to a Windows
    // message can run inside a different host update context and miss caches.
    if (displayPainted && !outputDepth && !refreshingUI && refreshController && nativeRefreshUI &&
        acquireScriptLock && releaseScriptLock && scriptRuntimeReady && scriptRuntimeReady()) {
        auto controller = read<Byte*>(refreshController);
        void* binding[2]{};
        if (controller && ReadProcessMemory(GetCurrentProcess(), controller + refreshBindingOffset,
                binding, sizeof(binding), nullptr) &&
            binding[0] == reinterpret_cast<void*>(nativeRefreshUI) && binding[1]) {
            refreshingUI = true;
            // Refresh may execute host script callbacks. ctypes and the native
            // language control can enter without the interpreter lock; the SDK
            // refresh method normally holds it. Resolve the owning runtime
            // from its verified import, without a Python version dependency.
            const int lockState = acquireScriptLock();
            nativeRefreshUI(binding[1]);
            releaseScriptLock(lockState);
            refreshingUI = false;
            recordHelpText("ui-refresh", "language-change", "synchronous");
        }
    }
}
extern "C" __declspec(dllexport) int TDCH_Enabled() { return initializationState == InitializationState::ready && enabled.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_CallCount() { return calls.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_ReplacementCount() { return replacements.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_ExcludedCount() { return excluded.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_UserPanelDrawCount() { return userPanelDraws.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_UserPanelDirectDrawCount() { return directPanelDraws.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_UserPanelOwnerDeleteCount() { return panelOwnerDeletes.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_UserPanelRootDeleteCount() { return panelRootDeletes.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_TableTextCallCount() { return tableTextCalls.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_TableReplacementCount() { return tableReplacements.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_TableDrawCount() { return tableDraws.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_TableInitializationCount() { return tableInitializations.load(); }
extern "C" __declspec(dllexport) uint64_t TDCH_HelpSourceCount() {
    std::lock_guard<std::mutex> guard(helpMutex);
    return helpSources.size();
}
extern "C" __declspec(dllexport) uint64_t TDCH_LabelSourceCount() {
    std::lock_guard<std::mutex> guard(helpMutex);
    return labelSources.size();
}
extern "C" __declspec(dllexport) uint64_t TDCH_UserPanelRootCount() {
    std::lock_guard<std::mutex> guard(rootsMutex);
    return userPanelRoots.size();
}
extern "C" __declspec(dllexport) int TDCH_ClearDisplayRecords() {
    if (!diagnostic) return 0;
    // Collection batches need independent records instead of exceeding the
    // bounded diagnostic maps. This resets observations, never display caches.
    std::lock_guard<std::mutex> guard(recordMutex);
    observed.clear(); stacks.clear(); directPanelText.clear(); tableTexts.clear(); helpTexts.clear(); fontRecords.clear();
    systemLabelPaint.clear();
    displayMetrics.clear();
    return 1;
}
extern "C" __declspec(dllexport) int TDCH_WriteObserved(const wchar_t* path) {
    std::ofstream out{std::filesystem::path(path), std::ios::binary};
    if (!out) return 0;
    std::lock_guard<std::mutex> guard(recordMutex);
    for (const auto& item : observed) out << item.first << '\t' << item.second << '\n';
    return out.good();
}
extern "C" __declspec(dllexport) int TDCH_WriteStacks(const wchar_t* path) {
    std::ofstream out{std::filesystem::path(path), std::ios::binary};
    if (!out) return 0;
    std::lock_guard<std::mutex> guard(recordMutex);
    for (const auto& item : stacks) out << item.first << '\t' << item.second << '\n';
    return out.good();
}
extern "C" __declspec(dllexport) int TDCH_WriteDirectPanelText(const wchar_t* path) {
    std::ofstream out{std::filesystem::path(path), std::ios::binary};
    if (!out) return 0;
    std::lock_guard<std::mutex> guard(recordMutex);
    for (const auto& item : directPanelText) out << item.first << '\t' << item.second << '\n';
    return out.good();
}
extern "C" __declspec(dllexport) int TDCH_WritePanelLifecycle(const wchar_t* path) {
    if (!diagnostic) return 0;
    std::ofstream out{std::filesystem::path(path), std::ios::binary};
    if (!out) return 0;
    std::lock_guard<std::mutex> guard(recordMutex);
    for (const auto& event : panelLifecycle) out << event << '\n';
    return out.good();
}
std::string jsonString(const std::string& value) {
    std::ostringstream output;
    output << '"';
    constexpr char hex[] = "0123456789abcdef";
    for (unsigned char c : value) {
        if (c == '"' || c == '\\') output << '\\' << c;
        else if (c < 32) output << "\\u00" << hex[c >> 4] << hex[c & 15];
        else output << c;
    }
    output << '"';
    return output.str();
}
extern "C" __declspec(dllexport) int TDCH_WriteTableText(const wchar_t* path) {
    if (!diagnostic) return 0;
    std::ofstream out{std::filesystem::path(path), std::ios::binary};
    if (!out) return 0;
    std::lock_guard<std::mutex> guard(recordMutex);
    for (const auto& group : tableTexts)
        for (const auto& item : group.second)
            out << "{\"scope\":" << jsonString(group.first) << ",\"original\":" << jsonString(item.first.first)
                << ",\"display\":" << jsonString(item.first.second) << ",\"count\":" << item.second << "}\n";
    return out.good();
}
extern "C" __declspec(dllexport) int TDCH_WriteHelpText(const wchar_t* path) {
    if (!diagnostic) return 0;
    std::ofstream out{std::filesystem::path(path), std::ios::binary};
    if (!out) return 0;
    std::lock_guard<std::mutex> guard(recordMutex);
    for (const auto& group : helpTexts)
        for (const auto& item : group.second)
            out << "{\"scope\":" << jsonString(group.first) << ",\"original\":" << jsonString(item.first.first)
                << ",\"display\":" << jsonString(item.first.second) << ",\"count\":" << item.second << "}\n";
    return out.good();
}
extern "C" __declspec(dllexport) int TDCH_WriteSystemLabelPaint(const wchar_t* path) {
    if (!diagnostic) return 0;
    std::ofstream out{std::filesystem::path(path), std::ios::binary};
    if (!out) return 0;
    std::lock_guard<std::mutex> guard(recordMutex);
    for (const auto& item : systemLabelPaint) {
        const auto& row = item.first;
        out << "{\"path\":" << jsonString(std::get<0>(row))
            << ",\"original\":" << jsonString(std::get<1>(row))
            << ",\"display\":" << jsonString(std::get<2>(row))
            << ",\"output\":" << (std::get<3>(row) ? "true" : "false")
            << ",\"chinese\":" << (std::get<4>(row) ? "true" : "false")
            << ",\"count\":" << item.second << "}\n";
    }
    return out.good();
}
extern "C" __declspec(dllexport) int TDCH_WriteDisplayMetrics(const wchar_t* path) {
    if (!diagnostic) return 0;
    std::ofstream out{std::filesystem::path(path), std::ios::binary};
    if (!out) return 0;
    std::lock_guard<std::mutex> guard(recordMutex);
    for (const auto& item : displayMetrics) {
        const auto& row = item.second;
        out << "{\"owner\":" << item.first.first << ",\"kind\":" << jsonString(row.kind) << ",\"original\":" << jsonString(row.source)
            << ",\"display\":" << jsonString(row.display) << ",\"required\":" << row.required
            << ",\"allocated\":" << row.allocated << ",\"start\":" << row.start
            << ",\"chinese\":" << (row.chinese ? "true" : "false")
            << ",\"output\":" << (row.output ? "true" : "false") << "}\n";
    }
    return out.good();
}
extern "C" __declspec(dllexport) int TDCH_WriteFontRecords(const wchar_t* path) {
    if (!diagnostic) return 0;
    std::ofstream out{std::filesystem::path(path), std::ios::binary};
    if (!out) return 0;
    std::lock_guard<std::mutex> guard(recordMutex);
    for (const auto& item : fontRecords) {
        const auto& row = item.second;
        out << "{\"source\":" << row.source << ",\"display\":" << row.display
            << ",\"sourceFamily\":" << jsonString(row.sourceFamily)
            << ",\"displayFamily\":" << jsonString(row.displayFamily)
            << ",\"role\":" << jsonString(row.role) << ",\"output\":" << (row.output ? "true" : "false")
            << ",\"chinese\":" << (row.chinese ? "true" : "false") << ",\"count\":" << row.count << "}\n";
    }
    return out.good();
}
extern "C" __declspec(dllexport) int TDCH_VerifyUIFont() {
    if (!diagnostic || !originalLookFont || !nativeFontDestroy) return 0;
    alignas(16) Byte look[0xa0]{};
    auto source = static_cast<Byte*>(originalLookFont(look));
    if (!source || read<void**>(source) != fontTable) return 0;
    Byte before[0xc0];
    std::memcpy(before, source + 0x18, sizeof(before));
    const bool wasEnabled = enabled.exchange(true);
    auto copy = static_cast<Byte*>(lookFont(look));
    bool valid = copy != source && text(copy + 0x58) == "Microsoft YaHei UI" &&
                 !std::memcmp(before, source + 0x18, sizeof(before)) &&
                 !std::memcmp(source + 0xd0, copy + 0xd0, 0x38) && measuredTextWidth(copy, "中文界面") > 0;
    {
        OutputScope scope;
        valid = valid && lookFont(look) == source;
    }
    enabled = false;
    valid = valid && lookFont(look) == source && !std::memcmp(before, source + 0x18, sizeof(before));
    // Also exercise the native destructor on an unbound owned font. Display
    // cache objects stay alive while the host may retain borrowed render data.
    UIFontCopy independentStorage(fontObjectSize, fontMethodCount);
    auto independent = independentStorage.object;
    nativeFontConstruct(independent);
    nativeFontParameters(independent + 0x18, source + 0x18);
    const int uiSlugBackend = 3;
    std::memcpy(independent + 0x18, &uiSlugBackend, sizeof(uiSlugBackend));
    nativeFontFace(independent + 0x38, uiFontRegularFace);
    std::memcpy(independent + 0xd0, source + 0xd0, 0x38);
    nativeFontUpdate(independent);
    nativeFontDestroy(independent);
    enabled = wasEnabled;
    return valid;
}
extern "C" __declspec(dllexport) int TDCH_VerifyTemporary() {
    if (!original) return 0;
    // Exercise the actual host getter and COW allocator; no real UI object or
    // project data is changed. Only the getter's proven unbound-text branch runs.
    alignas(16) Byte look[0xa0]{};
    alignas(16) Byte output[16]{};
    auto source = look + 0x68;
    constructString(source);
    assignUtf8(source, "File", 4, 4);
    const bool wasEnabled = enabled.exchange(true);
    translatedText(look, output);
    const auto item = dictionary.find("File");
    bool valid = item != dictionary.end() && text(source) == "File" && text(output) == item->second;
    // Chinese character count must be 2, independently of its six UTF-8 bytes.
    valid = valid && read<int64_t>(read<Byte*>(output) + 0x28) == 2;
    destroyString(output);
    enabled = false;
    translatedText(look, output);
    valid = valid && text(source) == "File" && text(output) == "File";
    destroyString(output);
    destroyString(source);
    enabled = wasEnabled;
    return valid ? 1 : 0;
}
extern "C" __declspec(dllexport) int TDCH_VerifyDisplayCopy(const char* input, const char* expected) {
    if (!diagnostic || !original || !input || !expected || std::strlen(input) > 4096 || std::strlen(expected) > 4096) return 0;
    alignas(16) Byte look[0xa0]{};
    alignas(16) Byte output[16]{};
    auto source = look + 0x68;
    constructString(source);
    assignUtf8(source, input, static_cast<int64_t>(std::strlen(input)), -1);
    const bool previous = enabled.exchange(true);
    translatedText(look, output);
    bool valid = text(source) == input && text(output) == expected;
    destroyString(output);
    {
        OutputScope scope;
        translatedText(look, output);
        valid = valid && text(source) == input && text(output) == input;
        destroyString(output);
    }
    enabled = false;
    translatedText(look, output);
    valid = valid && text(source) == input && text(output) == input;
    destroyString(output);
    destroyString(source);
    enabled = previous;
    return valid ? 1 : 0;
}
extern "C" __declspec(dllexport) int TDCH_VerifyQualifiedCache(const char* source, const char* factory, const char* generic) {
    if (!diagnostic || !source || !factory || !generic || std::strlen(source) > 4096 ||
        std::strlen(factory) > 4096 || std::strlen(generic) > 4096) return 0;
    bool valid;
    {
        FactoryTextScope scope(true);
        valid = lookupDisplay(source) == factory;
    }
    {
        FactoryTextScope scope(false);
        valid = valid && lookupDisplay(source) == generic;
    }
    return valid ? 1 : 0;
}
