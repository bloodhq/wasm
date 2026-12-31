# The code that every module's machine code for x86-64 starts with: `FRAME` in wasm/x86_64.blood, and its labels there.
# tests/routines-x86_64.sh prints both. wasm/x86_64.blood says what the registers and the block at rbp have.
.intel_syntax noprefix
# At 0: returns from calls that the interpreter made. rax is the link. The caller's frame, and its pc. The module's first
# call returns to 0, and is done.
start:
    mov rdx, rax
    shr rdx, 48
    shl rdx, 3
    sub rbx, rdx
    mov ecx, eax
    and ecx, 0xffffff
    mov edx, 8                  # WHY_AGAIN
    jnz end
    mov ecx, 1
    xor edx, edx                # WHY_DONE
    jmp end
# At a function's start the link isn't in its slot yet.
leave_start:
    mov rdx, [rbp]
    mov [rdx + 16], rax
# Leaves the instruction at pc ecx to the interpreter.
leave:
    mov edx, 7                  # WHY_STEP
end:
    mov rax, [rbp]
    mov [rax], rcx
    mov [rax + 32], rdx
    sub rbx, [rbp + 8]
    shr rbx, 3
    mov [rax + 8], rbx
    xor ecx, ecx
    test r14, r14
    cmovs r14, rcx
    mov [rax + 24], r14
    lea rsp, [rbp + 112]
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret

# What the first return address on the processor's stack is: the call was made before control came from outside, or before
# `deep`. The link in rax says where it goes on.
back:
    lea rdx, [rip + back]
    push rdx
    mov rcx, rax
    shr rcx, 24
    and ecx, 0xffffff
    shl rcx, 2
    add rcx, [rbp + 80]
    jmp rcx

# At a function's start, when its part of the processor's stack is full: forgets the return addresses but for the last one.
# Goes on at rcx.
deep:
    pop rdx
    mov rsp, [rbp + 88]
    push rdx
    jmp rcx

# memory.copy of up to 4096 bytes, to rdi, from rsi, rcx bytes. For more, and out of bounds, it returns with "above" and has
# done nothing. Changes rax, rcx, rdx, rsi, rdi, r8, xmm14 and xmm15. From 16 bytes on it copies 16 at a time, downwards
# if the target starts in the source; the last ones, which it reads first, may overlap others. Fewer bytes are all read,
# then written.
copy:
    lea rax, [rdi + rcx]
    cmp rax, [rbp + 24]
    ja 9f
    lea rax, [rsi + rcx]
    cmp rax, [rbp + 24]
    ja 9f
    cmp rcx, 4096
    ja 9f
    mov rax, rcx
    shr rax, 8
    sub r14, rax
    add rdi, r15
    add rsi, r15
    cmp rcx, 16
    jb 3f
    mov rax, rdi
    sub rax, rsi
    cmp rax, rcx
    jb 2f
    vmovdqu xmm15, [rsi + rcx - 16]
    lea rdx, [rdi + rcx - 16]
    sub rcx, 16
    jbe 4f
1:  vmovdqu xmm14, [rsi]
    vmovdqu [rdi], xmm14
    add rsi, 16
    add rdi, 16
    sub rcx, 16
    ja 1b
4:  vmovdqu [rdx], xmm15
    jmp 8f
2:  vmovdqu xmm15, [rsi]
5:  vmovdqu xmm14, [rsi + rcx - 16]
    vmovdqu [rdi + rcx - 16], xmm14
    sub rcx, 16
    cmp rcx, 16
    ja 5b
    vmovdqu [rdi], xmm15
    jmp 8f
3:  test ecx, 8
    jz 6f
    mov rax, [rsi]
    mov rdx, [rsi + rcx - 8]
    mov [rdi], rax
    mov [rdi + rcx - 8], rdx
    jmp 8f
6:  test ecx, 4
    jz 7f
    mov eax, [rsi]
    mov edx, [rsi + rcx - 4]
    mov [rdi], eax
    mov [rdi + rcx - 4], edx
    jmp 8f
7:  test ecx, ecx
    jz 8f
    mov r8d, ecx
    shr r8d, 1
    movzx eax, byte ptr [rsi]
    movzx edx, byte ptr [rsi + rcx - 1]
    movzx esi, byte ptr [rsi + r8]
    mov [rdi], al
    mov [rdi + r8], sil
    mov [rdi + rcx - 1], dl
8:  xor eax, eax
9:  ret

# memory.fill in the same way, with the byte in sil.
fill:
    lea rax, [rdi + rcx]
    cmp rax, [rbp + 24]
    ja 9f
    cmp rcx, 4096
    ja 9f
    mov rax, rcx
    shr rax, 8
    sub r14, rax
    add rdi, r15
    vmovd xmm15, esi
    vpbroadcastb xmm15, xmm15
    cmp rcx, 16
    jb 3f
    lea rdx, [rdi + rcx - 16]
1:  vmovdqu [rdi], xmm15
    add rdi, 16
    sub rcx, 16
    ja 2f
    vmovdqu [rdx], xmm15
    jmp 8f
2:  cmp rcx, 16
    jae 1b
    vmovdqu [rdx], xmm15
    jmp 8f
3:  test ecx, 8
    jz 6f
    vmovq [rdi], xmm15
    vmovq [rdi + rcx - 8], xmm15
    jmp 8f
6:  test ecx, 4
    jz 7f
    vmovd [rdi], xmm15
    vmovd [rdi + rcx - 4], xmm15
    jmp 8f
7:  test ecx, ecx
    jz 8f
    mov edx, ecx
    shr edx, 1
    mov [rdi], sil
    mov [rdi + rdx], sil
    mov [rdi + rcx - 1], sil
8:  xor eax, eax
9:  ret

# The way in, called as C calls a function: the context, the stack, the memory, the globals, table 0 and `funcs`.
entry:
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    sub rsp, 112
    mov rbp, rsp
    mov [rbp], rdi
    mov [rbp + 8], rsi
    mov r15, rdx
    mov rax, [rdi + 48]
    lea rax, [rsi + rax * 8]
    mov [rbp + 16], rax
    mov rax, [rdi + 40]
    mov [rbp + 24], rax
    mov rax, [rdi + 56]
    lea rax, [rcx + rax * 8]
    mov [rbp + 32], rax
    mov [rbp + 40], rcx
    mov [rbp + 48], r8
    mov rax, [rdi + 72]
    mov [rbp + 56], rax
    mov [rbp + 64], r9
    mov rax, [rdi + 64]
    mov [rbp + 72], rax
    lea rax, [rip + start]
    mov [rbp + 80], rax
    mov rax, [rdi + 136]
    mov [rbp + 96], rax
    mov rax, [rdi + 8]
    lea rbx, [rsi + rax * 8]
    mov r14, [rdi + 24]
    # The part of the processor's stack for return addresses: up to 511 of them, where the last one is at a multiple of 4096.
    lea rcx, [rbp - 8]
    and rcx, -4096
    mov rsp, rcx
    sub rcx, 8
    mov [rbp + 88], rcx
    lea rdx, [rip + back]
    push rdx
    mov rcx, [rdi + 112]
    add rcx, [rbp + 80]
    mov rax, [rdi + 16]
    # At a landing, which starts with sub rbx, the frame has to be the function's that returned, and the result in both
    # registers. The function may have been the host's, which has no frame, so this looks whether the stack has its first
    # slot.
    mov edx, [rcx]
    and edx, 0xffffff
    cmp edx, 0xeb8148
    jne 1f
    mov edx, [rcx + 3]
    add rbx, rdx
    cmp rbx, [rbp + 16]
    jae 1f
    mov rsi, [rbx]
    vmovq xmm0, qword ptr [rbx]
1:  jmp rcx
