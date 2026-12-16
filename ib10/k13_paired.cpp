// K10: paired native A/B benchmark (candidate vs baseline in one process).
//
// For each n/op/case the two arms are called back-to-back on identical input,
// alternating order (candidate-first / baseline-first) to cancel drift. Each
// arm is checked against the frozen SHA-256 oracle. Metric: median paired
// saving = 100*(baseline - candidate)/baseline; positive means candidate faster.
#include "k8_sha256.hpp"

#include <dlfcn.h>
#include <sched.h>
#include <unistd.h>

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

using Clock = std::chrono::steady_clock;
namespace fs = std::filesystem;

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

static std::map<std::string, std::string> load_oracle(const std::string& path) {
  std::map<std::string, std::string> m;
  std::ifstream f(path);
  int n, c;
  std::string op, sha;
  while (f >> n >> op >> c >> sha) m[std::to_string(n) + "|" + op + "|" + std::to_string(c)] = sha;
  return m;
}

struct Lib {
  void* handle = nullptr;
  void* (*create)(uint64_t, uint64_t, uint64_t) = nullptr;
  int (*run)(void*, uint64_t*, int) = nullptr;
  void (*destroy)(void*) = nullptr;
};

static std::string lib_file_name(const std::string& arm) {
  if (arm == "hexl_shared") return "hexl";
  return arm;
}

static Lib load_lib(const std::string& dir, const std::string& arm) {
  Lib l;
  std::string path = dir + "/libd_" + lib_file_name(arm) + ".so";
  l.handle = dlopen(path.c_str(), RTLD_NOW | RTLD_LOCAL);
  if (!l.handle) {
    std::cerr << "dlopen failed " << path << ": " << dlerror() << "\n";
    return l;
  }
  l.create = reinterpret_cast<void* (*)(uint64_t, uint64_t, uint64_t)>(dlsym(l.handle, "d_create"));
  l.run = reinterpret_cast<int (*)(void*, uint64_t*, int)>(dlsym(l.handle, "d_run"));
  l.destroy = reinterpret_cast<void (*)(void*)>(dlsym(l.handle, "d_destroy"));
  if (!l.create || !l.run || !l.destroy) std::cerr << "missing symbols in " << path << "\n";
  return l;
}

static double median_us(std::vector<long long>& v) {
  if (v.empty()) return 0.0;
  std::sort(v.begin(), v.end());
  return double(v[v.size() / 2]) / 1000.0;
}

static double p95_us(std::vector<long long>& v) {
  if (v.empty()) return 0.0;
  std::sort(v.begin(), v.end());
  return double(v[size_t(0.95 * double(v.size() - 1))]) / 1000.0;
}

static double median_double(std::vector<double>& v) {
  if (v.empty()) return 0.0;
  std::sort(v.begin(), v.end());
  return v[v.size() / 2];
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
  std::string libs, oracle_path, out, pairs_arg, sizes_arg, ops_arg;
  int reps = 20;
  int cpu = -1;
  for (int i = 1; i < argc; ++i) {
    std::string k = argv[i];
    auto need = [&]() -> std::string {
      if (i + 1 >= argc) { std::cerr << "missing value for " << k << "\n"; std::exit(2); }
      return argv[++i];
    };
    if (k == "--libs") libs = need();
    else if (k == "--oracle") oracle_path = need();
    else if (k == "--out") out = need();
    else if (k == "--pairs") pairs_arg = need();
    else if (k == "--sizes") sizes_arg = need();
    else if (k == "--ops") ops_arg = need();
    else if (k == "--reps") reps = std::atoi(need().c_str());
    else if (k == "--cpu") cpu = std::atoi(need().c_str());
    else { std::cerr << "unknown argument " << k << "\n"; return 2; }
  }
  cpu_set_t allowed, one, actual; CPU_ZERO(&allowed); CPU_ZERO(&one);CPU_ZERO(&actual);
  if(sched_getaffinity(0,sizeof(allowed),&allowed))return 2;
  if(cpu<0){for(int j=0;j<CPU_SETSIZE;++j)if(CPU_ISSET(j,&allowed)){cpu=j;break;}}
  if(cpu<0||cpu>=CPU_SETSIZE||!CPU_ISSET(cpu,&allowed)||reps<2||reps%2)return 2;
  CPU_SET(cpu,&one);
  if(sched_setaffinity(0,sizeof(one),&one)||sched_getaffinity(0,sizeof(actual),&actual)||CPU_COUNT(&actual)!=1||!CPU_ISSET(cpu,&actual))return 2;
  if (pairs_arg.empty()) {
    pairs_arg = "k5_shared_radix2:hexl,k5_shared_radix2:hexl_shared,k9_export1:k5_shared_radix2,k9_nocanon:k5_shared_radix2";
  }
  if (sizes_arg.empty()) sizes_arg = "4096,131072,1048576";
  if (ops_arg.empty()) ops_arg = "forward,inverse,product";
  auto pairs = split(pairs_arg, ',');
  auto sizes = split(sizes_arg, ',');
  auto ops = split(ops_arg, ',');
  auto oracle = load_oracle(oracle_path);
  if (oracle.empty()) { std::cerr << "empty oracle\n"; return 2; }

  std::ostringstream rows;
  bool first_row = true;
  int row_count = 0;
  for (const auto& size_s : sizes) {
    int n = std::atoi(size_s.c_str());
    uint64_t root = root_for(n);
    std::vector<std::vector<uint64_t>> ta(3), tb(3);
    for (int c = 0; c < 3; ++c) case_operands(n, c, ta[c], tb[c]);
    for (const auto& pair_s : pairs) {
      auto parts = split(pair_s, ':');
      if (parts.size() != 2) { std::cerr << "bad pair " << pair_s << "\n"; return 2; }
      const std::string cand_name = parts[0], base_name = parts[1];
      Lib lc = load_lib(libs, cand_name), lb = load_lib(libs, base_name);
      if (!lc.handle || !lb.handle) return 2;
      void* hc = lc.create(uint64_t(n), P, root);
      void* hb = lb.create(uint64_t(n), P, root);
      if (!hc || !hb) { std::cerr << "create failed " << pair_s << "\n"; return 2; }
      auto isa=[](Lib& l){auto fn=reinterpret_cast<int(*)()>(dlsym(l.handle,"d_k11_isa"));return fn?fn():0;};
      int ci=isa(lc),bi=isa(lb);
      auto verify_isa=[](const std::string& name,int isa){
        if(name.find("prdu_forced")!=std::string::npos)return isa==2;
        if(name.find("prdu_auto")!=std::string::npos)return isa==2||isa==512;
        return isa==0;
      };
      if(!verify_isa(cand_name,ci)||!verify_isa(base_name,bi))return 2;
      auto warm = [&](Lib& l, void* h) {
        std::vector<uint64_t> a = ta[0], b = tb[0];
        if (l.run(h, a.data(), 0)) std::exit(3);
        if (l.run(h, a.data(), 1)) std::exit(3);
        a = ta[0]; b = tb[0];
        if (l.run(h, a.data(), 0) || l.run(h, b.data(), 0)) std::exit(3);
        for (int i = 0; i < n; ++i) a[i] = (a[i] * b[i]) % P;
        if (l.run(h, a.data(), 1)) std::exit(3);
      };
      warm(lc, hc);
      warm(lb, hb);
      auto hit=[](Lib& l){
        auto f=reinterpret_cast<uint64_t(*)()>(dlsym(l.handle,"d_k13_hits"));
        return f?f():uint64_t(0);
      };
      if(ci!=512||bi!=512||hit(lc)==0||hit(lb)!=0){
        std::cerr<<"K13 candidate prefix not executed or invalid baseline\n";
        return 3;
      }
      const auto start_hits=hit(lc);

      auto run_one = [&](Lib& l, void* h, const std::string& op, int c) -> long long {
        std::vector<uint64_t> a = ta[c], b = tb[c];
        auto t = Clock::now();
        if (op == "forward") {
          if (l.run(h, a.data(), 0)) std::exit(3);
        } else if (op == "inverse") {
          if (l.run(h, a.data(), 1)) std::exit(3);
        } else {
          if (l.run(h, a.data(), 0) || l.run(h, b.data(), 0)) std::exit(3);
          for (int i = 0; i < n; ++i) a[i] = (a[i] * b[i]) % P;
          if (l.run(h, a.data(), 1)) std::exit(3);
        }
        long long ns = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - t).count();
        auto it = oracle.find(std::to_string(n) + "|" + op + "|" + std::to_string(c));
        if (it == oracle.end() || sha_vec(a) != it->second) {
          std::cerr << "mismatch " << pair_s << " n=" << n << " op=" << op << " case=" << c << "\n";
          std::exit(4);
        }
        return ns;
      };

      for (const auto& op : ops) {
        for (int c = 0; c < 3; ++c) {
          std::vector<long long> cn, bn;
          std::vector<double> save;
          for (int r = 0; r < reps; ++r) {
            long long tc, tbns;
            if (r % 2 == 0) {
              tc = run_one(lc, hc, op, c);
              tbns = run_one(lb, hb, op, c);
            } else {
              tbns = run_one(lb, hb, op, c);
              tc = run_one(lc, hc, op, c);
            }
            cn.push_back(tc);
            bn.push_back(tbns);
            save.push_back(100.0 * (double(tbns) - double(tc)) / double(tbns));
          }
          int wins = 0;
          for (double s : save) if (s > 0) ++wins;
          std::vector<long long> cn_copy = cn, bn_copy = bn;
          std::vector<double> save_copy = save;
          std::sort(save_copy.begin(), save_copy.end());
          double saving_med = median_double(save);
          std::ostringstream o;
          o << std::fixed << std::setprecision(3);
          if (!first_row) rows << ",\n";
          first_row = false;
          o << "{\"n\":" << n << ",\"pair\":\"" << pair_s << "\",\"candidate\":\"" << cand_name
            << "\",\"baseline\":\"" << base_name << "\",\"op\":\"" << op << "\",\"case\":" << c
            << ",\"reps\":" << reps << ",\"pairs\":" << reps << ",\"exact\":true"
            << ",\"candidate_isa\":" << ci << ",\"baseline_isa\":" << bi << ",\"cpu\":" << cpu
            << ",\"candidate_median_us\":" << median_us(cn_copy)
            << ",\"baseline_median_us\":" << median_us(bn_copy)
            << ",\"candidate_p95_us\":" << p95_us(cn)
            << ",\"baseline_p95_us\":" << p95_us(bn)
            << ",\"saving_pct_median\":" << saving_med
            << ",\"wins\":" << wins << ",\"candidate_ns\":[";
          for(size_t j=0;j<cn.size();++j)o<<(j?",":"")<<cn[j];
          o<<"],\"baseline_ns\":[";
          for(size_t j=0;j<bn.size();++j)o<<(j?",":"")<<bn[j];
          o<<"]}";
          rows << o.str();
          ++row_count;
        }
      }
      uint64_t expected_hits=0;
      for(const auto& op:ops)if(op!="forward")expected_hits+=3ULL*reps;
      if(hit(lc)-start_hits!=expected_hits||hit(lb)!=0)return 3;
      std::cout<<"K13 prefix witness "<<cand_name<<" n="<<n<<" calls="<<expected_hits<<"\n";
      lc.destroy(hc);
      lb.destroy(hb);
      dlclose(lc.handle);
      dlclose(lb.handle);
    }
  }
  std::string body = rows.str();
  fs::create_directories(fs::path(out).parent_path());
  std::ofstream f(out);
  f << "{\"status\":\"PASS_EXACTNESS\",\"mode\":\"paired native A/B, alternating order\","
    << "\"host\":\"" << cpu_model() << "\","
    << "\"sizes\":\"" << sizes_arg << "\",\"ops\":\"" << ops_arg << "\","
    << "\"pairs\":\"" << pairs_arg << "\",\"rows\":[\n"
    << body << "\n]}\n";
  std::cout << "wrote " << out << " with " << row_count << " rows\n";
  return 0;
}
