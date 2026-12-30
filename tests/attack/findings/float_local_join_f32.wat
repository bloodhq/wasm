(module
  (func (export "f") (result i32)
    (local $d f32)
    (local.set $d (f32.const 7.0))
    (block $B
      (drop (f32.add (local.get $d) (f32.const 1.0)))
      (br_if $B (i32.const 0))
      (local.set $d (f32.add (local.get $d) (f32.const 2.5))))
    (i32.reinterpret_f32 (local.get $d))))
