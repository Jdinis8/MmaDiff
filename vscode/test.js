const vscode = require('vscode');
const assert = require('assert');
const path = require('path');
const fs = require('fs');

async function waitForText(doc, expected) {
  for (let i = 0; i < 100; i++) {
    if (doc.getText().includes(expected)) return;
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  assert.fail('No refresh for ' + expected + ': ' + doc.getText());
}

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
    const saved = fs.readFileSync(uri.fsPath, 'utf8');
    if (command === 'staged') {
      const index = docs.find(doc => doc.getText().includes('3 + 2'));
      fs.writeFileSync(uri.fsPath, saved.replace('{"4",', '{"8",'));
      await api.repositories[0].status();
      assert(index.getText().includes('3 + 2'));
      fs.writeFileSync(uri.fsPath, saved);
    } else {
      const right = docs.find(doc => doc.getText().includes('4 + 2'));
      fs.writeFileSync(uri.fsPath + '.new', saved.replace('{"4",', '{"7",'));
      fs.renameSync(uri.fsPath + '.new', uri.fsPath);
      await waitForText(right, '7 + 2');
      fs.writeFileSync(uri.fsPath, saved);
      await waitForText(right, '4 + 2');
    }
    fs.writeFileSync(path.join(api.repositories[0].rootUri.fsPath, command + '.pass'), 'ok');
    await vscode.commands.executeCommand('workbench.action.closeAllEditors');
  }
};
