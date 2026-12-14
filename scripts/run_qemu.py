"""Capture real UART output; stop the host QEMU after a firmware marker.

The guest never calls semihosting or a QEMU exit service. This host runner owns
the emulator process and terminates it after the complete serial message.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time
from datetime import datetime, timezone

def run(qemu, elf, output, timeout=15.0, extra=None):
    target = Path(output)
    target.mkdir(parents=True, exist_ok=True)
    command = [qemu, '-M', 'mps2-an385', '-cpu', 'cortex-m3', '-display', 'none',
               '-monitor', 'none', '-serial', 'stdio', '-semihosting-config',
               'enable=off', '-kernel', str(elf), '-d', 'unimp,guest_errors',
               '-D', str(target / 'qemu-debug.log')]
    command += list(extra or [])
    started = datetime.now(timezone.utc).isoformat()
    begin = time.monotonic()
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    events, chunks, errors = [], [], []
    messages = queue.Queue()
    def read_stdout():
        for line in iter(proc.stdout.readline, b''):
            messages.put(line)
        messages.put(None)
    def read_stderr():
        errors.append(proc.stderr.read())
    thread = threading.Thread(target=read_stdout, daemon=True)
    err_thread = threading.Thread(target=read_stderr, daemon=True)
    thread.start()
    err_thread.start()
    complete = False
    try:
        while time.monotonic() - begin < timeout:
            try:
                line = messages.get(timeout=0.1)
            except queue.Empty:
                if proc.poll() is not None and not thread.is_alive():
                    break
                continue
            if line is None:
                break
            chunks.append(line)
            text = line.decode('utf-8', 'replace').rstrip('\r\n')
            events.append({'elapsed_s': round(time.monotonic() - begin, 6), 'line': text})
            print(text, flush=True)
            if text == 'E1_DONE':
                complete = True
                break
            if text == 'E1_FAULT':
                break
    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        thread.join(timeout=2)
        err_thread.join(timeout=2)
    (target / 'uart.log').write_bytes(b''.join(chunks))
    (target / 'stderr.log').write_bytes(b''.join(errors))
    version = subprocess.run([qemu, '--version'], capture_output=True, text=True, check=True).stdout.splitlines()[0]
    # Keep run metadata portable; never store local user paths or credentials.
    portable_command = command.copy()
    portable_command[0] = Path(qemu).name
    (target / 'run.json').write_text(json.dumps({
        'started_utc': started, 'qemu_version': version,
        'command': portable_command,
        'elf_sha256': hashlib.sha256(Path(elf).read_bytes()).hexdigest(),
        'complete': complete, 'elapsed_s': round(time.monotonic() - begin, 6),
        'events': events,
        'termination': 'host terminated QEMU after UART completion marker' if complete else 'fault, process exit, or timeout',
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return complete, '\n'.join(e['line'] for e in events)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qemu', default='qemu-system-arm')
    parser.add_argument('--elf', default='build/firmware.elf')
    parser.add_argument('--output', default='results/latest')
    parser.add_argument('--timeout', type=float, default=15)
    args = parser.parse_args()
    ok, _ = run(args.qemu, args.elf, args.output, args.timeout)
    raise SystemExit(0 if ok else 1)
