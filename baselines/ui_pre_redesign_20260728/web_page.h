#pragma once

static constexpr char kWebPage[] = R"VIDHTML(
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
  <meta name="theme-color" content="#f3f5f0">
  <title>VID | Diagnostico movil</title>
  <style>
    :root {
      --ink:#14241f; --muted:#62716b; --paper:#f3f5f0; --panel:#fff;
      --line:#d8ded9; --green:#217a55; --red:#c64d32; --gold:#b57a17;
    }
    * { box-sizing:border-box; }
    body {
      margin:0; color:var(--ink); background:var(--paper);
      font:15px/1.45 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
      letter-spacing:0;
    }
    header {
      position:sticky; top:0; z-index:2; display:flex; align-items:center;
      justify-content:space-between; gap:12px; padding:14px 16px;
      background:rgba(243,245,240,.96); border-bottom:1px solid var(--line);
    }
    h1 { margin:0; font-size:20px; font-weight:750; }
    .status {
      display:flex; align-items:center; gap:7px; color:var(--green);
      font-size:12px; font-weight:700; text-transform:uppercase;
    }
    .dot { width:9px; height:9px; border-radius:50%; background:var(--green); }
    main { width:min(980px,100%); margin:auto; padding:14px; }
    .grid { display:grid; grid-template-columns:minmax(0,1.35fr) minmax(280px,.65fr); gap:14px; }
    .panel { background:var(--panel); border:1px solid var(--line); border-radius:8px; overflow:hidden; }
    .preview {
      position:relative; display:grid; place-items:center; min-height:380px;
      background:#e6ebe6;
    }
    canvas { display:none; width:100%; height:100%; object-fit:contain; image-rendering:auto; }
    .empty { max-width:300px; padding:30px; text-align:center; color:var(--muted); }
    .empty strong { display:block; color:var(--ink); font-size:18px; margin-bottom:7px; }
    .toolbar { display:grid; grid-template-columns:1fr 1fr; gap:9px; padding:12px; border-top:1px solid var(--line); }
    button,.file-button {
      min-height:48px; display:flex; align-items:center; justify-content:center; gap:8px;
      padding:10px 13px; border:1px solid #bfc9c1; border-radius:6px;
      background:#fff; color:var(--ink); font:inherit; font-weight:700; cursor:pointer;
    }
    button.primary,.file-button.primary { color:#fff; background:var(--green); border-color:var(--green); }
    button:disabled { opacity:.5; cursor:default; }
    input[type=file] { position:absolute; width:1px; height:1px; opacity:0; pointer-events:none; }
    .result { padding:18px; }
    .eyebrow { margin:0 0 4px; color:var(--muted); font-size:12px; text-transform:uppercase; font-weight:700; }
    .diagnosis { margin:0; font-size:30px; color:var(--green); line-height:1.15; overflow-wrap:anywhere; }
    .diagnosis.uncertain { color:#68756f; }
    .metrics { margin:6px 0 18px; color:var(--muted); }
    .bar-row { margin:13px 0; }
    .bar-label { display:flex; justify-content:space-between; gap:10px; margin-bottom:5px; font-weight:650; }
    .track { height:8px; background:#e5eae6; border-radius:4px; overflow:hidden; }
    .fill { width:0; height:100%; background:var(--green); transition:width .45s ease; }
    .fill.c0 { background:var(--red); }
    .fill.c1 { background:#718542; }
    .fill.c2 { background:var(--gold); }
    .fill.c3 { background:var(--green); }
    .notice { margin:0 18px 18px; padding:11px 12px; background:#eef4ef; border-left:3px solid var(--green); color:#415149; }
    .technical { padding:13px 18px; border-top:1px solid var(--line); color:var(--muted); font-size:12px; }
    .spinner { display:none; width:18px; height:18px; border:2px solid #ffffff66; border-top-color:#fff; border-radius:50%; animation:spin .8s linear infinite; }
    .busy .spinner { display:block; }
    .busy .button-text { display:none; }
    @keyframes spin { to { transform:rotate(360deg); } }
    @media (max-width:760px) {
      .grid { grid-template-columns:1fr; }
      .preview { min-height:min(78vw,520px); aspect-ratio:1; }
      .toolbar { position:sticky; bottom:0; background:#fff; }
    }
  </style>
</head>
<body>
  <header>
    <h1>VID | Diagnostico movil</h1>
    <div class="status"><span class="dot"></span><span id="deviceState">ESP32 listo</span></div>
  </header>
  <main>
    <div class="grid">
      <section class="panel">
        <div class="preview">
          <div class="empty" id="emptyState">
            <strong>Enfoque una hoja completa</strong>
            Tome la fotografia con luz uniforme y evitando sombras o reflejos intensos.
          </div>
          <canvas id="preview" width="160" height="160"></canvas>
        </div>
        <div class="toolbar">
          <label class="file-button primary" for="cameraInput">Camara</label>
          <label class="file-button" for="galleryInput">Fototeca</label>
          <input id="cameraInput" type="file" accept="image/*" capture="environment">
          <input id="galleryInput" type="file" accept="image/*">
          <button class="primary" id="analyzeButton" disabled>
            <span class="button-text">Analizar hoja</span><span class="spinner"></span>
          </button>
          <button id="newButton" disabled>Nueva imagen</button>
        </div>
      </section>

      <section class="panel">
        <div class="result">
          <p class="eyebrow">Resultado experimental</p>
          <h2 class="diagnosis uncertain" id="diagnosis">Pendiente</h2>
          <p class="metrics" id="metrics">Seleccione o tome una fotografia.</p>
          <div id="bars"></div>
        </div>
        <p class="notice" id="notice">La inferencia se ejecuta dentro del ESP32-S3. El telefono solamente captura y prepara la imagen.</p>
        <div class="technical" id="technical">Entrada: recorte central 160 x 160 RGB</div>
      </section>
    </div>
  </main>
  <script>
    const labels = ["Bacteriana","Mildiu","Oidio","Saludables"];
    const preview = document.getElementById("preview");
    const ctx = preview.getContext("2d", {willReadFrequently:true});
    const emptyState = document.getElementById("emptyState");
    const analyzeButton = document.getElementById("analyzeButton");
    const newButton = document.getElementById("newButton");
    const diagnosis = document.getElementById("diagnosis");
    const metrics = document.getElementById("metrics");
    const technical = document.getElementById("technical");
    const notice = document.getElementById("notice");
    let rgbPayload = null;

    document.getElementById("bars").innerHTML = labels.map((label,index) =>
      `<div class="bar-row"><div class="bar-label"><span>${label}</span><span id="p${index}">0.00%</span></div><div class="track"><div class="fill c${index}" id="b${index}"></div></div></div>`
    ).join("");

    async function decodeImage(file) {
      if ("createImageBitmap" in window) {
        try { return await createImageBitmap(file, {imageOrientation:"from-image"}); }
        catch (_) { try { return await createImageBitmap(file); } catch (_) {} }
      }
      return await new Promise((resolve,reject) => {
        const image = new Image();
        const url = URL.createObjectURL(file);
        image.onload = () => { URL.revokeObjectURL(url); resolve(image); };
        image.onerror = () => { URL.revokeObjectURL(url); reject(new Error("No se pudo abrir la imagen")); };
        image.src = url;
      });
    }

    async function prepare(file) {
      const image = await decodeImage(file);
      const width = image.naturalWidth || image.width;
      const height = image.naturalHeight || image.height;
      const side = Math.min(width,height);
      const sx = Math.floor((width-side)/2);
      const sy = Math.floor((height-side)/2);
      ctx.clearRect(0,0,160,160);
      ctx.drawImage(image,sx,sy,side,side,0,0,160,160);
      if (image.close) image.close();
      const rgba = ctx.getImageData(0,0,160,160).data;
      rgbPayload = new Uint8Array(160*160*3);
      for (let src=0,dst=0; src<rgba.length; src+=4) {
        rgbPayload[dst++]=rgba[src];
        rgbPayload[dst++]=rgba[src+1];
        rgbPayload[dst++]=rgba[src+2];
      }
      emptyState.style.display="none";
      preview.style.display="block";
      analyzeButton.disabled=false;
      newButton.disabled=false;
      diagnosis.textContent="Lista para analizar";
      diagnosis.classList.add("uncertain");
      metrics.textContent=`Original: ${width} x ${height} | Entrada IA: 160 x 160`;
      resetBars();
    }

    function resetBars() {
      labels.forEach((_,i) => {
        document.getElementById(`p${i}`).textContent="0.00%";
        document.getElementById(`b${i}`).style.width="0%";
      });
    }

    async function analyze() {
      if (!rgbPayload) return;
      analyzeButton.disabled=true;
      analyzeButton.classList.add("busy");
      diagnosis.textContent="Analizando";
      diagnosis.classList.add("uncertain");
      metrics.textContent="El ESP32-S3 esta ejecutando el modelo...";
      try {
        const response = await fetch("/api/v1/infer", {
          method:"POST",
          headers:{"Content-Type":"application/octet-stream"},
          body:rgbPayload
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
        data.probabilities.forEach((value,i) => {
          const percent=value*100;
          document.getElementById(`p${i}`).textContent=`${percent.toFixed(2)}%`;
          document.getElementById(`b${i}`).style.width=`${percent}%`;
        });
        diagnosis.textContent=data.conclusive ? labels[data.class_index] : "No concluyente";
        diagnosis.classList.toggle("uncertain",!data.conclusive);
        metrics.textContent=`Confianza ${(data.confidence*100).toFixed(2)}% | Margen ${(data.margin*100).toFixed(2)}%`;
        technical.textContent=`ESP32-S3: ${data.latency_ms} ms | Modelo int8: ${(data.model_bytes/1048576).toFixed(2)} MB`;
        notice.textContent=data.conclusive
          ? "Resultado obtenido. Para una evaluacion valida, registre tambien la etiqueta confirmada por el equipo."
          : "La confianza o la separacion entre clases es insuficiente. Repita la fotografia con mejor luz y encuadre.";
      } catch (error) {
        diagnosis.textContent="Error de conexion";
        metrics.textContent=error.message;
        technical.textContent="Compruebe que el iPhone siga conectado a VID-IPHONE-AI.";
      } finally {
        analyzeButton.disabled=false;
        analyzeButton.classList.remove("busy");
      }
    }

    function clearImage() {
      rgbPayload=null;
      preview.style.display="none";
      emptyState.style.display="block";
      analyzeButton.disabled=true;
      newButton.disabled=true;
      diagnosis.textContent="Pendiente";
      diagnosis.classList.add("uncertain");
      metrics.textContent="Seleccione o tome una fotografia.";
      resetBars();
      document.getElementById("cameraInput").value="";
      document.getElementById("galleryInput").value="";
    }

    for (const id of ["cameraInput","galleryInput"]) {
      document.getElementById(id).addEventListener("change",event => {
        const file=event.target.files && event.target.files[0];
        if (file) prepare(file).catch(error => {
          diagnosis.textContent="Imagen no compatible";
          metrics.textContent=error.message;
        });
      });
    }
    analyzeButton.addEventListener("click",analyze);
    newButton.addEventListener("click",clearImage);
    fetch("/api/v1/status").then(r=>r.json()).then(data => {
      document.getElementById("deviceState").textContent=data.ready ? "ESP32 listo" : "IA no disponible";
    }).catch(()=>document.getElementById("deviceState").textContent="Sin respuesta");
  </script>
</body>
</html>
)VIDHTML";
