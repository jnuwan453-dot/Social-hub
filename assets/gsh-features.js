(function(){
  "use strict";
  var KEY = "gsh-saved-reads";
  var ARTICLE = window.GSH_ARTICLE || {};
  function getSaved(){
    try { var v = JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(v) ? v : []; }
    catch(e){ return []; }
  }
  function setSaved(list){ try { localStorage.setItem(KEY, JSON.stringify(list)); } catch(e){} }
  function isSaved(){ return getSaved().some(function(i){ return i.url === ARTICLE.url; }); }
  var toastTimer = null;
  function toast(msg){
    var t = document.getElementById("gsh-toast");
    t.textContent = msg; t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function(){ t.classList.remove("show"); }, 3200);
  }
  function refresh(){
    var saved = isSaved(), list = getSaved();
    var btn = document.getElementById("gsh-save-btn");
    btn.setAttribute("aria-pressed", saved ? "true" : "false");
    document.getElementById("gsh-save-label").textContent = saved ? "Saved ✓" : "Save for Later";
    document.getElementById("gsh-saved-count").textContent = String(list.length);
  }
  function toggleSave(){
    var list = getSaved();
    if (isSaved()) {
      setSaved(list.filter(function(i){ return i.url !== ARTICLE.url; }));
      toast("Removed from your saved reads.");
    } else {
      list.unshift({ title: ARTICLE.title, url: ARTICLE.url, date: (function(d){return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");})(new Date()) });
      setSaved(list);
      toast("Saved. Find it any time under My Saved Reads.");
    }
    refresh(); renderSaved();
  }
  function esc(s){ return String(s).replace(/[&<>"']/g, function(c){
    return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  function renderSaved(){
    var list = getSaved(), body = document.getElementById("gsh-saved-body");
    if (!list.length) {
      body.innerHTML = '<div class="gsh-empty"><span class="gsh-empty-ico" aria-hidden="true">🔖</span>' +
        '<strong>Nothing saved yet</strong>Tap “Save for Later” on any article and it will wait for you here — on this device only.</div>';
      return;
    }
    body.innerHTML = '<ul class="gsh-saved-list">' + list.map(function(i){
      return '<li class="gsh-saved-item"><div class="gsh-saved-main">' +
        '<a class="gsh-saved-title" href="' + esc(i.url) + '">' + esc(i.title) + '</a>' +
        '<div class="gsh-saved-meta">Saved ' + esc(i.date) + ' · ' + esc(i.url) + '</div></div>' +
        '<button type="button" class="gsh-remove" data-remove="' + esc(i.url) + '">Remove</button></li>';
    }).join("") + '</ul>';
    Array.prototype.forEach.call(body.querySelectorAll("[data-remove]"), function(b){
      b.addEventListener("click", function(){
        setSaved(getSaved().filter(function(i){ return i.url !== b.getAttribute("data-remove"); }));
        refresh(); renderSaved(); toast("Removed from your saved reads.");
      });
    });
  }
  function openModal(){ renderSaved(); document.getElementById("gsh-modal-backdrop").classList.add("open");
    document.getElementById("gsh-modal-close").focus(); }
  function closeModal(){ document.getElementById("gsh-modal-backdrop").classList.remove("open"); }

  function buildCitation(){
    return 'Janaka, Nuwan. "' + ARTICLE.title + '." Global Social Hub, ' + ARTICLE.dateLabel + '. ' + ARTICLE.url;
  }
  function copyText(text){
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).catch(function(){ return legacyCopy(text); });
    }
    return legacyCopy(text);
  }
  function legacyCopy(text){
    return new Promise(function(resolve, reject){
      var ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly","");
      ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy") ? resolve() : reject(new Error("copy failed")); }
      catch(e){ reject(e); }
      document.body.removeChild(ta);
    });
  }
  function copyCitation(){
    copyText(buildCitation()).then(function(){
      toast("Citation copied — paste it anywhere.");
    }).catch(function(){
      toast("Copy did not work in this browser — please copy the article link instead.");
    });
  }

  /* ---- Shareable fact card: 1080x1080 PNG drawn on canvas ---- */
  function wrapLines(ctx, text, maxWidth){
    var words = text.split(/\s+/), lines = [], line = "";
    words.forEach(function(w){
      var test = line ? line + " " + w : w;
      if (ctx.measureText(test).width > maxWidth && line) { lines.push(line); line = w; }
      else line = test;
    });
    if (line) lines.push(line);
    return lines;
  }
  var factImg = new Image(); factImg.src = ARTICLE.image || ""; /* embedded so canvas export works on file:// sample; live same-origin file also works */
  function drawFactCard(){
    var S = 1080, c = document.createElement("canvas");
    c.width = S; c.height = S;
    var ctx = c.getContext("2d");
    var g = ctx.createLinearGradient(0, 0, S, S);
    g.addColorStop(0, "#081426"); g.addColorStop(0.55, "#10294d"); g.addColorStop(1, "#1b3f6e");
    ctx.fillStyle = g; ctx.fillRect(0, 0, S, S);
    if (factImg.complete && factImg.naturalWidth) {
      var sc = Math.max(S / factImg.naturalWidth, S / factImg.naturalHeight);
      var dw = factImg.naturalWidth * sc, dh = factImg.naturalHeight * sc;
      ctx.drawImage(factImg, (S - dw) / 2, (S - dh) / 2, dw, dh);
      var ov = ctx.createLinearGradient(0, 0, 0, S);
      ov.addColorStop(0, "rgba(6,16,32,.72)"); ov.addColorStop(0.45, "rgba(6,16,32,.55)");
      ov.addColorStop(1, "rgba(6,16,32,.88)");
      ctx.fillStyle = ov; ctx.fillRect(0, 0, S, S);
    }
    /* deterministic starfield */
    var seed = 42;
    function rnd(){ seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; }
    for (var i = 0; i < 220; i++) {
      ctx.globalAlpha = 0.25 + rnd() * 0.75;
      ctx.fillStyle = "#ffffff";
      ctx.beginPath(); ctx.arc(rnd() * S, rnd() * S, 0.8 + rnd() * 1.9, 0, Math.PI * 2); ctx.fill();
    }
    ctx.globalAlpha = 1;
    ctx.fillStyle = "rgba(120,100,70,.55)";
    [[895,110,14],[945,150,10],[915,165,8],[950,105,7]].forEach(function(cr){
      ctx.beginPath(); ctx.arc(cr[0], cr[1], cr[2], 0, Math.PI * 2); ctx.fill(); });
    var pad = 92, maxW = S - pad * 2;
    /* brand row */
    ctx.fillStyle = "#d94b52";
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(pad, 84, 86, 86, 18); else ctx.rect(pad, 84, 86, 86);
    ctx.fill();
    ctx.fillStyle = "#ffffff"; ctx.font = "bold 34px Georgia, serif";
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText("GSH", pad + 43, 129);
    ctx.textAlign = "left";
    ctx.font = "bold 44px Georgia, serif"; ctx.fillStyle = "#ffffff";
    ctx.fillText("Global Social ", pad + 112, 118);
    var gw = ctx.measureText("Global Social ").width;
    ctx.fillStyle = "#f5b942"; ctx.fillText("Hub", pad + 112 + gw, 118);
    ctx.font = "bold 23px Arial"; ctx.fillStyle = "#bcd2f2";
    ctx.fillText("S P A C E   ·   S C I E N C E   ·   D I S C O V E R I E S", pad + 114, 158);
    /* kicker + gold rule */
    ctx.fillStyle = "#f5b942"; ctx.fillRect(pad, 268, 84, 7);
    ctx.font = "bold 27px Arial"; ctx.fillStyle = "#f5b942";
    ctx.fillText("DID YOU KNOW?", pad, 322);
    /* fact text: shrink until it fits its box, so no word is ever cropped */
    var size = 66, lines = [], lineH = 0;
    while (size > 30) {
      ctx.font = "bold " + size + "px Georgia, serif";
      lines = wrapLines(ctx, ARTICLE.fact, maxW);
      lineH = Math.round(size * 1.32);
      if (lines.length * lineH <= 430) break;
      size -= 4;
    }
    ctx.fillStyle = "#ffffff"; ctx.textBaseline = "alphabetic";
    var y = 412;
    lines.forEach(function(l){ ctx.fillText(l, pad, y); y += lineH; });
    /* context line */
    ctx.font = "29px Arial"; ctx.fillStyle = "#bcd2f2";
    wrapLines(ctx, ARTICLE.title || "", maxW)
      .forEach(function(l){ ctx.fillText(l, pad, y + 26); y += 40; });
    /* footer */
    ctx.fillStyle = "rgba(255,255,255,.22)"; ctx.fillRect(pad, 928, maxW, 2);
    ctx.font = "bold 31px Arial"; ctx.fillStyle = "#ffffff";
    ctx.fillText("theglobalsocialhub.com", pad, 982);
    ctx.font = "26px Arial"; ctx.fillStyle = "#bcd2f2";
    ctx.fillText("Read the full story \u2192", pad, 1024);
    return c;
  }
  function downloadFactCard(){
    var c = drawFactCard();
    var done = function(href){
      var a = document.createElement("a");
      a.href = href; a.download = "global-social-hub-" + (ARTICLE.slug || "article") + "-fact-card.png";
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      toast("Fact card downloaded — share it anywhere.");
    };
    if (c.toBlob) {
      c.toBlob(function(blob){
        if (blob) { var u = URL.createObjectURL(blob); done(u);
          setTimeout(function(){ URL.revokeObjectURL(u); }, 4000); }
        else done(c.toDataURL("image/png"));
      }, "image/png");
    } else done(c.toDataURL("image/png"));
  }

  document.getElementById("gsh-save-btn").addEventListener("click", toggleSave);
  document.getElementById("gsh-saved-btn").addEventListener("click", openModal);
  document.getElementById("gsh-modal-close").addEventListener("click", closeModal);
  document.getElementById("gsh-modal-backdrop").addEventListener("click", function(e){
    if (e.target === this) closeModal(); });
  document.addEventListener("keydown", function(e){ if (e.key === "Escape") closeModal(); });
  document.getElementById("gsh-cite-btn").addEventListener("click", copyCitation);
  document.getElementById("gsh-fact-btn").addEventListener("click", downloadFactCard);
  document.getElementById("gsh-print-btn").addEventListener("click", function(){ window.print(); });
  refresh();
  window.GSHFeatures = { getSaved: getSaved, isSaved: isSaved, toggleSave: toggleSave,
    buildCitation: buildCitation, drawFactCard: drawFactCard, openModal: openModal, KEY: KEY };
})();