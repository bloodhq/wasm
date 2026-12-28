;; Waits for standard input or half a second. The status: 10 times how many there were, plus 7 for the input or 9 for the time.
(module (import "wasi_snapshot_preview1" "poll_oneoff" (func $p (param i32 i32 i32 i32) (result i32))) (import "wasi_snapshot_preview1" "proc_exit" (func $e (param i32)))
(memory (export "memory") 1)
(func (export "_start") ;; sub 0: stdin read, user 7; sub 1: clock 500ms user 9
 (i64.store (i32.const 0) (i64.const 7)) (i32.store8 (i32.const 8) (i32.const 1))
 (i64.store (i32.const 48) (i64.const 9)) (i32.store (i32.const 64) (i32.const 1)) (i64.store (i32.const 72) (i64.const 500000000))
 (if (call $p (i32.const 0) (i32.const 200) (i32.const 2) (i32.const 400)) (then (call $e (i32.const 99))))
 (call $e (i32.add (i32.mul (i32.const 10) (i32.load (i32.const 400))) (i32.wrap_i64 (i64.load (i32.const 200)))))))
