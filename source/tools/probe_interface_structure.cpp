// Resolve structural contracts in an inert PE mapping. No host entry points,
// allocators, constructors, script code or hooks are executed by this tool.
#include "../native/display_hook.cpp"
#include <iostream>

int wmain(int argc, wchar_t** argv) try {
    if (argc != 4) { std::cerr << "host-dll profile output-json\n"; return 1; }
    auto module = LoadLibraryExW(argv[1], nullptr, DONT_RESOLVE_DLL_REFERENCES);
    if (!module) return 2;
    struct Mapping { HMODULE value; ~Mapping() { FreeLibrary(value); } } mapping{module};
    if (!image.read()) return 3;
    std::string snapshot;
    if (!readResource(argv[2], 256 * 1024, snapshot)) return 4;
    std::istringstream input(snapshot);
    std::vector<std::string> definitions;
    for (std::string line; std::getline(input, line);) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        const auto signature = pattern(line);
        if (definitions.size() >= TDInterfaces::count ||
            (!(line == "@derive-v1" && TDInterfaces::structural(definitions.size())) &&
             (signature.size() < 32 || signature.front() < 0))) return 4;
        definitions.push_back(std::move(line));
    }
    if (!input.eof() || definitions.size() != TDInterfaces::count) return 4;
    indexTables();
    const auto method = [&](const char* type, size_t role) { return uniqueMethodSlot(type, definitions.at(role)); };
    const auto signature = [&](size_t role) { return uniqueSignature(pattern(definitions.at(role))); };
    std::map<std::string, uint64_t> results;
    bool passed = true;
    const auto record = [&](const char* name, size_t role, const void* address) {
        const bool valid = interfaceAssertion(definitions.at(role), address);
        results[name] = address ? static_cast<const Byte*>(address) - image.base : 0;
        results[std::string(name) + "-assertion"] = valid;
        passed = passed && valid;
    };
    auto draw = method(".?AVUI_FloaterInputField@@", 49), layout = method(".?AVPAN_TextureFeel@@", 5);
    auto tableLayout = feelOverride(".?AVPAN_TableFeel@@", layout);
    record("table-layout", 13, tableLayout ? *tableLayout : nullptr);
    auto choice = feelOverride(".?AVPSI2_CallbackMenu@@", draw, ".?AVUI_FloaterInputField@@");
    record("choice-draw", 29, choice ? *choice : nullptr);
    auto binding = memberMethod(".?AVPSI2_CallbackMenu@@", {{0x2e8, 0x1c}, {0x320, 0xd0}, {0x320, 0xd8}});
    record("choice-binding", 30, binding ? *binding : nullptr);
    const auto tooltip = panelTooltipBindingFrom(definitions.at(48));
    results["panel-tooltip-table"] = tooltip.table ? reinterpret_cast<Byte*>(tooltip.table) - image.base : 0;
    results["panel-tooltip-method-count"] = tooltip.methods;
    passed = passed && tooltip.table;
    auto viewer = feelOverride(".?AVfuse_viewerLocator@@", draw, ".?AVUI_FloaterInputField@@");
    record("node-viewer-draw", 53, viewer ? *viewer : nullptr);
    passed = passed && viewer && TDCode::memberReads(codeGraph(static_cast<Byte*>(*viewer))).has({0x100});
    const auto textTables = tables(".?AVUI_Text@@", 0), fonts = tables(".?AVGX_Font@@", 0);
    auto factory = textTables.size() == 1 && fonts.size() == 1 ? defaultFontFrom(textTables.front(), fonts.front(), signature(67), signature(68)) : nullptr;
    record("default-font", 64, factory);
    const auto allocation = factory ? fontAllocation(factory, fonts.front()) : FontAllocation{};
    record("font-constructor", 65, allocation.constructor);
    auto destructor = fonts.size() == 1 ? fontDestructorFrom(fonts.front()) : nullptr;
    record("font-destructor", 66, destructor);
    results["font-cow-layout-verified"] = factory && fontLayoutCompatible(factory, allocation.constructor, fonts.front(), signature(68));
    passed = passed && results["font-cow-layout-verified"];
    record("font-getter", 63, factory ? fontGetterFrom(textTables.front(), factory) : nullptr);
    record("font-update", 70, fonts.size() == 1 ? uniqueMethodCalling(fonts.front(), signature(69)) : nullptr);
    auto toggle = method(".?AVUI_ParmToggleThumbLook@@", 26);
    const auto off = toggle ? literalCall(static_cast<Byte*>(*toggle), "Off") : nullptr;
    const auto on = toggle ? literalCall(static_cast<Byte*>(*toggle), "On") : nullptr;
    record("ascii-draw", 27, off && on && off->relativeTarget() == on->relativeTarget() ? off->relativeTarget() : nullptr);
    constexpr const char* helpType = ".?AV?$TextView@VUI_TextMultiSlugView@@@@";
    auto paragraph = method(helpType, 17);
    const auto helpTables = tables(helpType, 0);
    auto recordSlot = paragraph && helpTables.size() == 1 ? virtualTarget(helpTables.front(), static_cast<Byte*>(*paragraph)) : nullptr;
    record("paragraph-record", 38, recordSlot ? *recordSlot : nullptr);
    results["font-object-size"] = allocation.size;
    results["font-method-count"] = fonts.size() == 1 ? tableLength(fonts.front()) : 0;
    const bool noHooks = slots.empty() && boundaries.empty() && toggleCalls.empty() && tooltipCalls.empty() && initializationState == InitializationState::idle;
    passed = passed && allocation.size && noHooks;
    std::ofstream output{std::filesystem::path(argv[3])};
    output << "{\n  \"passed\":" << (passed ? "true" : "false") << ",\n  \"readOnly\":" << (noHooks ? "true" : "false") << ",\n  \"resolved\":{\n";
    size_t index{};
    for (const auto& item : results) {
        if (index++) output << ",\n";
        output << "    \"" << item.first << "\":" << item.second;
    }
    output << "\n  }\n}\n";
    if (!output.good()) return 6;
    std::cout << "Structural interfaces " << (passed ? "verified" : "rejected") << "; host code not executed\n";
    return passed ? 0 : 5;
} catch (const std::exception& error) { std::cerr << error.what() << '\n'; return 7; }
