// Drop-in replacement for the FormSubmit action on every form.
// Usage: <form data-form-mail="learn-toolstack"> ...same fields... </form>
//        <script src="/form-mail.js" defer></script>
// Shows a premium thank-you state in place; on failure shows an honest
// error with the direct email, never a fake success.
(function () {
  var ENDPOINT = "https://form-mail.jnuwan453.workers.dev/submit";
  document.querySelectorAll("form[data-form-mail]").forEach(function (form) {
    var loadedAt = Date.now();
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var btn = form.querySelector("button[type=submit]");
      var original = btn ? btn.textContent : "";
      if (btn) { btn.disabled = true; btn.textContent = "Sending…"; }
      var data = new FormData(form);
      data.set("form_type", form.getAttribute("data-form-mail"));
      data.set("_t", String(loadedAt));
      fetch(ENDPOINT, { method: "POST", body: data })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok && j.ok, j: j }; }); })
        .then(function (res) {
          if (res.ok) {
            form.innerHTML =
              '<div class="form-thanks" role="status">' +
              "<h3>Thank you — your request is on its way.</h3>" +
              "<p>We read every request. If you left your email, we can reply to you directly.</p></div>";
          } else { throw new Error("send"); }
        })
        .catch(function () {
          if (btn) { btn.disabled = false; btn.textContent = original; }
          var note = form.querySelector(".form-error");
          if (!note) {
            note = document.createElement("p");
            note.className = "form-error";
            note.setAttribute("role", "alert");
            form.appendChild(note);
          }
          note.textContent = "Sorry, that did not send. Please try again, or email us at contact@thetoolstackreviews.com.";
        });
    });
  });
})();
