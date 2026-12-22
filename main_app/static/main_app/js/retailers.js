import { sendRetailerInquiry } from "./api.js";

const form = document.getElementById("inquiry-form");
const statusEl = document.getElementById("status");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const f = form.elements;
  const button = form.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    await sendRetailerInquiry({
      name: f.name.value.trim(),
      store_name: f.store_name.value.trim(),
      email: f.email.value.trim(),
      message: f.message.value.trim(),
    });
    form.reset();
    statusEl.textContent = "Thank you! We'll get back to you by email.";
    statusEl.className = "";
  } catch (error) {
    statusEl.textContent = error.status === 429
      ? "Too many messages from this connection. Please try again later."
      : error.message;
    statusEl.className = "error";
  } finally {
    button.disabled = false;
  }
});
