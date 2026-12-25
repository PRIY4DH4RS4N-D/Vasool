const canvas = document.querySelector("#forecast");
if (canvas) {
  const points = JSON.parse(canvas.dataset.points);
  const context = canvas.getContext("2d");
  const min = Math.min(0, ...points);
  const max = Math.max(1, ...points);
  const currency = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0, notation: "compact" });

  new ResizeObserver(() => {
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = width * ratio;
    canvas.height = height * ratio;
    context.scale(ratio, ratio);
    const x = index => 66 + index * (width - 78) / (points.length - 1);
    const y = value => 14 + (max - value) * (height - 42) / (max - min);
    context.font = "11px system-ui";
    for (const level of new Set([min, 0, max])) {
      context.strokeStyle = level === 0 ? "#a98171" : "#383b4c";
      context.beginPath();
      context.moveTo(x(0), y(level));
      context.lineTo(x(points.length - 1), y(level));
      context.stroke();
      context.fillStyle = "#bac3d6";
      context.fillText(currency.format(level / 100), 0, y(level) + 4);
    }
    context.beginPath();
    points.forEach((value, index) => {
      if (index === 0) context.moveTo(x(index), y(value));
      else context.lineTo(x(index), y(value));
    });
    context.strokeStyle = "#61e3bb";
    context.lineWidth = 3;
    context.stroke();
    context.fillText(canvas.dataset.first, x(0), height - 8);
    context.textAlign = "right";
    context.fillText(canvas.dataset.last, x(points.length - 1), height - 8);
  }).observe(canvas);
}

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
document.querySelector("#toggle").onclick = () => document.body.classList.toggle("compact");
document.querySelector("#search")?.addEventListener("input", event => {
  for (const row of document.querySelectorAll("#invoices tbody tr")) {
    row.hidden = !row.cells[0].textContent.toLowerCase().includes(event.target.value.toLowerCase());
  }
});
document.querySelectorAll(".remove").forEach(form => form.onsubmit = () => confirm("Remove this payable from the forecast?"));
