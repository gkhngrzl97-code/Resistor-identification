// Python (Pyodide)-г тусдаа урсгалд ажиллуулна: таних явцад хуудас гацахгүй.
importScripts("https://cdn.jsdelivr.net/pyodide/v0.28.3/full/pyodide.js");
const FILES = ["resistor_codes.py", "neural.py", "resistor_vision.py", "web.py", "resistor_net.npz", "resistor_cam.npz"];
let web = null;

(async () => {
  try {
    const py = await loadPyodide();
    await py.loadPackage(["numpy", "opencv-python"]);
    for (const f of FILES) {
      const r = await fetch(f, {cache: "no-cache"});
      if (!r.ok) throw new Error(f + " олдсонгүй");
      py.FS.writeFile(f, new Uint8Array(await r.arrayBuffer()));
    }
    py.runPython("import sys; sys.path.insert(0, '.')");
    web = py.pyimport("web");
    postMessage({ready: true});
  } catch (e) {
    postMessage({fatal: String(e && e.message || e)});
  }
})();

onmessage = e => {
  const {id, type, buf, w, h} = e.data;
  try {
    let data;
    if (type === "photo") data = web.photo(buf, w, h);
    else if (type === "frame") data = web.frame(buf, w, h);
    else if (type === "reset") { web.reset(); data = "null"; }
    postMessage({id, ok: true, data});
  } catch (err) {
    postMessage({id, ok: false, err: String(err && err.message || err)});
  }
};
