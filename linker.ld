/* AN385: executable SSRAM1 at 0, independent SSRAM2/3 at 0x20000000. */
ENTRY(Reset_Handler)
MEMORY
{
    CODE (rx)  : ORIGIN = 0x00000000, LENGTH = 4M
    RAM  (rwx) : ORIGIN = 0x20000000, LENGTH = 4M
}
_estack = ORIGIN(RAM) + LENGTH(RAM);
SECTIONS
{
    .isr_vector : ALIGN(256) { KEEP(*(.isr_vector)) } > CODE
    .text : ALIGN(4) { *(.text*) *(.rodata*) . = ALIGN(4); } > CODE
    .ARM.exidx : { *(.ARM.exidx*) } > CODE
    .data : ALIGN(4)
    {
        _sdata = .; *(.data*) . = ALIGN(4); _edata = .;
    } > RAM AT > CODE
    _sidata = LOADADDR(.data);
    .bss (NOLOAD) : ALIGN(4)
    {
        _sbss = .; *(.bss*) *(COMMON) . = ALIGN(4); _ebss = .;
    } > RAM
    . = ALIGN(8);
    _end = .;
    ASSERT(_end + 4096 <= _estack, "RAM overflow: reserve 4 KiB for stack")
    /DISCARD/ : { *(.comment) *(.note*) }
}
