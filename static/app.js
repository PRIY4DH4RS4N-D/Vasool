const message = document.querySelector("#message");
if (message) {
  const language = document.querySelector("#language");
  const approve = document.querySelector("#approve");
  const copy = document.querySelector("#copy");
  const status = document.querySelector("#copy-status");
  const { customer, reference, amount } = message.dataset;
  const drafts = {
    en: message.value,
    ta: `வணக்கம் ${customer}, ${reference} விலைப்பட்டியலுக்கான ${amount} இன்னும் நிலுவையில் உள்ளது. எப்போது செலுத்த முடியும் என்பதைத் தெரிவிக்க முடியுமா? நன்றி.`,
    hi: `नमस्ते ${customer}, चालान ${reference} की ${amount} राशि बकाया है। कृपया भुगतान की संभावित तारीख बताएं। धन्यवाद।`,
  };

  function resetApproval() {
    approve.checked = false;
    copy.disabled = true;
    status.textContent = "";
  }

  language.addEventListener("change", () => {
    message.value = drafts[language.value];
    message.lang = language.value;
    resetApproval();
  });
  message.addEventListener("input", resetApproval);
  approve.addEventListener("change", () => {
    copy.disabled = !approve.checked || !message.value.trim();
  });
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(message.value);
      status.textContent = "Reminder copied.";
    } catch {
      message.select();
      status.textContent = "Reminder selected. Use your device’s copy command.";
    }
  });
}
document.querySelector("#toggle").onclick = () =>
  document.body.classList.toggle("compact");
document.querySelector("#search")?.addEventListener("input", (event) => {
  for (const row of document.querySelectorAll("#invoices tbody tr")) {
    row.hidden = !row.cells[0].textContent
      .toLowerCase()
      .includes(event.target.value.toLowerCase());
  }
});
document
  .querySelectorAll(".remove")
  .forEach(
    (form) =>
      (form.onsubmit = () => confirm("Remove this payable from the forecast?")),
  );
