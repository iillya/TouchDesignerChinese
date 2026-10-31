// The JSON reader is shared in design with Toolbag; exercise this local copy
// independently of injection and verify the complete shipped corpus as well.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "../native/translation_dictionary.h"
#include <fstream>
#include <iostream>
#include <map>
#include <stdexcept>

int main(int argc, char** argv) try {
    size_t checks{};
    const auto check = [&](bool value) {
        if (!value) throw std::runtime_error("Dictionary JSON check " + std::to_string(checks + 1));
        ++checks;
    };
    using Map = std::map<std::string, std::string>;
    const std::string valid = R"({"$schema":"sp-translation-v1","language":"zh-CN","translations":{"line\nnext\tcell":"多行\n文本\t单元","path\\new":"路径\\new","emoji":"\ud83d\ude00"},"metadata":{"nested":[true,false,null,1.2e-3]}})";
    Map result;
    check(TDCHDictionary::Parse(valid, result));
    check(result.at("line\nnext\tcell") == "多行\n文本\t单元");
    check(result.at("path\\new") == "路径\\new");
    check(result.at("emoji") == "\xf0\x9f\x98\x80");
    check(TDCHDictionary::Parse("\xef\xbb\xbf" + valid, result));
    auto alternate = valid;
    alternate.replace(alternate.find("$schema"), 7, "schema");
    check(TDCHDictionary::Parse(alternate, result));
    const auto envelope = [](const std::string& entries) {
        return "{\"$schema\":\"sp-translation-v1\",\"language\":\"zh-CN\",\"translations\":" + entries + "}";
    };
    const auto reject = [&](const std::string& source) {
        const Map before = result;
        check(!TDCHDictionary::Parse(source, result) && result == before);
    };
    for (const auto& entries : {
        "{}", "[]", "null", "{\"a\":1}", "{\"a\":\"\"}", "{\"\":\"b\"}",
        "{\"a\":\"b\",\"a\":\"c\"}", "{\"a\":\"b\",}",
        "{\"a\":\"\\u0000\"}", "{\"\\u0000\":\"b\"}",
        "{\"a\":\"\\ud800\"}", "{\"a\":\"\\udc00\"}",
        "{\"a\":\"\\q\"}", "{\"a\":\"b\n\"}"}) reject(envelope(entries));
    reject(valid + " garbage");
    reject(valid.substr(0, valid.size() - 1));
    reject("{\"translations\":{\"a\":\"b\"}}");
    reject("{\"$schema\":\"wrong\",\"language\":\"zh-CN\",\"translations\":{\"a\":\"b\"}}");
    reject("{\"$schema\":\"sp-translation-v1\",\"schema\":\"sp-translation-v1\",\"language\":\"zh-CN\",\"translations\":{\"a\":\"b\"}}");
    reject("{\"$schema\":\"sp-translation-v1\",\"language\":\"en\",\"translations\":{\"a\":\"b\"}}");
    reject(envelope("{\"a\":\"" + std::string(1, '\xff') + "\"}"));
    reject(envelope("{\"a\":\"" + std::string(4097, 'x') + "\"}"));
    reject(std::string(16 * 1024 * 1024 + 1, ' '));
    std::string tooMany = "{";
    for (size_t i = 0; i < 65537; ++i)
        tooMany += (i ? "," : "") + std::string("\"key") + std::to_string(i) + "\":\"v\"";
    reject(envelope(tooMany + "}"));
    auto metadata = std::string("0");
    for (int depth = 0; depth < 64; ++depth) metadata = "[" + metadata + "]";
    const auto withMetadata = [&](const std::string& value) {
        auto document = envelope("{\"a\":\"b\"}");
        document.pop_back();
        return document + ",\"note\":" + value + "}";
    };
    check(TDCHDictionary::Parse(withMetadata(metadata), result));
    check(TDCHDictionary::Parse(withMetadata(std::string(5000, '9')), result));
    reject(envelope("{\"File\":" + std::string(5000, '9') + "}"));
    reject(withMetadata("[" + metadata + "]"));
    reject(withMetadata("\"\\ud800\""));
    reject(withMetadata("{\"\\ud800\":\"value\"}"));
    if (argc == 2) {
        std::ifstream input(argv[1], std::ios::binary);
        const std::string bytes((std::istreambuf_iterator<char>(input)), std::istreambuf_iterator<char>());
        check(input.is_open() && !input.bad() && TDCHDictionary::Parse(bytes, result));
        check(result.at("@tdch-node-v1:.?AVTOP_MovieFileIn@@|moviefilein") == "视频文件输入");
        check(result.at("Movie File In") == "视频文件输入");
        check(result.at("@tdch-op-caption-v1:Perform") == "性能监测");
    }
    std::cout << checks << " strict JSON dictionary checks passed\n";
    return 0;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
