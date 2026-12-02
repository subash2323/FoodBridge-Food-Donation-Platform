document.addEventListener("DOMContentLoaded", () => {
  const menuToggle = document.getElementById("menuToggle");
  const mainNav = document.getElementById("mainNav");
  if (menuToggle && mainNav) {
    menuToggle.addEventListener("click", () => {
      const open = mainNav.classList.toggle("nav-open");
      menuToggle.setAttribute("aria-expanded", String(open));
    });
  }

  document.querySelectorAll(".flash-close").forEach((button) => {
    button.addEventListener("click", () => button.closest(".flash")?.remove());
  });

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });

  const roleSelect = document.getElementById("accountRole");
  const organizationField = document.getElementById("organizationField");
  const updateOrganizationField = () => {
    if (!roleSelect || !organizationField) return;
    organizationField.classList.toggle("hidden", roleSelect.value !== "ngo");
    const input = organizationField.querySelector("input");
    if (input) input.required = roleSelect.value === "ngo";
  };
  roleSelect?.addEventListener("change", updateOrganizationField);
  updateOrganizationField();

  const imageInput = document.getElementById("foodImage");
  const previewWrap = document.getElementById("previewWrap");
  const imagePreview = document.getElementById("imagePreview");
  const removePreview = document.getElementById("removePreview");
  let previewUrl = null;
  imageInput?.addEventListener("change", () => {
    const file = imageInput.files?.[0];
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      alert("Please choose an image file.");
      imageInput.value = "";
      return;
    }
    if (file.size > 4 * 1024 * 1024) {
      alert("Please choose an image smaller than 4 MB.");
      imageInput.value = "";
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(file);
    imagePreview.src = previewUrl;
    previewWrap.classList.remove("hidden");
  });
  removePreview?.addEventListener("click", () => {
    imageInput.value = "";
    imagePreview.removeAttribute("src");
    previewWrap.classList.add("hidden");
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = null;
  });

  const deadline = document.querySelector('input[name="pickup_deadline"]');
  if (deadline) {
    const now = new Date();
    now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
    deadline.min = now.toISOString().slice(0, 16);
  }
});
