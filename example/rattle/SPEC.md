# Rattle 1

A Rattle program is one script. It can declare functions and data types anywhere
at file scope. Execution starts at the first statement. The native profile here
is Linux x86-64 with the LLVM backend, the default native build settings and
an 8 MiB or larger stack. [Build instructions](README.md) · [Implementation notes](FRICTION.md)

## Edition and source text

Omitting the version selects **1**, permanently. An explicit header occupies
the first physical line. It allows horizontal space, a trailing comment and
EOF in place of the final newline. Only the exact spelling `1` is supported.
The version is a string of non-whitespace bytes up to `#` or end of line,
compared as text so it cannot wrap. A bad version names the supported set at
the version's first byte. Extra tokens after a valid version are an error.
`rattle` remains an ordinary name elsewhere and a call such as `rattle (3)`
at the start of a script is still a call.
[Default](../../test/rattle/accepted/arith.rattle) ·
[Explicit](../../test/rattle/v1/accepted/version.rattle) ·
[Name](../../test/rattle/v1/accepted/names.rattle) ·
[Zero](../../test/rattle/v1/rejected/version_0.rattle) ·
[Future](../../test/rattle/v1/rejected/version_2.rattle) ·
[Overflow](../../test/rattle/v1/rejected/version_18446744073709551617.rattle) ·
[Extra tokens](../../test/rattle/v1/rejected/version_extra.rattle)

Source is UTF-8 without NUL. Positions count lines and **bytes** from one.
LF, CR and CRLF each advance one line. A tab advances one byte. All locations
include the header and comments. The shared compiler reads text before invoking
a reader. For arbitrary byte files use `example/rattle/compile.py FILE --emit=native -o OUTPUT`
with `RATTLE` set to the built compiler (default `./out/rattle`). It locates a
bad encoding or NUL before invoking that compiler. The raw host can report
these two file-format errors with just a path and code.
[Header location](../../test/rattle/v1/rejected/version_location.rattle) ·
[Byte and newline tests](../../test/rattle/stress/regressions.py)

## Tokens

| Token or boundary | Rule | Example |
|---|---|---|
| `H` | Space or horizontal tab. Horizontal space separates tokens and otherwise disappears outside strings. | [Spacing](../../test/rattle/accepted/arith.rattle) |
| `NL` | One or more line endings, possibly separated by spaces or comments. `#` starts a comment through the next line ending or EOF, even immediately after a token. A comment preserves the line break. Block comments and statement semicolons are errors. | [Comments](../../test/rattle/accepted/comments.rattle), [unfinished line](../../test/rattle/rejected/commented_operator.rattle), [block](../../test/rattle/rejected/block_comment.rattle), [semicolon](../../test/rattle/rejected/semicolon.rattle) |
| `Name` | Case-sensitive ASCII `[A-Za-z_][A-Za-z_0-9]*` except keywords. Read the longest name. | [Names](../../test/rattle/v1/accepted/names.rattle), [non-ASCII](../../test/rattle/v1/rejected/non_ascii.rattle) |
| Keywords | `fn kind let set do end say while if then else true false match with shake catch in resume` | [Reserved](../../test/rattle/v1/rejected/keyword.rattle) |
| `Number` | One or more ASCII decimal digits, leading zeros allowed. A minus is a separate token. | [Endpoints](../../test/rattle/accepted/int_bounds.rattle), [too large](../../test/rattle/rejected/out_of_range.rattle) |
| `String` | A pair of matching single or double quotes around zero or more bytes of text. No raw line ending, unescaped delimiter or bare backslash. Escapes are `\n`, `\t`, `\r`, `\\` and the escaped opening delimiter. | [Escapes](../../test/rattle/v1/accepted/escapes.rattle), [unknown escape](../../test/rattle/v1/rejected/bad_escape.rattle), [unclosed](../../test/rattle/rejected/unfinished_string.rattle) |
| Punctuation | The symbolic terminals below are literal tokens. Prefer a two-character operator where possible. `--` is two minuses. The scanner also groups `++ += -= *= /= %= << >>`, none of which is grammatical. | [Subtraction](../../test/rattle/accepted/arith.rattle), [double negative](../../test/rattle/v1/accepted/wrap.rattle), [assignment](../../test/rattle/rejected/assignment.rattle) |

## Grammar

EBNF uses juxtaposition for a sequence, `|` for alternatives, `[ ]` for an
optional part, `{ }` for repetition and `( )` for grouping. Quoted text is a
terminal. `EOF` is the end of input. Only the header is read before whitespace
and comment processing. Its optional comment includes the leading `#`.
An item cannot continue across `NL` unless its rule explicitly allows that
break. No line break is required immediately before a closing keyword.
[Missing operand](../../test/rattle/rejected/unfinished_sum.rattle) ·
[Missing delimiter](../../test/rattle/rejected/missing_end.rattle)

| Production | EBNF | Test |
|---|---|---|
| File | `Header EOF \| [ Header NL ] [ NL ] [ Item { NL Item } [ NL ] ] EOF` | [Script](../../test/rattle/accepted/tickets.rattle), [header only](../../test/rattle/v1/accepted/empty.rattle) |
| Header | `{ H } "rattle" H { H } "1" { H } [ Comment ]` | [Header](../../test/rattle/v1/accepted/version.rattle) |
| Comment | `"#" { any character except CR and LF }` | [Hash](../../test/rattle/accepted/comments.rattle) |
| Item | `Function \| Kind \| Statement` | [File scope](../../test/rattle/accepted/tickets.rattle) |
| Function | `"fn" Name Parameters "->" Type ( "=" Expr \| Block )` | [Expression](../../test/rattle/accepted/fib.rattle), [block](../../test/rattle/accepted/tree.rattle) |
| Parameters | `"(" [ Field { "," Field } ] ")"` | [Typed](../../test/rattle/accepted/higher_order.rattle), [empty](../../test/rattle/accepted/answers.rattle) |
| Field | `Name ":" Type` | [Fields](../../test/rattle/accepted/shapes.rattle), [missing type](../../test/rattle/v1/rejected/missing_type.rattle) |
| Type | `Name \| "fn" "(" [ Type { "," Type } ] ")" "->" Type` | [Argument](../../test/rattle/accepted/higher_order.rattle), [result](../../test/rattle/accepted/counter.rattle) |
| Kind | `"kind" Name "=" [ NL ] Variant { [ NL ] "\|" [ NL ] Variant }` | [Variants](../../test/rattle/v1/accepted/grammar.rattle), [recursive](../../test/rattle/accepted/tree.rattle) |
| Variant | `Name [ Parameters ]` | [Payloads](../../test/rattle/accepted/labels.rattle) |
| Block | `"do" Sequence "end"` | [Block value](../../test/rattle/accepted/shadow.rattle) |
| Sequence | `[ NL ] Statement { NL Statement } [ NL ]` | [Sequence](../../test/rattle/accepted/generator.rattle), [empty](../../test/rattle/v1/rejected/empty_block.rattle) |
| Statement | `("let" \| "set") Name "=" Expr \| "say" Expr \| "while" Expr Block \| Expr` | [Mutation](../../test/rattle/accepted/fizzbuzz.rattle), [value](../../test/rattle/accepted/counter.rattle) |
| Expr | `And { "\|\|" And }` | [Or](../../test/rattle/accepted/short_circuit.rattle) |
| And | `Equality { "&&" Equality }` | [And](../../test/rattle/accepted/short_circuit.rattle) |
| Equality | `Order { ("==" \| "!=") Order }` | [Equality](../../test/rattle/accepted/text.rattle) |
| Order | `Sum { ("<" \| ">" \| "<=" \| ">=") Sum }` | [Comparisons](../../test/rattle/v1/accepted/grammar.rattle), [greater](../../test/rattle/accepted/arith.rattle) |
| Sum | `Product { ("+" \| "-") Product }` | [Associativity](../../test/rattle/accepted/arith.rattle) |
| Product | `Prefix { ("*" \| "/" \| "%") Prefix }` | [Arithmetic](../../test/rattle/accepted/arith.rattle) |
| Prefix | `("-" \| "!") Prefix \| Atom { Arguments }` | [Negation](../../test/rattle/v1/accepted/wrap.rattle), [calls](../../test/rattle/accepted/nested_closure.rattle) |
| Arguments | `"(" [ Expr { "," Expr } ] ")"` | [Calls](../../test/rattle/accepted/evaluation_order.rattle) |
| Atom | `Number \| String \| "true" \| "false" \| Name \| "(" Expr ")" \| Block \| If \| Match \| Lambda \| Catch \| Shake \| Resume` | [Literals](../../test/rattle/accepted/text.rattle), [group](../../test/rattle/accepted/arith.rattle), [block](../../test/rattle/accepted/shadow.rattle), [effects](../../test/rattle/accepted/tickets.rattle) |
| If | `"if" Expr "then" [ NL ] Statement [ NL ] "else" [ NL ] Statement` | [Branches](../../test/rattle/accepted/fizzbuzz.rattle) |
| Match | `"match" Expr "with" [ NL ] [ "\|" ] Arm { [ NL ] "\|" [ NL ] Arm } [ NL ] "end"` | [Layout](../../test/rattle/v1/accepted/grammar.rattle) |
| Arm | `Name [ "(" [ Name { "," Name } ] ")" ] "->" [ NL ] Statement` | [Patterns](../../test/rattle/accepted/nested_match.rattle) |
| Lambda | `"\" ( [ Binders ] \| "(" [ Binders ] ")" ) "->" [ NL ] Expr` | [Bare](../../test/rattle/accepted/higher_order.rattle), [parenthesized](../../test/rattle/v1/accepted/grammar.rattle), [empty](../../test/rattle/accepted/siblings.rattle) |
| Binders | `Binder { "," Binder }` | [Many](../../test/rattle/accepted/higher_order.rattle) |
| Binder | `Name [ ":" Type ]` | [Mixed annotations](../../test/rattle/v1/accepted/grammar.rattle) |
| Catch | `"catch" Name "(" Name ")" "->" Sequence "in" Sequence "end"` | [Handler](../../test/rattle/accepted/generator.rattle) |
| Shake | `"shake" Name "(" Expr ")"` | [Request](../../test/rattle/accepted/ask.rattle) |
| Resume | `"resume" Expr` | [Reply](../../test/rattle/accepted/resume_bool.rattle), [illegal context](../../test/rattle/rejected/outside_resume.rattle) |

Repeated binary operators fold left at each level. Calls chain left, prefix
operators nest right. A minus immediately before a number takes that number
first, which allows the minimum integer. A lambda body, resume argument or
final branch consumes its whole expression up to the enclosing delimiter.
Parenthesize a lambda before calling it directly.
[Order](../../test/rattle/accepted/arith.rattle) ·
[Immediate call](../../test/rattle/accepted/higher_order.rattle) ·
[Reply expression](../../test/rattle/accepted/answers.rattle)

## Types and execution

The checker visits all branches, including unreachable ones. A program has
no implicit output. It executes statements in source order, discards the last
value at file scope and returns status 0 on success.
[Script](../../test/rattle/accepted/tickets.rattle) ·
[Empty script](../../test/rattle/v1/accepted/empty.rattle)

| Rule | Static requirement and observable result | Test |
|---|---|---|
| Types | `Int`, `Bool`, `Str` and `Unit` are distinct. Each kind introduces a distinct nominal type. Function types agree exactly in arity, ordered argument types and result type. Annotations must name known types. There are no implicit conversions. | [Higher order](../../test/rattle/accepted/higher_order.rattle), [function arity](../../test/rattle/v1/rejected/function_arity.rattle), [unknown](../../test/rattle/rejected/unknown_type.rattle), [reserved](../../test/rattle/v1/rejected/reserved_type.rattle) |
| Declarations | Collect kind names, constructors and function signatures before checking bodies. Kinds have a separate type namespace. Function and constructor names share one value namespace. No duplicates within either. Forward references, mutual recursion and recursive fields work. | [Mutual](../../test/rattle/accepted/mutual.rattle), [tree](../../test/rattle/accepted/tree.rattle), [type collision](../../test/rattle/v1/rejected/duplicate_kind.rattle), [value collision](../../test/rattle/v1/rejected/duplicate_global.rattle) |
| Named functions | All parameters and the result require annotations. Parameter names must be unique. The body's type must equal the result. Bodies can see parameters and file-wide declarations. They cannot see script locals. | [Annotation](../../test/rattle/v1/rejected/missing_type.rattle), [duplicate](../../test/rattle/v1/rejected/duplicate_param.rattle), [result](../../test/rattle/rejected/return_type.rattle), [scope](../../test/rattle/v1/rejected/file_scope.rattle) |
| Blocks | A sequence introduces a lexical scope and yields its final statement's type and value. Earlier results are discarded. Every block except the script is nonempty. Inner scopes may shadow outer bindings, including parameters in a `do` body. | [Shadow](../../test/rattle/accepted/shadow.rattle), [scope](../../test/rattle/v1/accepted/scope.rattle), [empty](../../test/rattle/v1/rejected/empty_block.rattle) |
| `let` | Evaluate the initializer before binding its name. Create a fresh mutable binding of that type. Reject a duplicate in the same scope. The statement yields `Unit`, the unique result for an action without a value. | [Initializer](../../test/rattle/accepted/shadow.rattle), [duplicate](../../test/rattle/rejected/duplicate_let.rattle) |
| Lookups and `set` | Read the nearest binding. Assignment evaluates its right side once and replaces the nearest local (including a parameter or pattern binding) with a value of the same type. Result `Unit`. Global declarations cannot be set. | [Update](../../test/rattle/accepted/capture.rattle), [unknown](../../test/rattle/rejected/unknown_name.rattle), [unbound](../../test/rattle/rejected/set_unbound.rattle), [type](../../test/rattle/rejected/wrong_set.rattle) |
| Literals | Numbers have type `Int`, `true` and `false` have type `Bool` and strings have type `Str`. Decimal literals must fit −2⁶³ through 2⁶³−1, counting an immediately preceding unary minus. The parenthesized positive magnitude in `-(9223372036854775808)` is out of range. | [Limits](../../test/rattle/accepted/int_bounds.rattle), [underflow](../../test/rattle/v1/rejected/min_range.rattle), [strings](../../test/rattle/accepted/comments.rattle) |
| Integer operations | Unary `-` and binary `+ - * / %` take and return `Int`. Results wrap modulo 2⁶⁴ interpreted as signed. Division truncates toward zero. Remainder is dividend minus divisor times the mathematical quotient. Minimum divided by −1 wraps to minimum with remainder zero. | [Arithmetic](../../test/rattle/accepted/arith.rattle), [wrap](../../test/rattle/v1/accepted/wrap.rattle), [type](../../test/rattle/v1/rejected/bad_math.rattle) |
| Comparison | `< <= > >=` compare signed integers. `== !=` require the same scalar type on both sides. Scalars are `Int Bool Str`. Strings compare by decoded bytes, without normalization. Results are `Bool`. | [Order](../../test/rattle/accepted/arith.rattle), [bytes](../../test/rattle/v1/accepted/escapes.rattle), [kind](../../test/rattle/v1/rejected/bad_compare.rattle) |
| Logic | `! && \|\|` require and return `Bool`. A false left operand skips the right of `&&`. A true left operand skips the right of `\|\|`. | [Short circuit](../../test/rattle/accepted/short_circuit.rattle), [operand](../../test/rattle/v1/rejected/bad_logic.rattle), [negation](../../test/rattle/v1/rejected/bad_unary.rattle) |
| `say` | Evaluate one scalar. Write decimal digits with a minus if negative, lowercase `true` or `false`, or the decoded bytes, then LF. Result `Unit`. | [Output](../../test/rattle/accepted/text.rattle), [escapes](../../test/rattle/accepted/comments.rattle), [function](../../test/rattle/v1/rejected/bad_print.rattle) |
| `if` | Evaluate a `Bool` condition once. Check both statements in fresh scopes with equal result types, then evaluate only the selected one. Its value is the result. | [Branches](../../test/rattle/accepted/fizzbuzz.rattle), [mismatch](../../test/rattle/v1/rejected/branches.rattle), [if condition](../../test/rattle/v1/rejected/if_condition.rattle) |
| `while` | Evaluate a `Bool` condition before each iteration, including the first. While true execute the body in a fresh scope and discard its result. The loop yields `Unit`. | [Reevaluation](../../test/rattle/accepted/loop_condition.rattle), [fresh cells](../../test/rattle/v1/accepted/cells.rattle), [type](../../test/rattle/rejected/wrong_condition.rattle) |
| Lambdas | Creating a lambda captures bindings by reference. Each activation creates fresh parameters. Its function type comes from its parameters and body. Shared cells outlive the creating call and pass through intervening lambdas. | [Creation](../../test/rattle/accepted/capture.rattle), [escape](../../test/rattle/accepted/counter.rattle), [siblings](../../test/rattle/accepted/siblings.rattle), [nested](../../test/rattle/accepted/nested_closure.rattle) |
| Inference | Omitted lambda annotations introduce fresh type variables. Unify calls, annotations, operations and effect uses across the file. A binding has one type at all uses. Reject infinite function types. Default still-unconstrained operands of `say` or equality to `Int` after checking the file. Other unconstrained positions can remain unused. | [Inference](../../test/rattle/accepted/higher_order.rattle), [monomorphic](../../test/rattle/v1/rejected/monomorphic.rattle), [cycle](../../test/rattle/v1/rejected/cycle.rattle), [unused](../../test/rattle/v1/accepted/default_int.rattle) |
| Calls and order | Evaluate the callee first, then each argument once from left to right. Finish an operand, including its side effects or failure, before starting the next. Match the exact number and types of arguments and return the declared or inferred result. A named function must be called. A lambda can be passed as a value. | [Order](../../test/rattle/accepted/evaluation_order.rattle), [call order](../../test/rattle/v1/accepted/call_order.rattle), [bare function](../../test/rattle/v1/rejected/bare_fn.rattle), [nonfunction](../../test/rattle/v1/rejected/bad_call.rattle), [arity](../../test/rattle/rejected/closure_count.rattle) |
| Constructors | Fields have unique names and declared types. Constructor arguments match positionally. Constructing a variant gives a value of its enclosing kind. A nullary constructor can also be written without parentheses. | [Both forms](../../test/rattle/v1/accepted/grammar.rattle), [field](../../test/rattle/rejected/wrong_field.rattle), [duplicate field](../../test/rattle/v1/rejected/duplicate_field.rattle) |
| `match` | Evaluate the kind value once. Use each of its constructors exactly once. Bind distinct arm-local names in field order with the corresponding field types. All arms must agree on one result type. Execute only the selected arm. | [Choice](../../test/rattle/accepted/match_choice.rattle), [subject](../../test/rattle/v1/rejected/match_type.rattle), [unknown](../../test/rattle/v1/rejected/unknown_case.rattle), [arity](../../test/rattle/rejected/wrong_pattern.rattle), [pattern binders](../../test/rattle/v1/rejected/pattern_binders.rattle), [arm results](../../test/rattle/v1/rejected/arm_results.rattle), [missing](../../test/rattle/rejected/missing_case.rattle), [duplicate](../../test/rattle/rejected/duplicate_case.rattle) |

## Effects

| Rule | Static requirement and execution | Test |
|---|---|---|
| Signature | Each effect name denotes one file-wide question type `Q` and answer type `A` in its own namespace. All payloads and handler parameters unify with `Q`. All shake results and resume arguments unify with `A`. Either may be a nonscalar. | [Kinds](../../test/rattle/v1/accepted/effect_types.rattle), [payload mismatch](../../test/rattle/rejected/inconsistent_effect.rattle), [reply mismatch](../../test/rattle/v1/rejected/answer_type.rattle) |
| `catch E(x) -> H in B end` | Install the handler for the dynamic extent of `B` and run `B` first. If it finishes normally, remove the handler and return its value. The catch has `B`'s type `R`. A handler that finishes without resuming must also produce `R`. Only `H` sees its fresh `x`. | [No request](../../test/rattle/v1/accepted/default_int.rattle), [type](../../test/rattle/v1/rejected/bad_abort.rattle), [choice](../../test/rattle/accepted/match_choice.rattle) |
| `shake E(q)` | Evaluate `q` before suspending. Search dynamically for the nearest matching catch, skipping other names. Run its clause with the payload, outside that catch and the intervening suspended handlers. A further request can reach an outer catch of the same name. | [Nested](../../test/rattle/accepted/nested_handlers.rattle), [forwarding](../../test/rattle/v1/accepted/reenter.rattle), [closures](../../test/rattle/accepted/suspended_closure.rattle) |
| `resume a` | Evaluate `a` and transfer its value to the waiting shake. Reinstate the suspended handlers and continue from there. Each request permits at most one resumption, as the handler's final action. The resume expression checks as `R`. The continuation cannot escape. A subsequent shake gets a fresh opportunity to resume. | [Successive requests](../../test/rattle/accepted/answers.rattle), [reinstatement](../../test/rattle/v1/accepted/reenter.rattle), [twice](../../test/rattle/rejected/non_tail_resume.rattle) |
| Final position | Starting at the handler's last statement, final position passes through grouping, the last statement of a block, either selected `if` branch or any `match` arm. It never passes through an operand, initializer, condition, loop, call, lambda or another catch. A nested handler establishes its own final position. | [Block](../../test/rattle/accepted/logger.rattle), [branch](../../test/rattle/accepted/answers.rattle), [arm](../../test/rattle/accepted/handler_match.rattle), [loop](../../test/rattle/v1/rejected/resume_loop.rattle), [lambda](../../test/rattle/rejected/hidden_resume.rattle), [outside](../../test/rattle/rejected/outside_resume.rattle) |
| Abandonment | A normal handler result replaces the whole catch. Discard the suspended path up to that activation, including pending operands, loops and nested calls. Previously executed writes and output remain visible. | [Early result](../../test/rattle/accepted/abort.rattle), [nested abandonment](../../test/rattle/v1/accepted/propagate.rattle) |
| Unanswered requests | Follow direct calls from the script, checking all branches conservatively even if a condition is constant. Reject a reachable unprotected shake. An indirect call through a value can select different bodies. If such a request escapes, fail at the actual shake's effect name. | [Direct](../../test/rattle/rejected/uncaught.rattle), [indirect](../../test/rattle/runtime/forwarded.rattle), [header](../../test/rattle/v1/runtime/header_request.rattle) |

## Errors and resource limits

* Reader errors stop compilation. The text diagnostic starts with
  `file:line:byte-column:`. A dynamically unanswered request and stack
  exhaustion print a located diagnostic to standard error and exit 1.
  [Reader](../../test/rattle/rejected/unknown_name.rattle) ·
  [Request](../../test/rattle/runtime/unanswered.rattle) ·
  [Stack](../../test/rattle/v1/runtime/stack.rattle)
* Zero divisors retain the existing native trap contract. Both `/` and `%`
  terminate with SIGFPE and no diagnostic bytes on this profile. A later
  operand or handler cannot intercept that trap.
  [Division](../../test/rattle/runtime/divide_first.rattle) ·
  [Remainder](../../test/rattle/runtime/argument_order.rattle)
* Function, lambda, loop-step and handler entries check stack distance from
  script startup. At 4 MiB the runtime reports the entry site, reserving
  headroom for diagnostics. Frame sizes determine call depth. The language
  makes no tail-call guarantee. A loop or sequence of resumed requests
  reuses stack space. A nonterminating loop has no implicit iteration limit.
  [Recursion](../../test/rattle/v1/runtime/stack.rattle) ·
  [Million iterations](../../test/rattle/stress/run.py)
* Names are limited to 1,024 bytes to keep diagnostics bounded. At most
  120,000 non-layout tokens follow the header. Limit simultaneous recursive
  parsing of expressions, `while` statements and function types to 3,072
  entries, and tree height to 2,048 edges including the script block. This
  also bounds chains assembled iteratively. Within one lowered function,
  allow 120 nested conditional branches (including match arms and the right
  side of short-circuit operators), leaving space under the host's default
  512-level AST limit. These limits produce located errors.
  [Boundary probes](../../test/rattle/stress/regressions.py) ·
  [Deep valid programs](../../test/rattle/stress/run.py)
* Strings, constructed values, user closures and shared cells can live for
  the process lifetime. There is no garbage collector. Repeated construction
  can exhaust memory. OS allocation failure, smaller native stacks and
  stricter host input or AST budgets are outside the language error contract.
  A 1 MiB literal, 1,000 nested closures and 500 active handlers are tested
  sizes. Larger inputs depend on available resources. [Stress cases](../../test/rattle/stress/run.py)

## Adding a later version

1. Keep [the gate](rattle.lang) independent of the grammar. Extend the
   supported spellings and diagnostic together. Always send an omitted
   header to `r_v1`. Retain the complete original byte buffer for locations.
2. Add a separate entry point beside `r_v1`. Dispatch **before** parsing or
   checking. Keep new tokens, syntax, type rules and lowering choices in that
   entry point. Share helpers only where behavior agrees.
3. Add a sibling of [v1](../../test/rattle/v1/) with its own `accepted`,
   `rejected` and `runtime` fixtures and byte-exact `.expected` files.
   Register the directory in [the runner](../../test/rattle/run.py).
   Preserve the unversioned corpus, the five README examples and all v1
   expectations. When a currently unsupported spelling becomes supported,
   update that gate test and add a new future-version rejection.
4. Run the [test commands](../../test/rattle/README.md). The runner checks
   the original positive programs both unversioned and with `rattle 1`
   against the same output. The original negative and runtime programs keep
   their exact byte locations. Explicit header tests cover shifted positions.
