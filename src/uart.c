#include "platform.h"
/* CMSDK APB UART0, AN385. SYSCLK 25 MHz / BAUDDIV 217 ~= 115207 baud. */
#define UART_BASE 0x40004000u
#define UART_DATA MMIO32(UART_BASE + 0x00u)
#define UART_STATE MMIO32(UART_BASE + 0x04u)
#define UART_CTRL MMIO32(UART_BASE + 0x08u)
#define UART_BAUDDIV MMIO32(UART_BASE + 0x10u)
void uart_init(void) {
    UART_CTRL = 0u;
    UART_BAUDDIV = 217u;
    UART_CTRL = 1u; /* TXEN, polling, no interrupts. */
}
static void uart_putc(char c) {
    while ((UART_STATE & 1u) != 0u) { }
    UART_DATA = (uint32_t)(unsigned char)c;
}
void uart_puts(const char *text) {
    while (*text != '\0') {
        if (*text == '\n') { uart_putc('\r'); }
        uart_putc(*text++);
    }
}
void uart_hex(const char *name, uint32_t value) {
    const char digits[] = "0123456789ABCDEF";
    uart_puts(name);
    uart_puts("=0x");
    for (int shift = 28; shift >= 0; shift -= 4) {
        uart_putc(digits[(value >> (unsigned)shift) & 15u]);
    }
    uart_puts("\n");
}
void fault_report(void) {
    uart_init();
    uart_puts("FAULT: unexpected exception\n");
    uart_hex("SCB_CFSR", MMIO32(0xE000ED28u));
    uart_hex("SCB_HFSR", MMIO32(0xE000ED2Cu));
    uart_puts("E1_FAULT\n");
}
