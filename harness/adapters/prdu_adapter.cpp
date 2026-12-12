// Adaptador PRDU: carga el backend especializado y mide la llamada completa.
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#include <dlfcn.h>

#include "../include/correction.h"

using plan_create_threads_fn = void* (*)(int, int);
using plan_destroy_fn = void (*)(void*);
using execute_fn = int (*)(const void*, const uint8_t*, int, uint32_t*, int);

int main(int argc, char** argv) {
    if (argc != 8) {
        std::fprintf(stderr,
                     "uso: %s <lib.so> <entrada> <salida> <longitud> <hilos> <repeticiones> <plano:0|1>\n",
                     argv[0]);
        return 2;
    }
    const char* lib_path = argv[1];
    const char* input_path = argv[2];
    const char* output_path = argv[3];
    const int length = std::atoi(argv[4]);
    const int threads = std::atoi(argv[5]);
    const int repeats = std::atoi(argv[6]);
    const bool recreate_plan = std::atoi(argv[7]) != 0;

    void* handle = dlopen(lib_path, RTLD_NOW | RTLD_LOCAL);
    if (!handle) {
        std::fprintf(stderr, "dlopen: %s\n", dlerror());
        return 3;
    }
    auto create = reinterpret_cast<plan_create_threads_fn>(dlsym(handle, "n093_plan_create_threads"));
    auto destroy = reinterpret_cast<plan_destroy_fn>(dlsym(handle, "n093_plan_destroy"));
    auto execute = reinterpret_cast<execute_fn>(dlsym(handle, "n093_execute"));
    if (!create || !destroy || !execute) {
        std::fprintf(stderr, "la biblioteca no expone la API n093_* esperada\n");
        return 4;
    }

    std::vector<uint8_t> bits(static_cast<size_t>(length));
    std::FILE* input = std::fopen(input_path, "rb");
    if (!input || std::fread(bits.data(), 1, bits.size(), input) != bits.size()) {
        std::fprintf(stderr, "no se pudo leer la entrada\n");
        return 5;
    }
    std::fclose(input);

    // n093_execute already returns the 2L-1 contract coefficients: the correction
    // is part of the specialised backend, so this adapter must not repeat it.
    std::vector<uint32_t> output(static_cast<size_t>(2 * length - 1));

    void* plan = create(length, threads);
    if (!plan) {
        std::fprintf(stderr, "plan rechazado\n");
        return 6;
    }

    auto call_once = [&]() {
        if (execute(plan, bits.data(), length, output.data(), threads) != 0) {
            std::fprintf(stderr, "execute falló\n");
            std::exit(7);
        }
    };

    for (int i = 0; i < 3; ++i) {
        call_once();
    }

    const auto start = std::chrono::steady_clock::now();
    for (int i = 0; i < repeats; ++i) {
        if (recreate_plan) {
            destroy(plan);
            plan = create(length, threads);
            if (!plan) {
                std::fprintf(stderr, "plan rechazado en la repetición\n");
                return 6;
            }
        }
        call_once();
    }
    const auto stop = std::chrono::steady_clock::now();
    const double ns = std::chrono::duration<double, std::nano>(stop - start).count() / repeats;

    std::FILE* out = std::fopen(output_path, "wb");
    if (!out) {
        std::fprintf(stderr, "no se pudo escribir la salida\n");
        return 9;
    }
    std::fwrite(output.data(), sizeof(uint32_t), output.size(), out);
    std::fclose(out);

    if (!recreate_plan) {
        destroy(plan);
    }
    dlclose(handle);
    std::printf("%.3f\n", ns);
    return 0;
}
