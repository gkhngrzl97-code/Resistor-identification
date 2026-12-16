/* ResistorLens – бүртгэл цуглуулагч (Google Apps Script)
   Google Sheet-ээ нээгээд: Өргөтгөл (Extensions) → Apps Script → энэ кодыг бүтнээр нь буулгана. */
const SHEET_NAME = "Бүртгэл";
const HEADERS = ["Огноо, цаг", "Эх сурвалж", "Төхөөрөмж (нэргүй ID)", "Эсэргүүцэл", "Цагирагийн өнгө", "Хүлцэл", "Цагирагийн тоо", "Итгэлийн түвшин (%)"];

function clean(v) {                       // "=" эсвэл "+" гэж эхэлсэн текстийг томьёо болгохгүй
  v = String(v === undefined || v === null ? "" : v).slice(0, 200);
  return /^[=+\-@]/.test(v) ? "'" + v : v;
}

function doGet() {                        // хаягийг хөтөч дээр нээхэд ажиллаж байгааг харуулна
  return ContentService.createTextOutput("ResistorLens бүртгэл ажиллаж байна");
}

function testPost() {                     // гараар туршихад: функцийн сонголтоос testPost-ыг сонгоод Run дарна
  doPost({postData: {contents: JSON.stringify({dev: "test", rows: [{src: "туршилт", name: "4.7kΩ", colors: "Шар - Ягаан - Улаан - Алт", tol: "±5%", bands: 4, conf: 95}]})}});
}

function doPost(e) {
  if (!e || !e.postData) return ContentService.createTextOutput("no data");
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    const data = JSON.parse(e.postData.contents);
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const sh = ss.getSheetByName(SHEET_NAME) || ss.insertSheet(SHEET_NAME);
    if (sh.getLastRow() === 0) {
      sh.appendRow(HEADERS);
      sh.getRange(1, 1, 1, HEADERS.length).setFontWeight("bold").setBackground("#1F3864").setFontColor("#FFFFFF");
      sh.setFrozenRows(1);
    }
    const now = Utilities.formatDate(new Date(), "Asia/Ulaanbaatar", "yyyy-MM-dd HH:mm:ss");
    const rows = (data.rows || []).slice(0, 100).map(r => [now, clean(r.src), clean(data.dev), clean(r.name), clean(r.colors), clean(r.tol), clean(r.bands), clean(r.conf)]);
    if (rows.length) sh.getRange(sh.getLastRow() + 1, 1, rows.length, HEADERS.length).setValues(rows);
    return ContentService.createTextOutput("ok");
  } finally {
    lock.releaseLock();
  }
}
