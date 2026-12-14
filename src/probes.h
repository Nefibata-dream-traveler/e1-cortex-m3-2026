#ifndef PROBES_H
#define PROBES_H
#include <stdint.h>
typedef enum { PROBE_EMULATOR_LIKE, PROBE_HARDWARE_LIKE, PROBE_UNKNOWN } probe_result;
probe_result probe_dwt(void);
probe_result probe_fpb(void);
int probe_systick(void);
const char *classify(probe_result dwt, probe_result fpb, int timer_ok);
#endif
