#include "../native/instruction_graph.h"
#include <array>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>

int main() try {
    size_t checks{};
    const auto check = [&](bool value) { if (!value) throw std::runtime_error("Instruction check " + std::to_string(checks + 1)); ++checks; };
    std::array<unsigned char, 128> code{};
    code.fill(0xcc);
    const auto call = [&](size_t site, size_t target) {
        code[site] = 0xe8;
        const int32_t displacement = static_cast<int32_t>(target) - static_cast<int32_t>(site + 5);
        std::memcpy(code.data() + site + 1, &displacement, 4);
    };
    // Moving a call changes its displacement and position, not the relation.
    for (size_t padding : {0u, 1u, 7u, 29u}) {
        code.fill(0xcc);
        std::fill_n(code.data(), padding, static_cast<unsigned char>(0x90));
        call(padding, 100); code[padding + 5] = 0xc3;
        const auto graph = TDCode::decode(code.data(), code.size());
        check(graph.complete && graph.oneCallTo(code.data() + 100) == code.data() + padding);
        check(!graph.oneCallTo(code.data() + 101));
    }
    // E8 inside an immediate or skipped block must never be a call site.
    code.fill(0xcc);
    const unsigned char immediate[] = {0xb8, 0xe8, 0xe8, 0xe8, 0xe8, 0xeb, 0x05, 0xe8, 0, 0, 0, 0, 0xc3};
    std::memcpy(code.data(), immediate, sizeof(immediate));
    auto graph = TDCode::decode(code.data(), code.size());
    check(graph.complete && graph.callees().empty());
    // Both reachable branches count, even when a RET ends the first branch.
    code.fill(0xcc); code[0] = 0x74; code[1] = 8;
    call(2, 100); code[7] = 0xc3; call(10, 100); code[15] = 0xc3;
    graph = TDCode::decode(code.data(), code.size());
    check(graph.complete && graph.callsTo(code.data() + 100).size() == 2 && !graph.oneCallTo(code.data() + 100));
    check(!TDCode::decode(code.data(), 2).complete);
    check(!TDCode::decode(code.data(), code.size(), 1).complete);
    check(!TDCode::decode(code.data(), code.size(), 100, 1).complete);
    // A jump into the middle of a decoded instruction is rejected.
    const unsigned char overlap[] = {0x74, 0x01, 0xb8, 0x90, 0x90, 0x90, 0x90, 0xc3};
    check(!TDCode::decode(overlap, sizeof(overlap)).complete);
    const unsigned char loop[] = {0xeb, 0xfe};
    check(TDCode::decode(loop, sizeof(loop)).complete);
    const unsigned char partial[] = {0xe8, 0x01};
    check(!TDCode::decode(partial, sizeof(partial)).complete);
    check(!TDCode::decode(nullptr, 12).complete);
    check(!TDCode::contains(code.data(), 128, code.data() + 127, 2));
    // Two calls can share the callee but use different source text. Select the
    // call forwarding the actual incoming text, not a stack-generated label.
    for (const auto padding : {0u, 9u}) {
        code.fill(0x90);
        const unsigned char save[] = {0x49,0x8b,0xf8}; // mov rdi,r8
        std::memcpy(code.data(), save, sizeof(save));
        const unsigned char temporary[] = {0x4c,0x8d,0x44,0x24,0x20}; // lea r8,[rsp+20]
        std::memcpy(code.data() + 3, temporary, sizeof(temporary)); call(8, 100);
        const unsigned char forward[] = {0x4c,0x8b,0xc7}; // mov r8,rdi
        std::memcpy(code.data() + 13 + padding, forward, sizeof(forward)); call(16 + padding, 100);
        code[21 + padding] = 0xc3;
        graph = TDCode::decode(code.data(), code.size());
        check(graph.callsTo(code.data() + 100).size() == 2 && graph.forwardedCallTo(code.data() + 100, ZYDIS_REGISTER_R8) == code.data() + 16 + padding);
        // Clobbering the saved source makes the relation unprovable.
        code[13] = 0x48; code[14] = 0x31; code[15] = 0xff; // xor rdi,rdi
        check(!TDCode::decode(code.data(), code.size()).forwardedCallTo(code.data() + 100, ZYDIS_REGISTER_R8));
    }
    // Restoring a register on an early-return path cannot clobber the other
    // path's source. Control flow, rather than address order, decides this.
    code.fill(0xcc);
    const unsigned char earlyReturn[] = {0x49,0x8b,0xf8,0x74,0x02,0x5f,0xc3,0x4c,0x8b,0xc7};
    std::memcpy(code.data(), earlyReturn, sizeof(earlyReturn)); call(10, 100); code[15] = 0xc3;
    check(TDCode::decode(code.data(), code.size()).forwardedCallTo(code.data() + 100, ZYDIS_REGISTER_R8) == code.data() + 10);
    // An alternate edge can enter after the R8 assignment. The other path's
    // stack label must not be mistaken for the saved original argument.
    code.fill(0xcc);
    const unsigned char bypass[] = {0x49,0x8b,0xf8,0x4c,0x8d,0x44,0x24,0x20,
        0x85,0xc9,0x74,0x03,0x4c,0x8b,0xc7};
    std::memcpy(code.data(), bypass, sizeof(bypass)); call(15, 100); code[20] = 0xc3;
    check(!TDCode::decode(code.data(), code.size()).forwardedCallTo(code.data() + 100, ZYDIS_REGISTER_R8));
    // MUL writes RAX implicitly; CPUID writes RBX implicitly. Looking only at
    // printed operands would retain a vtable or text carrier that no longer exists.
    const unsigned char multiply[] = {0x48,0x8b,0x01,0x48,0xf7,0xe1,0xff,0x50,0x08,0xc3};
    check(TDCode::entryCall(multiply, sizeof(multiply)).incomingVirtualSlot() == -1);
    const unsigned char cpuid[] = {0x0f,0xa2,0xc3};
    graph = TDCode::decode(cpuid, sizeof(cpuid));
    check(graph.complete && TDCode::writes(graph.instructions.front(), ZYDIS_REGISTER_RBX));
    for (const int32_t slot : {0, 9, 166, 201}) {
        code.fill(0xcc);
        const unsigned char dispatch[] = {0x48,0x8b,0x01,0x90,0xff,0x90,0,0,0,0,0xc3};
        std::memcpy(code.data(), dispatch, sizeof(dispatch));
        const int32_t displacement = slot * 8;
        std::memcpy(code.data() + 6, &displacement, 4);
        check(TDCode::decode(code.data(), code.size()).incomingVirtualSlot() == slot);
        check(TDCode::entryCall(code.data(), code.size()).incomingVirtualSlot() == slot);
        code[2] = 0x03; // Table from RBX is not the incoming this object.
        check(TDCode::decode(code.data(), code.size()).incomingVirtualSlot() == -1);
        check(TDCode::entryCall(code.data(), code.size()).incomingVirtualSlot() == -1);
        code[2] = 0x01; code[6] |= 1; // Misaligned virtual function access.
        check(TDCode::decode(code.data(), code.size()).incomingVirtualSlot() == -1);
        check(TDCode::entryCall(code.data(), code.size()).incomingVirtualSlot() == -1);
    }
    // Independent callback/context offsets and Python None references.
    for (int32_t field : {0x58, 0x2258, 0x3200}) {
        const unsigned char wrapper[] = {
            0x48,0x83,0xec,0x28,0x48,0x8b,0x0d,0,0,0,0,
            0x48,0x8b,0x81,0,0,0,0,0x48,0x85,0xc0,0x74,9,
            0x48,0x8b,0x89,0,0,0,0,0xff,0xd0,
            0x48,0x8b,0x05,0,0,0,0,0x48,0xff,0,
            0x48,0x8b,0x05,0,0,0,0,0x48,0x83,0xc4,0x28,0xc3};
        code.fill(0xcc); std::memcpy(code.data(), wrapper, sizeof(wrapper));
        const int32_t context = field + 8, firstNone = 112 - 39, secondNone = 112 - 49;
        std::memcpy(code.data() + 14, &field, 4); std::memcpy(code.data() + 26, &context, 4);
        std::memcpy(code.data() + 35, &firstNone, 4); std::memcpy(code.data() + 45, &secondNone, 4);
        auto binding = TDCode::refreshBinding(TDCode::decode(code.data(), sizeof(wrapper)));
        check(binding.controllerSlot == code.data() + 11 && binding.noneSlot == code.data() + 112 && binding.member == static_cast<size_t>(field));
        code[26] ^= 8;
        check(!TDCode::refreshBinding(TDCode::decode(code.data(), sizeof(wrapper))).controllerSlot);
        code[26] ^= 8; code[45] ^= 1;
        check(!TDCode::refreshBinding(TDCode::decode(code.data(), sizeof(wrapper))).controllerSlot);
        code[45] ^= 1;
        code[22] = 7; // Nullable branch jumps straight to CALL, bypassing the context load.
        check(!TDCode::refreshBinding(TDCode::decode(code.data(), sizeof(wrapper))).controllerSlot);
        code[22] = 9;
        // Keep all matching loads while overwriting the callback between the
        // function load and CALL. Counting instruction shapes accepted this.
        code[18] = 0x31; code[19] = 0xc0; code[20] = 0x90;
        check(!TDCode::refreshBinding(TDCode::decode(code.data(), sizeof(wrapper))).controllerSlot);
        code[18] = 0x48; code[19] = 0x85; code[20] = 0xc0;
        // Partial RCX writes invalidate the original controller as well.
        code[18] = 0xb1; code[19] = 0; code[20] = 0x90;
        check(!TDCode::refreshBinding(TDCode::decode(code.data(), sizeof(wrapper))).controllerSlot);
    }
    // Member discovery follows the object through aliases and nullable paths.
    const unsigned char members[] = {0x48,0x8b,0xf1,0x48,0x8b,0x86,0x18,0x01,0,0,
        0x48,0x85,0xc0,0x74,0x07,0x48,0x8b,0x88,0xc0,0,0,0,0xc3};
    auto reads = TDCode::memberReads(TDCode::decode(members, sizeof(members)));
    check(reads.complete && reads.has({0x118}) && reads.has({0x118,0xc0}));
    check(!reads.has({0xc0}) && !reads.has({0x118,0xc8}));
    // A path which bypasses the first pointer load invalidates the joined alias.
    const unsigned char bypassMember[] = {0x48,0x8b,0xf1,0x85,0xd2,0x74,0x07,
        0x48,0x8b,0x86,0x18,0x01,0,0,0x48,0x8b,0x88,0xc0,0,0,0,0xc3};
    reads = TDCode::memberReads(TDCode::decode(bypassMember, sizeof(bypassMember)));
    check(reads.complete && reads.has({0x118}) && !reads.has({0x118,0xc0}));
    const unsigned char volatileMember[] = {0x48,0x8b,0x81,0x18,0x01,0,0,
        0xe8,0,0,0,0,0x48,0x8b,0x88,0xc0,0,0,0,0xc3};
    reads = TDCode::memberReads(TDCode::decode(volatileMember, sizeof(volatileMember)));
    check(reads.complete && !reads.has({0x118,0xc0}));
    const unsigned char savedMember[] = {0x48,0x8b,0xf1,0xe8,0,0,0,0,
        0x48,0x8b,0x86,0x18,0x01,0,0,0x48,0x8b,0x88,0xc0,0,0,0,0xc3};
    reads = TDCode::memberReads(TDCode::decode(savedMember, sizeof(savedMember)));
    check(reads.complete && reads.has({0x118,0xc0}));
    const unsigned char partialMember[] = {0x48,0x8b,0x81,0x18,0x01,0,0,
        0xb0,0,0x48,0x8b,0x88,0xc0,0,0,0,0xc3};
    check(!TDCode::memberReads(TDCode::decode(partialMember, sizeof(partialMember))).has({0x118,0xc0}));
    const unsigned char implicitMember[] = {0x48,0x8b,0xd9,0x0f,0xa2,
        0x48,0x8b,0x83,0x18,0x01,0,0,0xc3};
    check(!TDCode::memberReads(TDCode::decode(implicitMember, sizeof(implicitMember))).has({0x118}));
    check(!TDCode::memberReads(TDCode::decode(members, 3)).complete);
    const unsigned char loopMember[] = {0x48,0x8b,0xd9,0x48,0x8b,0x83,0x18,0x01,0,0,
        0x85,0xd2,0x75,0xf5,0xc3};
    reads = TDCode::memberReads(TDCode::decode(loopMember, sizeof(loopMember)));
    check(reads.complete && reads.has({0x118}));
    const unsigned char fontPrefix[] = {0x48,0x8d,0x05,0,0,0,0,0x48,0x89,0x01,
        0x31,0xff,0x48,0x89,0x79,0x08,0xc7,0x41,0x10,1,0,0,0,
        0x48,0x83,0xc1,0x18,0xe8,0,0,0,0,0xc3};
    code.fill(0xcc); std::memcpy(code.data(), fontPrefix, sizeof(fontPrefix));
    const int32_t vtableDisplacement = 112 - 7;
    std::memcpy(code.data() + 3, &vtableDisplacement, 4); call(27, 100);
    const auto headerValid = [&] { return TDCode::fontHeader(TDCode::decode(code.data(), sizeof(fontPrefix)), code.data() + 112); };
    check(headerValid());
    code[18] = 0x14; check(!headerValid()); code[18] = 0x10; // Dirty field moved.
    code[15] = 0x10; check(!headerValid()); code[15] = 8; // Renderer field moved.
    code[26] = 0x20; check(!headerValid()); code[26] = 0x18; // Parameter block moved.
    code[3] ^= 1; check(!headerValid()); code[3] ^= 1;
    code[9] = 0x02; check(!headerValid()); code[9] = 0x01; // Vtable is stored into RDX's object.
    code[11] = 0xf6; check(!headerValid()); code[11] = 0xff; // Renderer value is not proven zero.
    code[24] = 0x8d; code[25] = 0x49; check(headerValid()); // LEA replaces ADD without changing the field.
    check(!TDCode::fontHeader(TDCode::decode(code.data(), 2), code.data() + 112));
    std::cout << checks << " instruction graph checks passed\n";
    return 0;
} catch (const std::exception& error) { std::cerr << error.what() << '\n'; return 1; }
