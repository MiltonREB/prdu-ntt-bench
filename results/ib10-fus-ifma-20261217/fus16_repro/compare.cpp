#define main unused_upstream_main
#include "experimental.cpp"
#undef main
#include "oracle.hpp"
#include <hexl/hexl.hpp>

#include <array>
#include <cfenv>

using Clock = std::chrono::steady_clock;

static double milliseconds(Clock::duration duration) {
    return std::chrono::duration<double, std::milli>(duration).count();
}

template<class Kernel>
void measure(char route, int batch, int position, const std::vector<U>& a,
             const std::vector<U>& b, std::vector<U>& x, std::vector<U>& y, Kernel kernel) {
    const auto start = Clock::now();
    std::copy(a.begin(), a.end(), x.begin());
    std::copy(b.begin(), b.end(), y.begin());
    const auto copied = Clock::now();
    kernel();
    const auto done = Clock::now();
    std::printf("%d,%d,%d,%c,%.9f,%.9f\n", batch, batch < 6, position, route,
                milliseconds(done - start), milliseconds(done - copied));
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
    for (int batch = 0; batch < 30; ++batch) {
        for (auto& value : a) value = input() % full.q;
        for (auto& value : b) value = input() % full.q;
        if (batch % 6 == 0) std::shuffle(schedules.begin(), schedules.end(), order);
        const auto& schedule = schedules[batch % 6];
        for (int index = 0; index < 3; ++index) {
            const char route = schedule[index];
            switch (route) {
            case 'C':
                measure(route, batch, index, a, b, x, y, [&] {
                    full.forward_allcontig(x);
                    full.forward_allcontig(y);
                    full.pointwise(x, y);
                    full.inverse_allcontig(x);
                });
                break;
            case 'F':
                measure(route, batch, index, a, b, x, y, [&] {
                    compact.forward_allcontig(x);
                    compact.forward_allcontig(y);
                    compact.pointwise(x, y);
                    compact.inverse_compact(x);
                });
                break;
            case 'H':
                measure(route, batch, index, a, b, x, y, [&] {
                    hexl.ComputeForward(x.data(), x.data(), 1, 4);
                    hexl.ComputeForward(y.data(), y.data(), 1, 4);
                    intel::hexl::EltwiseMultMod(x.data(), x.data(), y.data(), n, full.q, 4);
                    hexl.ComputeInverse(x.data(), x.data(), 1, 1);
                });
                break;
            }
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
}
