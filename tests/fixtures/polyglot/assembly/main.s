.globl _start
.text
_start:
    mov x0, #1
    adr x1, text
    mov x2, #16
    mov x8, #64
    svc #0
    mov x0, #0
    mov x8, #93
    svc #0
text:
    .ascii "fca assembly 42\n"
