const select = (selector) => document.querySelector(selector);
const format = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});
const hero = select("#top");
const canvas = select("canvas");
const ctx = canvas.getContext("2d");
const stack = select(".stack");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const motion = select("#motion");
const articles = [...document.querySelectorAll("article")];
const bars = document.querySelectorAll(".bars span");
const states = [
  [0, "Two buyers could cover the gap."],
  [0, "Kurinji alone could cover the gap."],
  [32000, "₹20,000 remains on Kurinji’s invoice."],
  [52000, "The close still depends on Kaveri."],
];
const opening = 68000;
const scheduled = 200000;
const expected = 80000;
function showCash(element, value) {
  element.textContent = format.format(value).replace("-", "−");
  element.style.color = value < 0 ? "#ff978c" : "#77f4c2";
}
function scenario() {
  const payment = Number(select("#payment").value);
  select("#amount").textContent = format.format(payment);
  showCash(
    select("output"),
    opening + payment + (select("#late").checked ? 0 : expected) - scheduled,
  );
}
select("#payment").oninput = scenario;
select("#late").onchange = scenario;
scenario();

let current = -1;
function chapter() {
  const target = innerWidth <= 740 ? (innerHeight + select(".sticky").offsetHeight) / 2 : innerHeight / 2;
  const distances = articles.map((article) => {
    const rect = article.getBoundingClientRect();
    return Math.abs(rect.top + rect.height / 2 - target);
  });
  const next = distances.indexOf(Math.min(...distances));
  if (next === current) return;
  current = next;
  articles.forEach((article, index) =>
    article.classList.toggle("active", index === next),
  );
  const [payment, note] = states[next];
  const available = opening + payment;
  const close = available + expected - scheduled;
  select("#available").textContent = format.format(available);
  showCash(select("#close"), close);
  select("#note").textContent = note;
  [available, expected, -close].forEach(
    (value, index) => (bars[index].style.flexGrow = value),
  );
}
chapter();
addEventListener("scroll", chapter, { passive: true });
const observer = new IntersectionObserver(
  (entries) => {
    for (const entry of entries)
      if (entry.isIntersecting) {
        entry.target.classList.add("visible");
        observer.unobserve(entry.target);
      }
  },
  { threshold: 0.15 },
);
document
  .querySelectorAll(".reveal")
  .forEach((section) => observer.observe(section));

let width,
  height,
  frame,
  last = 0,
  phase = 0,
  paused = reduced.matches;
let x = 0,
  y = 0,
  tx = 0,
  ty = 0;
function resize() {
  const ratio = Math.min(devicePixelRatio, 1.5);
  width = hero.clientWidth;
  height = hero.clientHeight;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  chapter();
  render();
}
function render() {
  ctx.clearRect(0, 0, width, height);
  const mobile = width <= 740;
  const glow = ctx.createLinearGradient(0, 0, width, 0);
  glow.addColorStop(0, "rgba(80,226,200,0)");
  glow.addColorStop(0.39, "rgba(80,226,200,.055)");
  glow.addColorStop(0.68, "rgba(105,255,195,.56)");
  glow.addColorStop(1, "rgba(108,219,235,.34)");
  ctx.strokeStyle = glow;
  ctx.lineWidth = 0.85;
  for (let row = 0; row < 68; row++) {
    const f = row / 67;
    ctx.beginPath();
    for (let step = 0; step <= 120; step++) {
      const u = step / 120;
      const wave = Math.sin(u * 6.7 + phase * 0.45 + f * 1.7);
      const fold = Math.cos(u * 9.6 + f * 2.4 - phase * 0.31);
      const base = mobile ? 0.75 : 0.54;
      const offset = wave * 0.16 + fold * 0.11 + (f - 0.5) * 0.33 + y * 0.035;
      ctx.lineTo(width * u, height * (base + offset * (mobile ? 0.52 : 1)));
    }
    ctx.stroke();
  }
  const scroll = paused ? 0 : Math.min(scrollY / height, 1);
  stack.style.transform =
    "translateY(" +
    (Math.sin(phase) * 9 - scroll * 100) +
    "px) rotateX(" +
    (18 - y * 10 + scroll * 24) +
    "deg) rotateY(" +
    (-28 + x * 14) +
    "deg) rotateZ(" +
    (13 + scroll * 13) +
    "deg)";
}
function tick(now) {
  if (paused || document.hidden || scrollY >= height) return;
  frame = requestAnimationFrame(tick);
  if (now - last < 30) return;
  phase += Math.min(now - last, 60) * 0.001;
  last = now;
  x += (tx - x) * 0.08;
  y += (ty - y) * 0.08;
  render();
}
function restart() {
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(tick);
}
function syncMotion() {
  document.body.classList.toggle("paused", paused && !reduced.matches);
  motion.setAttribute(
    "aria-label",
    paused ? "Play animation" : "Pause animation",
  );
  motion.replaceChildren(
    lucide.createElement(paused ? lucide.icons.Play : lucide.icons.Pause),
  );
  restart();
}
hero.onpointermove = (e) => {
  tx = e.clientX / width - 0.5;
  ty = e.clientY / height - 0.5;
};
hero.onpointerleave = () => {
  tx = ty = 0;
};
motion.onclick = () => {
  paused = !paused;
  syncMotion();
};
reduced.onchange = () => {
  paused = reduced.matches;
  syncMotion();
};
document.addEventListener("visibilitychange", restart);
new IntersectionObserver(restart).observe(hero);
new ResizeObserver(resize).observe(hero);
lucide.createIcons();
resize();
syncMotion();
