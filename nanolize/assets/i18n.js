// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

/* Page language runtime for nanolize's self-contained pages (viewer, report, selection).
   English is the source text and the lookup key; a locale's dictionary maps each exact string
   to its translation and a missing key falls back to English. The page language is picked per
   visit: ?lang= first, then a #lang= fragment, then the saved choice (localStorage), then the
   <html lang> the page was written with. A page that carries #language-switch (or
   [data-language-switch]) gets the English / Chinese control; changing it saves the choice and
   reloads the page with the language in its address.
   While Chinese is shown, text nodes and a few attributes whose whole trimmed value is a key
   are translated as the page renders them (MutationObserver), so scripts that write English
   text still reach the reader in Chinese where a translation exists. */
(function (root, factory) {
  "use strict";
  const api = factory(root);
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.NanolizeI18n = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";
  const LOCALES = ["en", "zh-CN"];
  const STORAGE_KEY = "nanolize-language";
  const ATTRS = ["title", "placeholder", "aria-label", "alt", "data-label", "value"];
  const SKIP = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEXTAREA", "CODE", "PRE"]);
  const DICTS = Object.create(null);
  let locale = "en";

  function normalize(value) {
    return LOCALES.includes(value) ? value : "en";
  }
  function register(dict, lang = "zh-CN") {
    if (!dict || typeof dict !== "object") return;
    const target = DICTS[lang] || (DICTS[lang] = Object.create(null));
    for (const key of Object.keys(dict)) target[key] = String(dict[key]);
  }
  function dict() { return DICTS[locale] || null; }
  function setLocale(value) {
    locale = normalize(value);
    return locale;
  }
  function getLocale() { return locale; }
  function has(template, lang = locale) {
    const table = DICTS[lang];
    return Boolean(table) && Object.prototype.hasOwnProperty.call(table, template);
  }
  function T(template, values) {
    const table = dict();
    const text = typeof template === "string" ? template : String(template ?? "");
    const chosen = locale === "zh-CN" && table && Object.prototype.hasOwnProperty.call(table, text) ? table[text] : text;
    if (!values) return chosen;
    return chosen.replace(/\{(\w+)\}/g, (slot, key) => Object.prototype.hasOwnProperty.call(values, key) ? String(values[key]) : slot);
  }
  // Counted nouns: English picks the singular or plural template, Chinese uses one template with {n}.
  function count(n, one, many) {
    return T(n === 1 ? one : many, {n});
  }

  function storageOf(win) {
    try { return win && win.localStorage ? win.localStorage : null; } catch (_) { return null; }
  }
  function remember(value, win = root) {
    const lang = normalize(value);
    const store = storageOf(win);
    try { if (store) store.setItem(STORAGE_KEY, lang); } catch (_) {}
    return lang;
  }
  function queryLanguage(win) {
    try {
      const search = win && win.location ? String(win.location.search || "") : "";
      if (!search) return null;
      const asked = new URLSearchParams(search).get("lang");
      return LOCALES.includes(asked) ? asked : null;
    } catch (_) { return null; }
  }
  function hashLanguage(win) {
    try {
      const raw = String(win && win.location ? win.location.hash || "" : "").replace(/^#/, "");
      if (!raw) return null;
      const asked = new URLSearchParams(raw).get("lang");
      return LOCALES.includes(asked) ? asked : null;
    } catch (_) { return null; }
  }
  // ?lang= > #lang= > saved choice > the page's <html lang> > English.
  function resolve(doc, win = root) {
    const asked = queryLanguage(win) || hashLanguage(win);
    if (asked) return asked;
    try {
      const saved = storageOf(win) && storageOf(win).getItem(STORAGE_KEY);
      if (LOCALES.includes(saved)) return saved;
    } catch (_) {}
    const page = doc && doc.documentElement ? doc.documentElement.lang : "";
    return LOCALES.includes(page) ? page : "en";
  }

  function translateText(text) {
    if (typeof text !== "string" || !text.trim() || locale !== "zh-CN") return null;
    const key = text.trim();
    if (!has(key)) return null;
    return text.replace(key, T(key));
  }
  function translateAttributes(el) {
    if (!el || el.nodeType !== 1 || typeof el.getAttribute !== "function") return;
    for (const name of ATTRS) {
      const value = el.getAttribute(name);
      if (!value) continue;
      const key = value.trim();
      if (key === value && has(key)) el.setAttribute(name, T(key));
    }
  }
  function skipped(node) {
    if (!node || node.nodeType !== 1) return false;
    if (SKIP.has(String(node.tagName || "").toUpperCase())) return true;
    return typeof node.getAttribute === "function" && node.getAttribute("data-no-i18n") !== null;
  }
  function translateTree(node, win) {
    if (!node || locale !== "zh-CN") return;
    if (node.nodeType === 3) {
      if (node.parentElement && skipped(node.parentElement)) return;
      const next = translateText(node.nodeValue);
      if (next !== null && next !== node.nodeValue) node.nodeValue = next;
      return;
    }
    if (node.nodeType !== 1 && node.nodeType !== 9 && node.nodeType !== 11) return;
    if (node.nodeType === 1) {
      if (skipped(node)) return;
      translateAttributes(node);
    }
    const children = node.childNodes ? Array.from(node.childNodes) : [];
    for (const child of children) translateTree(child, win);
  }
  function translateDocument(doc, win = root) {
    if (!doc || locale !== "zh-CN") return;
    if (typeof doc.title === "string" && has("nanolize Capability Planner")) {
      const suffix = T("nanolize Capability Planner");
      if (doc.title.includes("nanolize Capability Planner")) doc.title = doc.title.replace("nanolize Capability Planner", suffix);
    }
    translateTree(doc.body || doc.documentElement, win);
  }
  function observe(doc, win = root) {
    if (!doc || !doc.body || typeof win.MutationObserver !== "function") return null;
    const Observer = win.MutationObserver;
    const observer = new Observer(mutations => {
      if (locale !== "zh-CN") return;
      for (const mutation of mutations) {
        if (mutation.type === "characterData") translateTree(mutation.target, win);
        else if (mutation.type === "attributes") translateTree(mutation.target, win);
        else if (mutation.type === "childList") {
          for (const added of Array.from(mutation.addedNodes || [])) translateTree(added, win);
        }
      }
    });
    observer.observe(doc.body, {childList: true, subtree: true, characterData: true,
      attributes: true, attributeFilter: ATTRS});
    return observer;
  }

  function mountSwitch(container, current, onSelect, doc = container && container.ownerDocument) {
    if (!container || typeof document === "undefined" && !doc) return null;
    const el = container;
    if (typeof el.replaceChildren === "function") el.replaceChildren();
    else if ("textContent" in el) el.textContent = "";
    const make = (lang, label) => {
      const button = doc.createElement("button");
      button.type = "button";
      button.className = "nz-lang-btn" + (lang === current ? " active" : "");
      button.setAttribute("data-lang", lang);
      button.setAttribute("aria-pressed", lang === current ? "true" : "false");
      button.setAttribute("title", lang === "zh-CN" ? "\u4e2d\u6587" : "English");
      button.textContent = label;
      button.addEventListener("click", event => {
        if (event && typeof event.preventDefault === "function") event.preventDefault();
        if (lang !== current) onSelect(lang);
      });
      return button;
    };
    el.append(make("en", "EN"), make("zh-CN", "\u4e2d\u6587"));
    return el;
  }
  // Changing the language reloads the page with the chosen language in its address: ?lang= when the
  // URL already carries one, else a #lang= fragment (static hosts and previews ignore fragments, and
  // the saved choice in localStorage is not reachable from every preview sandbox). The reload lets
  // the page scripts redraw every sentence in the chosen language from the start.
  function switchWithReload(value, win = root) {
    const lang = remember(value, win);
    try {
      const location = win && win.location;
      const href = location ? String(location.href || "") : "";
      if (href) {
        const url = new URL(href);
        if (url.searchParams.has("lang")) {
          url.searchParams.set("lang", lang);
          if (typeof location.replace === "function") {
            location.replace(url.toString());
            return lang;
          }
          if (typeof location.assign === "function") {
            location.assign(url.toString());
            return lang;
          }
        } else {
          const params = new URLSearchParams(String(url.hash || "").replace(/^#/, ""));
          params.set("lang", lang);
          url.hash = params.toString();
          if (typeof location.replace === "function") location.replace(url.toString());
          if (typeof location.reload === "function") location.reload();
          return lang;
        }
      }
    } catch (_) {}
    try { if (win && win.location && typeof win.location.reload === "function") win.location.reload(); } catch (_) {}
    return lang;
  }
  function boot(options = {}) {
    if (!options.document && typeof document === "undefined") return "en";
    const doc = options.document || document;
    const win = options.window || root;
    const lang = setLocale(resolve(doc, win));
    if (doc.documentElement) doc.documentElement.lang = lang;
    const target = doc.getElementById ? doc.getElementById("language-switch") : null;
    if (target) {
      mountSwitch(target, lang, value => switchWithReload(value, win), doc);
    } else if (typeof doc.querySelector === "function") {
      const other = doc.querySelector("[data-language-switch]");
      if (other) mountSwitch(other, lang, value => switchWithReload(value, win), doc);
    }
    if (lang === "zh-CN") {
      translateDocument(doc, win);
      observe(doc, win);
    }
    return lang;
  }

  return {LOCALES, STORAGE_KEY, register, setLocale, getLocale, has, T, count, normalize,
    remember, resolve, translateText, translateTree, translateDocument, observe, mountSwitch, switchWithReload, boot};
});
