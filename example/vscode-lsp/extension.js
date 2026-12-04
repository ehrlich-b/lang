const path = require("node:path");
const vscode = require("vscode");
const {LanguageClient, TransportKind} = require("vscode-languageclient/node");

const readers = {
    shipping: "example/shipping/shipping.lang",
    tariff: "examples/dsl-compare/lang/tariff.lang",
    lox: "example/lox/lox.lang",
};
const clients = [];

async function activate() {
    const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
    if (!root) return;

    const compiler = path.resolve(root, vscode.workspace.getConfiguration("langReader").get("compiler"));
    for (const [language, reader] of Object.entries(readers)) {
        const server = {
            command: compiler,
            args: ["lsp", "--reader", path.join(root, reader)],
            options: {cwd: root},
            transport: TransportKind.stdio,
        };
        const client = new LanguageClient(`lang-${language}`, `Lang (${language})`, server, {
            documentSelector: [{scheme: "file", language}],
        });
        clients.push(client);
    }
    await Promise.all(clients.map(client => client.start()));
}

async function deactivate() {
    await Promise.all(clients.map(client => client.stop()));
}

module.exports = {activate, deactivate};
