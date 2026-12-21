#include <stdint.h>

#define PKT_SOF          0xA5u
#define PKT_CMD_PING     0x01u
#define PKT_CMD_WRITE    0x42u
#define PKT_CMD_RESET    0x99u
#define PKT_MAX_PAYLOAD  16u

/*
 * On a real device this buffer is filled by the UART/radio driver. For the
 * example we leave it as a plain global so angr can make all eight bytes
 * symbolic without having to model a peripheral.
 */
volatile uint8_t rx_packet[8];

extern void crash(void) __attribute__((noreturn));

/*
 * Packet format:
 *
 *   byte 0     : SOF (0xA5)
 *   byte 1..2  : payload length, little endian
 *   byte 3     : checksum = SOF ^ len_low ^ len_high ^ command
 *   byte 4     : command
 *   byte 5..7  : payload bytes
 */
static void handle_packet(void)
{
    const uint8_t *pkt = (const uint8_t *)rx_packet;

    if (pkt[0] != PKT_SOF) {
        return;
    }

    uint16_t length = (uint16_t)(pkt[1] | ((uint16_t)pkt[2] << 8));
    uint8_t command = pkt[4];
    uint8_t checksum = pkt[3];
    uint8_t expected = (uint8_t)(PKT_SOF ^ pkt[1] ^ pkt[2] ^ command);

    if (checksum != expected) {
        return;
    }

    switch (command) {
    case PKT_CMD_PING:
        return;

    case PKT_CMD_WRITE:
        /* Deliberate bug: an oversized write request must be rejected. */
        if (length > PKT_MAX_PAYLOAD) {
            crash();
        }
        return;

    case PKT_CMD_RESET:
        return;

    default:
        return;
    }
}

void app_main(void)
{
    for (;;) {
        handle_packet();
        __asm__ volatile("nop");
    }
}
