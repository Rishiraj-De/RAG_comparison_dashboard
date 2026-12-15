

function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function ShinyText(element, text, { speed = 2, angle = 120, shineWidth = 40 } = {}) {
  element.textContent = text;

  if (prefersReducedMotion()) {
    element.classList.add("shiny-still");
    return () => element.classList.remove("shiny-still");
  }

  element.classList.add("shiny-text");
  const start = performance.now();
  let running = true;

  function frame(now) {
    if (!running) return;

    const t = ((now - start) / (speed * 1000)) % 1;
    const eased = 0.5 - Math.cos(Math.PI * t) / 2;
    const position = 100 + shineWidth - eased * (100 + 2 * shineWidth);

    const half = shineWidth / 2;
    element.style.backgroundImage =
      `linear-gradient(${angle}deg, var(--shine-base) ${position - half}%, ` +
      `var(--shine-light) ${position}%, var(--shine-base) ${position + half}%)`;

    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  return function stop() {
    running = false;
    element.classList.remove("shiny-text");
    element.style.backgroundImage = "";
  };
}

function CountUp(element, { to, from = 0, duration = 1, format = (n) => n.toFixed(2) } = {}) {
  if (to === null || to === undefined) {
    element.textContent = "N/A";
    return;
  }
  if (prefersReducedMotion() || from === to) {
    element.textContent = format(to);
    return;
  }

  const start = performance.now();

  function frame(now) {
    const progress = Math.min(1, (now - start) / (duration * 1000));
    const eased = 1 - Math.pow(1 - progress, 3);
    element.textContent = format(from + (to - from) * eased);
    if (progress < 1) requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}

function SpotlightCard(element, { size = 240 } = {}) {
  element.classList.add("spotlight-card");
  element.style.setProperty("--spot-size", `${size}px`);

  function follow(event) {
    const box = element.getBoundingClientRect();
    element.style.setProperty("--spot-x", `${event.clientX - box.left}px`);
    element.style.setProperty("--spot-y", `${event.clientY - box.top}px`);
  }

  element.addEventListener("pointermove", follow);
  element.addEventListener("dragover", follow);
}
