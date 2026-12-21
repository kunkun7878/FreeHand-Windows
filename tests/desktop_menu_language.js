"use strict";
// The desktop menu's own words follow the language saved in config.json; no Electron, window or service is started.
const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path"), vm = require("node:vm");
const root = path.join(__dirname, "..", "desktop");
const source = fs.readFileSync(path.join(root, "main.js"), "utf8");

function harness({ settings, home } = {}) {
  const h = { menu: null, read: [], settings };
  const context = vm.createContext({
    __dirname: root, URL, AbortSignal, process: { env: home ? { FREEHAND_HOME: home } : {}, platform: "linux" },
    setTimeout() { return 1; }, clearTimeout() {}, setInterval() { return 1; }, clearInterval() {},
    require(name) {
      if (name === "electron") return {
        app: { isPackaged: true, getPath: () => "/unused", requestSingleInstanceLock: () => false, quit() {},
               on() {} },
        BrowserWindow: class {}, screen: {},
        Menu: { setApplicationMenu(template) { h.menu = template; }, buildFromTemplate: (template) => template },
        dialog: { showMessageBox() {} }, ipcMain: { on() {}, handle() {} }, shell: {}, nativeImage: {},
        nativeTheme: {},
      };
      if (name === "node:fs") return { readFileSync(file) {
        h.read.push(file);
        if (h.settings !== undefined && file.endsWith("config.json")) return JSON.stringify(h.settings);
        throw new Error("No saved state");
      } };
      if (name === "node:path") return path;
      if (name === "node:os") return { homedir: () => "/home" };
      if (name === "node:child_process") return { spawn() { throw new Error("Must not start a service"); } };
      if (name === "./package.json") return {};
      if (name === "./recovery") return {};
      if (name === "./notice") return { createNotices: () => ({ show() {}, clear() {}, resized() {}, clicked() {},
        pointer() {}, close() {} }) };
      throw new Error(`Unexpected dependency: ${name}`);
    },
  });
  vm.runInContext(source, context, { timeout: 1000 });
  h.build = () => { vm.runInContext("buildMenu()", context, { timeout: 1000 }); return h.menu; };
  return h;
}

// Every label the menu sets itself (role items are drawn by Electron in the system's language, so they have none).
function labels(template) {
  const found = [];
  for (const menu of template) {
    if (typeof menu.label === "string") found.push(menu.label);
    for (const item of menu.submenu || []) if (typeof item.label === "string" && item.type !== "separator")
      found.push(item.label);
  }
  return found;
}

const ENGLISH = ["File", "New Session", "Open Folder…", "Go Anywhere…", "Settings…", "Edit", "Find…", "Find Next",
  "Find Previous", "View", "Files", "Git", "Terminal", "Inbox", "Service Health", "Toggle Sidebar", "Window",
  "Minimize", "Zoom", "Close", "Help", "Service Health & Recovery", "Check for Updates…"];
const CHINESE = ["文件", "新建会话", "打开文件夹…", "快速跳转…", "设置…", "编辑", "查找…", "查找下一个", "查找上一个",
  "视图", "文件", "Git", "终端", "收件箱", "服务状态", "切换侧栏", "窗口", "最小化", "缩放", "关闭", "帮助",
  "服务状态与恢复", "检查更新…"];

{
  // No config yet (first start), and a config without the key: English, the source language.
  for (const settings of [undefined, {}, { language: "fr" }, { language: "" }, { language: 7 }]) {
    const h = harness({ settings });
    const shown = labels(h.build());
    for (const word of ENGLISH) assert.ok(shown.includes(word), `English menu missing ${word}: ${shown}`);
    assert.ok(!shown.some((word) => /[\u4e00-\u9fff]/.test(word)), `unexpected Chinese in English menu: ${shown}`);
    assert.equal(shown.length, ENGLISH.length, `every label is one of the table's: ${shown}`);
  }
}

{
  // "zh" (what the Appearance select and `/language` save) and the spellings freehand.i18n also reads as Chinese.
  for (const value of ["zh", "zh-CN", " zh ", "zh-Hans"]) {
    const h = harness({ settings: { language: value } });
    const shown = labels(h.build());
    for (const word of CHINESE) assert.ok(shown.includes(word), `${JSON.stringify(value)} menu missing ${word}: ${shown}`);
    assert.ok(!shown.some((word) => /[A-Za-z]/.test(word) && word !== "Git"), `English left in Chinese menu: ${shown}`);
    assert.equal(shown.length, CHINESE.length);
  }
}

{
  // The chosen language is read from config.json in FREEHAND_HOME (where the CLI keeps it), else ~/.freehand.
  const custom = harness({ settings: { language: "zh" }, home: "/custom/home" });
  assert.ok(labels(custom.build()).includes("文件"));
  assert.ok(custom.read.includes(path.join("/custom/home", "config.json")), `read: ${custom.read}`);
  const plain = harness({ settings: { language: "zh" } });
  assert.ok(labels(plain.build()).includes("文件"));
  assert.ok(plain.read.includes(path.join("/home", ".freehand", "config.json")), `read: ${plain.read}`);
}

{ // A config that cannot be read is English, never a crash that would leave the app without a menu.
  const h = harness();
  h.build();
  const broken = harness({ settings: undefined });
  assert.ok(labels(broken.build()).includes("File"));
}

{ // The menu is built again (shortcuts changed) and follows a language changed meanwhile.
  const h = harness({ settings: { language: "en" } });
  assert.ok(labels(h.build()).includes("File"));
  h.settings = { language: "zh" };
  assert.ok(labels(h.build()).includes("文件"), "a rebuilt menu reads the language again");
  h.settings = { language: "en" };
  assert.ok(labels(h.build()).includes("File"), "and back, as the setting is the file's");
}

console.log("ok");
