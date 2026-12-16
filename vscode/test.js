const vscode = require('vscode');
const assert = require('assert');
const path = require('path');

exports.run = async function () {
  const api = (await vscode.extensions.getExtension('vscode.git').activate()).getAPI(1);
  if (!api.repositories.length) {
    await new Promise(resolve => {
      const listener = api.onDidOpenRepository(() => { listener.dispose(); resolve(); });
    });
  }
  const uri = vscode.Uri.file(path.join(api.repositories[0].rootUri.fsPath, 'equations α.nb'));
  for (const [command, a, b] of [['staged', 2, 3], ['working', 3, 4]]) {
    await vscode.commands.executeCommand('mmadiff.' + command, {resourceUri: uri});
    const docs = vscode.workspace.textDocuments.filter(doc => doc.uri.scheme === 'mmadiff');
    assert(docs.some(doc => doc.getText().includes(a + ' + 2')));
    assert(docs.some(doc => doc.getText().includes(b + ' + 2')));
    assert.strictEqual(vscode.workspace.fs.isWritableFileSystem('mmadiff') === true, false);
    require('fs').writeFileSync(path.join(api.repositories[0].rootUri.fsPath, command + '.pass'), 'ok');
    await vscode.commands.executeCommand('workbench.action.closeAllEditors');
  }
};
