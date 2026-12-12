// Adaptador ACL: convolución modular con la ACL de AtCoder (CC0), versión 1.5.1.
// La correlación se obtiene convolucionando la entrada con su reverso: el
// coeficiente L-1+d es la correlación lineal en el desplazamiento d, que en una
// entrada con relleno de ceros coincide con la autocorrelación del contrato.
#include <chrono>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

#include "atcoder/convolution.hpp"

#include "../include/correction.h"

namespace {
constexpr int MOD = 998244353;

using mint = atcoder::static_modint<MOD>;

std::vector<uint32_t> correlation(const std::vector<uint8_t>& bits) {
    const size_t length = bits.size();
    std::vector<mint> forward(length);
    for (size_t i = 0; i < length; ++i) {
        forward[i] = mint(bits[i]);
    }
    std::vector<mint> reversed(forward.rbegin(), forward.rend());
    const std::vector<mint> product = atcoder::convolution(forward, reversed);
    std::vector<uint32_t> circular(length);
    for (size_t d = 0; d < length; ++d) {
        circular[d] = product[length - 1 + d].val();
    }
    return circular;
}
}  // namespace

int main(int argc, char** argv) {
    if (argc != 7) {
        std::fprintf(stderr,
                     "uso: %s <entrada> <salida> <longitud> <hilos> <repeticiones> <plano:0|1>\n",
                     argv[0]);
        return 2;
    }
    const char* input_path = argv[1];
    const char* output_path = argv[2];
    const int length = std::atoi(argv[3]);
    const int repeats = std::atoi(argv[5]);

    std::vector<uint8_t> bits(static_cast<size_t>(length));
    std::FILE* input = std::fopen(input_path, "rb");
    if (!input || std::fread(bits.data(), 1, bits.size(), input) != bits.size()) {
        std::fprintf(stderr, "no se pudo leer la entrada\n");
        return 5;
    }
    std::fclose(input);

    std::vector<uint32_t> output(static_cast<size_t>(2 * length - 1));
    auto call_once = [&]() {
        const std::vector<uint32_t> circular = correlation(bits);
        if (!prdu_make_coefficients(bits.data(), static_cast<size_t>(length),
                                    circular.data(), output.data())) {
            std::fprintf(stderr, "la corrección rechazó la salida\n");
            std::exit(8);
        }
    };

    for (int i = 0; i < 3; ++i) {
        call_once();
    }

    // Enmienda de muestreo: tres llamadas de calentamiento y mediana del lote.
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

    std::FILE* out = std::fopen(output_path, "wb");
    if (!out) {
        std::fprintf(stderr, "no se pudo escribir la salida\n");
        return 9;
    }
    std::fwrite(output.data(), sizeof(uint32_t), output.size(), out);
    std::fclose(out);
    std::printf("%.3f\n", ns);
    return 0;
}
