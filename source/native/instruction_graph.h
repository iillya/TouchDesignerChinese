#pragma once
#include <Zydis.h>
#include <algorithm>
#include <cstdint>
#include <initializer_list>
#include <map>
#include <set>
#include <vector>

namespace TDCode {
using Byte = unsigned char;
struct Instruction {
    const Byte* address{};
    ZydisDecodedInstruction value{};
    ZydisDecodedOperand operands[ZYDIS_MAX_OPERAND_COUNT]{};
    const Byte* next() const { return address + value.length; }
    const Byte* relativeTarget() const {
        for (unsigned i = 0; i < value.operand_count_visible; ++i) {
            const auto& op = operands[i];
            if (op.type == ZYDIS_OPERAND_TYPE_IMMEDIATE && op.imm.is_relative) {
                ZyanU64 target{};
                if (ZYAN_SUCCESS(ZydisCalcAbsoluteAddress(&value, &op, reinterpret_cast<ZyanU64>(address), &target)))
                    return reinterpret_cast<const Byte*>(target);
            }
        }
        return nullptr;
    }
    const Byte* ripTarget(unsigned operand) const {
        if (operand >= value.operand_count_visible || operands[operand].type != ZYDIS_OPERAND_TYPE_MEMORY ||
            operands[operand].mem.base != ZYDIS_REGISTER_RIP) return nullptr;
        ZyanU64 target{};
        return ZYAN_SUCCESS(ZydisCalcAbsoluteAddress(&value, operands + operand,
            reinterpret_cast<ZyanU64>(address), &target)) ? reinterpret_cast<const Byte*>(target) : nullptr;
    }
};
inline bool reg(const ZydisDecodedOperand& operand, ZydisRegister value) {
    return operand.type == ZYDIS_OPERAND_TYPE_REGISTER && operand.reg.value == value;
}
inline bool memory(const ZydisDecodedOperand& operand, ZydisRegister base) {
    return operand.type == ZYDIS_OPERAND_TYPE_MEMORY && operand.mem.base == base && operand.mem.index == ZYDIS_REGISTER_NONE;
}
inline bool writes(const Instruction& instruction, ZydisRegister value) {
    for (unsigned i = 0; i < instruction.value.operand_count; ++i) {
        const auto& operand = instruction.operands[i];
        if (operand.type == ZYDIS_OPERAND_TYPE_REGISTER &&
            ZydisRegisterGetLargestEnclosing(ZYDIS_MACHINE_MODE_LONG_64, operand.reg.value) == value &&
            (operand.actions & ZYDIS_OPERAND_ACTION_MASK_WRITE)) return true;
    }
    return false;
}
inline bool nonvolatile(ZydisRegister reg) {
    return reg == ZYDIS_REGISTER_RBX || reg == ZYDIS_REGISTER_RBP || reg == ZYDIS_REGISTER_RSI || reg == ZYDIS_REGISTER_RDI ||
        (reg >= ZYDIS_REGISTER_R12 && reg <= ZYDIS_REGISTER_R15);
}
inline bool contains(const Byte* begin, size_t size, const Byte* address, size_t length = 1) {
    const auto base = reinterpret_cast<uintptr_t>(begin), value = reinterpret_cast<uintptr_t>(address);
    return begin && address && value >= base && length <= size && value - base <= size - length;
}
struct Graph {
    std::vector<Instruction> instructions;
    bool complete{};
    bool linearPredecessor(const Instruction& previous, const Byte* next) const {
        if (!complete || previous.next() != next) return false;
        for (const auto& instruction : instructions) {
            if (instruction.address == previous.address) continue;
            const auto category = instruction.value.meta.category;
            if ((category == ZYDIS_CATEGORY_COND_BR || category == ZYDIS_CATEGORY_UNCOND_BR) &&
                instruction.relativeTarget() == next) return false;
            if (category != ZYDIS_CATEGORY_UNCOND_BR && category != ZYDIS_CATEGORY_RET &&
                instruction.value.mnemonic != ZYDIS_MNEMONIC_INT3 && instruction.next() == next) return false;
        }
        return previous.value.meta.category != ZYDIS_CATEGORY_UNCOND_BR &&
            previous.value.meta.category != ZYDIS_CATEGORY_RET && previous.value.mnemonic != ZYDIS_MNEMONIC_INT3;
    }
    std::vector<const Instruction*> callsTo(const Byte* target) const {
        std::vector<const Instruction*> result;
        if (complete && target) for (const auto& instruction : instructions)
            if (instruction.value.mnemonic == ZYDIS_MNEMONIC_CALL && instruction.relativeTarget() == target)
                result.push_back(&instruction);
        return result;
    }
    const Byte* oneCallTo(const Byte* target) const {
        const auto found = callsTo(target);
        return found.size() == 1 ? found.front()->address : nullptr;
    }
    std::vector<const Byte*> callees() const {
        std::vector<const Byte*> result;
        if (complete) for (const auto& instruction : instructions)
            if (instruction.value.mnemonic == ZYDIS_MNEMONIC_CALL && instruction.relativeTarget())
                result.push_back(instruction.relativeTarget());
        return result;
    }
    int64_t incomingVirtualSlot() const {
        if (!complete) return -1;
        bool thisTable = false;
        for (const auto& instruction : instructions) {
            const auto& operand = instruction.operands[0];
            if (instruction.value.meta.category == ZYDIS_CATEGORY_COND_BR || instruction.value.meta.category == ZYDIS_CATEGORY_UNCOND_BR) return -1;
            if (instruction.value.mnemonic != ZYDIS_MNEMONIC_CALL) {
                if (writes(instruction, ZYDIS_REGISTER_RCX)) return -1;
                if (writes(instruction, ZYDIS_REGISTER_RAX))
                    thisTable = instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV && reg(operand, ZYDIS_REGISTER_RAX) &&
                        memory(instruction.operands[1], ZYDIS_REGISTER_RCX) && instruction.operands[1].mem.disp.value == 0;
                continue;
            }
            if (!thisTable || !memory(operand, ZYDIS_REGISTER_RAX)) return -1;
            const auto displacement = operand.mem.disp.value;
            return displacement >= 0 && displacement % 8 == 0 && displacement < 8192 ? displacement / 8 : -1;
        }
        return -1;
    }
    const Byte* forwardedCallTo(const Byte* target, ZydisRegister argument) const {
        if (!complete || !target) return nullptr;
        // Track an incoming argument saved before the first call. The carrier
        // must remain unchanged on every decoded path before the chosen call.
        std::vector<std::pair<ZydisRegister, const Byte*>> carriers;
        for (const auto& instruction : instructions) {
            if (instruction.value.mnemonic == ZYDIS_MNEMONIC_CALL || instruction.value.meta.category == ZYDIS_CATEGORY_COND_BR ||
                instruction.value.meta.category == ZYDIS_CATEGORY_UNCOND_BR || instruction.value.meta.category == ZYDIS_CATEGORY_RET ||
                writes(instruction, argument)) break;
            if (instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV && reg(instruction.operands[1], argument) &&
                instruction.operands[0].type == ZYDIS_OPERAND_TYPE_REGISTER && nonvolatile(instruction.operands[0].reg.value))
                carriers.push_back({instruction.operands[0].reg.value, instruction.address});
        }
        const Byte* found = nullptr;
        std::map<const Byte*, std::vector<const Byte*>> predecessors;
        for (const auto& instruction : instructions) {
            const auto category = instruction.value.meta.category;
            if (category == ZYDIS_CATEGORY_COND_BR || category == ZYDIS_CATEGORY_UNCOND_BR) {
                const auto branch = instruction.relativeTarget();
                if (branch) predecessors[branch].push_back(instruction.address);
            }
            if (category != ZYDIS_CATEGORY_UNCOND_BR && category != ZYDIS_CATEGORY_RET && instruction.value.mnemonic != ZYDIS_MNEMONIC_INT3)
                predecessors[instruction.next()].push_back(instruction.address);
        }
        for (size_t index = 0; index < instructions.size(); ++index) {
            const auto& call = instructions[index];
            if (call.value.mnemonic != ZYDIS_MNEMONIC_CALL || call.relativeTarget() != target) continue;
            ZydisRegister source = ZYDIS_REGISTER_NONE;
            auto next = call.address;
            for (size_t i = index; i > 0; --i) {
                const auto& instruction = instructions[i - 1];
                const auto incoming = predecessors.find(next);
                if (incoming == predecessors.end() || incoming->second.size() != 1 ||
                    incoming->second.front() != instruction.address) break;
                if (instruction.next() != next || instruction.value.meta.category == ZYDIS_CATEGORY_CALL ||
                    instruction.value.meta.category == ZYDIS_CATEGORY_COND_BR || instruction.value.meta.category == ZYDIS_CATEGORY_UNCOND_BR) break;
                next = instruction.address;
                if (!writes(instruction, argument)) continue;
                if (instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV && instruction.operands[1].type == ZYDIS_OPERAND_TYPE_REGISTER)
                    source = instruction.operands[1].reg.value;
                break;
            }
            for (const auto& carrier : carriers) {
                if (source != carrier.first) continue;
                std::set<const Byte*> ancestors;
                std::vector<const Byte*> pending{call.address};
                while (!pending.empty()) {
                    const auto address = pending.back(); pending.pop_back();
                    if (!ancestors.insert(address).second) continue;
                    const auto incoming = predecessors.find(address);
                    if (incoming != predecessors.end())
                        pending.insert(pending.end(), incoming->second.begin(), incoming->second.end());
                }
                bool preserved = true;
                for (const auto& instruction : instructions)
                    if (instruction.address > carrier.second && ancestors.count(instruction.address) && writes(instruction, carrier.first)) preserved = false;
                for (const auto predecessor : predecessors[carrier.second])
                    if (predecessor >= carrier.second) preserved = false;
                if (preserved) { if (found) return nullptr; found = call.address; }
            }
        }
        return found;
    }
};

struct MemberReads {
    bool complete{};
    std::set<std::vector<int64_t>> paths;
    bool has(std::initializer_list<int64_t> path) const { return paths.count(std::vector<int64_t>(path)) != 0; }
};
// Follow pointer loads from the incoming this argument. At a control-flow join
// retain a register only when every predecessor proves the same source. Calls
// invalidate volatile registers, including an unknown return value. Collect
// observations only after convergence, never from an optimistic first pass.
inline MemberReads memberReads(const Graph& graph) {
    if (!graph.complete || graph.instructions.empty()) return {};
    using State = std::map<ZydisRegister, std::vector<int64_t>>;
    std::map<const Byte*, size_t> positions;
    for (size_t i = 0; i < graph.instructions.size(); ++i) positions.emplace(graph.instructions[i].address, i);
    std::vector<State> incoming(graph.instructions.size());
    std::vector<bool> reached(graph.instructions.size());
    incoming.front()[ZYDIS_REGISTER_RCX] = {};
    reached.front() = true;
    std::vector<size_t> pending{0};
    const auto pathFor = [](const State& state, const ZydisDecodedOperand& operand) {
        std::vector<int64_t> result;
        if (operand.type != ZYDIS_OPERAND_TYPE_MEMORY || operand.mem.index != ZYDIS_REGISTER_NONE ||
            operand.mem.disp.value < 0 || operand.mem.disp.value > 1048576) return result;
        const auto found = state.find(operand.mem.base);
        if (found == state.end() || found->second.size() >= 4) return result;
        result = found->second;
        result.push_back(operand.mem.disp.value);
        return result;
    };
    const auto transfer = [&](size_t index, State state) {
        const auto& instruction = graph.instructions[index];
        const auto& op = instruction.operands;
        std::vector<int64_t> assigned;
        bool assignment = false;
        if (instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV && instruction.value.operand_count_visible == 2 &&
            op[0].type == ZYDIS_OPERAND_TYPE_REGISTER && op[0].size == 64) {
            if (op[1].type == ZYDIS_OPERAND_TYPE_REGISTER && op[1].size == 64) {
                const auto source = state.find(op[1].reg.value);
                if (source != state.end()) { assigned = source->second; assignment = true; }
            } else if (op[1].type == ZYDIS_OPERAND_TYPE_MEMORY && op[1].size == 64) {
                assigned = pathFor(state, op[1]);
                assignment = !assigned.empty();
            }
        }
        for (unsigned i = 0; i < instruction.value.operand_count; ++i)
            if (op[i].type == ZYDIS_OPERAND_TYPE_REGISTER && (op[i].actions & ZYDIS_OPERAND_ACTION_MASK_WRITE))
                state.erase(ZydisRegisterGetLargestEnclosing(ZYDIS_MACHINE_MODE_LONG_64, op[i].reg.value));
        if (instruction.value.meta.category == ZYDIS_CATEGORY_CALL)
            for (const auto value : {ZYDIS_REGISTER_RAX, ZYDIS_REGISTER_RCX, ZYDIS_REGISTER_RDX,
                                    ZYDIS_REGISTER_R8, ZYDIS_REGISTER_R9, ZYDIS_REGISTER_R10, ZYDIS_REGISTER_R11}) state.erase(value);
        if (assignment) state[op[0].reg.value] = std::move(assigned);
        return state;
    };
    size_t steps{};
    while (!pending.empty()) {
        if (++steps > graph.instructions.size() * 64) return {};
        const auto index = pending.back(); pending.pop_back();
        const auto state = transfer(index, incoming[index]);
        const auto& instruction = graph.instructions[index];
        const auto category = instruction.value.meta.category;
        std::vector<const Byte*> successors;
        if (category == ZYDIS_CATEGORY_COND_BR || category == ZYDIS_CATEGORY_UNCOND_BR)
            successors.push_back(instruction.relativeTarget());
        if (category != ZYDIS_CATEGORY_UNCOND_BR && category != ZYDIS_CATEGORY_RET &&
            instruction.value.mnemonic != ZYDIS_MNEMONIC_INT3) successors.push_back(instruction.next());
        for (const auto successor : successors) {
            const auto found = positions.find(successor);
            if (found == positions.end()) continue; // An external tail transfer.
            const auto next = found->second;
            if (!reached[next]) { incoming[next] = state; reached[next] = true; pending.push_back(next); continue; }
            auto merged = incoming[next];
            for (auto item = merged.begin(); item != merged.end();) {
                const auto other = state.find(item->first);
                if (other == state.end() || other->second != item->second) item = merged.erase(item);
                else ++item;
            }
            if (merged != incoming[next]) { incoming[next] = std::move(merged); pending.push_back(next); }
        }
    }
    MemberReads result{true, {}};
    for (size_t i = 0; i < graph.instructions.size(); ++i) if (reached[i]) {
        const auto& instruction = graph.instructions[i];
        if (instruction.value.mnemonic == ZYDIS_MNEMONIC_LEA) continue;
        for (unsigned j = 0; j < instruction.value.operand_count_visible; ++j)
            if (instruction.operands[j].actions & ZYDIS_OPERAND_ACTION_MASK_READ) {
                auto path = pathFor(incoming[i], instruction.operands[j]);
                if (!path.empty()) result.paths.insert(std::move(path));
            }
    }
    return result;
}

// The native COW parameter block still has an ABI. Verify its placement and
// the renderer/dirty header before permitting an independently allocated font.
// Extra tail members are allowed; moving these required fields is rejected.
inline bool fontHeader(const Graph& graph, const void* methods) {
    if (!graph.complete || graph.instructions.empty() || !methods) return false;
    std::set<ZydisRegister> self{ZYDIS_REGISTER_RCX}, tables, zero;
    bool vtable = false, renderer = false, dirty = false;
    int64_t parameter = -1;
    for (size_t i = 0; i < graph.instructions.size(); ++i) {
        const auto& instruction = graph.instructions[i]; const auto& op = instruction.operands;
        if (i && !graph.linearPredecessor(graph.instructions[i - 1], instruction.address)) return false;
        if (instruction.value.mnemonic == ZYDIS_MNEMONIC_CALL)
            return instruction.relativeTarget() && vtable && renderer && dirty && parameter == 0x18;
        if (instruction.value.meta.category == ZYDIS_CATEGORY_COND_BR ||
            instruction.value.meta.category == ZYDIS_CATEGORY_UNCOND_BR || instruction.value.meta.category == ZYDIS_CATEGORY_RET) return false;
        if (instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV && op[0].type == ZYDIS_OPERAND_TYPE_MEMORY &&
            op[0].mem.index == ZYDIS_REGISTER_NONE && self.count(op[0].mem.base)) {
            const auto field = op[0].mem.disp.value;
            if (field == 0 && op[0].size == 64 && op[1].type == ZYDIS_OPERAND_TYPE_REGISTER && tables.count(op[1].reg.value)) vtable = true;
            if (field == 8 && op[0].size == 64 && ((op[1].type == ZYDIS_OPERAND_TYPE_IMMEDIATE && op[1].imm.value.u == 0) ||
                (op[1].type == ZYDIS_OPERAND_TYPE_REGISTER && zero.count(op[1].reg.value)))) renderer = true;
            if (field == 0x10 && op[0].size == 32 && op[1].type == ZYDIS_OPERAND_TYPE_IMMEDIATE && op[1].imm.value.u == 1) dirty = true;
        }
        ZydisRegister newSelf = ZYDIS_REGISTER_NONE, newTable = ZYDIS_REGISTER_NONE, newZero = ZYDIS_REGISTER_NONE;
        int64_t newParameter = -1;
        if (instruction.value.mnemonic == ZYDIS_MNEMONIC_MOV && op[0].type == ZYDIS_OPERAND_TYPE_REGISTER &&
            op[0].size == 64 && op[1].type == ZYDIS_OPERAND_TYPE_REGISTER && self.count(op[1].reg.value)) newSelf = op[0].reg.value;
        if (instruction.value.mnemonic == ZYDIS_MNEMONIC_LEA && op[0].type == ZYDIS_OPERAND_TYPE_REGISTER) {
            if (instruction.ripTarget(1) == methods) newTable = op[0].reg.value;
            if (reg(op[0], ZYDIS_REGISTER_RCX) && op[1].type == ZYDIS_OPERAND_TYPE_MEMORY &&
                op[1].mem.index == ZYDIS_REGISTER_NONE && self.count(op[1].mem.base)) newParameter = op[1].mem.disp.value;
        }
        if (instruction.value.mnemonic == ZYDIS_MNEMONIC_ADD && reg(op[0], ZYDIS_REGISTER_RCX) &&
            self.count(ZYDIS_REGISTER_RCX) && op[1].type == ZYDIS_OPERAND_TYPE_IMMEDIATE) newParameter = op[1].imm.value.s;
        if (instruction.value.mnemonic == ZYDIS_MNEMONIC_XOR && op[0].type == ZYDIS_OPERAND_TYPE_REGISTER &&
            op[1].type == ZYDIS_OPERAND_TYPE_REGISTER && op[0].reg.value == op[1].reg.value && op[0].size >= 32)
            newZero = ZydisRegisterGetLargestEnclosing(ZYDIS_MACHINE_MODE_LONG_64, op[0].reg.value);
        if (writes(instruction, ZYDIS_REGISTER_RCX)) parameter = newParameter;
        for (unsigned j = 0; j < instruction.value.operand_count; ++j) if (op[j].type == ZYDIS_OPERAND_TYPE_REGISTER &&
            (op[j].actions & ZYDIS_OPERAND_ACTION_MASK_WRITE)) {
            const auto value = ZydisRegisterGetLargestEnclosing(ZYDIS_MACHINE_MODE_LONG_64, op[j].reg.value);
            self.erase(value); tables.erase(value); zero.erase(value);
        }
        if (newSelf != ZYDIS_REGISTER_NONE) self.insert(newSelf);
        if (newTable != ZYDIS_REGISTER_NONE) tables.insert(newTable);
        if (newZero != ZYDIS_REGISTER_NONE) zero.insert(newZero);
    }
    return false;
}

// Decode reachable basic blocks, never raw byte-search for E8/FF. A failed,
// overlapping or budget-exhausted walk is unusable for every query.
inline Graph decode(const Byte* begin, size_t size, size_t instructionBudget = 4096, size_t blockBudget = 128) {
    Graph result;
    if (!begin || !size || !instructionBudget || !blockBudget) return result;
    ZydisDecoder decoder{};
    if (!ZYAN_SUCCESS(ZydisDecoderInit(&decoder, ZYDIS_MACHINE_MODE_LONG_64, ZYDIS_STACK_WIDTH_64))) return result;
    std::vector<const Byte*> pending{begin};
    std::map<const Byte*, Instruction> decoded;
    std::set<const Byte*> occupied;
    size_t blocks{};
    while (!pending.empty()) {
        if (++blocks > blockBudget) return {};
        auto cursor = pending.back(); pending.pop_back();
        if (!contains(begin, size, cursor)) return {};
        while (!decoded.count(cursor)) {
            if (decoded.size() >= instructionBudget || !contains(begin, size, cursor) || occupied.count(cursor)) return {};
            Instruction instruction{}; instruction.address = cursor;
            const auto available = size - static_cast<size_t>(cursor - begin);
            if (!ZYAN_SUCCESS(ZydisDecoderDecodeFull(&decoder, cursor,
                    (std::min)(available, static_cast<size_t>(ZYDIS_MAX_INSTRUCTION_LENGTH)),
                    &instruction.value, instruction.operands)) || !instruction.value.length) return {};
            for (size_t i = 0; i < instruction.value.length; ++i) if (occupied.count(cursor + i)) return {};
            for (size_t i = 0; i < instruction.value.length; ++i) occupied.insert(cursor + i);
            decoded.emplace(cursor, instruction);
            const auto category = instruction.value.meta.category;
            if (category == ZYDIS_CATEGORY_COND_BR) {
                const auto target = instruction.relativeTarget();
                if (!contains(begin, size, target)) return {};
                pending.push_back(target);
            }
            if (category == ZYDIS_CATEGORY_UNCOND_BR) {
                const auto target = instruction.relativeTarget();
                // A direct jump out of the unwind range is a tail transfer.
                if (target && contains(begin, size, target)) pending.push_back(target);
                break;
            }
            if (category == ZYDIS_CATEGORY_RET || instruction.value.mnemonic == ZYDIS_MNEMONIC_INT3) break;
            cursor = instruction.next();
        }
    }
    result.instructions.reserve(decoded.size());
    for (const auto& item : decoded) result.instructions.push_back(item.second);
    result.complete = true;
    return result;
}
// A virtual accessor's first dispatch can be proven entirely in its entry
// block. Later string cleanup branches are unrelated to that dispatch.
inline Graph entryCall(const Byte* begin, size_t size) {
    Graph result;
    if (!begin || !size) return result;
    ZydisDecoder decoder{};
    if (!ZYAN_SUCCESS(ZydisDecoderInit(&decoder, ZYDIS_MACHINE_MODE_LONG_64, ZYDIS_STACK_WIDTH_64))) return result;
    auto cursor = begin;
    for (size_t count = 0; count < 128 && contains(begin, size, cursor); ++count) {
        Instruction instruction{}; instruction.address = cursor;
        if (!ZYAN_SUCCESS(ZydisDecoderDecodeFull(&decoder, cursor,
                (std::min)(size - static_cast<size_t>(cursor - begin), static_cast<size_t>(ZYDIS_MAX_INSTRUCTION_LENGTH)),
                &instruction.value, instruction.operands))) return {};
        const auto category = instruction.value.meta.category;
        if (category == ZYDIS_CATEGORY_COND_BR || category == ZYDIS_CATEGORY_UNCOND_BR || category == ZYDIS_CATEGORY_RET ||
            instruction.value.mnemonic == ZYDIS_MNEMONIC_INT3) return {};
        result.instructions.push_back(instruction);
        if (category == ZYDIS_CATEGORY_CALL) { result.complete = true; return result; }
        cursor = instruction.next();
    }
    return {};
}

// Read the callback/context pair used by the host's Python refresh wrapper.
// Register and memory relationships are checked; instruction positions and the
// controller's member offset are obtained from the decoded instructions.
struct RefreshBinding { const Byte* controllerSlot{}; const Byte* noneSlot{}; size_t member{}; };
inline RefreshBinding refreshBinding(const Graph& graph) {
    RefreshBinding result;
    if (!graph.complete) return result;
    size_t controllerCount{}, functionCount{}, contextCount{}, indirectCalls{}, noneCount{};
    const Byte* firstNone{};
    const Instruction* controllerLoad{}, *functionLoad{}, *contextLoad{}, *callback{};
    for (const auto& instruction : graph.instructions) {
        const auto& op = instruction.operands;
        if (instruction.value.mnemonic == ZYDIS_MNEMONIC_CALL) {
            if (instruction.value.operand_count_visible != 1 || !reg(op[0], ZYDIS_REGISTER_RAX)) return {};
            callback = &instruction; ++indirectCalls;
        }
        if (instruction.value.mnemonic != ZYDIS_MNEMONIC_MOV || instruction.value.operand_count_visible != 2) continue;
        if (reg(op[0], ZYDIS_REGISTER_RCX) && memory(op[1], ZYDIS_REGISTER_RIP)) {
            result.controllerSlot = instruction.ripTarget(1); controllerLoad = &instruction; ++controllerCount;
        } else if (reg(op[0], ZYDIS_REGISTER_RAX) && memory(op[1], ZYDIS_REGISTER_RCX)) {
            const auto member = op[1].mem.disp.value;
            if (member < 0 || member > 1048576 || member % sizeof(void*)) return {};
            result.member = static_cast<size_t>(member); functionLoad = &instruction; ++functionCount;
        } else if (reg(op[0], ZYDIS_REGISTER_RCX) && memory(op[1], ZYDIS_REGISTER_RCX)) {
            if (functionCount != 1 || op[1].mem.disp.value != static_cast<int64_t>(result.member + sizeof(void*))) return {};
            contextLoad = &instruction; ++contextCount;
        } else if (reg(op[0], ZYDIS_REGISTER_RAX) && memory(op[1], ZYDIS_REGISTER_RIP)) {
            const auto slot = instruction.ripTarget(1);
            if (firstNone && firstNone != slot) return {};
            firstNone = slot; ++noneCount;
        }
    }
    if (controllerCount != 1 || functionCount != 1 || contextCount != 1 || indirectCalls != 1 || noneCount != 2) return {};
    if (!controllerLoad || !functionLoad || !contextLoad || !callback ||
        !(controllerLoad->address < functionLoad->address && functionLoad->address < contextLoad->address &&
          contextLoad->address < callback->address)) return {};
    // Counting matching loads is insufficient: a branch can bypass the context
    // assignment, or another instruction can overwrite the callback register.
    // Prove one unbroken incoming path to the actual call, allowing its nullable
    // callback branch to leave that path but never to re-enter after a load.
    const Instruction* previous = controllerLoad;
    for (const auto& instruction : graph.instructions) {
        if (instruction.address <= controllerLoad->address) continue;
        if (instruction.address > callback->address) break;
        if (!graph.linearPredecessor(*previous, instruction.address)) return {};
        if (&instruction != callback &&
            ((&instruction != contextLoad && writes(instruction, ZYDIS_REGISTER_RCX)) ||
             (instruction.address > functionLoad->address && writes(instruction, ZYDIS_REGISTER_RAX)))) return {};
        previous = &instruction;
    }
    result.noneSlot = firstNone;
    return result;
}
}
