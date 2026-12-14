#include "platform.h"
static volatile uint32_t initialized_cookie = 0x13579BDFu;
static volatile uint32_t zero_cookie;
int main(void) {
    uart_init();
    uart_puts("E1 Cortex-M3 bare-metal / mps2-an385\n");
    uart_hex("DATA_COOKIE", initialized_cookie);
    uart_hex("BSS_COOKIE", zero_cookie);
    uart_puts((initialized_cookie == 0x13579BDFu && zero_cookie == 0u)
        ? "STARTUP=PASS\n" : "STARTUP=FAIL\n");
    uart_hex("SCB_CPUID", MMIO32(0xE000ED00u));
    uart_puts("CPUID_ONLY=INCONCLUSIVE (QEMU emulates a valid Cortex-M3 ID)\n");
    uart_puts("E1_DONE\n");
    for (;;) { __asm volatile("wfi"); }
}
