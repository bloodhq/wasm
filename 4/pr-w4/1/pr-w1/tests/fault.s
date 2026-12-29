// The handler of SIGBUS: x0 = the signal, x1 = what is known about it, x2 = the thread's state.
    .p2align 2
fault:
    b start
    .word 0x6d736177            // tells that a handler is this one
start:
    ldr x9, [x2, #48]           // the registers
    ldr x10, [x9, #272]         // pc
    ldr x11, [x9, #72]          // x7, where a module's code starts
    tst x11, #0x3fff
    b.ne other
    subs x12, x10, x11
    b.lo other
    lsr x13, x12, #27
    cbnz x13, other
    ldr x13, [x9]               // the address
    ldr x14, [x9, #168]         // x19, the memory
    subs x13, x13, x14
    b.lo other
    lsr x13, x13, #33
    cbnz x13, other
    ldp w13, w14, [x11, #8]
    ldr w15, magic
    cmp w13, w15
    b.ne other
    ldr w15, [x11, #16]         // how many loads and stores there are
    add x14, x11, x14, lsl #2   // and their list: where each is and where to go instead, in words
    lsr x12, x12, #2
    mov x13, #0
search:
    cmp x13, x15
    b.hs other
    add x16, x13, x15
    lsr x16, x16, #1
    add x17, x14, x16, lsl #3
    ldr w17, [x17]
    cmp x17, x12
    b.eq found
    csinc x13, x13, x16, hs     // the later half
    csel x15, x16, x15, hs
    b search
found:
    add x17, x14, x16, lsl #3
    ldr w17, [x17, #4]
    add x17, x11, x17, lsl #2
    str x17, [x9, #272]
    ret
other:
    ldr x16, before
    cmp x16, #1
    b.ls none
    br x16                      // the handler there was
none:                           // none: the instruction fails again, and ends the program
    ldr x16, signal
    mov x1, #0
    br x16
magic: .word 0x65646f63
    .p2align 3
before: .quad 0
signal: .quad 0
