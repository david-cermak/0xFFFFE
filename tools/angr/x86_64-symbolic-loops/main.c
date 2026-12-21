/*
 * x86_64 symbolic-execution demo: a packet parser with symbolic-length loops.
 *
 * The parser is deliberately vulnerable.  It accepts a 24-byte frame, checks a
 * rolling checksum over a symbolic-length payload, and then copies the payload
 * into an 8-byte buffer without checking the length.  The copy loop uses the
 * same symbolic length, so angr has to reason about two loops whose bounds are
 * not known until the solver picks a packet.
 *
 * Build with ./build.sh and analyze with solution.py.
 */

#include <stdint.h>

#define PKT_SOF       0xA5u
#define CMD_WRITE     0x42u
#define MIN_PAYLOAD   12u
#define MAX_PAYLOAD   20u
#define BUF_SIZE      8u
#define GUARD_VALUE   0xCAFEBABEu
#define RX_SIZE       24u

/* Filled by the "driver" before handle_packet() runs.  solution.py makes every
 * byte symbolic. */
volatile uint8_t rx_packet[RX_SIZE];

typedef struct {
    volatile uint8_t data[BUF_SIZE];
    volatile uint32_t guard;
    /* Absorb the rest of a maximum-length overflow so the demo does not
     * scribble over unrelated globals. */
    volatile uint8_t padding[16];
} frame_t;

static frame_t g_frame = {.guard = GUARD_VALUE};

extern void crash(void) __attribute__((noreturn));

__attribute__((noinline))
static uint8_t rolling_checksum(const volatile uint8_t *payload, uint8_t length)
{
    uint8_t checksum = 0x5Au;
    for (uint8_t i = 0; i < length; i++) {
        checksum = (uint8_t)((checksum << 1) | (checksum >> 7));
        checksum ^= payload[i];
    }
    return checksum;
}

__attribute__((noinline))
static void handle_packet(void)
{
    const volatile uint8_t *pkt = rx_packet;

    if (pkt[0] != PKT_SOF) {
        return;
    }

    uint8_t command = pkt[1];
    uint8_t length = pkt[2];
    if (length < MIN_PAYLOAD || length > MAX_PAYLOAD) {
        return;
    }

    const volatile uint8_t *payload = &pkt[4];
    if (pkt[3] != rolling_checksum(payload, length)) {
        return;
    }

    if (command != CMD_WRITE) {
        return;
    }

    /* Make the recovered packet self-describing. */
    if (payload[0] != 'P' || payload[1] != 'W' || payload[2] != 'N' || payload[3] != '!') {
        return;
    }

    /* Deliberate bug: data is only BUF_SIZE bytes, but length can be larger. */
    for (uint8_t i = 0; i < length; i++) {
        g_frame.data[i] = payload[i];
    }

    if (g_frame.guard != GUARD_VALUE) {
        crash();
    }
}

/* A firmware-style main loop.  Never returning keeps the rejected-packet paths
 * active instead of letting them dead-end on an unmodelled return address. */
__attribute__((noreturn)) int main(void)
{
    for (;;) {
        handle_packet();
        __asm__ volatile("nop");
    }
}
