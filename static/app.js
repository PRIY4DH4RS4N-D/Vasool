const message = document.querySelector("#message");
if (message) {
  const language = document.querySelector("#language");
  const approve = document.querySelector("#approve");
  const copy = document.querySelector("#copy");
  const status = document.querySelector("#copy-status");
  const { customer, reference, amount, due } = message.dataset;
  const drafts = {
    en: message.value,
    ta: `வணக்கம் ${customer}, ${reference} விலைப்பட்டியல் (கடைசி தேதி ${due}) தொடர்பாக ${amount} இன்னும் நிலுவையில் உள்ளது. எப்போது செலுத்த முடியும் என்பதைத் தெரிவிக்க முடியுமா? நன்றி.`,
    hi: `नमस्ते ${customer}, चालान ${reference} (देय तिथि ${due}) की ${amount} राशि बकाया है। कृपया भुगतान की संभावित तारीख बताएं। धन्यवाद।`,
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
const navToggle = document.querySelector("#toggle");
const narrowNav = matchMedia("(max-width: 760px)");
function setCompact(compact) {
  document.body.classList.toggle("compact", compact);
  navToggle.setAttribute("aria-expanded", String(!compact));
}
setCompact(narrowNav.matches);
narrowNav.addEventListener("change", (e) => setCompact(e.matches));
navToggle.onclick = () =>
  setCompact(!document.body.classList.contains("compact"));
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

const restartForm = document.querySelector(".restart");
if (restartForm) {
  restartForm.onsubmit = () =>
    confirm("Start a fresh demo and expire these buyer links?");
}
if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const appear = new IntersectionObserver((entries, observer) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.animate(
        [
          { opacity: 0.35, transform: "translateY(14px)" },
          { opacity: 1, transform: "none" },
        ],
        { duration: 380, easing: "cubic-bezier(.16,.8,.3,1)" },
      );
      observer.unobserve(entry.target);
    }
  });
  document
    .querySelectorAll("main > .section, .metrics article")
    .forEach((element) => appear.observe(element));
}
const calculator = document.querySelector("#discount");
if (calculator) {
  const format = new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
  });
  const result = calculator.querySelector("output");
  function compareCosts() {
    if (!calculator.checkValidity()) {
      result.textContent = "Check the percentages and whole days.";
      return;
    }
    const values = new FormData(calculator);
    const principal = BigInt(calculator.dataset.paise);
    const points = (field) =>
      BigInt(Math.round(Number(values.get(field)) * 100));
    const cost = (principal * points("discount") + 5000n) / 10000n;
    const waiting =
      (principal * points("rate") * BigInt(Number(values.get("days"))) +
        1825000n) /
      3650000n;
    const display = (value) => format.format(Number(value) / 100);
    const decision =
      cost > 0n && waiting > cost
        ? "Consider offering it. Estimated saving " + display(waiting - cost)
        : "Keep the full amount.";
    result.textContent =
      "Discount cost " +
      display(cost) +
      " · Waiting cost " +
      display(waiting) +
      " · " +
      decision;
  }
  calculator.oninput = compareCosts;
  calculator.onsubmit = (event) => event.preventDefault();
  compareCosts();
}

if (document.body.dataset.balance) {
  let edited = false,
    checking = false;
  document.addEventListener("input", (event) => {
    if (event.target.closest("form")) edited = true;
  });
  async function checkBalance() {
    if (document.hidden || checking || document.querySelector("dialog[open]"))
      return;
    checking = true;
    try {
      const response = await fetch("/api/v1/balance", { cache: "no-store" });
      if (!response.ok) return;
      const snapshot = await response.json();
      if (String(snapshot.balance_paise) !== document.body.dataset.balance) {
        if (!edited) location.reload();
        else if (!document.querySelector("#cashChanged")) {
          const link = document.createElement("a");
          link.id = "cashChanged";
          link.className = "notice";
          link.href = location.href.split("#")[0];
          link.textContent =
            "Cash changed. Reload to update the forecast and discard unsaved edits.";
          document.querySelector("header").after(link);
        }
      }
    } catch {
    } finally {
      checking = false;
    }
  }
  window.addEventListener("focus", checkBalance);
  window.addEventListener("pageshow", (e) => {
    if (e.persisted) checkBalance();
  });
  setInterval(checkBalance, 10000);
}

const plan = document.querySelector("#coveragePlan");
if (plan) {
  const preview = () => {
    const chosen = [...plan.querySelectorAll("input:checked")];
    const total = chosen.reduce(
      (sum, box) => sum + Number(box.dataset.amount),
      0,
    );
    const balance = total - Number(plan.dataset.gap);
    const amount = new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      minimumFractionDigits: 0,
      maximumFractionDigits: 2,
    }).format(Math.abs(balance) / 100);
    plan.querySelector("output").textContent =
      balance < 0
        ? amount + " still needed"
        : balance === 0
          ? "Gap covered exactly"
          : amount + " above zero on deadline";
    plan.querySelector("button").disabled = !chosen.length;
  };
  plan.addEventListener("change", preview);
  window.addEventListener("pageshow", preview);
  preview();
}
