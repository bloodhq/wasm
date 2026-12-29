;; In a loop, an instruction for the interpreter right before a place where a jump comes with a value in a register.
(module (memory (export "m") 1) (table 4 funcref)
 (func (export "f") (param i32) (result i64) (local $i i32) (local $x i64) (local $sum i64) (local $a i64)
  (loop $l
   (local.set $a (i64.add (i64.mul (local.get $a) (i64.const 3)) (i64.extend_i32_u (local.get $i))))
   (local.set $sum (i64.add (i64.xor (local.get $sum) (local.get $a)) (i64.mul (local.get $a) (local.get $sum))))
   (local.set $x (i64.extend_i32_u (i32.add (local.get $i) (i32.const 100))))
   (block $j
    (br_if $j (i32.and (local.get $i) (i32.const 63)))
    (table.set (i32.const 1) (ref.null func)))
   (local.set $sum (i64.add (local.get $sum) (local.get $x)))
   (br_if $l (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 1000))))
  (local.get $sum)))
