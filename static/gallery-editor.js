const gallery = document.querySelector("#gallery");

if (gallery) {
  let pending = false;
  gallery.addEventListener("submit", async (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    event.preventDefault();
    if (pending) return;
    const data = new FormData(form);
    const submitter = event.submitter;
    if (submitter?.name) data.set(submitter.name, submitter.value);
    const status = gallery.querySelector("[data-gallery-status]");
    pending = true;
    if (submitter) submitter.disabled = true;
    status.textContent = "Updating gallery…";

    try {
      const response = await fetch(form.action, {method: "POST", body: data});
      if (!response.ok) throw new Error("Gallery request failed");
      const page = new DOMParser().parseFromString(await response.text(), "text/html");
      const replacement = page.querySelector("#gallery");
      if (!replacement) throw new Error("Updated gallery not found");
      gallery.replaceChildren(...replacement.children);
      gallery.querySelector("[data-gallery-status]").textContent =
        page.querySelector(".notices")?.textContent.trim() || "";
      (gallery.querySelector("[aria-invalid=true]") || gallery.querySelector("#gallery-title")).focus();
    } catch {
      status.textContent = "Gallery update could not be confirmed. Try again.";
      if (submitter) submitter.disabled = false;
    } finally {
      pending = false;
    }
  });
}
