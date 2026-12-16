"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const ADMIN = new URLSearchParams(location.search).has("admin");   // хөгжүүлэгчийн горим: сайтын хаяган дээр ?admin нэмнэ
document.body.classList.toggle("admin", ADMIN);

const HEX = {Black: "#161616", Brown: "#7b3f12", Red: "#d62828", Orange: "#f77f00", Yellow: "#fcdc2a", Green: "#2a9d3a",
  Blue: "#2a5fd6", Violet: "#8a4fd1", Grey: "#8d8d8d", White: "#f5f5f5", Gold: "#cfa43a", Silver: "#c0c0c8"};
const MN = {Black: "Хар", Brown: "Хүрэн", Red: "Улаан", Orange: "Улбар шар", Yellow: "Шар", Green: "Ногоон", Blue: "Цэнхэр",
  Violet: "Ягаан", Grey: "Саарал", White: "Цагаан", Gold: "Алт", Silver: "Мөнгө"};
const DIGITS = ["Black", "Brown", "Red", "Orange", "Yellow", "Green", "Blue", "Violet", "Grey", "White"];

function fmt(v) {
  const n = x => Number(x.toPrecision(6));
  return v >= 1e6 ? n(v / 1e6) + "MΩ" : v >= 1e3 ? n(v / 1e3) + "kΩ" : n(v) + "Ω";
}

/* ---------- Python ажилтан (Web Worker) ---------- */
const worker = new Worker("worker.js");
const pending = new Map();
let seq = 0, ready = false;
worker.onmessage = e => {
  const m = e.data;
  if (m.ready) { ready = true; $("status").textContent = "Бэлэн боллоо. Зураг оруулах эсвэл камераа асаана уу."; $("drop").classList.remove("off"); $("camBtn").disabled = false; return; }
  if (m.fatal) { $("status").textContent = "Ачаалж чадсангүй: " + m.fatal; return; }
  const p = pending.get(m.id);
  pending.delete(m.id);
  if (p) m.ok ? p.res(m.data) : p.rej(new Error(m.err));
};
worker.onerror = e => { $("status").textContent = "Боловсруулах хэсэгт алдаа гарлаа: " + e.message; };
function call(type, buf, w, h) {
  return new Promise((res, rej) => {
    const id = ++seq;
    pending.set(id, {res, rej});
    worker.postMessage({id, type, buf, w, h}, buf ? [buf.buffer] : []);
  });
}

function grab(source, sw, sh, maxSide, roi) {
  const [rx, ry, rw, rh] = roi || [0, 0, sw, sh];
  const k = Math.min(1, maxSide / Math.max(rw, rh));
  const c = document.createElement("canvas");
  c.width = Math.round(rw * k); c.height = Math.round(rh * k);
  const g = c.getContext("2d", {willReadFrequently: true});
  g.drawImage(source, rx, ry, rw, rh, 0, 0, c.width, c.height);
  return {canvas: c, buf: new Uint8Array(g.getImageData(0, 0, c.width, c.height).data), w: c.width, h: c.height};
}

/* ---------- Резисторын зураг ---------- */
const LAYOUT = {3: [85, 125, 165], 4: [72, 108, 144, 222], 5: [66, 96, 126, 156, 224], 6: [60, 88, 116, 144, 196, 236]};
function resistorSVG(colors, n) {
  n = n || colors.length || 4;
  const xs = LAYOUT[n] || LAYOUT[4];
  const bands = xs.map((x, i) => `<rect x="${x}" y="8" width="16" height="64" fill="${HEX[colors[i]] || "none"}" ${colors[i] ? "" : 'opacity="0"'}/>`).join("");
  return `<svg viewBox="0 0 300 80" role="img" aria-label="резистор"><path d="M0 40h34M266 40h34" stroke="#8d8d9a" stroke-width="5" stroke-linecap="round"/>
    <rect x="30" y="4" width="240" height="72" rx="34" fill="#efe1bd"/>${bands}<rect x="46" y="12" width="208" height="12" rx="6" fill="#fff" opacity=".35"/></svg>`;
}

/* ---------- Табууд ---------- */
function setTab(name) {
  document.querySelectorAll(".tab").forEach(b => b.classList.toggle("on", b.dataset.tab === name));
  $("tab-photo").hidden = name !== "photo";
  $("tab-cam").hidden = name !== "cam";
  if (name !== "cam") stopCamera();
}
document.querySelectorAll(".tab").forEach(b => b.onclick = () => setTab(b.dataset.tab));
document.querySelectorAll("[data-go]").forEach(a => a.addEventListener("click", () => setTab(a.dataset.go)));

/* ---------- Зургаар таних ---------- */
let photo = null;   // {items, groups, base}
$("file").onchange = e => { const f = e.target.files[0]; if (f) handleFile(f); e.target.value = ""; };
["dragover", "dragenter"].forEach(t => $("drop").addEventListener(t, e => { e.preventDefault(); $("drop").classList.add("over"); }));
["dragleave", "drop"].forEach(t => $("drop").addEventListener(t, e => { e.preventDefault(); $("drop").classList.remove("over"); }));
$("drop").addEventListener("drop", e => { const f = e.dataTransfer.files[0]; if (f) handleFile(f); });

async function handleFile(file) {
  if (!ready) return;
  $("busy").hidden = false; $("result").hidden = true;
  try {
    const bmp = await createImageBitmap(file, {imageOrientation: "from-image"});
    const g = grab(bmp, bmp.width, bmp.height, 2400);
    const out = JSON.parse(await call("photo", g.buf, g.w, g.h));
    photo = {items: out.items, groups: out.groups, base: g.canvas, sel: undefined};
    renderPhoto();
    record(Object.fromEntries(out.groups.map(x => [x.name, x.count])));
    report("зураг", out.items);
  } catch (err) {
    $("status").textContent = "Зургийг уншиж чадсангүй. JPG эсвэл PNG зураг оруулна уу: " + err.message;
  }
  $("busy").hidden = true;
}

function drawOverlay() {
  const v = $("view"), base = photo.base, ctx = v.getContext("2d");
  v.width = base.width; v.height = base.height;
  ctx.drawImage(base, 0, 0);
  const lw = Math.max(3, base.width / 320), colorOf = new Map(photo.groups.map(g => [g.value, g.color]));
  ctx.font = `700 ${Math.max(14, base.width / 55)}px system-ui, sans-serif`;
  ctx.textBaseline = "bottom";
  for (const it of photo.items) {
    const key = it.ok ? it.value : null;
    const active = photo.sel === undefined || photo.sel === key;
    ctx.globalAlpha = active ? 1 : 0.22;
    ctx.strokeStyle = colorOf.get(key) || "#ff5566"; ctx.lineWidth = lw;
    ctx.beginPath();
    it.box.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
    ctx.closePath(); ctx.stroke();
    const top = it.box.reduce((a, b) => b[1] < a[1] ? b : a), text = `#${it.no} ${it.ok ? it.name : "?"}`;
    const tw = ctx.measureText(text).width + 12, fs = Math.max(14, base.width / 55);
    ctx.fillStyle = ctx.strokeStyle;
    ctx.fillRect(top[0] - 2, top[1] - fs - 10, tw, fs + 8);
    ctx.fillStyle = "#1a0838"; ctx.fillText(text, top[0] + 4, top[1] - 6);
  }
  ctx.globalAlpha = 1;
}

function renderPhoto() {
  const {items, groups} = photo;
  const kinds = groups.filter(g => g.value !== null).length, unk = items.filter(i => !i.ok);
  $("total").textContent = items.length
    ? `${items.length} резистор олдлоо · ${kinds} өөр утга${unk.length ? " · " + unk.length + " танигдаагүй" : ""}`
    : "Резистор олдсонгүй. Цагаан цаасан дээр, ойроос, сайн гэрэлтэй үед зураг авна уу.";
  drawOverlay();
  $("groups").innerHTML = groups.filter(g => g.value !== null).map(g => {
    const first = items.find(i => i.no === g.numbers[0]);
    const thumbs = g.numbers.slice(0, 5).map(n => `<img src="${items.find(i => i.no === n).crop}" alt="">`).join("");
    return `<article class="gcard" data-v="${g.value}" style="--c:${g.color}">
      <header><span class="dot"></span><h4>${esc(g.name)}</h4><span class="x">${g.count} ширхэг</span></header>
      ${resistorSVG(first.colors, first.bands)}
      <p class="meta">${first.colors.map(c => MN[c] || c).join(" - ")} · ${esc(g.tol)} · ${first.bands} цагираг</p>
      <div class="chips">${g.numbers.map(n => `<span>№${n}</span>`).join("")}</div>
      <div class="thumbs">${thumbs}</div></article>`;
  }).join("");
  document.querySelectorAll(".gcard").forEach(card => card.onclick = () => {
    const v = Number(card.dataset.v);
    photo.sel = photo.sel === v ? undefined : v;
    document.querySelectorAll(".gcard").forEach(c => c.classList.toggle("on", Number(c.dataset.v) === photo.sel));
    drawOverlay();
  });
  $("unk").innerHTML = unk.length ? `<div class="unk"><h3>Танигдаагүй: ${unk.length}</h3>` + unk.map(i =>
    `<div class="urow"><img src="${i.crop}" alt=""><div><b>№${i.no}</b><div>${esc(i.note || "тодорхойгүй")}</div></div></div>`).join("") +
    "<p class=hint>Эдгээрийг камераар ойроос, бүтэн биеийг нь харуулж шалгана уу.</p></div>" : "";
  $("result").hidden = false;
  $("result").scrollIntoView({behavior: "smooth", block: "start"});
}

function download(name, blob) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
const csvBlob = rows => new Blob(["﻿" + rows.map(r => r.map(c => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\n")], {type: "text/csv"});
const colorsMn = cs => cs.map(c => MN[c] || c).join(" - ");

/* ---------- Google Sheet руу бүртгэх (config.js-д SHEET_URL тавьсан үед л) ---------- */
const devId = (() => { try { let d = localStorage.getItem("resistorDev"); if (!d) { d = Math.random().toString(36).slice(2, 10); localStorage.setItem("resistorDev", d); } return d; } catch { return "-"; } })();
function report(src, items) {
  if (!window.SHEET_URL || !items.length) return;
  const rows = items.map(i => ({src, name: itemName(i), colors: colorsMn(i.colors || []), tol: i.tol || "", bands: i.bands || "", conf: Math.round((i.conf || 0) * 100)}));
  try { fetch(window.SHEET_URL, {method: "POST", mode: "no-cors", keepalive: true, headers: {"Content-Type": "text/plain;charset=utf-8"}, body: JSON.stringify({dev: devId, rows})}).catch(() => {}); } catch {}
}
if (window.SHEET_URL) { const f = document.querySelector("footer"); f.textContent = "Таны зураг төхөөрөмжөөс гадагш гарахгүй, бүх тооцоог вэб хөтөч дээр гүйцэтгэнэ. Харин таньсан резисторын утгын мэдээлэл (зураггүй, нэргүй) бүртгэлийн зорилгоор цуглуулагдана."; }
const itemName = i => i.ok ? i.name : "Тодорхойгүй";
function photoSheets() {
  return [
    {name: "Нэгтгэл", widths: [16, 12, 40], rows: [["Эсэргүүцэл", "Ширхэг", "Дугаар"],
      ...photo.groups.map(g => [g.value === null ? "Тодорхойгүй" : g.name, g.count, g.numbers.map(n => "№" + n).join(", ")])]},
    {name: "Дэлгэрэнгүй", widths: [6, 16, 38, 10, 14, 18, 44], rows: [["№", "Эсэргүүцэл", "Цагирагийн өнгө", "Хүлцэл", "Цагирагийн тоо", "Итгэлийн түвшин (%)", "Тайлбар"],
      ...photo.items.map(i => [i.no, itemName(i), colorsMn(i.colors), i.tol, i.bands || "", Math.round((i.conf || 0) * 100), i.note])]},
  ];
}
$("dlPng").onclick = () => photo && $("view").toBlob(b => download("resistors_annotated.png", b));
$("dlXls").onclick = () => photo && download("resistors_" + today() + ".xlsx", xlsxBlob(photoSheets()));
$("dlSum").onclick = () => photo && download("resistor_summary.csv", csvBlob(photoSheets()[0].rows));
$("dlAll").onclick = () => photo && download("resistor_all.csv", csvBlob(photoSheets()[1].rows));

/* ---------- Камер ---------- */
let stream = null, roi = null, votes = [], current = null, lastSeen = 0, bestItem = null, reported = null;
$("camBtn").onclick = () => stream ? stopCamera() : startCamera();
$("camSel").onchange = async () => { if (stream) { stopCamera(); await startCamera(); } };

async function startCamera() {
  try {
    const dev = $("camSel").value;
    stream = await navigator.mediaDevices.getUserMedia({video: {...(dev ? {deviceId: {exact: dev}} : {}), width: {ideal: 2560}, height: {ideal: 1440}, frameRate: {ideal: 30}, facingMode: {ideal: "environment"}}});
  } catch (e) { $("live").textContent = "Камер нээгдсэнгүй: " + e.message; return; }
  const mine = stream;
  const trk = stream.getVideoTracks()[0];
  for (const c of [{focusMode: "continuous"}, {exposureMode: "continuous"}, {whiteBalanceMode: "continuous"}]) {
    try { await trk.applyConstraints({advanced: [c]}); } catch {}       // боломжтой бол авто фокус, гэрэл, цагаан тэнцвэр
  }
  try {                                                  // боломжит камерын жагсаалт (гадны вэб камер, утсыг камер болгосон гэх мэт)
    const sel = $("camSel"), cams = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === "videoinput");
    if (sel.options.length <= 1) cams.forEach((d, i) => sel.add(new Option(d.label || "Камер " + (i + 1), d.deviceId)));
  } catch {}
  let focusNote = "";
  try { const cap = trk.getCapabilities ? trk.getCapabilities() : {}; if (!cap.focusMode && !cap.focusDistance) focusNote = " · Энэ камер автомат фокусгүй тул резисторыг 25–40 см зайнаас барих, эсвэл утсаараа нээхийг зөвлөж байна"; } catch {}
  $("video").srcObject = stream; await $("video").play();
  $("camEmpty").hidden = true; $("camBtn").firstChild.textContent = "Камер хаах";
  $("live").textContent = "Резисторын бүтэн биеийг голын тасархай хүрээний орчимд барина уу" + focusNote;
  votes = []; current = null;
  await call("reset");
  while (stream === mine) {
    const v = $("video");
    if (v.videoWidth) {
      const vw = v.videoWidth, vh = v.videoHeight;
      const z = parseFloat($("zoom").value) || 1, f = 0.7 / z;
      roi = [vw * (1 - f) / 2, vh * (1 - f) / 2, vw * f, vh * f];      // голын 70% -ийг бүтэн нягтралаар уншина (жижиг резистор ч харагдана)
      const g = grab(v, vw, vh, 1000, roi);
      try { onFrame(JSON.parse(await call("frame", g.buf, g.w, g.h)), g.w, v, roi); }
      catch (e) { $("live").textContent = "Алдаа: " + e.message; await sleep(1000); }
    }
    await sleep(20);
  }
}

function stopCamera() {
  if (!stream) return;
  stream.getTracks().forEach(t => t.stop());
  stream = null; current = null; votes = []; reported = null;
  $("video").srcObject = null; $("camEmpty").hidden = false;
  $("camBtn").firstChild.textContent = "Камер асаах"; $("keep").hidden = true; $("live").textContent = "";
  const o = $("ov"); o.getContext("2d").clearRect(0, 0, o.width, o.height);
}

function onFrame(it, fw, video, roi) {
  const blurry = it && it.ok && (it.sharp ?? 1) < 0.55;     // хөдөлгөөнөөс бүдгэрсэн кадрыг саналд оруулахгүй
  if (!blurry) { votes.push(it && it.ok ? it.name : null); votes = votes.slice(-8); }
  const count = {};
  votes.filter(Boolean).forEach(x => count[x] = (count[x] || 0) + 1);
  const [first, second] = Object.entries(count).sort((a, b) => b[1] - a[1]);
  const cand = first && first[1] >= 3 && (!second || first[1] >= 2 * second[1]) ? first[0] : null;
  if (cand) { current = cand; lastSeen = performance.now(); if (it && it.ok && it.name === cand) bestItem = it; }
  else if (current && it && performance.now() - lastSeen < 1500) { /* хөдөлж байхад хоромхон алдагдвал өмнөх утгыг хадгална */ }
  else current = null;
  if (current && current !== reported) {                 // камераар баталгаажсан резисторыг Sheet-д нэг удаа автоматаар бүртгэнэ
    report("камер", [bestItem && bestItem.name === current ? bestItem : {ok: true, name: current, colors: []}]);
    reported = current;
  }
  if (!current) reported = null;
  $("live").textContent = !it ? "Резисторын бүтэн биеийг голын тасархай хүрээний орчимд барина уу"
    : current ? `${current}  ${it.tol || ""}` : `? ${it.ok ? it.name : (it.note || "уншиж байна")} (${Math.round((it.conf || 0) * 100)}%) — ${blurry ? "бүдгэрсэн байна, хөдөлгөөнгүй барина уу" : "хөдөлгөөнгүй барьж, бүх цагирагийг харуулна уу"}`;
  $("keep").hidden = !current;
  const o = $("ov"), cw = o.clientWidth, ch = o.clientHeight;
  o.width = cw; o.height = ch;
  const g = o.getContext("2d");
  g.clearRect(0, 0, cw, ch);
  const zf = 0.7 / (parseFloat($("zoom").value) || 1), gw = cw * zf * 0.42, gh = gw / 3.2;
  g.setLineDash([10, 8]); g.strokeStyle = "rgba(255,255,255,.55)"; g.lineWidth = 2;
  g.strokeRect((cw - gw) / 2, (ch - gh) / 2, gw, gh); g.setLineDash([]);
  if (!it) return;
  const s = Math.max(cw / video.videoWidth, ch / video.videoHeight), k = roi[2] / fw * s;
  const ox = (cw - video.videoWidth * s) / 2 + roi[0] * s, oy = (ch - video.videoHeight * s) / 2 + roi[1] * s;
  g.strokeStyle = current ? "#4cf0a4" : "#ffc247"; g.lineWidth = 4; g.lineJoin = "round";
  g.beginPath();
  it.box.forEach(([x, y], i) => i ? g.lineTo(x * k + ox, y * k + oy) : g.moveTo(x * k + ox, y * k + oy));
  g.closePath(); g.stroke();
}
$("keep").onclick = () => { if (!current) return; record({[current]: 1}); };

/* ---------- Бүртгэл ---------- */
const loadLog = () => { try { return JSON.parse(localStorage.getItem("resistorLog")) || {}; } catch { return {}; } };
const today = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
function record(counts) {
  const log = loadLog(), day = today();
  log[day] = log[day] || {};
  for (const [n, c] of Object.entries(counts)) log[day][n] = (log[day][n] || 0) + c;
  try { localStorage.setItem("resistorLog", JSON.stringify(log)); } catch {}
  drawLog();
}
function logRows() {
  const log = loadLog(), days = Object.keys(log).sort();
  const names = [...new Set(days.flatMap(d => Object.keys(log[d])))].sort();
  return [["Эсэргүүцэл", ...days], ...names.map(n => [n, ...days.map(d => log[d][n] || "")])];
}
function drawLog() {
  const rows = logRows();
  $("logTable").innerHTML = rows.length > 1 ? rows.map((r, i) => "<tr>" + r.map(c => i ? `<td>${esc(c)}</td>` : `<th>${esc(c)}</th>`).join("") + "</tr>").join("")
    : "<tr><td>Одоогоор бүртгэл байхгүй байна.</td></tr>";
}
const logSheet = () => { const r = logRows(); return {name: "Бүртгэл", widths: [18, ...r[0].slice(1).map(() => 14)],
  rows: r.map((row, i) => i ? row.map((c, j) => j && c !== "" ? Number(c) : c) : row)}; };
$("xls").onclick = () => { if (logRows().length < 2) { alert("Одоогоор бүртгэл байхгүй байна."); return; } download("resistor_log_" + today() + ".xlsx", xlsxBlob([logSheet()])); };
$("csv").onclick = () => download("resistor_log.csv", csvBlob(logRows()));
$("clear").onclick = () => { if (confirm("Бүх бүртгэлийг устгах уу?")) { localStorage.removeItem("resistorLog"); drawLog(); } };

/* ---------- Калькулятор ---------- */
const MULT = Object.fromEntries([...DIGITS.map((c, i) => [c, 10 ** i]), ["Gold", 0.1], ["Silver", 0.01]]);
const TOL = {Brown: 1, Red: 2, Green: 0.5, Blue: 0.25, Violet: 0.1, Grey: 0.05, Gold: 5, Silver: 10};
const PPM = {Black: 250, Brown: 100, Red: 50, Orange: 15, Yellow: 25, Green: 20, Blue: 10, Violet: 5, Grey: 1};
const D = {opts: DIGITS, label: "Цифр", info: c => DIGITS.indexOf(c)};
const M = {opts: [...DIGITS, "Gold", "Silver"], label: "Үржүүлэгч", info: c => "×" + MULT[c]};
const T = {opts: Object.keys(TOL), label: "Хүлцэл", info: c => "±" + TOL[c] + "%"};
const P = {opts: Object.keys(PPM), label: "Температурын коэффициент", info: c => PPM[c] + " ppm/°C"};
const KINDS = {3: [D, D, M], 4: [D, D, M, T], 5: [D, D, D, M, T], 6: [D, D, D, M, T, P]};
const DEFAULT = {3: ["Brown", "Black", "Red"], 4: ["Brown", "Black", "Red", "Gold"], 5: ["Brown", "Black", "Black", "Red", "Brown"],
  6: ["Brown", "Black", "Black", "Red", "Brown", "Brown"]};
let calcN = 4, pick = [...DEFAULT[4]];

function calcValue(n, c) {
  const nd = n >= 5 ? 3 : 2;
  const num = c.slice(0, nd).reduce((a, x) => a * 10 + DIGITS.indexOf(x), 0);
  const value = num * MULT[c[nd]];
  const tol = n === 3 ? 20 : TOL[c[nd + 1]];
  return {value, tol, bad: c[0] === "Black"};
}

function drawCalc() {
  const kinds = KINDS[calcN];
  $("calcSvg").innerHTML = resistorSVG(pick, calcN);
  $("rows").innerHTML = kinds.map((k, i) => `<div class="row"><span>${i + 1}. ${k.label}</span><div class="sw">` +
    k.opts.map(c => `<button style="--c:${HEX[c]}" class="${pick[i] === c ? "on" : ""}" data-i="${i}" data-c="${c}" title="${MN[c]}: ${k.info(c)}" aria-label="${MN[c]}"></button>`).join("") +
    "</div></div>").join("");
  $("rows").querySelectorAll("button").forEach(b => b.onclick = () => { pick[+b.dataset.i] = b.dataset.c; drawCalc(); });
  document.querySelectorAll("#nSel button").forEach(b => b.classList.toggle("on", +b.dataset.n === calcN));
  const r = calcValue(calcN, pick);
  $("cVal").textContent = r.bad ? "1-р цифр хар өнгөтэй байж болохгүй" : fmt(r.value);
  $("cTol").textContent = r.bad ? "" : `±${r.tol}%` + (calcN === 6 ? ` · ${PPM[pick[5]]} ppm/°C` : "");
  $("cRange").textContent = r.bad ? "" : `${fmt(r.value * (1 - r.tol / 100))} … ${fmt(r.value * (1 + r.tol / 100))}`;
}
document.querySelectorAll("#nSel button").forEach(b => b.onclick = () => { calcN = +b.dataset.n; pick = [...DEFAULT[calcN]]; drawCalc(); });

function parseValue(text) {
  const m = text.trim().replace(/[Ωω]|ohm/gi, "").replace(",", ".").match(/^(\d+(?:\.\d+)?)\s*([rkm]?)(\d*)$/i);
  if (!m) return null;
  const unit = {"": 1, r: 1, k: 1e3, m: 1e6}[m[2].toLowerCase()];
  return Number(m[3] ? `${m[1]}.${m[3]}` : m[1]) * unit;
}
function bandsFor(value, digits, tol) {
  for (let e = -2; e <= 9; e++) {
    const base = value / 10 ** e, r = Math.round(base);
    if (r >= 10 ** (digits - 1) && r < 10 ** digits && Math.abs(base - r) < 1e-6 * r) {
      const mult = e < 0 ? (e === -1 ? "Gold" : "Silver") : DIGITS[e];
      return [...String(r).split("").map(d => DIGITS[+d]), mult, tol];
    }
  }
  return null;
}
$("rev").oninput = () => {
  const v = parseValue($("rev").value), out = $("revOut");
  if (v === null || v <= 0) { out.innerHTML = $("rev").value ? "Утгыг ойлгосонгүй. Жишээ нь: 4.7k, 220, 1M5 гэж бичнэ үү" : ""; return; }
  out.innerHTML = [[2, "Gold", "4 цагираг (±5%)"], [3, "Brown", "5 цагираг (±1%)"]].map(([d, t, label]) => {
    const c = bandsFor(v, d, t);
    return c ? `<div><b>${fmt(v)}</b> · ${label}${resistorSVG(c, c.length)}<div>${c.map(x => MN[x]).join(" - ")}</div></div>`
      : `<div>${label}: ${fmt(v)} утгыг ${d} цифрээр илэрхийлэх боломжгүй.</div>`;
  }).join("");
};

drawLog();
drawCalc();
