'use strict';
const vscode = require('vscode');
const path = require('path');
const fs = require('fs');
const { promisify } = require('util');
const run = promisify(require('child_process').execFile);

function explain(error) {
  return error.code === 'ENOENT' ? 'Set MmaDiff: Python Path to Python 3.10 or newer.' :
    (error.stderr || error.message).trim();
}

async function selectPair(selection) {
  const files = selection || await vscode.window.showOpenDialog({
    canSelectMany: true, filters: {Mathematica: ['nb']}, title: 'Choose two saved notebooks'
  });
  if (!files) return;
  if (files.length !== 2 || files.some(f => path.extname(f.fsPath) !== '.nb')) {
    throw new Error('Select exactly two .nb files.');
  }
  return files.map(f => f.fsPath);
}

async function selectGit(resource, staged, read) {
  const extension = vscode.extensions.getExtension('vscode.git');
  if (!extension) throw new Error('Enable the built-in Git extension to review repository changes.');
  const git = (await extension.activate()).getAPI(1);
  const uri = resource && (resource.resourceUri || resource);
  const label = staged ? 'staged' : 'unstaged';
  if (uri) {
    if (path.extname(uri.fsPath) !== '.nb') throw new Error('Right-click a Mathematica notebook (.nb).');
    const repo = git.getRepository(uri);
    if (!repo) throw new Error('Open the Git repository containing this notebook.');
    return {repo, label: path.relative(repo.rootUri.fsPath, uri.fsPath).split(path.sep).join('/')};
  }
  if (!git.repositories.length) throw new Error('Open a Git repository in VS Code first.');
  const choices = [];
  for (const repo of git.repositories) {
    const root = repo.rootUri.fsPath;
    for (const file of await read(root, '')) choices.push({label: file, description: root, repo});
  }
  if (!choices.length) {
    vscode.window.showInformationMessage('No ' + label + ' notebooks.');
    return;
  }
  return vscode.window.showQuickPick(choices, {placeHolder: 'Choose a ' + label + ' notebook'});
}

// Coalesce saves and Git events. Never publish an older render over a newer save.
function watch(files, repo, load, update) {
  let timer, closed = false, running = false, dirty = false;
  function schedule() {
    dirty = true;
    clearTimeout(timer);
    if (!running && !closed) timer = setTimeout(refresh, 250);
  }
  async function refresh() {
    running = true;
    dirty = false;
    try {
      const result = await load();
      if (!closed && !dirty) update(result ? [result.left, result.right] :
        ['No changes in this Git view.', 'No changes in this Git view.']);
    } catch (error) {
      const message = 'Preview unavailable: ' + explain(error);
      if (!closed && !dirty) update([message, message]);
    } finally {
      running = false;
      if (dirty) schedule();
    }
  }
  // Watch only open files, including notebooks outside the workspace and atomic replacements.
  for (const file of files) fs.watchFile(file, {interval: 650, persistent: false}, schedule);
  const gitChange = repo && repo.state.onDidChange(schedule);
  return () => {
    closed = true;
    clearTimeout(timer);
    if (gitChange) gitChange.dispose();
    for (const file of files) fs.unwatchFile(file, schedule);
  };
}

function activate(context) {
  const snapshots = new Map();
  const changed = new vscode.EventEmitter();
  const active = new Set();
  let serial = 0;
  context.subscriptions.push(changed,
    vscode.workspace.registerTextDocumentContentProvider('mmadiff', {
      onDidChange: changed.event,
      provideTextDocumentContent(uri) { return snapshots.get(uri.toString()); }
    }),
    {dispose() { for (const stop of active) stop(); }}
  );

  async function review(mode, resource, selection) {
    const config = vscode.workspace.getConfiguration('mmadiff');
    const python = config.get('pythonPath') || (process.platform === 'win32' ? 'python' : 'python3');
    const outputs = config.get('showOutputs', false);
    async function read(root, ...files) {
      const args = ['-I', context.asAbsolutePath('preview.py'), mode, String(outputs), ...files];
      const result = await run(python, args, {
        cwd: root, maxBuffer: 128 * 1024 * 1024, windowsHide: true,
        env: {...process.env, GIT_OPTIONAL_LOCKS: '0'}
      });
      return JSON.parse(result.stdout);
    }
    const pair = mode === 'compare';
    const staged = mode === 'staged';
    let load, files, repo, title, rightName;
    if (pair) {
      files = await selectPair(selection);
      if (!files) return;
      load = () => read(context.extensionPath, ...files);
      rightName = path.basename(files[1]);
      title = files.map(f => path.basename(f)).join(' ↔ ');
    } else {
      const pick = await selectGit(resource, staged, read);
      if (!pick) return;
      repo = pick.repo;
      const root = repo.rootUri.fsPath;
      files = staged ? [] : [path.join(root, pick.label)];
      load = () => read(root, pick.label);
      rightName = pick.label;
      title = pick.label + (staged ? ' · HEAD ↔ Index' : ' · Index ↔ Saved');
    }
    const result = await load();
    if (!result) return vscode.window.showInformationMessage('No changes in ' + title + '.');
    if (result.left === result.right) vscode.window.showInformationMessage('No visible cell changes.');
    const id = ++serial;
    const sides = pair ? ['Left', 'Right'] : staged ? ['HEAD', 'Index'] : ['Index', 'Saved'];
    const refs = sides.map((side, i) => vscode.Uri.from({
      scheme: 'mmadiff', path: '/' + id + '/' + side + '/' + (i ? rightName : result.before) + '.txt'
    }));
    const keys = refs.map(ref => ref.toString());
    snapshots.set(keys[0], result.left);
    snapshots.set(keys[1], result.right);
    const unwatch = watch(files, repo, load, texts => {
      texts.forEach((text, i) => {
        if (snapshots.get(keys[i]) !== text) {
          snapshots.set(keys[i], text);
          changed.fire(refs[i]);
        }
      });
    });
    const closing = vscode.workspace.onDidCloseTextDocument(doc => {
      if (keys.includes(doc.uri.toString())) stop();
    });
    function stop() {
      closing.dispose();
      unwatch();
      keys.forEach(key => snapshots.delete(key));
      active.delete(stop);
    }
    active.add(stop);
    try {
      await vscode.commands.executeCommand('vscode.diff', ...refs, title + (outputs ? '' : ' · outputs hidden'), {preview:true});
    } catch (error) {
      stop();
      throw error;
    }
  }

  for (const mode of ['staged', 'working', 'compare']) {
    context.subscriptions.push(vscode.commands.registerCommand('mmadiff.' + mode, async (...args) => {
      try { await review(mode, ...args); }
      catch (error) { vscode.window.showErrorMessage('MmaDiff: ' + explain(error)); }
    }));
  }
}
module.exports = {activate};
