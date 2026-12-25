global _start
section .text
_start:
    mov rax, 1
    mov rdi, 1
    lea rsi, [rel text]
    mov rdx, 12
    syscall
    mov rax, 60
    xor rdi, rdi
    syscall
section .rodata
text: db "fca nasm 42", 10
