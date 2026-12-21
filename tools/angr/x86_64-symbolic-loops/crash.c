#include <stdint.h>

volatile uint32_t g_fault;

/* Out of line so solution.py can use the symbol as an exploration target. */
__attribute__((noinline, noreturn)) void crash(void)
{
    g_fault = 0xDEADBEEFu;
    for (;;) {
        __asm__ volatile("nop");
    }
}
