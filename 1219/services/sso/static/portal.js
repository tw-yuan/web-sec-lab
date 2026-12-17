(() => {
  const img = document.getElementById("imgCaptcha");
  const hid = document.getElementById("hidCaptchaId");
  const txt = document.getElementById("txtCaptcha");
  if (!img || !hid) return;
  const renew = async () => {
    const r = await fetch("/Portal/Captcha.ashx?renew=1", { cache: "no-store", credentials: "same-origin" });
    if (!r.ok) return;
    const { id } = await r.json();
    hid.value = id;
    img.src = "/Portal/Captcha.ashx?id=" + encodeURIComponent(id);
    if (txt) { txt.value = ""; txt.focus(); }
  };
  img.addEventListener("click", renew);
  document.querySelectorAll("[data-captcha-renew]").forEach((b) => b.addEventListener("click", renew));
})();
