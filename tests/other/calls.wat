(module
  (import "env" "memory" (memory 1 100))
  (import "env" "add" (func $add (param i32 i32) (result i32)))
  (import "env" "twice" (func $twice (param i32) (result i32)))
  (func $own (param i32 i32) (result i32) (i32.add (local.get 0) (local.get 1)))
  (func (export "sum") (param i32 i32) (result i32) (i32.add (local.get 0) (local.get 1)))
  ;; Adds 1 to n numbers, by calls of the host's function or of its own.
  (func (export "ask_host") (param $n i32) (result i32) (local $x i32)
    (loop $l
      (local.set $x (call $add (local.get $x) (i32.const 1)))
      (br_if $l (local.tee $n (i32.sub (local.get $n) (i32.const 1)))))
    (local.get $x))
  (func (export "ask_own") (param $n i32) (result i32) (local $x i32)
    (loop $l
      (local.set $x (call $own (local.get $x) (i32.const 1)))
      (br_if $l (local.tee $n (i32.sub (local.get $n) (i32.const 1)))))
    (local.get $x))
  ;; The host's function calls "sum" of this module in turn.
  (func (export "through") (param i32) (result i32) (call $twice (local.get 0)))
  ;; Adds 1 to each of the first n bytes.
  (func (export "raise") (param $n i32)
    (loop $l
      (local.set $n (i32.sub (local.get $n) (i32.const 1)))
      (i32.store8 (local.get $n) (i32.add (i32.load8_u (local.get $n)) (i32.const 1)))
      (br_if $l (local.get $n))))
  ;; Makes the memory a page longer and writes into the new page.
  (func (export "grow") (result i32)
    (drop (memory.grow (i32.const 1)))
    (i32.store8 (i32.sub (i32.mul (memory.size) (i32.const 65536)) (i32.const 1)) (i32.const 7))
    (memory.size)))
