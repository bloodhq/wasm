;; As step_join, but the way to the place ends before it, and the interpreter gets there with a branch.
(module
 (func (export "f") (param i32) (result i64) (local $i i32) (local $x i64) (local $sum i64) (local $y i64) (local $m i64)
  (local.set $m (i64.const -1)) (local.set $y (i64.const 12345))
  (loop $l
   (local.set $sum (i64.add (i64.mul (local.get $sum) (i64.const 3)) (i64.xor (local.get $sum) (i64.const 5))))
   (local.set $x (i64.extend_i32_u (i32.add (local.get $i) (i32.const 100))))
   (block $j
    (local.set $y (i64.div_s (local.get $y) (local.get $m)))
    (br_if $j (i32.lt_u (local.get $i) (i32.const 5000)))
    (unreachable))
   (local.set $sum (i64.add (local.get $sum) (local.get $x)))
   (br_if $l (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 1000))))
  (i64.add (local.get $sum) (local.get $y))))
