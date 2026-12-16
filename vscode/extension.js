'use strict';
const vscode = require('vscode');
const path = require('path');
const { promisify } = require('util');
const run = promisify(require('child_process').execFile);

function activate(context) {
  const snapshots = new Map();
  let serial = 0;
  context.subscriptions.push(
    vscode.workspace.registerTextDocumentContentProvider('mmadiff', {
      provideTextDocumentContent(uri) { return snapshots.get(uri.toString()); }
    }),
    vscode.workspace.onDidCloseTextDocument(doc => snapshots.delete(doc.uri.toString()))
  );

  async function review(mode, resource) {
    const git = (await vscode.extensions.getExtension('vscode.git').activate()).getAPI(1);
    const uri = resource && (resource.resourceUri || resource);
    const config = vscode.workspace.getConfiguration('mmadiff');
    const python = config.get('pythonPath') || (process.platform === 'win32' ? 'python' : 'python3');
    const outputs = config.get('showOutputs', false);
    const staged = mode === 'staged';
    const label = staged ? 'Staged' : 'Unstaged';
    async function read(root, file) {
      const args = ['-I', context.asAbsolutePath('preview.py'), mode, file, String(outputs)];
      const result = await run(python, args, {
        cwd: root, maxBuffer: 128 * 1024 * 1024, windowsHide: true,
        env: {...process.env, GIT_OPTIONAL_LOCKS: '0'}
      });
      return JSON.parse(result.stdout);
    }

    let pick;
    if (uri) {
      // The Git menu is shared by the entire change group, unlike Explorer.
      if (path.extname(uri.fsPath) !== '.nb') {
        return vscode.window.showInformationMessage('MmaDiff: Right-click a Mathematica notebook (.nb).');
      }
      const repo = git.getRepository(uri);
      if (!repo) throw new Error('Open the Git repository containing this notebook.');
      const root = repo.rootUri.fsPath;
      pick = {root, label: path.relative(root, uri.fsPath).split(path.sep).join('/')};
    } else {
      if (!git.repositories.length) throw new Error('Open a Git repository in VS Code first.');
      const choices = [];
      for (const repo of git.repositories) {
        const root = repo.rootUri.fsPath;
        for (const file of await read(root, '')) {
          choices.push({label: file, description: root, root});
        }
      }
      if (!choices.length) return vscode.window.showInformationMessage('No ' + label.toLowerCase() + ' notebooks.');
      pick = await vscode.window.showQuickPick(choices, {placeHolder: label + ' notebooks'});
      if (!pick) return;
    }
    const result = await read(pick.root, pick.label);
    if (result === null) {
      return vscode.window.showInformationMessage(
        'No ' + label.toLowerCase() + ' changes in ' + pick.label + '.'
      );
    }
    const id = ++serial;
    function snapshot(side, file, text) {
      const ref = vscode.Uri.from({scheme:'mmadiff', path:'/' + id + '/' + side + '/' + file + '.txt'});
      snapshots.set(ref.toString(), text);
      return ref;
    }
    const left = snapshot(staged ? 'HEAD' : 'Index', result.before, result.left);
    const right = snapshot(staged ? 'Index' : 'Saved', pick.label, result.right);
    const title = pick.label + (staged ? ' · HEAD ↔ Index' : ' · Index ↔ Saved') +
      (outputs ? '' : ' · outputs hidden');
    if (result.left === result.right) {
      vscode.window.showInformationMessage('No visible cell changes. Check the raw Git diff for hidden changes.');
    }
    try {
      await vscode.commands.executeCommand('vscode.diff', left, right, title, {preview:true});
    } catch (error) {
      snapshots.delete(left.toString());
      snapshots.delete(right.toString());
      throw error;
    }
  }

  for (const mode of ['staged', 'working']) {
    context.subscriptions.push(vscode.commands.registerCommand('mmadiff.' + mode, async resource => {
      try { await review(mode, resource); }
      catch (error) {
        const message = error.code === 'ENOENT' ? 'Set MmaDiff: Python Path to Python 3.10 or newer.' :
          (error.stderr || error.message).trim();
        vscode.window.showErrorMessage('MmaDiff: ' + message);
      }
    }));
  }
}
module.exports = {activate};
