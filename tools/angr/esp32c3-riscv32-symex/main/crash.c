#include <stdint.h>

volatile uint32_t g_fault;

/*
 * Keep this in a separate translation unit and mark it noinline so the
 * compiler cannot duplicate the trap loop into handle_packet(). That gives
 * angr one stable symbol to use as the exploration target.
 */
__attribute__((noinline, noreturn)) void crash(void)
{
    g_fault = 0xDEADBEEFu;
    for (;;) {
        __asm__ volatile("nop");
    }
}
