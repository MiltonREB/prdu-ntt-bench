// Adaptador FFTW: FFT real, espectro de potencia, inversa y redondeo.
// Usa la API pública de FFTW con planes; no hay variante a medida.
#include <chrono>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

#include <fftw3.h>

#include "../include/correction.h"

int main(int argc, char** argv) {
    if (argc != 8) {
        std::fprintf(stderr,
                     "uso: %s <entrada> <salida> <longitud> <hilos> <repeticiones> <plano:0|1> "
                     "<medida:0|1>\n", argv[0]);
        return 2;
    }
    const char* input_path = argv[1];
    const char* output_path = argv[2];
    const int length = std::atoi(argv[3]);
    const int threads = std::atoi(argv[4]);
    const int repeats = std::atoi(argv[5]);
    const bool recreate_plan = std::atoi(argv[6]) != 0;
    // FFTW_MEASURE elige un plan mejor pero puede tardar minutos en tamaños grandes.
    const unsigned plan_flags = std::atoi(argv[7]) != 0 ? FFTW_MEASURE : FFTW_ESTIMATE;

    const size_t n = prdu_transform_size(static_cast<size_t>(length));
    std::vector<uint8_t> bits(static_cast<size_t>(length));
    std::FILE* input = std::fopen(input_path, "rb");
    if (!input || std::fread(bits.data(), 1, bits.size(), input) != bits.size()) {
        std::fprintf(stderr, "no se pudo leer la entrada\n");
        return 5;
    }
    std::fclose(input);

    // El plan se crea fuera de la región cronometrada, igual que el plan de PRDU,
    // así que se usa FFTW_MEASURE: es el equivalente justo a un plan preparado.
    fftw_init_threads();
    fftw_plan_with_nthreads(threads);

    std::vector<double> padded(n, 0.0);
    for (int i = 0; i < length; ++i) {
        padded[static_cast<size_t>(i)] = bits[static_cast<size_t>(i)];
    }
    std::vector<fftw_complex> spectrum(n / 2 + 1);
    auto* inverse = fftw_alloc_real(n);
    if (!inverse) {
        std::fprintf(stderr, "fftw_alloc_real falló\n");
        return 6;
    }

    fftw_plan forward = fftw_plan_dft_r2c_1d(static_cast<int>(n), padded.data(),
                                             spectrum.data(), plan_flags);
    fftw_plan backward = fftw_plan_dft_c2r_1d(static_cast<int>(n), spectrum.data(),
                                              inverse, plan_flags);
    if (!forward || !backward) {
        std::fprintf(stderr, "fftw_plan falló\n");
        return 7;
    }

    std::vector<uint32_t> circular(static_cast<size_t>(length));
    std::vector<uint32_t> output(static_cast<size_t>(2 * length - 1));

    auto call_once = [&]() {
        for (int i = 0; i < length; ++i) {
            padded[static_cast<size_t>(i)] = bits[static_cast<size_t>(i)];
        }
        for (size_t i = static_cast<size_t>(length); i < n; ++i) {
            padded[i] = 0.0;
        }
        fftw_execute(forward);
        for (size_t k = 0; k <= n / 2; ++k) {
            const double re = spectrum[k][0];
            const double im = spectrum[k][1];
            spectrum[k][0] = re * re + im * im;
            spectrum[k][1] = 0.0;
        }
        fftw_execute(backward);
        const double scale = 1.0 / static_cast<double>(n);
        for (size_t d = 0; d < static_cast<size_t>(length); ++d) {
            const double value = inverse[d] * scale;
            const double rounded = std::floor(value + 0.5);
            if (std::fabs(value - rounded) > 0.25) {
                std::fprintf(stderr, "el redondeo no es fiable en d=%zu (valor %.6f)\n", d, value);
                std::exit(10);
            }
            circular[d] = static_cast<uint32_t>(rounded);
        }
        if (!prdu_make_coefficients(bits.data(), static_cast<size_t>(length),
                                    circular.data(), output.data())) {
            std::fprintf(stderr, "la corrección rechazó la salida\n");
            std::exit(8);
        }
    };

    for (int i = 0; i < 3; ++i) {
        call_once();
    }

    // Enmienda de muestreo: tres llamadas de calentamiento sin cronometrar.
    for (int i = 0; i < 3; ++i) {
        if (recreate_plan) {
            fftw_destroy_plan(forward);
            fftw_destroy_plan(backward);
            forward = fftw_plan_dft_r2c_1d(static_cast<int>(n), padded.data(),
                                           spectrum.data(), plan_flags);
            backward = fftw_plan_dft_c2r_1d(static_cast<int>(n), spectrum.data(),
                                            inverse, plan_flags);
            if (!forward || !backward) {
                std::fprintf(stderr, "fftw_plan falló en la repetición\n");
                return 7;
            }
        }
        call_once();
    }
    std::vector<double> samples;
    samples.reserve(static_cast<std::size_t>(repeats));
    for (int i = 0; i < repeats; ++i) {
        const auto start = std::chrono::steady_clock::now();
        if (recreate_plan) {
            fftw_destroy_plan(forward);
            fftw_destroy_plan(backward);
            forward = fftw_plan_dft_r2c_1d(static_cast<int>(n), padded.data(),
                                           spectrum.data(), plan_flags);
            backward = fftw_plan_dft_c2r_1d(static_cast<int>(n), spectrum.data(),
                                            inverse, plan_flags);
            if (!forward || !backward) {
                std::fprintf(stderr, "fftw_plan falló en la repetición\n");
                return 7;
            }
        }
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

    fftw_destroy_plan(forward);
    fftw_destroy_plan(backward);
    fftw_free(inverse);
    std::printf("%.3f\n", ns);
    return 0;
}
