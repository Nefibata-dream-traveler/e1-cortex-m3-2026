PYTHON ?= python3
CROSS_COMPILE ?= arm-none-eabi-
QEMU ?= qemu-system-arm
CC = $(CROSS_COMPILE)gcc
OBJDUMP = $(CROSS_COMPILE)objdump
SIZE = $(CROSS_COMPILE)size
CFLAGS = -mcpu=cortex-m3 -mthumb -O2 -g3 -std=c11 -ffreestanding -fno-builtin -ffunction-sections -fdata-sections -Wall -Wextra -Werror
LDFLAGS = -nostdlib -nostartfiles -Wl,--gc-sections,-Map=build/firmware.map,--build-id=none -T linker.ld
SOURCES = src/startup.S src/main.c src/uart.c src/probes.c
.PHONY: all run test clean inspect
all: build/firmware.elf
build/firmware.elf: $(SOURCES) src/platform.h src/probes.h linker.ld
	$(PYTHON) -c "from pathlib import Path; Path('build').mkdir(exist_ok=True)"
	$(CC) $(CFLAGS) $(SOURCES) $(LDFLAGS) -o $@
	$(SIZE) $@
run: all
	$(PYTHON) scripts/run_qemu.py --qemu "$(QEMU)" --elf build/firmware.elf --output results/latest
test: all
	$(PYTHON) scripts/verify.py --qemu "$(QEMU)" --cross "$(CROSS_COMPILE)"
inspect: all
	$(OBJDUMP) -h -d build/firmware.elf
clean:
	$(PYTHON) -c "import shutil; shutil.rmtree('build', ignore_errors=True)"
