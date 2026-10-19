// Read-only PE mapping: does not execute the host's entry point or install hooks.
#include "../native/host_image.h"
#include "../native/signature_search.h"
#include "../native/instruction_graph.h"
#include <filesystem>
#include <fstream>
#include <string>
#include <iostream>

int wmain(int argc, wchar_t** argv) {
    if (argc != 5) { std::cerr << "host-dll profile entry-index target-index\n"; return 1; }
    HMODULE module = LoadLibraryExW(argv[1], nullptr, DONT_RESOLVE_DLL_REFERENCES);
    if (!module) return 2;
    struct Mapping { HMODULE handle; ~Mapping() { FreeLibrary(handle); } } mapping{module};
    const auto base = reinterpret_cast<const unsigned char*>(module);
    TDImage::Layout layout{};
    MEMORY_BASIC_INFORMATION memory{};
    if (!VirtualQuery(base, &memory, sizeof(memory)) || !TDImage::parse(base, (std::min)(memory.RegionSize, size_t{1048576}), layout)) return 3;
    std::ifstream input{std::filesystem::path(argv[2])};
    if (!input) return 4;
    std::vector<std::vector<int>> patterns;
    for (std::string line; std::getline(input, line);) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        auto signature = TDSignatures::pattern(line);
        if (signature.empty() && line != "@derive-v1") return 4;
        patterns.push_back(std::move(signature));
    }
    size_t entryIndex{}, targetIndex{};
    const auto index = [&](const wchar_t* value, size_t& result) {
        if (!*value) return false;
        for (; *value; ++value) {
            if (*value < L'0' || *value > L'9' || result > patterns.size()) return false;
            result = result * 10 + static_cast<size_t>(*value - L'0');
        }
        return result < patterns.size();
    };
    if (input.bad() || !index(argv[3], entryIndex) || !index(argv[4], targetIndex)) return 4;
    const auto code = base + layout.code.offset;
    const auto entry = TDSignatures::unique(code, layout.code.size, patterns[entryIndex]);
    const auto target = TDSignatures::unique(code, layout.code.size, patterns[targetIndex]);
    if (!entry || !target) return 5;
    DWORD64 imageBase{};
    const auto unwind = RtlLookupFunctionEntry(reinterpret_cast<DWORD64>(entry), &imageBase, nullptr);
    size_t length = patterns[entryIndex].size();
    if (unwind && imageBase == reinterpret_cast<DWORD64>(base) && base + unwind->BeginAddress == entry) length = unwind->EndAddress - unwind->BeginAddress;
    const auto graph = TDCode::decode(entry, length);
    std::cout << "entry=" << std::hex << entry - base << " target=" << target - base << " complete=" << graph.complete << '\n';
    ZydisFormatter formatter{}; ZydisFormatterInit(&formatter, ZYDIS_FORMATTER_STYLE_INTEL);
    for (size_t i = 0; i < (std::min)(size_t{30}, graph.instructions.size()); ++i) {
        const auto& instruction = graph.instructions[i]; char buffer[256]{};
        ZydisFormatterFormatInstruction(&formatter, &instruction.value, instruction.operands,
            instruction.value.operand_count_visible, buffer, sizeof(buffer), reinterpret_cast<ZyanU64>(instruction.address), nullptr);
        std::cout << std::hex << instruction.address - entry << ": " << buffer << '\n';
    }
    const auto forwarded = graph.forwardedCallTo(target, ZYDIS_REGISTER_R8);
    std::cout << "forwardedR8-rva=" << (forwarded ? static_cast<uint64_t>(forwarded - base) : 0) << '\n';
    for (size_t i = 0; i < graph.instructions.size(); ++i) {
        if (graph.instructions[i].value.mnemonic != ZYDIS_MNEMONIC_CALL || graph.instructions[i].relativeTarget() != target) continue;
        std::cout << "CALL CONTEXT\n";
        for (size_t j = i > 14 ? i - 14 : 0; j < (std::min)(i + 4, graph.instructions.size()); ++j) {
            const auto& instruction = graph.instructions[j]; char buffer[256]{};
            ZydisFormatterFormatInstruction(&formatter, &instruction.value, instruction.operands,
                instruction.value.operand_count_visible, buffer, sizeof(buffer), reinterpret_cast<ZyanU64>(instruction.address), nullptr);
            std::cout << std::hex << instruction.address - entry << ": " << buffer << '\n';
        }
    }
    return graph.complete ? 0 : 6;
}
