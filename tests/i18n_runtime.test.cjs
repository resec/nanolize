// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

"use strict";
// The page language runtime (nanolize/assets/i18n.js): lookup, fallback, language choice and
// the English / 中文 switch, over a stand-in for the document. No browser needed.
const assert = require("node:assert/strict");
const path = require("node:path");
const api = require(path.join(__dirname, "..", "nanolize", "assets", "i18n.js"));

function text(value) { return {nodeType: 3, nodeValue: value}; }
function element(tag, attrs = {}, children = []) {
  const node = {
    nodeType: 1, tagName: tag.toUpperCase(), attrs: {...attrs}, childNodes: [...children], listeners: {},
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null; },
    setAttribute(name, value) { this.attrs[name] = String(value); },
    append(...items) { this.childNodes.push(...items); },
    replaceChildren(...items) { this.childNodes = [...items]; },
    addEventListener(type, listener) { this.listeners[type] = listener; },
  };
  return node;
}
function allText(node) {
  if (node.nodeType === 3) return node.nodeValue;
  return node.childNodes.map(allText).join("");
}

api.register({
  "Submit & start": "Submit 并启动",
  "Find a capability": "按你的选择",
  "One check": "1 项检查",
  "{n} checks": "{n} 项检查",
  "hello {name}": "你好 {name}",
  "nanolize Capability Planner": "nanolize 能力规划",
});
api.setLocale("en");
assert.equal(api.T("Submit & start"), "Submit & start");
assert.equal(api.T("hello {name}", {name: "x"}), "hello x");
assert.equal(api.count(1, "One check", "{n} checks"), "One check");
assert.equal(api.count(3, "One check", "{n} checks"), "3 checks");
api.setLocale("zh-CN");
assert.equal(api.T("Submit & start"), "Submit 并启动");
assert.equal(api.T("hello {name}", {name: "小明"}), "你好 小明");
assert.equal(api.T("no such key"), "no such key");
assert.equal(api.translateText("  Submit & start\n"), "  Submit 并启动\n");
assert.equal(api.translateText("Submit & start!"), null);
assert.equal(api.count(1, "One check", "{n} checks"), "1 项检查");
assert.equal(api.count(3, "One check", "{n} checks"), "3 项检查");

// Which language a page opens in: ?lang= over #lang= over the saved choice over the <html lang>.
const store = {value: null};
const win = {location: {search: "", hash: "", href: "http://127.0.0.1:9/", replaced: null,
    replace(url) { this.replaced = url; }, reload() { this.reloads = (this.reloads || 0) + 1; }},
  localStorage: {getItem: () => store.value, setItem: (_, value) => { store.value = value; }}};
const doc = {documentElement: {lang: "zh-CN"}};
assert.equal(api.resolve(doc, win), "zh-CN");
store.value = "en";
assert.equal(api.resolve(doc, win), "en");
win.location.search = "?lang=zh-CN";
assert.equal(api.resolve(doc, win), "zh-CN", "?lang= wins over the saved choice");
win.location.search = "?lang=fr";
assert.equal(api.resolve(doc, win), "en", "an unknown ?lang= falls back to the saved choice");
win.location.search = "";
win.location.hash = "#lang=zh-CN";
assert.equal(api.resolve(doc, win), "zh-CN", "#lang= in the address wins over the saved choice");
win.location.search = "?lang=en";
assert.equal(api.resolve(doc, win), "en", "?lang= wins over #lang=");
win.location.search = "?lang=fr";
assert.equal(api.resolve(doc, win), "zh-CN", "an unknown ?lang= falls back to the #lang= fragment");
win.location.search = "";
win.location.hash = "";

// The page: text nodes and attributes are translated while the page is Chinese; the switch
// saves the choice and reloads the page in it.
api.setLocale("en");
const heading = element("H1", {}, [text("Submit & start")]);
const search = element("INPUT", {placeholder: "Find a capability", title: "keep me"});
const body = element("BODY", {}, [heading, search]);
const box = element("SPAN");
const created = [];
const page = {
  title: "Demo · nanolize Capability Planner", documentElement: {lang: "zh-CN"}, body,
  getElementById: id => id === "language-switch" ? box : null,
  createElement: tag => { const node = element(tag); created.push(node); return node; },
};
Object.assign(store, {value: null});
const outcome = api.boot({document: page, window: win});
assert.equal(outcome, "zh-CN");
assert.equal(allText(heading), "Submit 并启动");
assert.equal(search.getAttribute("placeholder"), "按你的选择");
assert.equal(search.getAttribute("title"), "keep me");
assert.equal(page.title, "Demo · nanolize 能力规划");
assert.equal(box.childNodes.length, 2);
assert.equal(box.childNodes[0].attrs["data-lang"], "en");
assert.equal(box.childNodes[1].attrs["data-lang"], "zh-CN");
assert.equal(box.childNodes[1].attrs["aria-pressed"], "true");
box.childNodes[1].listeners.click({preventDefault() {}});
assert.equal(win.location.reloads || 0, 0, "clicking the language already shown changes nothing");
box.childNodes[0].listeners.click({preventDefault() {}});
assert.equal(store.value, "en");
assert.equal(win.location.reloads, 1, "the switch saves the choice and reloads the page");
assert.match(String(win.location.replaced || ""), /#lang=en$/, "the reload carries the chosen language in the address");

// A URL that already carries ?lang= is replaced with the chosen language; no second reload.
const queryWin = {location: {search: "?lang=zh-CN", hash: "", href: "http://127.0.0.1:9/page.html?lang=zh-CN",
    replaced: null, reloads: 0, replace(url) { this.replaced = url; }, reload() { this.reloads += 1; }},
  localStorage: {getItem: () => null, setItem() {}}};
api.switchWithReload("en", queryWin);
assert.equal(queryWin.location.replaced, "http://127.0.0.1:9/page.html?lang=en");
assert.equal(queryWin.location.reloads, 0, "a ?lang= address is replaced, not reloaded");
console.log("i18n runtime ok");
