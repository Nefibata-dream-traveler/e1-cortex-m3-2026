"""Verify the ELF reset contract and run real positive and negative QEMU cases."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

from run_qemu import run

def require(condition, message):
    if not condition:
        raise AssertionError(message)

def inspect_elf(elf, cross):
    image = Path(elf).read_bytes()
    require(image[:7] == b'\x7fELF\x01\x01\x01', 'expected ELF32 little endian')
    require(struct.unpack_from('<H', image, 18)[0] == 40, 'expected Arm machine ID')
    entry = struct.unpack_from('<I', image, 24)[0]
    require(entry & 1 == 1, 'reset entry must have Thumb bit')
    table = subprocess.run([cross+'objdump', '-s', '-j', '.isr_vector', elf], capture_output=True, text=True, check=True).stdout
    # objcopy extracts exactly the loadable vector bytes rather than guessing
    # their file position from a particular linker version.
    vector = Path('build/vectors.bin')
    subprocess.run([cross+'objcopy', '-O', 'binary', '-j', '.isr_vector', elf, str(vector)], check=True)
    sp, reset = struct.unpack_from('<II', vector.read_bytes())
    require(sp == 0x20400000 and sp % 8 == 0, 'initial MSP outside designated RAM')
    require(reset == entry, 'vector Reset_Handler differs from ELF entry')
    require(len(vector.read_bytes()) == 48*4, 'all 16 core and 32 external vectors required')
    disasm = subprocess.run([cross+'objdump', '-d', elf], capture_output=True, text=True, check=True).stdout
    require(not re.search(r'\bbkpt\b|\bsvc\b', disasm), 'unexpected semihosting or supervisor instruction')
    require('wfi' in disasm and 'Reset_Handler' in disasm, 'missing bare metal startup or park loop')
    nm = subprocess.run([cross+'nm', '-u', elf], capture_output=True, text=True, check=True).stdout
    require(not nm.strip(), 'unresolved symbols / external runtime dependency')
    return {'initial_msp': hex(sp), 'reset_vector': hex(reset), 'vector_bytes': 192,
            'no_bkpt_or_svc': True, 'no_undefined_symbols': True,
            'elf_sha256': hashlib.sha256(image).hexdigest()}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qemu', default='qemu-system-arm')
    parser.add_argument('--cross', default='arm-none-eabi-')
    args = parser.parse_args()
    summary = {'elf': inspect_elf('build/firmware.elf', args.cross), 'cases': []}
    for name, options in [('normal', []), ('icount0', ['-icount', 'shift=0,align=off,sleep=off']),
                          ('icount3', ['-icount', 'shift=3,align=off,sleep=off'])]:
        ok, text = run(args.qemu, 'build/firmware.elf', 'results/'+name, extra=options)
        require(ok, name+': did not finish')
        for required in ['STARTUP=PASS', 'DATA_COOKIE=0x13579BDF', 'BSS_COOKIE=0x00000000',
                         'SYSTICK=PASS', 'DWT_RESULT=EMULATOR_LIKE', 'FPB_RESULT=EMULATOR_LIKE',
                         'VERDICT=EMULATOR_LIKELY', 'E1_DONE']:
            require(required in text.splitlines(), name+': missing '+required)
        require('FAULT:' not in text and 'STARTUP=FAIL' not in text, name+': startup/fault failure')
        values = dict(re.findall(r'^([A-Z0-9_]+)=0x([0-9A-F]+)$', text, re.M))
        require(int(values['DWT_DELTA'], 16) == 0, name+': DWT no longer matches reference QEMU')
        require(int(values['FP_CTRL_TOGGLED'], 16) == 0, name+': FPB no longer matches reference QEMU')
        log = Path('results/'+name+'/qemu-debug.log').read_text(encoding='utf-8', errors='replace')
        require('offset 0x1000' in log and 'offset 0x2000' in log,
                name+': emulator diagnostic evidence for both PPB blocks missing')
        summary['cases'].append({'name': name, 'passed': True, 'observed_registers': values})
    fault_elf = 'build/fault.elf'
    subprocess.run([args.cross+'gcc', '-mcpu=cortex-m3', '-mthumb', '-O2', '-g', '-std=c11',
                    '-ffreestanding', '-fno-builtin', '-Wall', '-Wextra', '-Werror',
                    '-DE1_TEST_FAULT=1', 'src/startup.S', 'src/main.c', 'src/uart.c', 'src/probes.c',
                    '-nostdlib', '-nostartfiles', '-T', 'linker.ld', '-o', fault_elf], check=True)
    ok, text = run(args.qemu, fault_elf, 'results/fault')
    require(not ok and 'E1_FAULT' in text and 'E1_DONE' not in text,
            'undefined instruction must not be recorded as a completed run')
    require('SCB_CFSR=0x00010000' in text and 'SCB_HFSR=0x40000000' in text,
            'expected undefined instruction UsageFault escalated to HardFault')
    summary['cases'].append({'name': 'undefined_instruction_fault', 'passed': True})
    # Real corrupt-kernel process failure must terminate promptly, not hang.
    Path('build/invalid.elf').write_bytes(b'not an ELF firmware\n')
    ok, _ = run(args.qemu, 'build/invalid.elf', 'results/invalid-kernel', timeout=1)
    require(not ok, 'invalid kernel must not claim successful completion')
    summary['cases'].append({'name': 'invalid_kernel', 'passed': True})
    summary['all_passed'] = True
    Path('results/verification.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    print('PASS: ELF reset contract and all 5 real QEMU cases')

if __name__ == '__main__':
    main()
