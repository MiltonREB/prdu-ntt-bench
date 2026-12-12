// Corrección común a todos los adaptadores, tomada de la definición congelada de N05.
// No mide: convierte la autocorrelación circular en el vector de 2L-1 coeficientes
// del contrato. Al ser idéntica en todos, la comparación mide la transformada.
#pragma once

#include <cstdint>
#include <cstddef>

inline bool prdu_make_coefficients(const uint8_t* bits, size_t length,
                                   const uint32_t* circular, uint32_t* out) {
    const uint32_t m = static_cast<uint32_t>(length / 2);
    uint32_t left = m;
    uint32_t right = m;
    out[length - 1] = 0;
    for (size_t d = 1; d < length; ++d) {
        right -= bits[d - 1];
        left -= bits[length - d];
        const uint32_t r = circular[d];
        if (r > left || r > right) {
            return false;
        }
        out[length - 1 + d] = right - r;
        out[length - 1 - d] = left - r;
    }
    return true;
}

inline size_t prdu_transform_size(size_t length) {
    size_t n = 1;
    while (n < 2 * length - 1) {
        n <<= 1;
    }
    return n;
}
