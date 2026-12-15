// K12: per-stage native profiler for the rooted K4 radix-2 bridge.
#include "k8_sha256.hpp"

#include <dlfcn.h>
#include <unistd.h>

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

using Clock = std::chrono::steady_clock;

static constexpr uint64_t P = 998244353ULL;
static constexpr uint64_t SEED_BASE = 0x9E3779B97F4A7C15ULL;
static constexpr uint64_t LCG_MUL = 6364136223846793005ULL;
static constexpr uint64_t LCG_INC = 1442695040888963407ULL;

static uint64_t root_for(int n) {
  if (n == 4096) return 730033ULL;
  if (n == 131072) return 2192ULL;
  if (n == 1048576) return 421ULL;
  std::abort();
}

static uint64_t mix_seed(int n, int c, int which) {
  uint64_t x = SEED_BASE;
  x ^= uint64_t(n) * 0xBF58476D1CE4E5B9ULL;
  x ^= uint64_t(c) * 0x94D049BB133111EBULL;
  x ^= uint64_t(which) * 0xD6E8FEB86659FD93ULL;
  return x;
}

static void lcg_fill(std::vector<uint64_t>& v, uint64_t seed) {
  uint64_t st = seed;
  for (size_t i = 0; i < v.size(); ++i) {
    st = st * LCG_MUL + LCG_INC;
    v[i] = st % P;
  }
}

static void case_operands(int n, int c, std::vector<uint64_t>& a, std::vector<uint64_t>& b) {
  a.assign(size_t(n), 0);
  b.assign(size_t(n), 0);
  if (c == 0) {
    a[size_t(n - 1)] = P - 1;
    b[size_t(n - 1)] = 1;
  } else if (c == 1) {
    std::fill(a.begin(), a.end(), P - 1);
    std::fill(b.begin(), b.end(), P - 2);
  } else {
    lcg_fill(a, mix_seed(n, c, 1));
    lcg_fill(b, mix_seed(n, c, 2));
  }
}

static std::string cpu_model() {
  std::ifstream f("/proc/cpuinfo");
  std::string line;
  while (std::getline(f, line)) {
    if (line.rfind("model name", 0) == 0) {
      auto pos = line.find(':');
      if (pos != std::string::npos) {
        std::string s = line.substr(pos + 1);
        while (!s.empty() && (s[0] == ' ' || s[0] == '\t')) s.erase(s.begin());
        return s;
      }
    }
  }
  return "unknown";
}

static std::string sha_vec(const std::vector<uint64_t>& a) {
  return k8sha::hex(reinterpret_cast<const uint8_t*>(a.data()), a.size() * sizeof(uint64_t));
}

static std::vector<std::string> split(const std::string& s, char delim) {
  std::vector<std::string> out;
  std::stringstream ss(s);
  std::string item;
  while (std::getline(ss, item, delim)) if (!item.empty()) out.push_back(item);
  return out;
}

int main(int argc, char** argv) {
  std::string libs, oracle_path, out, sizes_arg = "4096,131072,1048576";
  int reps = 5;
  for (int i = 1; i < argc; ++i) {
    std::string k = argv[i];
    auto need = [&]() -> std::string {
      if (i + 1 >= argc) { std::cerr << "missing value for " << k << "\n"; std::exit(2); }
      return argv[++i];
    };
    if (k == "--libs") libs = need();
    else if (k == "--oracle") oracle_path = need();
    else if (k == "--out") out = need();
    else if (k == "--sizes") sizes_arg = need();
    else if (k == "--reps") reps = std::atoi(need().c_str());
    else { std::cerr << "unknown argument " << k << "\n"; return 2; }
  }
  std::ifstream of(oracle_path);
  std::map<std::string, std::string> oracle;
  int on, oc; std::string oop, osha;
  while (of >> on >> oop >> oc >> osha) oracle[std::to_string(on) + "|" + oop + "|" + std::to_string(oc)] = osha;

  void* dh = dlopen((libs + "/libd_prof.so").c_str(), RTLD_NOW | RTLD_LOCAL);
  if (!dh) { std::cerr << "dlopen: " << dlerror() << "\n"; return 2; }
  auto create = reinterpret_cast<void* (*)(uint64_t, uint64_t, uint64_t)>(dlsym(dh, "d_create"));
  auto run = reinterpret_cast<int (*)(void*, uint64_t*, int)>(dlsym(dh, "d_run"));
  auto destroy = reinterpret_cast<void (*)(void*)>(dlsym(dh, "d_destroy"));
  auto prof = reinterpret_cast<int (*)(void*, uint64_t*, int, uint64_t*, int)>(dlsym(dh, "d_profile_stages"));
  if (!create || !run || !destroy || !prof) { std::cerr << "missing symbols\n"; return 2; }

  std::ostringstream rows;
  bool first = true;
  for (const auto& ss : split(sizes_arg, ',')) {
    int n = std::atoi(ss.c_str());
    uint64_t root = root_for(n);
    std::vector<uint64_t> a, b;
    case_operands(n, 0, a, b);
    std::vector<uint64_t> a0 = a;
    void* h = create(uint64_t(n), P, root);
    if (!h) { std::cerr << "create failed\n"; return 2; }
    // Warm both directions and both plans.
    std::vector<uint64_t> w = a0;
    if (run(h, w.data(), 0) || run(h, w.data(), 1)) { std::cerr << "warm failed\n"; return 2; }
    for (int dir = 0; dir < 2; ++dir) {
      for (int r = 0; r < reps; ++r) {
        std::vector<uint64_t> v = a0;
        uint64_t ns[129] = {0};
        int rc = prof(h, v.data(), dir, ns, 64);
        if (rc) { std::cerr << "profile failed rc=" << rc << "\n"; return 3; }
        std::string got = sha_vec(v);
        std::string key = std::to_string(n) + "|" + (dir ? "inverse" : "forward") + "|0";
        if (oracle.find(key) == oracle.end() || got != oracle[key]) {
          std::cerr << "oracle mismatch n=" << n << " dir=" << dir << "\n"; return 4;
        }
        uint64_t cnt = ns[0];
        long long total = 0;
        for (uint64_t i = 0; i < cnt; ++i) total += (long long)ns[2 + 2 * i];
        std::ostringstream o;
        o << std::fixed << std::setprecision(3);
        if (!first) rows << ",\n";
        first = false;
        o << "{\"n\":" << n << ",\"direction\":\"" << (dir ? "inverse" : "forward")
          << "\",\"rep\":" << r << ",\"total_us\":" << double(total) / 1000.0 << ",\"stages\":[";
        for (uint64_t i = 0; i < cnt; ++i) {
          if (i) o << ",";
          o << "{\"label\":" << (int64_t)ns[1 + 2 * i] << ",\"ns\":" << ns[2 + 2 * i] << "}";
        }
        o << "]}";
        rows << o.str();
      }
    }
    destroy(h);
  }
  std::ofstream f(out);
  f << "{\"status\":\"PASS_EXACTNESS\",\"mode\":\"K12 per-stage profile (K4 radix2, K5_SHARED=0)\","
    << "\"host\":\"" << cpu_model() << "\",\"reps\":" << reps << ",\"rows\":[\n"
    << rows.str() << "\n]}\n";
  std::cout << "wrote " << out << "\n";
  return 0;
}
