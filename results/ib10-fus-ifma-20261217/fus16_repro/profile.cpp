// FUS-16 phase profiler: same routes/inputs/verification as compare.cpp, but
// reports forward / pointwise / inverse separately. Does not modify engines.
#define main unused_upstream_main
#include "experimental.cpp"
#undef main
#include "oracle.hpp"
#include <hexl/hexl.hpp>

#include <array>
#include <cfenv>

using Clock = std::chrono::steady_clock;
static double ms(Clock::duration d) {
    return std::chrono::duration<double, std::milli>(d).count();
}

int main(int argc, char** argv) {
    if (argc != 3 || std::fegetround() != FE_TONEAREST) return 2;
    const size_t n = std::stoull(argv[1]);
    const unsigned replicate = std::stoul(argv[2]);
    if (n != 262144 && n != 1048576) return 2;
    const Native<false> full(n);
    const Native<true, true> compact(n);
    intel::hexl::NTT hexl(n, full.q, full.psi);
    std::vector<U> a(n), b(n), x(n), y(n), expected(n);
    std::mt19937_64 input(202612171600ULL + (U(n) << 8) + replicate);
    std::mt19937_64 order(202612171699ULL + n + replicate);
    std::array<std::array<char, 3>, 6> schedules{{
        {'C','F','H'}, {'C','H','F'}, {'F','C','H'},
        {'F','H','C'}, {'H','C','F'}, {'H','F','C'},
    }};
    std::printf("batch,warmup,position,mode,forward_ms,pointwise_ms,inverse_ms,total_ms,kernel_ms\n");
    for (int batch = 0; batch < 30; ++batch) {
        for (auto& value : a) value = input() % full.q;
        for (auto& value : b) value = input() % full.q;
        if (batch % 6 == 0) std::shuffle(schedules.begin(), schedules.end(), order);
        const auto& schedule = schedules[batch % 6];
        for (int index = 0; index < 3; ++index) {
            const char route = schedule[index];
            std::copy(a.begin(), a.end(), x.begin());
            std::copy(b.begin(), b.end(), y.begin());
            const auto start = Clock::now();
            double tf = 0, tp = 0, ti = 0;
            if (route == 'C') {
                auto t0 = Clock::now();
                full.forward_allcontig(x);
                full.forward_allcontig(y);
                auto t1 = Clock::now();
                full.pointwise(x, y);
                auto t2 = Clock::now();
                full.inverse_allcontig(x);
                auto t3 = Clock::now();
                tf = ms(t1 - t0); tp = ms(t2 - t1); ti = ms(t3 - t2);
            } else if (route == 'F') {
                auto t0 = Clock::now();
                compact.forward_allcontig(x);
                compact.forward_allcontig(y);
                auto t1 = Clock::now();
                compact.pointwise(x, y);
                auto t2 = Clock::now();
                compact.inverse_compact(x);
                auto t3 = Clock::now();
                tf = ms(t1 - t0); tp = ms(t2 - t1); ti = ms(t3 - t2);
            } else {
                auto t0 = Clock::now();
                hexl.ComputeForward(x.data(), x.data(), 1, 4);
                hexl.ComputeForward(y.data(), y.data(), 1, 4);
                auto t1 = Clock::now();
                intel::hexl::EltwiseMultMod(x.data(), x.data(), y.data(), n, full.q, 4);
                auto t2 = Clock::now();
                hexl.ComputeInverse(x.data(), x.data(), 1, 1);
                auto t3 = Clock::now();
                tf = ms(t1 - t0); tp = ms(t2 - t1); ti = ms(t3 - t2);
            }
            const auto done = Clock::now();
            const double total = ms(done - start);
            std::printf("%d,%d,%d,%c,%.9f,%.9f,%.9f,%.9f,%.9f\n", batch,
                        batch < 6, index, route, tf, tp, ti, total, tf + tp + ti);
            if (index == 0) std::copy(x.begin(), x.end(), expected.begin());
            else if (x != expected) return 1;
        }
    }
    for (U base = 3;; ++base) {
        const U root = power(base, (full.q - 1) / (2 * n));
        if (root != full.psi && power(root, n) == full.q - 1) {
            if (x != oracle(a, b, root)) return 1;
            break;
        }
    }
    std::fprintf(stderr, "oracle,%zu,PASS\n", n);
    return 0;
}
