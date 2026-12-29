// Synthetic images are decoded only; none of these bytes is executed.
#include "../native/display_hook.cpp"
#include <array>
#include <cstdlib>
#include <iostream>
#include <new>
#include <stdexcept>

namespace {
Byte* discardedLabel{};
size_t labelRebuilds{};
bool labelGuarded{};
Byte lifecyclePath[16]{}, lifecyclePathBacking[0x38]{}, lifecycleTextBacking[0x38]{};
bool auditWatchLargeAllocations{};
size_t auditLargeAllocations{}, auditProtectedSetterCalls{};
size_t auditCaptionDraws{};
void* auditCaptionSource{};
std::string auditAssignedText, auditDrawnText;
Byte auditDisplayBacking[0x38]{};
}

void* operator new(std::size_t size) {
    if (auditWatchLargeAllocations && size > 4096) ++auditLargeAllocations;
    if (void* value = std::malloc(size ? size : 1)) return value;
    throw std::bad_alloc();
}
void operator delete(void* value) noexcept { std::free(value); }
void operator delete(void* value, std::size_t) noexcept { std::free(value); }

int main() try {
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    size_t checks{};
    const auto check = [&](bool value) { if (!value) throw std::runtime_error("Resolver check " + std::to_string(checks + 1)); ++checks; };
    // Deterministically model replacement/growth/shrink between stat and read.
    for (const auto& bytes : {std::string("abc"), std::string("ab"), std::string("abcd"), std::string(1024 * 1024, 'x')}) {
        std::istringstream input(bytes);
        std::string output = "unchanged";
        const bool accepted = TDCHResources::readSnapshot(input, 3, output);
        check(accepted == (bytes == "abc"));
        check(output == (accepted ? "abc" : "unchanged"));
        if (bytes.size() > 3) { input.clear(); check(input.tellg() == 4); }
    }
    const auto schemaFile = std::filesystem::temp_directory_path() /
        (L"TDCH-schema-check-" + std::to_wstring(GetCurrentProcessId()) + L".templates");
    check(!std::filesystem::exists(schemaFile));
    struct SchemaFixture {
        std::filesystem::path path;
        ~SchemaFixture() { std::error_code error; std::filesystem::remove(path, error); }
    } schemaFixture{schemaFile};
    const auto schemaDocument = [](const std::string& schema) {
        std::string document = "TDCH_FACTORY_UI_V1\n";
        for (unsigned char c : schema) {
            document += "0123456789abcdef"[c >> 4]; document += "0123456789abcdef"[c & 15];
        }
        return document + '\n';
    };
    const auto schemaCheck = [&](const std::string& document, bool expected) {
        { std::ofstream output(schemaFile, std::ios::binary | std::ios::trunc); output << document; }
        factorySchemas = {"previous verified schema"};
        check(TDCHResources::loadFactorySchemas(schemaFile, factorySchemas) == expected);
        check(expected ? factorySchemas.count("previous verified schema") == 0 :
                         factorySchemas == std::set<std::string, std::less<>>{"previous verified schema"});
    };
    schemaCheck(schemaDocument("1:A0:"), true);
    schemaCheck(schemaDocument("1:A1:x1:B0:"), true);
    const auto crlfSchema = "TDCH_FACTORY_UI_V1\r\n313a41303a\r\n";
    schemaCheck(crlfSchema, true);
    check(factorySchemas == std::set<std::string, std::less<>>{"1:A0:"});
    schemaCheck(std::string(crlfSchema) + "\r\n", false);
    schemaCheck("TDCH_FACTORY_UI_V1\r\n313a41303a\r", false);
    schemaCheck(schemaDocument("1:B0:1:A0:"), false);
    schemaCheck(schemaDocument("1:A0:1:A0:"), false);
    schemaCheck(schemaDocument("0:0:"), false);
    schemaCheck(schemaDocument("1:A1:\xff"), false);
    schemaCheck(schemaDocument("1:A2:x"), false);
    schemaCheck(schemaDocument("1:A"), false);
    schemaCheck(schemaDocument("1:A0:") + '\n', false);
    schemaCheck("TDCH_FACTORY_UI_V1\n", false);
    factorySchemas.clear();
    std::array<Byte, 8192> storage{};
    storage.fill(0xcc);
    image.base = storage.data(); image.size = storage.size();
    image.code = {storage.data() + 256, 3072}; image.rdata = {storage.data() + 4096, 4096};
    constexpr Byte marker[] = {0x48, 0x89, 0x01};
    std::memcpy(image.code.begin + image.code.size - sizeof(marker), marker, sizeof(marker));
    check(codeBytes(image.code.begin, image.code.size - sizeof(marker), marker));
    check(!codeBytes(image.code.begin, image.code.size - 2, marker));
    check(!codeBytes(image.code.begin, SIZE_MAX, marker));
    check(!codeBytes(image.rdata.begin, 0, marker));
    check(!codeBytes(nullptr, 0, marker));
    CallPatch shortCall{}; WideCallPatch shortWideCall{};
    check(!prepareCall(image.code.begin + image.code.size - 1, image.code.begin, shortCall));
    check(!prepareWideCall(image.code.begin + image.code.size - 1, image.code.begin, 5, shortWideCall));
    auto table = reinterpret_cast<void**>(image.rdata.begin);
    auto fallback = image.code.begin + 1024;
    auto unrelated = image.code.begin + 1152;
    *fallback = *unrelated = 0xc3;
    const auto resetTable = [&] {
        for (size_t index = 0; index < 64; ++index) table[index] = unrelated;
        table[64] = nullptr;
        codeGraphs.clear();
    };
    const auto makeGetter = [&](Byte* entry, int32_t field, Byte* callee) {
        const Byte code[] = {0x53,0x48,0x83,0xec,0x20,0x48,0x8b,0x81,0,0,0,0,
            0x48,0x8b,0xd9,0x48,0x85,0xc0,0x75,0x0c,0xe8,0,0,0,0,
            0x48,0x89,0x83,0,0,0,0,0x48,0x83,0xc4,0x20,0x5b,0xc3};
        std::memcpy(entry, code, sizeof(code));
        std::memcpy(entry + 8, &field, 4); std::memcpy(entry + 28, &field, 4);
        const auto relative = static_cast<int32_t>(callee - (entry + 25));
        std::memcpy(entry + 21, &relative, 4);
    };
    auto first = image.code.begin, second = image.code.begin + 128;
    for (const int32_t field : {0x78, 0x178, 0x288}) {
        for (const size_t slot : {1u, 17u, 25u, 43u}) {
            resetTable(); makeGetter(first, field, fallback); table[slot] = first;
            check(slotFor(table, first) == table + slot);
            check(fontGetterFrom(table, fallback) == first);
            check(uniqueMethodCalling(table, fallback) == first);
            check(!uniqueEntryCallTo(table, fallback)); // Entry is conditional, not a linear deleting thunk.
        }
    }
    resetTable(); makeGetter(first, 0x78, fallback); table[17] = first; table[25] = first;
    check(!slotFor(table, first)); // Folded aliases cannot choose a patch slot.
    resetTable(); makeGetter(first, 0x78, fallback); makeGetter(second, 0x178, fallback);
    table[17] = first; table[18] = second;
    check(!fontGetterFrom(table, fallback) && !uniqueMethodCalling(table, fallback) && !uniqueEntryCallTo(table, fallback));
    resetTable(); makeGetter(first, 0x78, unrelated); table[17] = first;
    check(!fontGetterFrom(table, fallback));
    makeGetter(first, 0x78, fallback); first[7] = 0x82; // Reads field via RDX, an extra incoming argument.
    codeGraphs.clear(); check(!fontGetterFrom(table, fallback));
    resetTable(); makeGetter(first, 0x79, fallback); table[17] = first;
    check(!fontGetterFrom(table, fallback)); // Misaligned cache member.
    resetTable(); makeGetter(first, 0x78, fallback); table[17] = first;
    first[31] = 0x01; codeGraphs.clear();
    check(!fontGetterFrom(table, fallback)); // Read and write use different fields.
    const auto makeThunk = [&](Byte* entry) {
        entry[0] = 0x48; entry[1] = 0x8b; entry[2] = 0xd9; entry[3] = 0xe8;
        const auto relative = static_cast<int32_t>(fallback - (entry + 8));
        std::memcpy(entry + 4, &relative, 4); entry[8] = 0xc3;
    };
    resetTable(); makeThunk(first); table[40] = first;
    check(uniqueEntryCallTo(table, fallback) == first + 3);
    makeThunk(second); table[41] = second;
    check(!uniqueEntryCallTo(table, fallback));
    // Allocation size comes from a proven allocator -> constructor transfer,
    // with the constructor referring to the exact font RTTI table.
    auto fontFactory = image.code.begin + 1536, fontCtor = image.code.begin + 1664;
    const auto makeFontFactory = [&](uint32_t size) {
        const Byte code[] = {0xb9,0,0,0,0,0xe8,0,0,0,0,0x48,0x8b,0xc8,0xe8,0,0,0,0,0xc3};
        std::memcpy(fontFactory, code, sizeof(code)); std::memcpy(fontFactory + 1, &size, 4);
        const auto allocatorCall = static_cast<int32_t>(fallback - (fontFactory + 10));
        const auto constructorCall = static_cast<int32_t>(fontCtor - (fontFactory + 18));
        std::memcpy(fontFactory + 6, &allocatorCall, 4); std::memcpy(fontFactory + 14, &constructorCall, 4);
        const Byte constructor[] = {0x48,0x8d,0x05,0,0,0,0,0x48,0x89,0x01,0xc3};
        std::memcpy(fontCtor, constructor, sizeof(constructor));
        const auto tableReference = static_cast<int32_t>(reinterpret_cast<Byte*>(table) - (fontCtor + 7));
        std::memcpy(fontCtor + 3, &tableReference, 4); codeGraphs.clear();
    };
    for (const uint32_t size : {0x168u, 0x198u, 0x280u}) {
        makeFontFactory(size);
        const auto allocation = fontAllocation(fontFactory, table);
        check(allocation.size == size && allocation.constructor == fontCtor);
        UIFontCopy copy(size, 9);
        check(reinterpret_cast<uintptr_t>(copy.object) % 16 == 0 && copy.methods.size() == 10);
        check(copy.object >= copy.storage.get() && copy.object + size <= copy.storage.get() + size + 15);
        std::memset(copy.object, 0x5a, size); // Entire discovered object fits.
    }
    for (const uint32_t size : {0u, 0x100u, 0x169u, 65544u}) {
        makeFontFactory(size); check(!fontAllocation(fontFactory, table).size);
    }
    makeFontFactory(0x198); check(!fontAllocation(fontFactory, table + 1).size);
    makeFontFactory(0x198); fontFactory[12] = 0xca; codeGraphs.clear(); // RCX receives RDX, not the allocation.
    check(!fontAllocation(fontFactory, table).size);
    // English and protected output drawing must leave the source argument on
    // the native path without extra getters or temporary string operations.
    diagnostic = false;
    original = +[](void*, void* out) -> void* { calls.fetch_add(1); std::memset(out, 0, 16); return out; };
    constructString = +[](void* out) { replacements.fetch_add(1); std::memset(out, 0, 16); };
    assignUtf8 = +[](void*, const char*, int64_t, int64_t) { replacements.fetch_add(1); };
    destroyString = +[](void*) { replacements.fetch_add(1); };
    originalCachedLabelDraw = +[](void*, void*, float, float, float, float, void* source) {
        if (source) excluded.fetch_add(1);
    };
    alignas(8) Byte nativeSource[16]{};
    for (bool chinese : {false, true}) {
        enabled = chinese; outputDepth = chinese ? 1 : 0;
        for (void* source : {static_cast<void*>(nullptr), static_cast<void*>(nativeSource)}) {
            calls = replacements = excluded = 0;
            drawCachedLabel(nullptr, nullptr, 0, 0, 100, 20, source);
            check(calls == 0 && replacements == 0 && excluded == (source ? 1u : 0u));
        }
    }
    outputDepth = 0;
    enabled = true;
    calls = replacements = excluded = 0;
    drawCachedLabel(nullptr, nullptr, 0, 0, 100, 20, nullptr);
    check(calls == 1 && replacements == 1 && excluded == 1);
    // The production Chinese path gets one native temporary, paints it and
    // destroys it once; it must not fetch a second copy solely for diagnostics.
    // A synchronous native display setter can dispose another queued label.
    // Protect that allocation so any later stale dereference fails this process.
    auto views = static_cast<Byte*>(VirtualAlloc(nullptr, 8192, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE));
    check(views != nullptr);
    discardedLabel = views + 4096;
    std::array<Byte, 0x2000> node{};
    auto nodeAddress = node.data();
    for (auto view : {views, discardedLabel}) {
        std::memcpy(view + 0x7f0, &nodeAddress, sizeof(nodeAddress));
        const int variant = 3;
        std::memcpy(view + 0x378, &variant, sizeof(variant));
        std::memcpy(view + 0x358, &nodeAddress, sizeof(nodeAddress));
    }
    const auto backing = [](Byte* data, const char* value) {
        const int64_t length = static_cast<int64_t>(std::strlen(value)) + 1;
        std::memcpy(data + 0x18, &value, sizeof(value));
        std::memcpy(data + 0x30, &length, sizeof(length));
    };
    backing(lifecyclePathBacking, "/ui/dialogs/audit/label");
    backing(lifecycleTextBacking, "File");
    auto pathData = lifecyclePathBacking;
    std::memcpy(lifecyclePath, &pathData, sizeof(pathData));
    nativeNodePath = +[](void*, void*) -> void* { return lifecyclePath; };
    nativeLabelParagraph = +[](void*, void* out, int64_t) -> void* {
        auto data = lifecycleTextBacking; std::memcpy(out, &data, sizeof(data)); return out;
    };
    originalLabelText = +[](void*, void*) {
        ++labelRebuilds;
        labelSources.erase(discardedLabel);
        DWORD old{};
        labelGuarded = VirtualProtect(discardedLabel, 4096, PAGE_NOACCESS, &old) != FALSE;
    };
    labelSources[views] = labelSources[discardedLabel] = "File";
    dictionary["File"] = "文件";
    enabled = false; displayPainted = false;
    initializationState = InitializationState::ready; displayThread = GetCurrentThreadId();
    TDCH_SetEnabled(1);
    check(labelRebuilds == 1 && labelGuarded);
    labelSources.clear();
    check(VirtualFree(views, 0, MEM_RELEASE) != FALSE);
    // Static cascade headings share SelectorLook with parameter menus but have
    // no binding. Exercise the exact dispatch used by cached native painting.
    dictionary["Display"] = "显示";
    dictionary["Layout"] = "布局";
    {
        TabTextScope userTabs({false, true});
        check(lookupDisplay("Display").empty());
        {
            TabTextScope nestedSystemTabs({false, false});
            check(lookupDisplay("Display") == "显示");
        }
        check(lookupDisplay("Display").empty());
    }
    check(lookupDisplay("Display") == "显示" && !protectedTabScope);
    displayCatalogGeneration.fetch_add(1);
    enabled = true; choiceActive = false; tableScope = false; outputDepth = 0;
    bool cascade = false;
    check(selectorPaintDisplay("Display", SelectorScope::unknown, "", cascade) == "显示" && cascade);
    check(selectorPaintDisplay("Layout", SelectorScope::unknown, "", cascade) == "布局" && cascade);
    check(selectorPaintDisplay("Display", SelectorScope::custom, "", cascade).empty() && !cascade);
    choiceActive = true;
    check(selectorPaintDisplay("Display", SelectorScope::unknown, "", cascade).empty() && !cascade);
    choiceActive = false; tableScope = true;
    check(selectorPaintDisplay("Layout", SelectorScope::unknown, "", cascade).empty() && !cascade);
    tableScope = false;
    {
        OutputScope output;
        check(selectorPaintDisplay("Display", SelectorScope::unknown, "", cascade).empty());
        check(selectorPaintDisplay("Layout", SelectorScope::builtin, "", cascade).empty());
    }
    enabled = false;
    check(selectorPaintDisplay("Display", SelectorScope::unknown, "", cascade).empty());
    check(selectorPaintDisplay("Layout", SelectorScope::builtin, "", cascade).empty());
    enabled = true;
    check(selectorPaintDisplay("Display", SelectorScope::builtin, "", cascade) == "显示" && !cascade);
    // A protected user label must pass through without populating the display
    // cache or allocating large UTF-16/UTF-8 lookup buffers. The old path made
    // nine such allocations despite never displaying the resulting translation.
    std::array<Byte, 0x800> userLabel{};
    std::array<Byte, 0x38> userBacking{};
    std::array<Byte, 16> userSource{};
    const std::string userText(4096, 'x');
    const char* userChars = userText.c_str();
    const int64_t userBytes = static_cast<int64_t>(userText.size() + 1);
    Byte* userData = userBacking.data();
    std::memcpy(userBacking.data() + 0x18, &userChars, sizeof(userChars));
    std::memcpy(userBacking.data() + 0x30, &userBytes, sizeof(userBytes));
    std::memcpy(userSource.data(), &userData, sizeof(userData));
    originalLabelText = +[](void*, void*) { ++auditProtectedSetterCalls; };
    diagnostic = false;
    auditWatchLargeAllocations = true;
    translatedLabelText(userLabel.data(), userSource.data());
    auditWatchLargeAllocations = false;
    check(auditLargeAllocations == 0);
    check(auditProtectedSetterCalls == 1 && text(userSource.data()) == userText);
    std::array<Byte, 0x850> userHelp{};
    originalHelpText = +[](void*, void*) { ++auditProtectedSetterCalls; };
    auditWatchLargeAllocations = true;
    translatedHelpText(userHelp.data(), userSource.data());
    auditWatchLargeAllocations = false;
    check(auditLargeAllocations == 0);
    check(auditProtectedSetterCalls == 2 && text(userSource.data()) == userText);
    // English, render output and unbound titles/icons require no text copy.
    // Verify that the original native argument and its bytes survive intact.
    originalNodeCaptionString = +[](void*, void*, void* source) { ++auditCaptionDraws; auditCaptionSource = source; };
    original = +[](void*, void* output) -> void* { return output; };
    for (int mode = 0; mode < 3; ++mode) {
        enabled = mode != 1;
        outputDepth = mode == 2 ? 1u : 0u;
        nodeCaptionSubject = nodeIconSubject = mode == 0 ? nullptr : reinterpret_cast<Byte*>(1);
        auditLargeAllocations = 0; auditCaptionDraws = 0;
        auditWatchLargeAllocations = true;
        drawNodeCaptionString(nullptr, nullptr, userSource.data());
        void* icon = translatedNodeIcon(nullptr, userSource.data());
        auditWatchLargeAllocations = false;
        check(auditLargeAllocations == 0);
        check(auditCaptionDraws == 1 && auditCaptionSource == userSource.data() && icon == userSource.data());
        check(text(userSource.data()) == userText);
    }
    outputDepth = 0; nodeCaptionSubject = nodeIconSubject = nullptr;
    // Exercise the substituted path as well: only native temporaries change.
    std::array<Byte, 0x600> captionNode{};
    auto captionTable = reinterpret_cast<void**>(image.rdata.begin + 1024);
    Byte* locator = image.rdata.begin + 1200;
    Byte* descriptor = image.rdata.begin + 1280;
    const uint32_t locatorSignature = 1;
    const auto locatorRva = static_cast<uint32_t>(locator - image.base);
    const auto descriptorRva = static_cast<uint32_t>(descriptor - image.base);
    std::memset(locator, 0, 24);
    std::memcpy(locator, &locatorSignature, 4);
    std::memcpy(locator + 12, &descriptorRva, 4);
    std::memcpy(locator + 20, &locatorRva, 4);
    std::memcpy(descriptor + 16, ".?AVTOP_Noise@@", sizeof(".?AVTOP_Noise@@"));
    captionTable[-1] = locator;
    std::memcpy(captionNode.data(), &captionTable, sizeof(captionTable));
    constructString = +[](void* out) { std::memset(out, 0, 16); };
    destroyString = +[](void*) {};
    assignUtf8 = +[](void* out, const char* chars, int64_t bytes, int64_t) {
        auditAssignedText.assign(chars, static_cast<size_t>(bytes));
        const char* data = auditAssignedText.c_str(); const int64_t size = bytes + 1;
        std::memcpy(auditDisplayBacking + 0x18, &data, sizeof(data));
        std::memcpy(auditDisplayBacking + 0x30, &size, sizeof(size));
        auto backing = auditDisplayBacking; std::memcpy(out, &backing, sizeof(backing));
    };
    originalNodeCaptionString = +[](void*, void*, void* source) { auditDrawnText = text(source); };
    backing(userBacking.data(), "noise7");
    backing(lifecyclePathBacking, "/project1/noise7");
    nodeCaptionSubject = nodeIconSubject = captionNode.data(); enabled = true;
    nodeDictionary[".?AVTOP_Noise@@"] = {{"noise", "噪波"}};
    drawNodeCaptionString(nullptr, nullptr, userSource.data());
    check(auditDrawnText == "噪波7" && text(userSource.data()) == "noise7");
    nodeIconDictionary[".?AVTOP_Noise@@"]["noise7"] = "噪波";
    std::array<Byte, 16> iconOutput = userSource;
    check(translatedNodeIcon(nullptr, iconOutput.data()) == iconOutput.data());
    check(text(iconOutput.data()) == "噪波" && text(userSource.data()) == "noise7");
    nodeCaptionSubject = nodeIconSubject = nullptr;
    std::cout << checks << " resolver contract checks passed; moved slots/fields and ambiguity; synthetic code never executed\n";
    return 0;
} catch (const std::exception& error) { std::cerr << error.what() << '\n'; return 1; }
