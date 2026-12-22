# Rattle

On Linux x86-64 with Clang, Make and Python 3, run these commands from
the repository root. The ticket office prints `2` orders and a total of `33`.

```sh
make build
LANGBE=llvm ./out/lang_next compiler rattle example/rattle/rattle.lang \
  --runtime example/rattle/runtime.lang -o out/rattle
./out/rattle test/rattle/accepted/tickets.rattle --emit=native -o out/tickets
./out/tickets
```

A newline ends a statement. `#` starts a line comment.
`let` names a value. Use `set` to change it.
`say` prints an `Int`, `Bool` or `Str` on its own line.
```rattle
let n = 3  # seconds left
while n > 0 do
  say n
  set n = n - 1
end
```

Use `=` for one expression or `do … end` for a block. The last expression gives the result.
Rattle evaluates operands from left to right.
```rattle
fn sign(n: Int) -> Str = if n < 0 then "negative" else "nonnegative"
say sign(-4)
```

A `kind` lists the possible shapes of a value. A `match` must cover every case.
```rattle
kind Shape = Circle(r: Int) | Rect(w: Int, h: Int)
let s = Rect(6, 7)
say match s with Circle(r) -> 3*r*r | Rect(w, h) -> w*h end
```

A closure remembers variables. Here `add` sees the new value of `k`.
```rattle
let k = 2
let add = \x -> x + k
set k = 5
say add(37)
```

`shake` pauses the caller. The nearest matching `catch` can use `resume` once
to send back an answer, or return a result and stop the caller.
```rattle
fn ask(q: Str) -> Int = shake Ask(q)
say catch Ask(q) -> resume 42 in ask("How many?") + 1 end
```

Check the samples with `./test/rattle/run.py`. The [Rattle 1 reference](SPEC.md)
covers the optional `rattle 1` header and limits. There are no imports, floats or garbage collector.
