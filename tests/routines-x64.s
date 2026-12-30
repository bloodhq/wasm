# COPY and FILL of wasm/x64.blood: as routines.s, in Intel's syntax.
# as tests/routines-x64.s -o r.o && objdump -d -M intel r.o
.intel_syntax noprefix
copy:
 lea rsi, [rax+rdx]
 cmp rsi, [r15+40]
 ja 9f
 lea rsi, [rcx+rdx]
 cmp rsi, [r15+40]
 ja 9f
 cmp edx, 4096
 ja 9f
 mov esi, edx
 shr esi, 8
 sub r13, rsi
 add rax, r14
 add rcx, r14
 cmp edx, 16
 jb 3f
 mov rsi, rax
 sub rsi, rcx
 cmp rsi, rdx
 jb 2f
 movups xmm1, [rcx+rdx-16]
 lea rdi, [rax+rdx-16]
1: sub edx, 16
 jbe 4f
 movups xmm0, [rcx]
 movups [rax], xmm0
 add rcx, 16
 add rax, 16
 jmp 1b
4: movups [rdi], xmm1
 jmp 8f
2: movups xmm1, [rcx]
5: sub edx, 16
 jbe 6f
 movups xmm0, [rcx+rdx]
 movups [rax+rdx], xmm0
 jmp 5b
6: movups [rax], xmm1
 jmp 8f
3: test dl, 8
 jz 7f
 mov rsi, [rcx]
 mov rdi, [rcx+rdx-8]
 mov [rax], rsi
 mov [rax+rdx-8], rdi
 jmp 8f
7: test dl, 4
 jz 7f
 mov esi, [rcx]
 mov edi, [rcx+rdx-4]
 mov [rax], esi
 mov [rax+rdx-4], edi
 jmp 8f
7: sub edx, 1
 js 8f
 jz 7f
 movzx esi, word ptr [rcx]
 movzx edi, byte ptr [rcx+rdx]
 mov [rax], si
 mov [rax+rdx], dil
 jmp 8f
7: movzx esi, byte ptr [rcx]
 mov [rax], sil
8: cmp eax, eax
9: ret
fill:
 lea rsi, [rax+rdx]
 cmp rsi, [r15+40]
 ja 9f
 cmp edx, 4096
 ja 9f
 mov esi, edx
 shr esi, 8
 sub r13, rsi
 add rax, r14
 movzx ecx, cl
 movabs rsi, 0x0101010101010101
 imul rcx, rsi
 cmp edx, 16
 jb 3f
 movq xmm0, rcx
 punpcklqdq xmm0, xmm0
 lea rdi, [rax+rdx-16]
1: sub edx, 16
 jbe 4f
 movups [rax], xmm0
 add rax, 16
 jmp 1b
4: movups [rdi], xmm0
 jmp 8f
3: test dl, 8
 jz 7f
 mov [rax], rcx
 mov [rax+rdx-8], rcx
 jmp 8f
7: test dl, 4
 jz 7f
 mov [rax], ecx
 mov [rax+rdx-4], ecx
 jmp 8f
7: sub edx, 1
 js 8f
 mov [rax], cl
 mov [rax+rdx], cl
 shr edx, 1
 mov [rax+rdx], cl
8: cmp eax, eax
9: ret
end:
