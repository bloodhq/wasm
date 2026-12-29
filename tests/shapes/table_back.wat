;; Slots that are written before a call in a loop that only a br_table closes: the value was thought dead.
(module (memory (export "m") 1)
 (func $g (param i32) (result i32) (i32.add (local.get 0) (i32.const 1)))
 (func (export "f") (param i32) (result i64) (local $x i64) (local $i i32)
  (local.set $x (i64.const 5))
  (block $out (loop $l
    (i64.store (i32.const 8) (i64.add (local.get $x) (i64.load (i32.const 8))))
    (local.set $x (i64.mul (i64.load (i32.const 8)) (i64.const 7)))
    (local.set $i (call $g (local.get $i)))
    (br_table $l $out (i32.gt_u (local.get $i) (i32.const 5)))))
  (i64.load (i32.const 8))))
