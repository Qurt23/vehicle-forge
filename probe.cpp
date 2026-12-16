#include <algorithm>
#include <fstream>
#include <iostream>
#include <regex>
#include <string>

// Consume diagnostic text only. Never mount or mutate a streaming resource.
int main(int argc, char** argv) {
    if (argc != 3 || !std::regex_match(argv[2], std::regex("[a-z][a-z0-9_]{0,62}"))) {
        std::cerr << "Usage: vehicle-probe LOG lowercase_asset_stem\n";
        return 2;
    }
    std::ifstream log(argv[1]);
    if (!log) {
        std::cerr << "Cannot open diagnostic log\n";
        return 2;
    }
    const std::regex asset(std::string("\\b") + argv[2] + "\\b");
    const std::regex status("\\bregistered_addon\\b");
    std::string line;
    unsigned matches = 0;
    while (std::getline(log, line)) {
        if (std::regex_search(line, asset) && std::regex_search(line, status)) {
            std::cout << line << '\n';
            ++matches;
        }
    }
    if (log.bad()) return 2;
    std::cout << matches << " candidate diagnostic lines. Vehicle model registration unverified.\n";
    return matches ? 0 : 1;
}
