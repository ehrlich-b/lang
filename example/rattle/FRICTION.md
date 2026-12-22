# How Rattle uses Lang

[The checker](check.lang) resolves names and unifies types before
[lowering](lower.lang) builds the shared AST. Each Rattle value fits in one
64-bit word. This lets a function pass an integer, Boolean, string address,
closure or tagged value through the same call interface. The type checker
enforces the actual signature at every direct and indirect call.

## Kinds and mutable bindings

A Lang enum variant has one payload. A Rattle constructor stores its fields
in an array and puts that address in the payload. Even a nullary variant
has a nonzero address. The constructor copies its two-word enum to the heap
so it can outlive the call.

A match evaluates its subject once. Each tag test extracts the payload or
zero on mismatch. Independent tests keep large matches shallow. Exactly one
arm runs, and its final action can [resume a handler](../../test/rattle/accepted/handler_match.rattle).

An escaping lambda needs the same mutable binding as its siblings. A lifted
function takes an environment containing its entry point and one word per
captured cell. Even a grandparent's cell travels through the intermediate
environments. A [loop step](../../test/rattle/v1/accepted/cells.rattle)
gets fresh locals on each call. Returning from it releases the native stack
storage used by that iteration, including temporaries at `-O0`.

## Why a final resume can use an ordinary return

The [one-shot rule](SPEC.md#effects) means there is no work to do after
resuming and no way to store a continuation. A shake can keep its caller's
frames alive, call the handler and take its return value as the answer.
This also works through a [higher-order call](../../test/rattle/accepted/suspended_closure.rattle).
The native runtime uses the following protocol.

1. A catch links a stack record containing its name, handler and previous
   record. Its protected body runs in a separate function. This keeps core
   tree depth independent of the number of nested catches.
2. A shake evaluates its payload and looks up the nearest matching record.
   During the handler call, lookup starts at the selected record's parent.
   The caller restores its previous search path on return.
3. A tail resume returns the answer. Falling off the end of a handler marks
   its own catch record as the target of an early exit and returns the
   replacement result. Immediately after a call that can transmit that
   result, generated code checks for a pending exit. It propagates the
   result before starting the next operand. Only the target activation
   consumes the exit, even for [nested requests](../../test/rattle/v1/accepted/propagate.rattle).

The runtime is single-threaded. Handler records stay on live stacks and
their environments and loop-step environments are freed by their owners.
Captured cells, user closures and constructed values can survive until exit.
Repeated allocation can exhaust memory.

The compiler rejects unanswered requests along direct calls from the script.
For a dynamically selected closure, lookup failure reports the original shake
location. A line-start index maps source byte offsets to diagnostics without
rescanning the file for every lifted function.
