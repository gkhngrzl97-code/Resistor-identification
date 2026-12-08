const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let web, stream, votes = [], current = null;

async function boot() {
  try {
    const py = await loadPyodide();
    await py.loadPackage(["numpy", "opencv-python"]);
    for (const f of ["resistor_codes.py", "neural.py", "resistor_vision.py", "web.py", "resistor_net.npz"]) {
      const r = await fetch(f, {cache: "no-cache"});
      if (!r.ok) throw new Error(f + " олдсонгүй");
      py.FS.writeFile(f, new Uint8Array(await r.arrayBuffer()));
    }
    py.runPython("import sys; sys.path.insert(0, '.')");
    web = py.pyimport("web");
    $("status").textContent = "Бэлэн.";
    $("pick").classList.remove("off");
    $("camBtn").disabled = false;
  } catch (e) { $("status").textContent = "Ачаалж чадсангүй: " + e.message; }
}

function pixels(source, sx, sy, sw, sh, maxSide) {
  const k = Math.min(1, maxSide / Math.max(sw, sh));
  const c = document.createElement("canvas");
  c.width = Math.round(sw * k); c.height = Math.round(sh * k);
  const g = c.getContext("2d", {willReadFrequently: true});
  g.drawImage(source, sx, sy, sw, sh, 0, 0, c.width, c.height);
  return [new Uint8Array(g.getImageData(0, 0, c.width, c.height).data.buffer), c.width, c.height];
}

$("file").onchange = async e => {
  const file = e.target.files[0];
  if (!file) return;
  stopCamera();
  $("status").textContent = "Шинжилж байна…";
  await new Promise(r => setTimeout(r, 50));
  try {
    const bmp = await createImageBitmap(file, {imageOrientation: "from-image"});
    const out = JSON.parse(web.photo(...pixels(bmp, 0, 0, bmp.width, bmp.height, 3200)));
    show(out);
    $("status").textContent = `${out.items.length} эсэргүүцэл олдлоо.`;
  } catch (err) { $("status").textContent = "Зураг уншиж чадсангүй (JPG/PNG оруулна уу): " + err.message; }
  e.target.value = "";
};

function row(it) {
  return `<div class="row ${it.ok ? "" : "bad"}"><img src="${it.crop}" alt=""><div><b>${it.no}. ${esc(it.name)}</b><p>${esc(it.ok ? it.colors.join(" - ") : it.note)}</p></div></div>`;
}

function show({annotated, items}) {
  const counts = {};
  items.forEach(i => counts[i.name] = (counts[i.name] || 0) + 1);
  const ok = items.filter(i => i.ok), bad = items.filter(i => !i.ok);
  $("result").innerHTML = `<h2>Үр дүн</h2><img src="${annotated}" alt="тэмдэглэсэн зураг">
    <table><tr><th>Эсэргүүцэл</th><th>Тоо ширхэг</th></tr>${Object.entries(counts).map(([n, c]) => `<tr><td>${esc(n)}</td><td>${c}</td></tr>`).join("")}</table>
    ${ok.map(row).join("")}
    ${bad.length ? "<h2>Танигдаагүй — тусад нь ялгаад камераар шалгана</h2>" + bad.map(row).join("") : ""}`;
  record(counts);
}

const load = () => { try { return JSON.parse(localStorage.getItem("resistorLog")) || {}; } catch { return {}; } };
function today() { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); }
function record(counts) {
  const log = load(), day = today();
  log[day] = log[day] || {};
  for (const [n, c] of Object.entries(counts)) log[day][n] = (log[day][n] || 0) + c;
  try { localStorage.setItem("resistorLog", JSON.stringify(log)); } catch {}
  draw(log);
}
function table(log) {
  const days = Object.keys(log).sort();
  const names = [...new Set(days.flatMap(d => Object.keys(log[d])))].sort();
  return [["Эсэргүүцэл", ...days], ...names.map(n => [n, ...days.map(d => log[d][n] || "")])];
}
function draw(log = load()) {
  $("log").innerHTML = table(log).map((r, i) => "<tr>" + r.map(c => i ? `<td>${esc(c)}</td>` : `<th>${esc(c)}</th>`).join("") + "</tr>").join("");
}
$("csv").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["﻿" + table(load()).map(r => r.join(",")).join("\n")], {type: "text/csv"}));
  a.download = "resistor_log.csv"; a.click();
};
$("clear").onclick = () => { if (confirm("Бүртгэлийг устгах уу?")) { localStorage.removeItem("resistorLog"); draw(); } };

function stopCamera() {
  if (stream) stream.getTracks().forEach(t => t.stop());
  stream = null; votes = []; current = null;
  $("cam").style.display = "none"; $("live").textContent = ""; $("keep").hidden = true;
  $("camBtn").textContent = "Камер нээх";
}
$("camBtn").onclick = async () => {
  if (stream) return stopCamera();
  try {
    stream = await navigator.mediaDevices.getUserMedia({video: {width: {ideal: 1280}, height: {ideal: 720}, facingMode: "environment"}});
  } catch (e) { $("status").textContent = "Камер нээгдсэнгүй: " + e.message; return; }
  $("video").srcObject = stream; await $("video").play();
  $("cam").style.display = "block"; $("camBtn").textContent = "Камер хаах";
  $("live").textContent = "Эсэргүүцлийн биеийг шар хүрээнд яг дүүргэж барина уу";
  tick(stream);
};
function tick(mine) {
  if (stream !== mine) return;
  const v = $("video"), w = v.videoWidth, h = v.videoHeight;
  if (w) {
    // resistor_vision.aim_box-той ижил хүрээ
    const gh = (w * .26 / 3.2) / h * 100;
    Object.assign($("guide").style, {left: "37%", width: "26%", top: (50 - gh / 2) + "%", height: gh + "%"});
    const it = JSON.parse(web.frame(...pixels(v, 0, 0, w, h, 1280)));
    votes.push(it && it.ok ? it.name : null); votes = votes.slice(-10);
    const count = {};
    votes.filter(Boolean).forEach(x => count[x] = (count[x] || 0) + 1);
    const [first, second] = Object.entries(count).sort((a, b) => b[1] - a[1]);
    current = first && first[1] >= 3 && (!second || first[1] >= 3 * second[1]) ? first[0] : null;
    $("live").textContent = current || "? — биеийг нь хүрээнд тааруулаад хөдөлгөлгүй барь";
    $("keep").hidden = !current;
  }
  setTimeout(() => tick(mine), 150);
}
$("keep").onclick = () => current && record({[current]: 1});

draw();
boot();
