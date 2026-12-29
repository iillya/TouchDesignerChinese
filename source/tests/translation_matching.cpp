// Behavioral cases from the Nuke port: ambiguity, critical words and captures.
#include "../native/translation_matching.h"
#include "../native/translation_templates.h"
#include "../native/signature_search.h"
#include "../native/host_image.h"
#include <chrono>
#include <fstream>
#include <random>
#include <cstring>
#include <cstdint>
#include <iostream>
#include <stdexcept>

namespace {
const unsigned char* referenceSearch(const unsigned char* data, size_t size, const std::vector<int>& signature) {
    if (signature.size() < 32 || signature.front() < 0 || signature.size() > size) return nullptr;
    const unsigned char* found = nullptr;
    for (size_t offset = 0; offset <= size - signature.size(); ++offset) {
        bool matches = true;
        for (size_t i = 0; i < signature.size(); ++i)
            if (signature[i] >= 0 && data[offset + i] != signature[i]) { matches = false; break; }
        if (matches) { if (found) return nullptr; found = data + offset; }
    }
    return found;
}
}

int main(int argc, char** argv) try {
    int checks = 0;
    const auto check = [&](bool value) { ++checks; if (!value) throw std::runtime_error("Matching check " + std::to_string(checks)); };
    std::vector<unsigned char> header(1024);
    IMAGE_DOS_HEADER dos{};
    dos.e_magic = IMAGE_DOS_SIGNATURE; dos.e_lfanew = 128;
    IMAGE_NT_HEADERS64 imageHeader{};
    imageHeader.Signature = IMAGE_NT_SIGNATURE; imageHeader.FileHeader.Machine = IMAGE_FILE_MACHINE_AMD64;
    imageHeader.FileHeader.NumberOfSections = 3; imageHeader.FileHeader.SizeOfOptionalHeader = sizeof(imageHeader.OptionalHeader);
    imageHeader.OptionalHeader.Magic = IMAGE_NT_OPTIONAL_HDR64_MAGIC;
    imageHeader.OptionalHeader.SizeOfImage = 16384; imageHeader.OptionalHeader.SizeOfHeaders = 1024;
    std::memcpy(header.data(), &dos, sizeof(dos));
    std::memcpy(header.data() + 128, &imageHeader, sizeof(imageHeader));
    const size_t sectionOffset = 128 + sizeof(imageHeader);
    for (size_t i = 0; i < 3; ++i) {
        IMAGE_SECTION_HEADER section{};
        const char* names[] = {".text", ".data", ".rdata"};
        std::memcpy(section.Name, names[i], std::strlen(names[i]));
        section.VirtualAddress = static_cast<DWORD>((i + 1) * 4096);
        section.Misc.VirtualSize = 4096;
        section.Characteristics = IMAGE_SCN_MEM_READ | (i ? 0 : IMAGE_SCN_MEM_EXECUTE);
        std::memcpy(header.data() + sectionOffset + i * sizeof(section), &section, sizeof(section));
    }
    TDImage::Layout layout{};
    check(TDImage::parse(header.data(), header.size(), layout) && layout.code.offset == 4096 && layout.rdata.size == 4096);
    for (size_t length = 0; length < sectionOffset + 3 * sizeof(IMAGE_SECTION_HEADER); ++length)
        check(!TDImage::parse(header.data(), length, layout));
    auto malformed = header;
    const auto mutate = [&](size_t offset, uint32_t value) {
        malformed = header; std::memcpy(malformed.data() + offset, &value, sizeof(value));
        check(!TDImage::parse(malformed.data(), malformed.size(), layout) && !layout.size);
    };
    mutate(0x3c, 0x7fffffff); // unbounded NT offset
    mutate(128, 0); // wrong signature
    mutate(128 + 6, 0xffffffff); // oversized section count
    mutate(128 + 24 + 56, 1); // sections outside image
    mutate(sectionOffset + 8, 0xffffffff); // virtual-size overflow
    mutate(sectionOffset + 12, 0xffffffff); // virtual-address overflow
    mutate(sectionOffset + 36, IMAGE_SCN_MEM_READ); // non-executable code section
    mutate(sectionOffset + sizeof(IMAGE_SECTION_HEADER) + 12, 4096); // .data overlaps .text
    mutate(sectionOffset + 2 * sizeof(IMAGE_SECTION_HEADER) + 12, 8192); // .rdata overlaps .data
    mutate(sectionOffset + 12, 512); // section overlaps headers
    check(!TDImage::contains(16, 17, 0) && !TDImage::contains(16, 15, 2));
    check(TDSignatures::pattern(" 48\t?? aF\r\n") == std::vector<int>({0x48, -1, 0xaf}));
    for (const auto invalid : {"", " ", "4", "GG", "1ff", "-1", "??x", "0x48", "4g", "48;"})
        check(TDSignatures::pattern(invalid).empty());
    TDMatching::Catalog words;
    words.add(L"Parameter Transformations", L"参数变换");
    words.add(L"Enable Background Preview", L"启用背景预览");
    words.add(L"Maximum Render Quality 10", L"最高渲染质量 10");
    words.add(L"Layout Mode", L"布局模式");
    words.finalize();
    check(words.equivalent(L" LAYOUT   MODE ").translation == L"布局模式");
    check(words.equivalent(L"layout_mode").translation == L"布局模式");
    check(words.equivalent(L"Ｌａｙｏｕｔ Ｍｏｄｅ").translation == L"布局模式");
    check(words.fuzzy(L"Parameter Transformatons") == L"参数变换");
    check(words.fuzzy(L"Disable Background Preview").empty());
    check(words.fuzzy(L"Maximum Render Quality 11").empty());
    check(words.fuzzy(L"Minimum Render Quality 10").empty());
    check(words.fuzzy(L"/Layout/Mode").empty());
    check(words.fuzzy(L"Layout Mode %1").empty());
    check(words.fuzzy(L"x + Layout Mode").empty());
    check(words.fuzzy(std::wstring(193, L'a')).empty());
    TDMatching::Catalog ambiguous;
    ambiguous.add(L"Render Color Mode", L"颜色模式");
    ambiguous.add(L"render color mode", L"彩色模式");
    ambiguous.add(L"Render-Color-Mode", L"另一模式");
    ambiguous.finalize();
    check(ambiguous.equivalent(L"RENDER COLOR MODE").decided);
    check(ambiguous.equivalent(L"RENDER COLOR MODE").translation.empty());
    check(ambiguous.equivalent(L"render_color_mode").translation.empty());
    check(ambiguous.fuzzy(L"Render Colour Mode").empty());
    TDTemplates::Catalog sentences;
    TDMatching::Catalog identifiers;
    identifiers.add(L"Top", L"上");
    identifiers.add(L"Pop", L"弹出");
    identifiers.finalize();
    check(identifiers.equivalent(L"TOP").translation == L"TOP");
    check(identifiers.equivalent(L"POP").translation == L"POP");
    check(identifiers.equivalent(L"Top").translation == L"上");
    check(identifiers.equivalent(L"Pop").translation == L"弹出");
    check(identifiers.fuzzy(L"TOP").empty());
    check(identifiers.equivalent(L"CHOP").translation == L"CHOP");
    sentences.add(L"Undo %1", L"撤销 %1");
    sentences.add(L"Save to \"%1\" before you quit?", L"退出前要保存到“%1”吗？");
    check(sentences.translate(L"Save to \"用户项目.toe\" before you quit?") == L"退出前要保存到“用户项目.toe”吗？");
    check(sentences.translate(L"Save to \"C:/用户/my project.toe\" before you quit?") == L"退出前要保存到“C:/用户/my project.toe”吗？");
    check(sentences.translate(L"Save to \"file.toe\" before you quit? extra").empty());
    sentences.add(L"The file '%1' cannot be copied to '%2'.", L"无法将文件“%1”复制到“%2”。");
    sentences.add(L"The file '%1' refers to '%1'.", L"文件“%1”指向“%1”。");
    check(sentences.translate(L"Undo Create noiseTOP") == L"撤销 Create noiseTOP");
    check(sentences.translate(L"Undo /project1/noise1").empty());
    check(sentences.translate(L"The file 'C:/用户/a.toe' cannot be copied to 'D:/Backup/a.toe'.") == L"无法将文件“C:/用户/a.toe”复制到“D:/Backup/a.toe”。");
    check(sentences.translate(L"The file 'node1' refers to 'node1'.") == L"文件“node1”指向“node1”。");
    check(sentences.translate(L"The file 'node1' refers to 'node2'.").empty());
    check(sentences.translate(L"prefix The file 'node1' refers to 'node1'.").empty());
    check(sentences.translate(L"The file 'node1' refers to 'node1'. suffix").empty());
    check(sentences.translate(L"The file '<script>' cannot be copied to 'target'.").empty());
    check(sentences.translate(L"The file 'a\nb' cannot be copied to 'target'.").empty());
    TDTemplates::Catalog rejected;
    rejected.add(L"The file '%1' cannot be copied to '%2'.", L"无法复制 %1");
    rejected.add(L"The file '%1' cannot be copied to '%2'.", L"无法复制 %1 %2 %2");
    rejected.add(L"The file '%1%2' cannot be copied elsewhere.", L"无法复制 %1 %2");
    check(rejected.translate(L"The file 'a' cannot be copied to 'b'.").empty());
    TDTemplates::Catalog collision;
    collision.add(L"The file '%1' cannot be copied to '%2'.", L"无法将 %1 复制到 %2");
    collision.add(L"The file '%1' cannot be copied to '%2'.", L"%2 无法接收 %1");
    check(collision.translate(L"The file 'a' cannot be copied to 'b'.").empty());
    TDTemplates::Catalog reorder;
    reorder.add(L"The file '%1' cannot be copied to '%2'.", L"%2 无法接收 %1");
    check(reorder.translate(L"The file 'a' cannot be copied to 'b'.") == L"b 无法接收 a");
    check(reorder.translate(L"The file 'a' cannot be copied to 'b' cannot be copied to 'c'.").empty());
    check(sentences.translate(L"The file 'a' cannot be copied to 'b' cannot be copied to 'c'.").empty());
    TDTemplates::Catalog sameOutput;
    sameOutput.add(L"The file %1 to %2 is unavailable.", L"%1 to %2 无法使用");
    check(sameOutput.translate(L"The file a to b to c is unavailable.") == L"a to b to c 无法使用");
    check(reorder.translate(std::wstring(2049, L'a')).empty());
    TDTemplates::Catalog specials;
    specials.add(L"%1 Load errors.", L"%1 加载错误。");
    check(specials.translate(L"18:27:55 Load errors.") == L"18:27:55 加载错误。");
    check(specials.translate(L"00:00:00 Load errors.") == L"00:00:00 加载错误。");
    check(specials.translate(L"23:59:59 Load errors.") == L"23:59:59 加载错误。");
    check(specials.translate(L"24:00:00 Load errors.").empty());
    check(specials.translate(L"18:60:00 Load errors.").empty());
    check(specials.translate(L"18:00:60 Load errors.").empty());
    check(specials.translate(L"8:27:55 Load errors.").empty());
    check(specials.translate(L"/project1/Load errors.").empty());
    check(specials.translate(L"node1 Load errors.").empty());
    check(specials.translate(L"18:27:55 Load errors. suffix").empty());
    std::mt19937 random(20261007);
    for (int iteration = 0; iteration < 2000; ++iteration) {
        std::vector<unsigned char> bytes(32 + random() % 1024);
        for (auto& value : bytes) value = static_cast<unsigned char>(random() % 16);
        const auto length = static_cast<size_t>(1 + random() % 120);
        std::vector<int> signature(length);
        for (auto& value : signature) value = random() % 4 ? static_cast<int>(random() % 16) : -1;
        if (length <= bytes.size() && iteration % 2) {
            const auto offset = random() % (bytes.size() - length + 1);
            for (size_t i = 0; i < length; ++i) if (signature[i] >= 0) bytes[offset + i] = static_cast<unsigned char>(signature[i]);
        }
        check(TDSignatures::unique(bytes.data(), bytes.size(), signature) == referenceSearch(bytes.data(), bytes.size(), signature));
    }
    std::vector<unsigned char> repeated(64, 7);
    check(TDSignatures::unique(repeated.data(), repeated.size(), std::vector<int>(32, 7)) == nullptr);
    check(TDSignatures::unique(repeated.data(), 32, std::vector<int>(32, 7)) == repeated.data());
    if (argc == 3) {
        // File-backed .text is enough to compare both search algorithms. This
        // check never loads or modifies the inspected host library.
        std::ifstream file(argv[1], std::ios::binary), profile(argv[2]);
        check(file.good() && profile.good());
        std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(file)), {});
        const auto read32 = [&](size_t offset) { check(offset + 4 <= bytes.size()); uint32_t value; std::memcpy(&value, bytes.data() + offset, 4); return value; };
        const auto nt = read32(0x3c);
        check(nt + 24 <= bytes.size());
        uint16_t count{}, optionalSize{};
        std::memcpy(&count, bytes.data() + nt + 6, 2);
        std::memcpy(&optionalSize, bytes.data() + nt + 20, 2);
        size_t start = 0, size = 0;
        for (uint16_t i = 0; i < count; ++i) {
            const size_t section = nt + 24 + optionalSize + i * 40;
            check(section + 40 <= bytes.size());
            if (!std::memcmp(bytes.data() + section, ".text\0", 6)) { size = read32(section + 16); start = read32(section + 20); }
        }
        check(size && start <= bytes.size() && size <= bytes.size() - start);
        std::vector<std::vector<int>> patterns;
        std::string line;
        while (std::getline(profile, line)) {
            if (!line.empty() && line.back() == '\r') line.pop_back();
            if (line == "@derive-v1") continue;
            auto signature = TDSignatures::pattern(line);
            check(!signature.empty());
            patterns.push_back(std::move(signature));
        }
        std::vector<const unsigned char*> reference;
        const auto began = std::chrono::steady_clock::now();
        for (const auto& pattern : patterns) reference.push_back(referenceSearch(bytes.data() + start, size, pattern));
        const auto middle = std::chrono::steady_clock::now();
        for (size_t i = 0; i < patterns.size(); ++i)
            check(TDSignatures::unique(bytes.data() + start, size, patterns[i]) == reference[i]);
        const auto end = std::chrono::steady_clock::now();
        std::cout << patterns.size() << " host signatures identical; reference_ms="
                  << std::chrono::duration<double, std::milli>(middle - began).count() << " indexed_ms="
                  << std::chrono::duration<double, std::milli>(end - middle).count() << '\n';
    }
    std::cout << checks << " matching/template checks passed\n";
    return 0;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 2;
}
