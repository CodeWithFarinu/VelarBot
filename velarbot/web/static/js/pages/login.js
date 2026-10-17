const f = document.getElementById("f"), pw = document.getElementById("pw"),
      err = document.getElementById("err"), btn = document.getElementById("btn");

f.addEventListener("submit", async e => {
    e.preventDefault();
    err.textContent = "";
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner animate-spin"></i><span>Checking...</span>';
    try {
        const r = await fetch("/login", {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-Requested-With": "dash" },
            body: JSON.stringify({ password: pw.value }),
        });
        const j = await r.json().catch(() => ({}));
        if (r.ok) { location.replace("/"); return; }
        err.textContent = j.error || "Login failed";
        pw.select();
    } catch (_) {
        err.textContent = "Cannot reach the server";
    }
    btn.disabled = false;
    btn.innerHTML = "<span>Authenticate</span>";
});
