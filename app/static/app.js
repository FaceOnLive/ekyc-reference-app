(() => {
  const form = document.getElementById("f"), btn = document.getElementById("go"), msg = document.getElementById("msg");
  const out = document.getElementById("out"), decision = document.getElementById("decision");
  const reasons = document.getElementById("reasons"), steps = document.getElementById("steps");

  function text(tag, s, cls) { const e = document.createElement(tag); e.textContent = s; if (cls) e.className = cls; return e; }

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    btn.disabled = true; out.hidden = true; msg.textContent = "Checking: this takes a few seconds…";
    try {
      const res = await fetch("/api/kyc", { method: "POST", body: new FormData(form) });
      const body = await res.json();
      if (!res.ok) throw new Error(body.detail || ("HTTP " + res.status));
      decision.textContent = body.decision; decision.className = "badge " + body.decision;
      reasons.replaceChildren(...body.reasons.map((r) => text("li", r)));
      steps.replaceChildren(...body.steps.map((s) => {
        const li = text("li", s.title + ": " + (s.skipped ? "skipped" : s.passed ? "passed" : "failed"), s.skipped ? "skip" : s.passed ? "ok" : "no");
        li.append(text("small", s.detail));
        return li;
      }));
      out.hidden = false; msg.textContent = "";
    } catch (e) {
      msg.textContent = "Error: " + e.message;
    } finally {
      btn.disabled = false;
    }
  });
})();
