#pragma once
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <cstddef>
#include <cstring>

namespace TDImage {
struct Section { size_t offset{}, size{}; };
struct Layout { size_t size{}; Section code{}, data{}, rdata{}; };

inline bool contains(size_t size, size_t offset, size_t length) {
    return offset <= size && length <= size - offset;
}

// Validate the complete header before following any image-relative pointer.
// The input is a bounded copy of the loaded module's readable header region.
inline bool parse(const unsigned char* bytes, size_t count, Layout& result) {
    result = {};
    if (!bytes || count < sizeof(IMAGE_DOS_HEADER)) return false;
    IMAGE_DOS_HEADER dos{};
    std::memcpy(&dos, bytes, sizeof(dos));
    if (dos.e_magic != IMAGE_DOS_SIGNATURE || dos.e_lfanew < static_cast<LONG>(sizeof(dos))) return false;
    const auto ntOffset = static_cast<size_t>(dos.e_lfanew);
    if (!contains(count, ntOffset, sizeof(IMAGE_NT_HEADERS64))) return false;
    IMAGE_NT_HEADERS64 nt{};
    std::memcpy(&nt, bytes + ntOffset, sizeof(nt));
    if (nt.Signature != IMAGE_NT_SIGNATURE || nt.FileHeader.Machine != IMAGE_FILE_MACHINE_AMD64 ||
        nt.OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR64_MAGIC ||
        nt.FileHeader.SizeOfOptionalHeader < sizeof(IMAGE_OPTIONAL_HEADER64) ||
        !nt.FileHeader.NumberOfSections || nt.FileHeader.NumberOfSections > 96 ||
        !nt.OptionalHeader.SizeOfImage || nt.OptionalHeader.SizeOfHeaders > nt.OptionalHeader.SizeOfImage ||
        nt.OptionalHeader.NumberOfRvaAndSizes > IMAGE_NUMBEROF_DIRECTORY_ENTRIES)
        return false;
    const auto sections = ntOffset + sizeof(DWORD) + sizeof(IMAGE_FILE_HEADER) + nt.FileHeader.SizeOfOptionalHeader;
    const auto tableSize = static_cast<size_t>(nt.FileHeader.NumberOfSections) * sizeof(IMAGE_SECTION_HEADER);
    if (!contains(count, sections, tableSize) ||
        !contains(nt.OptionalHeader.SizeOfHeaders, sections, tableSize)) return false;
    Layout layout{nt.OptionalHeader.SizeOfImage};
    if (nt.OptionalHeader.NumberOfRvaAndSizes > IMAGE_DIRECTORY_ENTRY_IMPORT) {
        const auto& imports = nt.OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
        if (!contains(layout.size, imports.VirtualAddress, imports.Size) ||
            (imports.Size && (!imports.VirtualAddress || imports.Size < sizeof(IMAGE_IMPORT_DESCRIPTOR)))) return false;
    }
    Section occupied[96]{};
    for (unsigned i = 0; i < nt.FileHeader.NumberOfSections; ++i) {
        IMAGE_SECTION_HEADER section{};
        std::memcpy(&section, bytes + sections + i * sizeof(section), sizeof(section));
        if (!contains(layout.size, section.VirtualAddress, section.Misc.VirtualSize)) return false;
        if (section.Misc.VirtualSize) {
            if (section.VirtualAddress < nt.OptionalHeader.SizeOfHeaders) return false;
            for (unsigned prior = 0; prior < i; ++prior)
                if (occupied[prior].size && section.VirtualAddress < occupied[prior].offset + occupied[prior].size &&
                    occupied[prior].offset < static_cast<size_t>(section.VirtualAddress) + section.Misc.VirtualSize) return false;
        }
        occupied[i] = {section.VirtualAddress, section.Misc.VirtualSize};
        Section* destination = nullptr;
        if (!std::memcmp(section.Name, ".text\0", 6)) destination = &layout.code;
        else if (!std::memcmp(section.Name, ".data\0", 6)) destination = &layout.data;
        else if (!std::memcmp(section.Name, ".rdata\0", 7)) destination = &layout.rdata;
        if (destination) {
            if (destination->size || !section.Misc.VirtualSize ||
                !(section.Characteristics & IMAGE_SCN_MEM_READ) ||
                (destination == &layout.code && !(section.Characteristics & IMAGE_SCN_MEM_EXECUTE))) return false;
            *destination = {section.VirtualAddress, section.Misc.VirtualSize};
        }
    }
    if (!layout.code.size || !layout.data.size || !layout.rdata.size) return false;
    result = layout;
    return true;
}
}
