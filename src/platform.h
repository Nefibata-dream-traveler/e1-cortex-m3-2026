#ifndef PLATFORM_H
#define PLATFORM_H
#include <stdint.h>
#define MMIO32(address) (*(volatile uint32_t *)(uintptr_t)(address))
static inline void barriers(void) { __asm volatile("dsb\nisb" ::: "memory"); }
static inline void work_loop(void) {
    /* Volatile assembly: GCC cannot optimize the observation window away. */
    for (uint32_t n = 0; n < 16384u; ++n) { __asm volatile("nop" ::: "memory"); }
}
void uart_init(void);
void uart_puts(const char *text);
void uart_hex(const char *name, uint32_t value);
void fault_report(void);
#endif
