// Exercise VS Code's actual context menus using an isolated, installed VSIX.
const { _electron } = require('playwright-core');
const assert = require('node:assert/strict');

async function run() {
  const dir = process.argv[2];
  const app = await _electron.launch({
    executablePath: '/usr/share/code/code',
    chromiumSandbox: true,
    args: ['--user-data-dir=' + dir + '/profile', '--extensions-dir=' + dir + '/installed',
      '--disable-workspace-trust', '--skip-welcome', '--skip-release-notes', dir + '/demo']
  });
  try {
    const page = await app.firstWindow();
    page.setDefaultTimeout(15000);
    const sidebar = page.locator('.part.sidebar');
    const menu = page.locator('.monaco-menu-container');
    const name = 'equations α.nb';
    const staged = 'MmaDiff: Review Staged Notebook';
    const working = 'MmaDiff: Review Unstaged Notebook';
    async function open(row, command, expected, other, filename = name) {
      await row.click({button: 'right'});
      const item = menu.getByText(command, {exact:true});
      await item.waitFor();
      if (other) assert.equal(await menu.getByText(other, {exact:true}).count(), 0);
      // VS Code ignores clicks immediately following the right mouse release.
      // Hold the button through the menu's opening guard, then verify dismissal.
      await item.click({delay: 300});
      await item.waitFor({state: 'hidden'});
      const tab = page.locator('.tabs-container .tab').filter({hasText:filename}).filter({hasText:expected}).first();
      await tab.waitFor();
      console.log('Opened ' + filename + ' ' + expected);
      await page.keyboard.press('Control+w');
      await tab.waitFor({state: 'hidden'});
    }
    try {
      await page.locator('.monaco-workbench').waitFor();
      await page.keyboard.press('Control+Shift+g');
      const changes = sidebar.getByText(name, {exact:true});
      // The same file is partially staged. Both rows must exist.
      await changes.nth(1).waitFor();
      await open(changes.first(), staged, 'HEAD ↔ Index', working);
      await open(changes.nth(1), working, 'Index ↔ Saved', staged);
      await open(sidebar.getByText('another.nb', {exact:true}), working, 'Index ↔ Saved', staged, 'another.nb');
      await page.keyboard.press('Control+Shift+e');
      await sidebar.locator('.explorer-folders-view').waitFor();
      const file = sidebar.getByText(name, {exact:true});
      await open(file, working, 'Index ↔ Saved');
      await open(file, staged, 'HEAD ↔ Index');
      const first = sidebar.getByText('Orbit.nb', {exact:true});
      const second = sidebar.getByText('Revised.nb', {exact:true});
      await first.click();
      await second.click({modifiers:['Control']});
      await first.click({button:'right'});
      const compare = menu.getByText('MmaDiff: Compare Two Notebooks', {exact:true});
      await compare.click({delay:300});
      const editor = page.locator('.part.editor');
      await editor.locator('.tab').filter({hasText:'Orbit.nb'}).filter({hasText:'Revised.nb'}).first().waitFor();
      await page.keyboard.press('Control+b');
      await editor.locator('.monaco-diff-editor .line-insert').first().waitFor();
      const bounds = await editor.boundingBox();
      await page.screenshot({
        path: process.env.MMADIFF_SCREENSHOT, animations: 'disabled',
        clip: {...bounds, height: Math.min(bounds.height, 340)}
      });
    } catch (error) {
      console.error((await page.locator('body').innerText()).slice(-2000));
      throw error;
    }
  } finally {
    await app.close();
  }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
