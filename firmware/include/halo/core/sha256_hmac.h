#ifndef ZYD_HALO_SHA256_HMAC_H
#define ZYD_HALO_SHA256_HMAC_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    uint32_t state[8];
    uint64_t bitlen;
    uint8_t data[64];
    size_t datalen;
} halo_sha256_ctx_t;

void halo_sha256_init(halo_sha256_ctx_t *ctx);
void halo_sha256_update(halo_sha256_ctx_t *ctx, const uint8_t *data, size_t len);
void halo_sha256_final(halo_sha256_ctx_t *ctx, uint8_t out_hash[32]);
void halo_sha256_hex(const uint8_t *data, size_t len, char out_hex[65]);

void halo_hmac_sha256(const uint8_t *key, size_t key_len,
                      const uint8_t *msg, size_t msg_len,
                      uint8_t out_mac[32]);
void halo_hmac_sha256_hex(const char *key, const char *msg, char out_hex[65]);
bool halo_consttime_streq(const char *a, const char *b);

#ifdef __cplusplus
}
#endif

#endif /* ZYD_HALO_SHA256_HMAC_H */
