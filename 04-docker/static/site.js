"use strict";

const filters = document.querySelector("#filters");

if (filters) {
  const grid = document.querySelector("#games");
  const cards = [...grid.querySelectorAll(".card")];
  const categories = [...document.querySelectorAll("[data-category]")];
  const count = document.querySelector("#game-count");
  const empty = document.querySelector("#no-games");
  let category = "";

  function normalized(value) {
    return value.toLowerCase().replaceAll("ё", "е").trim();
  }

  function showGames() {
    const query = normalized(filters.elements.query.value);
    const players = Number(filters.elements.players.value);
    const minutes = Number(filters.elements.minutes.value);
    const sort = filters.elements.sort.value;
    const ordered = [...cards];
    if (sort) {
      ordered.sort((first, second) => Number(first.dataset[sort]) - Number(second.dataset[sort]));
    }

    let visible = 0;
    for (const card of ordered) {
      const key = `g.${card.dataset.id}.title`;
      const titles = normalized(`${i18n.text(key, "ru")} ${i18n.text(key, "en")}`);
      const fitsTitle = titles.includes(query);
      const fitsCategory = !category || card.dataset.kind === category;
      const fitsPlayers = !players || (players >= Number(card.dataset.min) && players <= Number(card.dataset.max));
      const fitsTime = !minutes || Number(card.dataset.minutes) <= minutes;
      card.hidden = !(fitsTitle && fitsCategory && fitsPlayers && fitsTime);
      if (!card.hidden) visible++;
      grid.append(card);
    }
    count.textContent = i18n.text("catalog.count").replace("{count}", visible);
    empty.hidden = visible > 0;
  }

  function selectCategory(value) {
    category = value;
    for (const button of categories) {
      button.setAttribute("aria-pressed", String(button.dataset.category === value));
    }
    showGames();
  }

  for (const button of categories) {
    button.addEventListener("click", () => selectCategory(button.dataset.category));
  }
  filters.addEventListener("input", showGames);
  filters.addEventListener("submit", (event) => event.preventDefault());
  filters.addEventListener("reset", () => setTimeout(() => selectCategory(""), 0));
  document.addEventListener("site-language", showGames);
  const fromLink = new URLSearchParams(location.search).get("category");
  selectCategory(categories.some((button) => button.dataset.category === fromLink) ? fromLink : "");
}

const dialog = document.querySelector("#game-dialog");

if (dialog) {
  document.addEventListener("click", (event) => {
    const link = event.target.closest("[data-preview]");
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || !dialog.showModal) return;
    const card = link.closest(".card");
    const image = card.querySelector("img");
    const key = `g.${card.dataset.id}`;
    event.preventDefault();
    document.querySelector("#preview-title").textContent = i18n.text(`${key}.title`);
    document.querySelector("#preview-description").textContent = i18n.text(`${key}.description`);
    document.querySelector("#preview-category").textContent = i18n.text(`category.${card.dataset.kind}`);
    const previewImage = document.querySelector("#preview-image");
    previewImage.src = image.src;
    previewImage.alt = image.alt;
    document.querySelector("#preview-link").href = link.href;
    dialog.showModal();
  });
}

for (const popup of document.querySelectorAll("dialog")) {
  popup.addEventListener("click", (event) => {
    if (event.target === popup) popup.close();
  });
}

const cartPicker = document.querySelector("#cart-picker");
if (cartPicker) {
  document.querySelector("#open-cart-picker").addEventListener("click", () => cartPicker.showModal());
}

const demoCart = document.querySelector("#demo-cart");

if (demoCart) {
  const totalLabel = document.querySelector("#cart-total");

  function setQuantity(row, next) {
    const quantity = Math.min(99, Math.max(1, next));
    row.querySelector("output").value = quantity;
    row.querySelector('[data-delta="-1"]').disabled = quantity === 1;
    row.querySelector('[data-delta="1"]').disabled = quantity === 99;
    row.querySelector(".row-total").textContent = `${Number(row.dataset.price) * quantity} ₽`;
  }

  function updateTotal() {
    let total = 0;
    for (const item of demoCart.querySelectorAll(".cart-row")) {
      total += Number(item.dataset.price) * Number(item.querySelector("output").value);
    }
    totalLabel.textContent = `${total} ₽`;
  }

  // Слушаем клики по кнопкам «−» и «+» через один обработчик списка.
  demoCart.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-delta]");
    if (!button) return;

    const row = button.closest(".cart-row");
    const current = Number(row.querySelector("output").value);
    setQuantity(row, current + Number(button.dataset.delta));
    updateTotal();
  });

  const pickerForm = document.querySelector("#cart-picker-form");
  pickerForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const card = event.submitter?.closest(".picker-card");
    if (!card) return;

    const key = `g.${event.submitter.value}.title`;
    const row = demoCart.firstElementChild.cloneNode(true);
    const link = row.querySelector(".cart-item a");
    row.dataset.price = card.dataset.price;
    link.href = i18n.localLink(card.dataset.link);
    link.dataset.i18n = key;
    link.textContent = i18n.text(key);
    setQuantity(row, 1);
    demoCart.append(row);
    updateTotal();

    card.remove();
    if (!pickerForm.querySelector(".picker-card")) {
      pickerForm.hidden = true;
      document.querySelector("#cart-picker-empty").hidden = false;
    }
    cartPicker.close();
  });
}

const feedback = document.querySelector("#feedback");

if (feedback) {
  const message = feedback.elements.message;
  message.addEventListener("input", () => message.setCustomValidity(""));
  feedback.addEventListener("submit", (event) => {
    if (!message.value.trim()) {
      event.preventDefault();
      message.setCustomValidity(i18n.text("feedback.required"));
      message.reportValidity();
      return;
    }
    if (feedback.hasAttribute("data-demo")) {
      event.preventDefault();
      const result = document.querySelector("#feedback-result");
      result.dataset.i18n = "feedback.demo";
      result.textContent = i18n.text("feedback.demo");
      result.hidden = false;
      feedback.reset();
    }
  });
}
