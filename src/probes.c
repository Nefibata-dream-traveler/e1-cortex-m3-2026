#include "platform.h"
#include "probes.h"

#define DEMCR MMIO32(0xE000EDFCu)
#define DWT_CTRL MMIO32(0xE0001000u)
#define DWT_CYCCNT MMIO32(0xE0001004u)
#define FP_CTRL MMIO32(0xE0002000u)
#define SYST_CTRL MMIO32(0xE000E010u)
#define SYST_LOAD MMIO32(0xE000E014u)
#define SYST_VAL MMIO32(0xE000E018u)

probe_result probe_dwt(void) {
    uint32_t demcr_saved = DEMCR;
    DEMCR = demcr_saved | (1u << 24); /* TRCENA: enable trace before access. */
    barriers();
    uint32_t ctrl_saved = DWT_CTRL;
    uint32_t count_saved = DWT_CYCCNT;
    DWT_CTRL = ctrl_saved & ~1u;
    DWT_CYCCNT = 0u;
    DWT_CTRL = ctrl_saved | 1u; /* CYCCNTENA */
    barriers();
    uint32_t enabled = DWT_CTRL;
    uint32_t before = DWT_CYCCNT;
    work_loop();
    barriers();
    uint32_t after = DWT_CYCCNT;
    DWT_CTRL = ctrl_saved & ~1u;
    DWT_CYCCNT = count_saved;
    DWT_CTRL = ctrl_saved;
    DEMCR = demcr_saved;
    barriers();
    uart_puts("CHECK1=DWT_CYCLE_COUNTER\n");
    uart_hex("DWT_CTRL_INITIAL", ctrl_saved);
    uart_hex("DWT_CTRL_ENABLED", enabled);
    uart_hex("DWT_NUMCOMP", ctrl_saved >> 28);
    uart_hex("DWT_NOCYCCNT", (ctrl_saved >> 25) & 1u);
    uart_hex("DWT_BEFORE", before);
    uart_hex("DWT_AFTER", after);
    uart_hex("DWT_DELTA", after - before);
    probe_result result = PROBE_UNKNOWN;
    if (ctrl_saved == 0u && enabled == 0u && after == before) {
        result = PROBE_EMULATOR_LIKE;
    } else if ((ctrl_saved & (1u << 25)) == 0u && (enabled & 1u) != 0u && after != before) {
        result = PROBE_HARDWARE_LIKE;
    }
    uart_puts(result == PROBE_EMULATOR_LIKE ? "DWT_RESULT=EMULATOR_LIKE\n" :
              result == PROBE_HARDWARE_LIKE ? "DWT_RESULT=HARDWARE_LIKE\n" : "DWT_RESULT=UNKNOWN\n");
    return result;
}

probe_result probe_fpb(void) {
    uint32_t original = FP_CTRL;
    /* KEY bit 1 must be 1 for writes to ENABLE to have an effect. No
       comparators are modified; restore ENABLE before returning. */
    FP_CTRL = 2u | ((original ^ 1u) & 1u);
    barriers();
    uint32_t toggled = FP_CTRL;
    FP_CTRL = 2u | (original & 1u);
    barriers();
    uint32_t restored = FP_CTRL;
    uint32_t code_comparators = ((original >> 4) & 15u) | ((original >> 8) & 0x70u);
    uart_puts("CHECK2=FPB_CONTROL\n");
    uart_hex("FP_CTRL_INITIAL", original);
    uart_hex("FP_CTRL_TOGGLED", toggled);
    uart_hex("FP_CTRL_RESTORED", restored);
    uart_hex("FP_NUM_CODE", code_comparators);
    probe_result result = PROBE_UNKNOWN;
    if (original == 0u && toggled == 0u && restored == 0u) {
        result = PROBE_EMULATOR_LIKE;
    } else if (code_comparators > 0u && ((original ^ toggled) & 1u) != 0u &&
               (restored & 1u) == (original & 1u)) {
        result = PROBE_HARDWARE_LIKE;
    }
    uart_puts(result == PROBE_EMULATOR_LIKE ? "FPB_RESULT=EMULATOR_LIKE\n" :
              result == PROBE_HARDWARE_LIKE ? "FPB_RESULT=HARDWARE_LIKE\n" : "FPB_RESULT=UNKNOWN\n");
    return result;
}

int probe_systick(void) {
    /* Positive control only. Both real hardware and QEMU implement SysTick.
       This reset-only firmware owns the timer; do not reuse in a running OS. */
    SYST_CTRL = 0u;
    SYST_LOAD = 0x00FFFFFFu;
    SYST_VAL = 0u;
    SYST_CTRL = 5u; /* Processor clock, enable, no SysTick interrupt. */
    work_loop();
    uint32_t before = SYST_VAL;
    work_loop();
    barriers();
    uint32_t after = SYST_VAL;
    SYST_CTRL = 0u;
    uart_puts("CONTROL=SYSTICK\n");
    uart_hex("SYSTICK_BEFORE", before);
    uart_hex("SYSTICK_AFTER", after);
    int ok = (before != after && before != 0u && after != 0u);
    uart_puts(ok ? "SYSTICK=PASS\n" : "SYSTICK=FAIL\n");
    return ok;
}

const char *classify(probe_result dwt, probe_result fpb, int timer_ok) {
    if (!timer_ok) { return "INCONCLUSIVE"; }
    if (dwt == PROBE_EMULATOR_LIKE && fpb == PROBE_EMULATOR_LIKE) {
        return "EMULATOR_LIKELY";
    }
    if (dwt == PROBE_HARDWARE_LIKE && fpb == PROBE_HARDWARE_LIKE) {
        return "HARDWARE_LIKE";
    }
    return "INCONCLUSIVE";
}
