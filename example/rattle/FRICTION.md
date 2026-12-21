# How Rattle uses Lang

Rattle checks types before building the shared syntax tree. Each checked
value fits in one 64-bit word. This lets a function pass an integer, a
Boolean, a string address, a closure or a tagged value through the same
effect interface. The compiler checks that every use of an effect agrees
on both the question type and the answer type.

- **Several fields in one case.** A Lang enum variant has one payload.
  A Rattle constructor puts its fields in an array and stores the address
  in that payload. Even an empty case has a nonzero address. The constructor
  copies the two-word enum to the heap so it can outlive the call.
- **Resuming from a match.** Lang can suspend in the branches of an
  `if` statement. A native `match` expression cannot suspend inside an
  arm. Rattle evaluates the subject once and uses `ast_match` to extract
  the fields or return zero on a mismatch. It then runs the selected arm
  in its own branch. The final action can resume the active handler there.
  See [a handler with two cases](../../test/rattle/accepted/handler_match.rattle).
- **Shared bindings.** Lang lambdas copy their captures. Rattle puts each
  captured binding in a shared cell so `set` is visible in sibling closures
  and in the original scope. Cells, closures and constructed values live
  until the program exits. Repeated allocation can exhaust memory.
- **A closure that shakes.** Lang needs a direct call path to a function
  that can suspend. Rattle follows calls until it knows which functions
  and closure argument counts can reach an effect. Ordinary closures use
  native calls. For an affected argument count, the native closure gives
  the caller its captured cells and the identity of its body. The caller
  then enters that body by name. [This example](../../test/rattle/accepted/suspended_closure.rattle)
  passes both kinds of closure to the same function.

A handler can answer once as its final action. Lang does not copy a
suspended computation for a second answer. [The quiz](../../test/rattle/accepted/answers.rattle)
runs twice with different answers instead.

The compiler reports missing handlers along direct calls from the script.
A call through a variable can choose a different closure each time. When
that call could leave a request unanswered, Rattle adds an outer handler.
It runs only if no closer handler answers. The request records its file,
line, byte column and effect name after evaluating its argument. The
handler runs immediately, so a nested request cannot change the location
before the handler reports it.
