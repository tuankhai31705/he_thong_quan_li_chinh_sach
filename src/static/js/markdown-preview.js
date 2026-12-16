// Server-side Markdown preview: the server renders and sanitizes (nh3); the client only shows the result.
(function () {
  "use strict";
  var button = document.getElementById("md-preview-button");
  if (!button) { return; }
  var source = document.getElementById(button.dataset.source);
  var target = document.getElementById(button.dataset.target);
  button.addEventListener("click", function () {
    var body = new URLSearchParams();
    body.set("text", source.value);
    fetch(button.dataset.url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRFToken": button.dataset.csrf, "Content-Type": "application/x-www-form-urlencoded" },
      body: body.toString()
    }).then(function (r) {
      if (!r.ok) { throw new Error("preview failed"); }
      return r.text();
    }).then(function (html) {
      target.innerHTML = html; // sanitized server-side with an allow-list
      target.hidden = false;
    }).catch(function () {
      target.textContent = "Không thể xem trước. Hãy thử lại.";
      target.hidden = false;
    });
  });
})();
