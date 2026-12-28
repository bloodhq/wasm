copy:
 add x16, x9, x11
 cmp x16, x2
 b.hi 9f
 add x16, x10, x11
 cmp x16, x2
 b.hi 9f
 cmp x11, #1, lsl #12
 b.hi 9f
 sub x5, x5, x11, lsr #8
 add x9, x9, x19
 add x9, x9, #1
 add x10, x10, x19
 add x10, x10, #1
 cmp x11, #16
 b.lo 3f
 sub x16, x9, x10
 cmp x16, x11
 b.lo 2f
 add x17, x10, x11
 ldur q1, [x17, #-16]
 add x17, x9, x11
1: subs x11, x11, #16
 b.ls 4f
 ldr q0, [x10], #16
 str q0, [x9], #16
 b 1b
4: stur q1, [x17, #-16]
 b 8f
2: ldr q1, [x10]
 add x10, x10, x11
 add x17, x9, x11
5: subs x11, x11, #16
 b.ls 6f
 ldr q0, [x10, #-16]!
 str q0, [x17, #-16]!
 b 5b
6: str q1, [x9]
 b 8f
3: tbz x11, #3, 7f
 sub x11, x11, #8
 ldr x16, [x10]
 ldr x17, [x10, x11]
 str x16, [x9]
 str x17, [x9, x11]
 b 8f
7: tbz x11, #2, 7f
 sub x11, x11, #4
 ldr w16, [x10]
 ldr w17, [x10, x11]
 str w16, [x9]
 str w17, [x9, x11]
 b 8f
7: cbz x11, 8f
 sub x11, x11, #1
 lsr x12, x11, #1
 ldrb w16, [x10]
 ldrb w17, [x10, x11]
 ldrb w13, [x10, x12]
 strb w16, [x9]
 strb w13, [x9, x12]
 strb w17, [x9, x11]
8: cmp xzr, xzr
9: ret
fill:
 add x16, x9, x11
 cmp x16, x2
 b.hi 9f
 cmp x11, #1, lsl #12
 b.hi 9f
 sub x5, x5, x11, lsr #8
 add x9, x9, x19
 add x9, x9, #1
 dup v0.16b, w10
 cmp x11, #16
 b.lo 3f
 add x17, x9, x11
1: subs x11, x11, #16
 b.ls 4f
 str q0, [x9], #16
 b 1b
4: stur q0, [x17, #-16]
 b 8f
3: tbz x11, #3, 7f
 sub x11, x11, #8
 str d0, [x9]
 str d0, [x9, x11]
 b 8f
7: tbz x11, #2, 7f
 sub x11, x11, #4
 str s0, [x9]
 str s0, [x9, x11]
 b 8f
7: cbz x11, 8f
 sub x11, x11, #1
 lsr x12, x11, #1
 strb w10, [x9]
 strb w10, [x9, x12]
 strb w10, [x9, x11]
8: cmp xzr, xzr
9: ret
landing:
 ldr w11, [x16]
 and w10, w11, #0xffc003ff
 movz w9, #0x21
 movk w9, #0xd100, lsl #16
 cmp w10, w9
 b.ne 9f
 ubfx x10, x11, #10, #12
 add x1, x1, x10
 ldr w11, [x16, #4]
 and w10, w11, #0xffc003ff
 movk w9, #0xd140, lsl #16
 cmp w10, w9
 b.ne 1f
 ubfx x10, x11, #10, #12
 add x1, x1, x10, lsl #12
1: cmp x1, x8
 b.hs 9f
 ldr x9, [x1]
 ldr d0, [x1]
9: br x16
exit:
 ldr w16, [x30, #4]
 add x16, x16, x30
 sub x17, x17, x16
 add x17, x30, x17, lsr #1
 ldrh w16, [x17, #2]
 ldr w17, [x30]
 add x16, x16, x17
