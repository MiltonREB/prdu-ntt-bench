// K8: native C++ benchmark for negacyclic engines (no Python in the timed path).
//
// Builds on the frozen oracle (k8_oracle.txt) and the pinned public adapters.
// Each configuration runs in its own exec'd child so peak RSS is isolated.
#include "k8_sha256.hpp"

#include <dlfcn.h>
#include <sched.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <mutex>
#include <random>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;

static constexpr uint64_t P = 998244353ULL;
static constexpr long double BUDGET_KIB = 512.0L * 1024.0L;
static constexpr int REPS = 3;
static constexpr uint64_t SEED_BASE = 0x9E3779B97F4A7C15ULL;
static constexpr uint64_t LCG_MUL = 6364136223846793005ULL;
static constexpr uint64_t LCG_INC = 1442695040888963407ULL;

static const int SIZES[] = {4096, 131072, 1048576};
static const int THREADS[] = {1, 4};
static const char* OPS[] = {"forward", "inverse", "product"};
static const char* SHARED_ARMS[] = {"k5_shared", "k5_shared_radix2", "k9_true_radix2", "hexl_shared"};

static int steps_for(int n) {
  if (n == 4096) return 90;
  if (n == 131072) return 24;
  return 12;
}

static uint64_t root_for(int n) {
  if (n == 4096) return 730033ULL;
  if (n == 131072) return 2192ULL;
  if (n == 1048576) return 421ULL;
  if (n == 4194304) return 421ULL;  // not used by K8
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

static long rss_kib() {
  struct rusage ru;
  getrusage(RUSAGE_SELF, &ru);
  return ru.ru_maxrss;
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

static std::string json_escape(const std::string& s) {
  std::string out;
  for (char ch : s) {
    if (ch == '"' || ch == '\\') out.push_back('\\');
    if (ch == '\n') { out += "\\n"; continue; }
    out.push_back(ch);
  }
  return out;
}

struct Lib {
  void* handle = nullptr;
  void* (*create)(uint64_t, uint64_t, uint64_t) = nullptr;
  int (*run)(void*, uint64_t*, int) = nullptr;
  void (*destroy)(void*) = nullptr;
  uint64_t (*bridge_bytes)(void*) = nullptr;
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
  l.create = reinterpret_cast<void* (*)(uint64_t, uint64_t, uint64_t)>(
      dlsym(l.handle, "d_create"));
  l.run = reinterpret_cast<int (*)(void*, uint64_t*, int)>(dlsym(l.handle, "d_run"));
  l.destroy = reinterpret_cast<void (*)(void*)>(dlsym(l.handle, "d_destroy"));
  l.bridge_bytes = reinterpret_cast<uint64_t (*)(void*)>(dlsym(l.handle, "d_bridge_bytes"));
  if (!l.create || !l.run || !l.destroy) {
    std::cerr << "missing d_create/d_run/d_destroy in " << path << "\n";
  }
  return l;
}

static std::map<std::string, std::string> load_oracle(const std::string& path) {
  std::map<std::string, std::string> m;
  std::ifstream f(path);
  int n, c;
  std::string op, sha;
  while (f >> n >> op >> c >> sha) {
    m[std::to_string(n) + "|" + op + "|" + std::to_string(c)] = sha;
  }
  if (m.empty()) std::cerr << "empty or missing oracle " << path << "\n";
  return m;
}

static std::string sha_vec(const std::vector<uint64_t>& a) {
  return k8sha::hex(reinterpret_cast<const uint8_t*>(a.data()), a.size() * sizeof(uint64_t));
}

static double median_us(std::vector<long long>& v) {
  if (v.empty()) return 0.0;
  std::sort(v.begin(), v.end());
  return double(v[v.size() / 2]) / 1000.0;
}

static double p95_us(std::vector<long long>& v) {
  if (v.empty()) return 0.0;
  std::sort(v.begin(), v.end());
  size_t i = size_t(0.95 * double(v.size() - 1));
  return double(v[i]) / 1000.0;
}

static bool is_shared(const std::string& arm) {
  for (const char* a : SHARED_ARMS) if (arm == a) return true;
  return false;
}

static std::vector<std::string> arms_for(int n) {
  std::vector<std::string> v = {"root_io", "k5_shared", "k5_shared_radix2", "k9_true_radix2", "hexl", "hexl_shared"};
  return v;
}

struct Args {
  bool worker = false;
  bool campaign = false;
  std::string libs, oracle, out, outdir, arm;
  int n = 0, threads = 0;
};

static Args parse_args(int argc, char** argv) {
  Args a;
  for (int i = 1; i < argc; ++i) {
    std::string k = argv[i];
    auto need = [&](const char* what) -> std::string {
      if (i + 1 >= argc) { std::cerr << "missing value for " << what << "\n"; std::exit(2); }
      return argv[++i];
    };
    if (k == "--worker") a.worker = true;
    else if (k == "--campaign") a.campaign = true;
    else if (k == "--libs") a.libs = need("--libs");
    else if (k == "--oracle") a.oracle = need("--oracle");
    else if (k == "--out") a.out = need("--out");
    else if (k == "--out-dir") a.outdir = need("--out-dir");
    else if (k == "--arm") a.arm = need("--arm");
    else if (k == "--n") a.n = std::atoi(need("--n").c_str());
    else if (k == "--threads") a.threads = std::atoi(need("--threads").c_str());
    else { std::cerr << "unknown argument " << k << "\n"; std::exit(2); }
  }
  return a;
}

struct SpinBarrier {
  explicit SpinBarrier(int n) : n_(n) {}
  void wait() {
    int g = gen_.load(std::memory_order_acquire);
    if (count_.fetch_add(1, std::memory_order_acq_rel) + 1 == n_) {
      count_.store(0, std::memory_order_relaxed);
      gen_.fetch_add(1, std::memory_order_release);
    } else {
      while (gen_.load(std::memory_order_acquire) == g) std::this_thread::yield();
    }
  }
  int n_;
  std::atomic<int> count_{0};
  std::atomic<int> gen_{0};
};

static int worker_main(const Args& a) {
  auto oracle = load_oracle(a.oracle);
  Lib lib = load_lib(a.libs, a.arm);
  if (!lib.handle || !lib.create || !lib.run || !lib.destroy) return 2;
  const int n = a.n;
  const int T = a.threads;
  const int steps = steps_for(n);
  const bool shared = is_shared(a.arm);
  const uint64_t root = root_for(n);

  std::vector<std::vector<uint64_t>> ta(3), tb(3);
  for (int c = 0; c < 3; ++c) case_operands(n, c, ta[c], tb[c]);
  long rss_start = rss_kib();

  std::vector<void*> handles;
  auto t0 = Clock::now();
  if (shared) {
    handles.push_back(lib.create(uint64_t(n), P, root));
  } else {
    for (int k = 0; k < T; ++k) handles.push_back(lib.create(uint64_t(n), P, root));
  }
  double create_ms = std::chrono::duration<double, std::milli>(Clock::now() - t0).count();
  for (void* h : handles) if (!h) { std::cerr << "d_create failed " << a.arm << "\n"; return 2; }

  // Warm the shared handle on the main thread so plan tables are built before
  // any worker runs; per-worker handles are warmed inside their own thread.
  if (shared) {
    std::vector<uint64_t> wa = ta[0], wb = tb[0];
    if (lib.run(handles[0], wa.data(), 0)) return 2;
    if (lib.run(handles[0], wa.data(), 1)) return 2;
    wa = ta[0]; wb = tb[0];
    if (lib.run(handles[0], wa.data(), 0) || lib.run(handles[0], wb.data(), 0)) return 2;
    for (int i = 0; i < n; ++i) wa[i] = (wa[i] * wb[i]) % P;
    if (lib.run(handles[0], wa.data(), 1)) return 2;
  }

  struct ThreadRes {
    std::vector<long long> fwd, inv, prod;
    long long wall_ns = 0;
  };
  std::vector<ThreadRes> results(T);
  SpinBarrier barrier(T);
  std::atomic<bool> failed{false};
  std::mutex err_mu;
  std::string err_msg;

  auto set_error = [&](const std::string& s) {
    if (!failed.exchange(true)) {
      std::lock_guard<std::mutex> lock(err_mu);
      err_msg = s;
    }
  };

  auto thread_fn = [&](int k) {
    cpu_set_t set,allowed;
    CPU_ZERO(&set);CPU_ZERO(&allowed);
    if(sched_getaffinity(0,sizeof(allowed),&allowed)){set_error("get affinity failed");barrier.wait();return;}
    std::vector<int> cpus;
    for(int j=0;j<CPU_SETSIZE;++j)if(CPU_ISSET(j,&allowed))cpus.push_back(j);
    if(k>=int(cpus.size())){set_error("not enough allowed CPUs");barrier.wait();return;}
    CPU_SET(cpus[k],&set);
    if(sched_setaffinity(0,sizeof(set),&set)){set_error("set affinity failed");barrier.wait();return;}
    void* h = shared ? handles[0] : handles[k];
    std::vector<uint64_t> va(n), vb(n);
    // Per-thread warmup (also allocates a thread-local workspace for K5 arms).
    for (int c = 0; c < 3 && !failed.load(); ++c) {
      va = ta[c]; vb = tb[c];
      if (lib.run(h, va.data(), 0)) { set_error("warmup forward failed"); barrier.wait(); return; }
      if (lib.run(h, va.data(), 1)) { set_error("warmup inverse failed"); barrier.wait(); return; }
      va = ta[c]; vb = tb[c];
      if (lib.run(h, va.data(), 0) || lib.run(h, vb.data(), 0)) { set_error("warmup product fwd failed"); barrier.wait(); return; }
      for (int i = 0; i < n; ++i) va[i] = (va[i] * vb[i]) % P;
      if (lib.run(h, va.data(), 1)) { set_error("warmup product inv failed"); barrier.wait(); return; }
    }
    barrier.wait();
    if(failed.load())return;
    auto start = Clock::now();
    ThreadRes& r = results[k];
    for (int rep = 0; rep < REPS && !failed.load(); ++rep) {
      for (int i = 0; i < steps && !failed.load(); ++i) {
        int oi = (i + rep) % 3;
        int c = (i / 3 + rep + k) % 3;
        va = ta[c]; vb = tb[c];
        auto t = Clock::now();
        if (oi == 0) {
          if (lib.run(h, va.data(), 0)) { set_error("forward failed"); return; }
        } else if (oi == 1) {
          if (lib.run(h, va.data(), 1)) { set_error("inverse failed"); return; }
        } else {
          if (lib.run(h, va.data(), 0) || lib.run(h, vb.data(), 0)) { set_error("product fwd failed"); return; }
          for (int j = 0; j < n; ++j) va[j] = (va[j] * vb[j]) % P;
          if (lib.run(h, va.data(), 1)) { set_error("product inv failed"); return; }
        }
        long long ns = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - t).count();
        std::string got = sha_vec(va);
        auto it = oracle.find(std::to_string(n) + "|" + OPS[oi] + "|" + std::to_string(c));
        if (it == oracle.end()) { set_error("oracle missing"); return; }
        if (got != it->second) {
          set_error("hash mismatch op=" + std::string(OPS[oi]) + " case=" + std::to_string(c) +
                    " got=" + got + " expected=" + it->second);
          return;
        }
        if (oi == 0) r.fwd.push_back(ns);
        else if (oi == 1) r.inv.push_back(ns);
        else r.prod.push_back(ns);
      }
    }
    r.wall_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
  };

  auto wall_start = Clock::now();
  std::vector<std::thread> threads;
  threads.reserve(T);
  for (int k = 0; k < T; ++k) threads.emplace_back(thread_fn, k);
  for (auto& th : threads) th.join();
  long long harness_wall_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - wall_start).count();
  (void)harness_wall_ns;
  if (failed.load()) {
    std::cerr << "worker error: " << err_msg << "\n";
    return 3;
  }

  long peak_rss = rss_kib();
  uint64_t bridge_bytes = 0;
  if (lib.bridge_bytes) {
    for (void* h : handles) bridge_bytes += lib.bridge_bytes(h);
  }

  std::vector<long long> fwd, inv, prod;
  long long max_wall = 0;
  for (int k = 0; k < T; ++k) {
    fwd.insert(fwd.end(), results[k].fwd.begin(), results[k].fwd.end());
    inv.insert(inv.end(), results[k].inv.begin(), results[k].inv.end());
    prod.insert(prod.end(), results[k].prod.begin(), results[k].prod.end());
    max_wall = std::max(max_wall, results[k].wall_ns);
  }
  // Parallel wall = barrier release to last worker completion (excludes
  // plan creation and per-thread warmup, which happen before the barrier).
  long long parallel_wall_ns = max_wall;
  std::vector<long long> all = fwd;
  all.insert(all.end(), inv.begin(), inv.end());
  all.insert(all.end(), prod.begin(), prod.end());

  long long calls = static_cast<long long>(T) * REPS * steps;
  if(all.size()!=size_t(calls)||fwd.size()!=size_t(calls/3)||inv.size()!=size_t(calls/3)||prod.size()!=size_t(calls/3))return 3;
  double thr = double(calls) / (double(parallel_wall_ns) / 1e9);
  std::ostringstream o;
  o << std::fixed << std::setprecision(3);
  auto ops_json = [&](const char* name, std::vector<long long>& v) -> std::string {
    std::vector<long long> copy = v;
    std::ostringstream s;
    s << std::fixed << std::setprecision(3);
    s << "\"" << name << "\":{\"calls\":" << v.size()
      << ",\"median_us\":" << median_us(copy)
      << ",\"p95_us\":" << p95_us(v) << "}";
    return s.str();
  };
  std::string fwd_json = ops_json("forward", fwd);
  std::string inv_json = ops_json("inverse", inv);
  std::string prod_json = ops_json("product", prod);
  bool within = double(peak_rss) <= double(BUDGET_KIB);
  o << "{\"arm\":\"" << a.arm << "\",\"n\":" << n << ",\"threads\":" << T
    << ",\"shared\":" << (shared ? "true" : "false")
    << ",\"steps\":" << steps << ",\"reps\":" << REPS
    << ",\"calls\":" << calls << ",\"exact\":true"
    << ",\"median_us\":" << median_us(all)
    << ",\"p95_us\":" << p95_us(all)
    << ",\"throughput_calls_s\":" << thr
    << ",\"parallel_wall_ms\":" << double(parallel_wall_ns) / 1e6
    << ",\"max_worker_ms\":" << double(max_wall) / 1e6
    << ",\"create_ms\":" << create_ms
    << ",\"rss_start_kib\":" << rss_start
    << ",\"peak_rss_kib\":" << peak_rss
    << ",\"plan_rss_delta_kib\":" << (peak_rss - rss_start)
    << ",\"memory_budget_kib\":" << long(BUDGET_KIB)
    << ",\"within_budget\":" << (within ? "true" : "false")
    << ",\"bridge_bytes\":" << bridge_bytes
    << ",\"ops\":{" << fwd_json << "," << inv_json << "," << prod_json << "}}";

  std::ofstream out(a.out);
  out << o.str() << "\n";
  for (void* h : handles) lib.destroy(h);
  return 0;
}

static std::string self_exe() {
  char buf[4096];
  ssize_t len = readlink("/proc/self/exe", buf, sizeof(buf) - 1);
  if (len <= 0) return "";
  buf[len] = 0;
  return std::string(buf);
}

static void write_text(const std::string& path, const std::string& s) {
  std::ofstream f(path);
  f << s;
}

static int campaign_main(const Args& a) {
  fs::create_directories(a.outdir);
  if (!fs::path(a.out).parent_path().empty()) fs::create_directories(fs::path(a.out).parent_path());
  std::string exe = self_exe();
  std::vector<std::string> rows;
  std::ostringstream arms_json;
  arms_json << "{";
  bool first_arm = true;
  for (int n : SIZES) {
    if (!first_arm) arms_json << ",";
    first_arm = false;
    arms_json << "\"" << n << "\":[";
    auto arms = arms_for(n);
    for (size_t i = 0; i < arms.size(); ++i) {
      if (i) arms_json << ",";
      arms_json << "\"" << arms[i] << "\"";
    }
    arms_json << "]";
  }
  arms_json << "}";
  for (int n : SIZES) {
    for (int T : THREADS) {
      auto arms = arms_for(n);
      std::mt19937 rng(uint32_t(0x9E3779B9u ^ uint32_t(n) ^ uint32_t(T)));
      std::shuffle(arms.begin(), arms.end(), rng);
      for (const auto& arm : arms) {
        std::string rowfile = a.outdir + "/row_" + std::to_string(n) + "_" +
                              std::to_string(T) + "_" + arm + ".json";
        pid_t pid = fork();
        if (pid == 0) {
          execl(exe.c_str(), exe.c_str(), "--worker", "--libs", a.libs.c_str(),
                "--oracle", a.oracle.c_str(), "--n", std::to_string(n).c_str(),
                "--threads", std::to_string(T).c_str(), "--arm", arm.c_str(),
                "--out", rowfile.c_str(), nullptr);
          _exit(127);
        }
        int status = 0;
        if (pid < 0 || waitpid(pid, &status, 0) < 0 || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
          std::cerr << "campaign child failed n=" << n << " T=" << T << " arm=" << arm << "\n";
          return 2;
        }
        std::ifstream f(rowfile);
        std::stringstream ss;
        ss << f.rdbuf();
        rows.push_back(ss.str());
      }
    }
  }
  std::ostringstream o;
  o << "{\"status\":\"PASS_EXACTNESS\",\"mode\":\"native C++ benchmark, no Python in timed path\","
    << "\"host\":\"" << json_escape(cpu_model()) << "\","
    << "\"sizes\":[4096,131072,1048576],\"threads\":[1,4],"
    << "\"reps\":" << REPS << ",\"memory_budget_kib\":" << long(BUDGET_KIB) << ","
    << "\"arms\":" << arms_json.str() << ",\"rows\":[\n";
  for (size_t i = 0; i < rows.size(); ++i) {
    if (i) o << ",\n";
    o << rows[i];
  }
  o << "\n]}\n";
  write_text(a.out, o.str());
  std::cout << "wrote " << a.out << " with " << rows.size() << " rows\n";
  return 0;
}

int main(int argc, char** argv) {
  Args a = parse_args(argc, argv);
  if (a.worker) return worker_main(a);
  if (a.campaign) return campaign_main(a);
  std::cerr << "usage: k8_native --worker|--campaign ...\n";
  return 2;
}
