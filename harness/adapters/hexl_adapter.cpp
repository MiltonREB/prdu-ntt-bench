// Adaptador de Intel HEXL — reconstruido a partir de la campaña ME03.3J.
//
// Secuencia contrastada:
//   1. rellenar la entrada y su reverso hasta N
//   2. dos transformadas directas
//   3. producto espectral con EltwiseMultMod
//   4. transformada inversa (sin permutación manual)
//   5. extraer desde la posición L-1
//   6. aplicar la corrección contractual compartida
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <vector>

#include <hexl/hexl.hpp>

#include "correction.h"

namespace {

constexpr std::uint64_t kModulus = 998244353;  // 119 * 2^23 + 1
constexpr std::size_t kMaxPoints = std::size_t(1) << 22;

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
    const std::size_t needed = 2 * length - 1;
    std::size_t size = 1;
    while (size < needed) size <<= 1;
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

    const std::size_t n = transform_size(length);
    if (n > kMaxPoints) {
        std::fprintf(stderr,
                     "HEXL con p=%llu cubre hasta %zu puntos y esta longitud necesita %zu: "
                     "no comparable\n",
                     static_cast<unsigned long long>(kModulus), kMaxPoints, n);
        return 9;
    }

    const auto bits = read_file(input_path, length);
    // Se guardan los originales: la transformada trabaja en sitio, así que cada
    // llamada tiene que partir del vector limpio.
    std::vector<std::uint64_t> original_x(n, 0);
    std::vector<std::uint64_t> original_y(n, 0);
    for (std::size_t index = 0; index < length; ++index) {
        original_x[index] = bits[index] ? 1 : 0;
        original_y[index] = bits[length - 1 - index] ? 1 : 0;
    }
    std::vector<std::uint64_t> x(n, 0);
    std::vector<std::uint64_t> y(n, 0);

    intel::hexl::NTT ntt(n, kModulus);
    std::vector<std::uint64_t> vuelta(n);
    std::vector<std::uint32_t> circular(length);
    std::vector<std::uint32_t> output(2 * length - 1);

    auto call_once = [&]() {
        std::copy(original_x.begin(), original_x.end(), x.begin());
        std::copy(original_y.begin(), original_y.end(), y.begin());
        ntt.ComputeForward(x.data(), x.data(), 1, 1);
        ntt.ComputeForward(y.data(), y.data(), 1, 1);
        intel::hexl::EltwiseMultMod(x.data(), x.data(), y.data(), n, kModulus, 1);
        ntt.ComputeInverse(x.data(), x.data(), 1, 1);
        // La autocorrelación r_d es la convolución con el reverso en L-1+d.
        for (std::size_t d = 0; d < length; ++d) {
            circular[d] = static_cast<std::uint32_t>(x[length - 1 + d] % kModulus);
        }
        if (!prdu_make_coefficients(bits.data(), length, circular.data(), output.data())) {
            std::fprintf(stderr, "la corrección rechazó la salida\n");
            std::exit(8);
        }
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
    out.write(reinterpret_cast<const char*>(output.data()),
              static_cast<std::streamsize>(output.size() * sizeof(std::uint32_t)));
    out.close();
    std::printf("%.3f\n", ns);
    return 0;
}
