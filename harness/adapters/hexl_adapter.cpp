// Adaptador de Intel HEXL para el banco neutral.
//
// Resuelve la misma operación que los demás adaptadores: autocorrelación
// circular del vector de bits con el módulo del producto, corregida al formato
// de coeficientes 2L-1 con la misma cabecera compartida.
//
// Avisos honestos:
//  - HEXL no reparte la transformada entre hilos, así que el argumento de hilos
//    se ignora y el adaptador lo declara.
//  - Con el módulo del producto (786433 = 3·2^18+1) la transformada directa
//    admite como mucho 2^18 puntos, así que solo se aceptan longitudes cuya
//    transformada quepa; para el resto el adaptador falla en voz alta.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <vector>

#include <hexl/ntt/ntt.hpp>

#include "correction.h"

namespace {

constexpr std::uint64_t kModulus = 786433;  // P = 3 * 2^18 + 1
constexpr std::uint64_t kRoot = 10;
constexpr std::size_t kMaxPoints = 1u << 18;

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
    while (size < length) size <<= 1;
    return size;
}

std::size_t reverse_bits(std::size_t value, unsigned bits) {
    std::size_t result = 0;
    for (unsigned index = 0; index < bits; ++index) {
        result = (result << 1) | ((value >> index) & 1u);
    }
    return result;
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
                     "HEXL no puede transformar %zu puntos con el módulo %llu "
                     "(máximo %zu); esta longitud no es comparable\n",
                     n, static_cast<unsigned long long>(kModulus), kMaxPoints);
        return 9;
    }

    const auto bits = read_file(input_path, length);
    std::vector<std::uint64_t> a(n, 0);
    for (std::size_t index = 0; index < length; ++index) {
        a[index] = bits[index] ? 1 : 0;
    }

    intel::hexl::NTT ntt(n, kModulus, kRoot);
    unsigned bits_of_index = 0;
    while ((std::size_t(1) << bits_of_index) < n) ++bits_of_index;
    std::vector<std::uint64_t> espectro(n);
    std::vector<std::uint64_t> vuelta(n);
    std::vector<std::uint32_t> circular(length);
    std::vector<std::uint32_t> output(2 * length - 1);

    auto call_once = [&]() {
        ntt.ComputeForward(espectro.data(), a.data(), 1, 1);
        for (std::size_t i = 0; i < n; ++i) {
            // Producto espectral: |NTT(a)|^2 en aritmética modular.
            const unsigned __int128 cuadrado =
                static_cast<unsigned __int128>(espectro[i]) * espectro[i];
            espectro[i] = static_cast<std::uint64_t>(cuadrado % kModulus);
        }
        ntt.ComputeInverse(vuelta.data(), espectro.data(), 1, 1);
        // HEXL devuelve la transformada inversa en orden de bits invertido.
        for (std::size_t d = 0; d < length; ++d) {
            const std::size_t origen = reverse_bits(d, bits_of_index);
            circular[d] = static_cast<std::uint32_t>(vuelta[origen] % kModulus);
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
