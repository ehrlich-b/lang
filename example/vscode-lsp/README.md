# VS Code client example

From the Lang checkout, build the compiler with `make build`. In
`example/vscode-lsp`, run `npm install`. Launch an Extension Development Host
with the Lang checkout as its workspace.

```sh
code --extensionDevelopmentPath="$PWD/example/vscode-lsp" "$PWD"
```

Open `examples/dsl-compare/fixtures/functions.tariff`. The Outline view lists
the functions and local variable, and Go to Definition on the call to `add`
opens its declaration. Delete the semicolon after `return 0` and restore it to
see the Problems entry appear and clear. Shipping and Lox are also registered.
For another reader, add its file association in `package.json` and its source
path in `extension.js`. The example uses the first workspace folder.
