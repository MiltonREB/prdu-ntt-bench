// Adaptador PRDU: usa la ABI pública del producto (prdu_ntt.h), no el backend
// interno. Es lo que un integrador llama de verdad, y evita depender de la API
// n093_* que no forma parte del contrato publicado.
#include <chrono>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

#include <dlfcn.h>

using engine_t = void*;
using create_fn = int (*)(const char*, int, int, size_t, engine_t*);
using correlate_fn = int (*)(engine_t, const uint8_t*, size_t, uint32_t*, size_t,
                             size_t*, int, int*);
using destroy_fn = void (*)(engine_t);

int main(int argc, char** argv) {
    if (argc != 8) {
        std::fprintf(stderr,
                     "uso: %s <libprdu_ntt.so> <directorio_nativo> <entrada> <salida> "
                     "<longitud> <hilos> <repeticiones>\n", argv[0]);
        return 2;
    }
    const char* lib_path = argv[1];
    const char* native_dir = argv[2];
    const char* input_path = argv[3];
    const char* output_path = argv[4];
    const int length = std::atoi(argv[5]);
    const int threads = std::atoi(argv[6]);
    const int repeats = std::atoi(argv[7]);

    void* handle = dlopen(lib_path, RTLD_NOW | RTLD_LOCAL);
    if (!handle) {
        std::fprintf(stderr, "dlopen: %s\n", dlerror());
        return 3;
    }
    auto create = reinterpret_cast<create_fn>(dlsym(handle, "prdu_engine_create"));
    auto correlate = reinterpret_cast<correlate_fn>(dlsym(handle, "prdu_engine_correlate"));
    auto destroy = reinterpret_cast<destroy_fn>(dlsym(handle, "prdu_engine_destroy"));
    if (!create || !correlate || !destroy) {
        std::fprintf(stderr, "la biblioteca no expone la ABI de prdu_ntt.h\n");
        return 4;
    }

    std::vector<uint8_t> bits(static_cast<size_t>(length));
    std::FILE* input = std::fopen(input_path, "rb");
    if (!input || std::fread(bits.data(), 1, bits.size(), input) != bits.size()) {
        std::fprintf(stderr, "no se pudo leer la entrada\n");
        return 5;
    }
    std::fclose(input);

    engine_t engine = nullptr;
    const int created = create(native_dir, threads, threads, size_t(128) * 1024 * 1024, &engine);
    if (created != 0 || !engine) {
        std::fprintf(stderr, "prdu_engine_create falló: %d\n", created);
        return 6;
    }

    std::vector<uint32_t> output(static_cast<size_t>(2 * length - 1));
    size_t produced = 0;
    int native_status = 0;
    auto call_once = [&]() {
        const int status = correlate(engine, bits.data(), size_t(length), output.data(),
                                     output.size(), &produced, 0, &native_status);
        if (status != 0 || produced != output.size()) {
            std::fprintf(stderr, "prdu_engine_correlate falló: %d (nativo %d)\n",
                         status, native_status);
            std::exit(7);
        }
    };

    // Enmienda de muestreo: tres llamadas de calentamiento sin cronometrar y se
    // publica la mediana de las llamadas del lote, no el promedio.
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
        return 8;
    }
    std::fwrite(output.data(), sizeof(uint32_t), output.size(), out);
    std::fclose(out);
    destroy(engine);
    dlclose(handle);
    std::printf("%.3f\n", ns);
    return 0;
}
