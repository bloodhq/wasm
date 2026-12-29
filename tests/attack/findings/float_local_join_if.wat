(module
  (func (export "f") (result i64)
    (local $d f64)
    (local.set $d (f64.const 7.0))
    (block $B
      (drop (f64.add (local.get $d) (f64.const 1.0)))
      (if (i32.const 0) (then (br $B)))
      (local.set $d (f64.add (local.get $d) (f64.const 2.5))))
    (i64.reinterpret_f64 (local.get $d))))
