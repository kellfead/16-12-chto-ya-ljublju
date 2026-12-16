(() => {
  "use strict";
  let hobbies = [];
  let selected = null;

  const $ = (selector) => document.querySelector(selector);
  const list = $("#hobby-list");
  const form = $("#hobby-form");

  async function load() {
    hobbies = await fetch("/api/hobbies").then((response) => response.json());
    list.innerHTML = hobbies.map((hobby, index) => `
      <button class="list-item ${selected?.id === hobby.id ? "active" : ""}" type="button" data-id="${hobby.id}">
        <i>${String(index + 1).padStart(2, "0")}</i>
        <span><strong>${escapeHtml(hobby.title)}</strong><small>${escapeHtml(hobby.category)}</small></span>
      </button>`).join("");
  }

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" }[char]));
  }

  function clearForm() {
    selected = null;
    form.reset();
    form.elements.id.value = "";
    form.elements.accent.value = "#d9c9ff";
    form.elements.sort_order.value = hobbies.length + 1;
    $("#editor-title").textContent = "Новое увлечение";
    $("#image-preview").removeAttribute("src");
    $("#admin-error").textContent = "";
    [...list.querySelectorAll(".list-item")].forEach((item) => item.classList.remove("active"));
  }

  function selectHobby(hobby) {
    selected = hobby;
    form.elements.id.value = hobby.id;
    form.elements.title.value = hobby.title;
    form.elements.slug.value = hobby.slug;
    form.elements.category.value = hobby.category;
    form.elements.subtitle.value = hobby.subtitle;
    form.elements.description.value = hobby.description;
    form.elements.accent.value = hobby.accent || "#d9c9ff";
    form.elements.sort_order.value = hobby.sort_order;
    form.elements.image.value = hobby.image;
    $("#editor-title").textContent = hobby.title;
    $("#image-preview").src = hobby.image || "";
    $("#admin-error").textContent = "";
    [...list.querySelectorAll(".list-item")].forEach((item) => item.classList.toggle("active", Number(item.dataset.id) === hobby.id));
  }

  list.addEventListener("click", (event) => {
    const button = event.target.closest("[data-id]");
    if (button) selectHobby(hobbies.find((hobby) => hobby.id === Number(button.dataset.id)));
  });

  $("#new-hobby").addEventListener("click", clearForm);

  $("#image-file").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    const body = new FormData();
    body.append("image", file);
    $("#admin-error").textContent = "Загрузка фото...";
    const response = await fetch("/api/upload", { method: "POST", body });
    const result = await response.json();
    if (!response.ok) {
      $("#admin-error").textContent = result.error;
      return;
    }
    form.elements.image.value = result.url;
    $("#image-preview").src = result.url;
    $("#admin-error").textContent = "";
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(form).entries());
    const id = data.id;
    delete data.id;
    data.sort_order = Number(data.sort_order);
    const response = await fetch(id ? `/api/hobbies/${id}` : "/api/hobbies", {
      method: id ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const result = await response.json();
    if (!response.ok) {
      $("#admin-error").textContent = result.error;
      return;
    }
    await load();
    selectHobby(result);
  });

  $("#delete-hobby").addEventListener("click", async () => {
    if (!selected || !window.confirm(`Удалить «${selected.title}»?`)) return;
    const response = await fetch(`/api/hobbies/${selected.id}`, { method: "DELETE" });
    if (!response.ok) return;
    await load();
    clearForm();
  });

  load().then(clearForm);
})();
