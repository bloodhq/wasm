// node run.mjs LIST: what `fuzz run LIST` (fuzz/main.blood) prints, with V8.
import { readFileSync, writeSync } from 'node:fs'

const bits = new DataView(new ArrayBuffer(8))
class Random {
	constructor(x) { this.x = x }
	next() {
		let x = this.x
		x ^= x << 13
		x ^= x >>> 17
		x ^= x << 5
		return (this.x = x >>> 0)
	}
	i32() {
		const x = this.next()
		if ((x & 3) === 0) return (x >>> 8) & 15
		if ((x & 3) === 1) return -((x >>> 8) & 15) >>> 0
		return x
	}
	float() {
		const x = this.next()
		return x % 7 === 0 ? Infinity : ((x % 2001) - 1000) / 8
	}
}
const kinds = [[/unreachable/, 'unreachable'], [/memory access/, 'memory'], [/by zero/, 'zero'], [/divide result/, 'overflow'], [/float unrep/, 'conversion'], [/table|null function|function signature|element segment/, 'table'], [/call stack/, 'stack'], [/data segment/, 'memory'], [/illegal cast/, 'cast'], [/unaligned/, 'unaligned'], [/array element/, 'array'], [/array is too large/, 'heap'], [/null/, 'null']]
const trap = e => e instanceof WebAssembly.Exception ? 'exception' : kinds.find(([p]) => p.test(e.message))?.[1] ?? e.message
const show = (t, v) => {
	if (t === 'i32') return `${v >>> 0}`
	if (t === 'i64') return `${BigInt.asUintN(64, v)}`
	if (t === 'f32') return bits.setFloat32(0, v), v !== v ? 'nan' : `f${bits.getUint32(0)}`
	if (t === 'f64') return bits.setFloat64(0, v), v !== v ? 'nan' : `d${bits.getBigUint64(0)}`
	return v === null ? 'null' : 'ref'
}
const types = { 0x7f: 'i32', 0x7e: 'i64', 0x7d: 'f32', 0x7c: 'f64', 0x7b: 'v128' }

/** The exports with their functions' types, and the memory's name: JavaScript doesn't tell the types. */
function exportsOf(b) {
	let at = 8
	const u32 = () => { let v = 0, s = 0; for (;;) { const c = b[at++]; v += (c & 127) * 2 ** s; s += 7; if (c < 128) return v } }
	const list = f => Array.from({ length: u32() }, f)
	const name = () => { const n = u32(); return b.subarray(at, (at += n)).toString() }
	const limits = () => { const f = b[at++]; u32(); if (f & 1) u32() }
	// A reference to an exception, or one that can't be null, is a type that JavaScript can't pass or that isn't passed here.
	const value = () => {
		const t = b[at++]
		if (t in types) return types[t]
		if (t !== 0x63 && t !== 0x64) return t === 0x69 || t === 0x74 ? 'exn' : 'ref'
		const h = b[at]
		u32()
		return h === 0x69 || h === 0x74 ? 'exn' : t === 0x64 ? 'some' : 'ref'
	}
	const one = () => {
		let form = b[at++]
		if (form === 0x50 || form === 0x4f) { list(u32); form = b[at++] }
		if (form === 0x60) return sigs.push({ params: list(value), results: list(value) })
		const field = () => { if (b[at] === 0x78 || b[at] === 0x77) at++; else value(); at++ }
		if (form === 0x5f) list(field); else field()
		sigs.push({})
	}
	const sigs = [], funcs = []
	let found = []
	while (at < b.length) {
		const id = b[at++], end = u32() + at
		if (id === 1) list(() => { if (b[at] === 0x4e) { at++; list(one) } else one() })
		else if (id === 2) list(() => { name(); name(); const k = b[at++]; if (k === 0) funcs.push(u32()); else if (k === 1) value(), limits(); else if (k === 2) limits(); else value(), at++ })
		else if (id === 3) list(() => funcs.push(u32()))
		else if (id === 7) found = list(() => ({ name: name(), kind: b[at++], index: u32() }))
		at = end
	}
	return found.map(e => (e.kind === 0 ? { ...e, ...sigs[funcs[e.index]] } : e))
}

for (const file of readFileSync(process.argv[2], 'utf8').trim().split('\n')) {
	const b = readFileSync(file)
	let out = `${file}\n`
	const say = s => (out += `  ${s}\n`)
	run: {
		let m, x
		try { m = new WebAssembly.Module(b) } catch (e) { say('bad ' + e.message); break run }
		try { x = new WebAssembly.Instance(m, {}).exports } catch (e) { say('start ' + trap(e)); break run }
		const all = exportsOf(b)
		for (const [i, e] of all.entries()) {
			if (e.kind !== 0 || e.params.includes('some') || ['v128', 'exn'].some(t => e.params.includes(t) || e.results.includes(t))) continue
			for (let round = 0; round < 3; round++) {
				const r = new Random(1 + i * 31 + round * 7919)
				const args = e.params.map(t => t === 'i32' ? r.i32() | 0 : t === 'i64' ? (BigInt(r.i32()) << 32n) | BigInt(r.i32()) : t[0] === 'f' ? r.float() : null)
				try {
					let v = x[e.name](...args)
					if (e.results.length < 2) v = [v]
					say([`${i}.${round}`, ...e.results.map((t, j) => show(t, v[j]))].join(' '))
				} catch (err) {
					say(`${i}.${round} ${trap(err)}`)
					if (trap(err) === 'stack') break run
				}
			}
		}
		const mem = all.find(e => e.kind === 2 && e.index === 0)
		if (mem) {
			const d = new Uint8Array(x[mem.name].buffer)
			let h = 2166136261
			for (let i = 0; i < Math.min(d.length, 1e6); i++) h = Math.imul(h ^ d[i], 16777619)
			say(`memory ${d.length} ${h >>> 0}`)
		}
	}
	writeSync(1, out)
}
