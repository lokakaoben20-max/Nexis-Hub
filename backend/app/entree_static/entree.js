// Le jeton est après le « # » : il reste dans ce navigateur. Le bouton le
// passe à l'app, qui est la seule à pouvoir s'en servir (clé du téléphone).
(function () {
  "use strict";
  var token = location.hash.slice(1);
  if (!/^[A-Za-z0-9_-]{32}$/.test(token)) return;
  var phone = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
  document.getElementById("broken").hidden = true;
  document.getElementById(phone ? "open" : "computer").hidden = false;
  if (phone) document.getElementById("button").href = "nexishub://entrer?t=" + token;
})();
