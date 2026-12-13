// Adaptador de Intel HEXL para el banco neutral.
//
// Misma interfaz que los demás adaptadores: entrada, salida, longitud, hilos y
// llamadas por ronda. Mide la mediana de las llamadas cronometradas.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <vector>

#include <hexl/ntt/ntt.hpp>

namespace {

constexpr std::uint64_t kModulus = 786433;  // P = 3 * 2^18 + 1
constexpr std::uint64_t kRoot = 10;

std::vector<std::uint8_t> read_file(const char* path, std::size_t expected) {
    std::ifstream stream(path, std::ios::binary);
    std::vector<std::uint8_t> data(expected);
    stream.read(reinterpret_cast<char*>(data.data()), static_cast<std::streamsize>(expected));
    if (!stream) {
        std::fprintf(stderr, "no se pudo leer la entrada\n");
        std::exit(4);
    }
    return data;
}

std::size_t transform_size(std::size_t length) {
    std::size_t size = 1;
    while (size < 2 * length - 1) size <<= 1;
    return size;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 7 && argc != 8) {
        std::fprintf(stderr,
                     "uso: %s <entrada> <salida> <longitud> <hilos> <repeticiones> <recrear>\n",
                     argv[0]);
        return 2;
    }
    const char* input_path = argv[1];
    const char* output_path = argv[2];
    const std::size_t length = static_cast<std::size_t>(std::atoi(argv[3]));
    const int repeats = std::atoi(argv[5]);

    const auto bits = read_file(input_path, length);
    const std::size_t n = transform_size(length);

    std::vector<std::uint64_t> a(n, 0);
    for (std::size_t index = 0; index < length; ++index) {
        a[index] = bits[index] ? 1 : 0;
    }

    intel::hexl::NTT ntt(n, kModulus, kRoot);
    std::vector<std::uint64_t> resultado(2 * length - 1, 0);

    auto call_once = [&]() {
        std::vector<std::uint64_t> work = a;
        ntt.ComputeForward(work.data(), work.data(), 1, 1);
        ntt.ComputeInverse(work.data(), work.data(), 1, 1);
        std::copy(work.begin(), work.begin() + static_cast<std::ptrdiff_t>(2 * length - 1),
                  resultado.begin());
    };

    for (int i = 0; i < 3; ++i) {
        call_once();
    }
    std::vector<double> samples;
    samples.reserve(static_cast<std::size_t>(repeats));
    for (int i = 0; i < repeats; ++i) {
        const auto start = std::chrono::steady_clock::now();
        call_once();
        const auto stop = std::chrono::steady_clock::now();
        samples.push_back(std::chrono::duration<double, std::nano>(stop - start).count());
    }
    std::sort(samples.begin(), samples.end());
    const double ns = samples[samples.size() / 2];

    std::ofstream out(output_path, std::ios::binary);
    if (!out) {
        std::fprintf(stderr, "no se pudo escribir la salida\n");
        return 8;
    }
    out.write(reinterpret_cast<const char*>(resultado.data()),
              static_cast<std::streamsize>(resultado.size() * sizeof(std::uint64_t)));
    out.close();
    std::printf("%.3f\n", ns);
    return 0;
}
