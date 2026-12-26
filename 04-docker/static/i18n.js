"use strict";

const i18n = (() => {
  let translations = JSON.parse(document.querySelector("#translations").textContent);
  const file = new URL("locales.json", document.currentScript.src);
  const buttons = document.querySelectorAll("[data-language]");
  const storageKey = "at-the-table-language";
  let language = document.documentElement.lang;

  function text(key, code = language) {
    return translations[code][key] ?? "";
  }

  function localLink(href) {
    if (location.protocol !== "file:" || href.startsWith("#")) return href;
    const target = new URL(href, location.href);
    if (target.protocol !== "file:") return href;
    target.searchParams.set("lang", language);
    return target.href;
  }

  function updateFileLinks() {
    if (location.protocol !== "file:") return;
    for (const link of document.querySelectorAll("a[href]")) {
      link.href = localLink(link.getAttribute("href"));
    }
  }

  function set(code) {
    if (!Object.hasOwn(translations, code)) return;
    language = code;
    document.documentElement.lang = code;
    try { localStorage.setItem(storageKey, code); } catch { /* Браузер может запретить хранилище. */ }

    for (const element of document.querySelectorAll("[data-i18n]")) {
      element.textContent = text(element.dataset.i18n);
    }
    for (const attribute of ["placeholder", "aria-label", "alt", "title"]) {
      for (const element of document.querySelectorAll(`[data-i18n-${attribute}]`)) {
        element.setAttribute(attribute, text(element.getAttribute(`data-i18n-${attribute}`)));
      }
    }

    const title = document.querySelector("title");
    document.title = `${text(title.dataset.titleKey)} · ${text("brand")}`;
    for (const button of buttons) {
      button.setAttribute("aria-pressed", String(button.dataset.language === code));
    }
    updateFileLinks();
    document.dispatchEvent(new Event("site-language"));
  }

  let saved;
  try { saved = localStorage.getItem(storageKey); } catch { /* Ссылки тоже передают язык. */ }
  const fromLink = new URLSearchParams(location.search).get("lang");
  set([fromLink, saved, "ru"].find((code) => Object.hasOwn(translations, code)));
  for (const button of buttons) {
    button.addEventListener("click", () => set(button.dataset.language));
  }
  if (location.protocol !== "file:") {
    fetch(file)
      .then((response) => response.ok ? response.json() : null)
      .then((dictionary) => {
        if (!dictionary?.ru || !dictionary.en) return;
        translations = dictionary;
        set(language);
      })
      .catch(() => { /* Используем JSON из HTML, если файл недоступен. */ });
  }

  return { text, localLink };
})();
