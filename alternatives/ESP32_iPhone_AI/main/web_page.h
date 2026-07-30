#pragma once

static constexpr char kWebPage[] = R"VIDHTML(
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
  <meta name="theme-color" content="#123b2c">
  <title>VID | Diagnostico movil</title>
  <style>
    :root {
      --forest:#123b2c; --forest-2:#174f39; --green:#23845e;
      --green-soft:#ddebe2; --paper:#f3f6f2; --surface:#ffffff;
      --ink:#17251e; --muted:#66746c; --line:#d7e1da;
      --bacteria:#c9563c; --mildiu:#768b3e; --oidio:#c28a24;
      --shadow:0 12px 28px rgba(18,59,44,.08);
    }
    * { box-sizing:border-box; }
    html { background:var(--paper); }
    body {
      margin:0; min-height:100vh; color:var(--ink); background:var(--paper);
      font:15px/1.45 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
      letter-spacing:0; -webkit-font-smoothing:antialiased;
    }
    button,.file-button { -webkit-tap-highlight-color:transparent; }
    .appbar {
      position:sticky; top:0; z-index:10; display:flex; align-items:center;
      justify-content:space-between; gap:14px;
      padding:12px max(16px,env(safe-area-inset-right)) 12px max(16px,env(safe-area-inset-left));
      background:var(--forest); color:#fff; border-bottom:1px solid #315c49;
    }
    .brand { display:flex; align-items:center; gap:11px; min-width:0; }
    .brand-mark {
      display:grid; place-items:center; width:40px; height:40px; flex:0 0 40px;
      color:#fff; background:var(--green); border:1px solid #54a687; border-radius:8px;
    }
    .brand-copy { min-width:0; }
    h1 { margin:0; font-size:19px; line-height:1.15; font-weight:750; }
    .subtitle { margin:2px 0 0; color:#b9d2c5; font-size:11px; }
    .device-status {
      display:flex; align-items:center; gap:7px; flex:0 0 auto;
      color:#dff5e9; font-size:11px; font-weight:750; text-transform:uppercase;
    }
    .status-dot {
      width:9px; height:9px; border-radius:50%; background:#58d89a;
      box-shadow:0 0 0 4px rgba(88,216,154,.12);
      transition:background .18s ease,box-shadow .18s ease;
    }
    .device-status.error { color:#ffd9cf; }
    .device-status.error .status-dot {
      background:#e87a61; box-shadow:0 0 0 4px rgba(232,122,97,.12);
    }
    main {
      width:min(1080px,100%); margin:auto;
      padding:18px max(16px,env(safe-area-inset-right))
        calc(22px + env(safe-area-inset-bottom)) max(16px,env(safe-area-inset-left));
    }
    .workspace {
      display:grid; grid-template-columns:minmax(0,1.28fr) minmax(310px,.72fr);
      align-items:start; gap:16px;
    }
    .surface {
      background:var(--surface); border:1px solid var(--line);
      border-radius:8px; overflow:hidden; box-shadow:var(--shadow);
    }
    .preview-shell {
      position:relative; display:grid; place-items:center; width:100%;
      aspect-ratio:1; overflow:hidden; background:#dfe8e1;
    }
    .preview-shell::after {
      content:""; position:absolute; inset:12px; pointer-events:none;
      border:1px solid rgba(255,255,255,.46); border-radius:6px;
    }
    canvas {
      display:none; width:100%; height:100%; object-fit:cover; image-rendering:auto;
      opacity:0; transform:scale(.99);
    }
    canvas.visible {
      display:block; opacity:1; transform:scale(1);
      animation:image-in .22s cubic-bezier(.22,.61,.36,1) both;
    }
    .empty {
      width:min(330px,84%); text-align:center; color:var(--muted);
    }
    .empty-icon {
      display:grid; place-items:center; width:62px; height:62px; margin:0 auto 15px;
      color:var(--green); background:#f7faf8; border:1px solid #cbdcd1; border-radius:8px;
    }
    .empty strong {
      display:block; margin-bottom:6px; color:var(--ink); font-size:19px; font-weight:750;
    }
    .empty p { margin:0; }
    .toolbar {
      display:grid; grid-template-columns:1fr 1fr; gap:9px;
      padding:12px; border-top:1px solid var(--line); background:#fbfcfb;
    }
    button,.file-button {
      min-height:50px; display:flex; align-items:center; justify-content:center; gap:9px;
      padding:10px 13px; border:1px solid #bdcbc1; border-radius:6px;
      background:#fff; color:var(--ink); font:inherit; font-weight:750; cursor:pointer;
      transition:background .14s ease,border-color .14s ease,color .14s ease,transform .14s ease;
    }
    button:hover,.file-button:hover { background:#edf3ee; border-color:#7ea28f; }
    button:active,.file-button:active { transform:translateY(1px); background:#e2ece5; }
    button.primary,.file-button.primary {
      color:#fff; background:var(--green); border-color:var(--green);
    }
    button.primary:hover,.file-button.primary:hover {
      background:#1d7251; border-color:#1d7251;
    }
    button:disabled { color:#8c9991; background:#e7ece8; border-color:#d9e0db; cursor:default; }
    button:disabled:active { transform:none; }
    .button-icon { width:19px; height:19px; flex:0 0 19px; }
    input[type=file] {
      position:absolute; width:1px; height:1px; opacity:0; pointer-events:none;
    }
    .result-panel { position:relative; }
    .result-accent { height:5px; background:var(--green); }
    .result { padding:20px 20px 17px; }
    .eyebrow {
      margin:0 0 5px; color:var(--muted); font-size:11px;
      text-transform:uppercase; font-weight:750;
    }
    .diagnosis {
      margin:0; color:var(--green); font-size:31px; line-height:1.12;
      font-weight:780; overflow-wrap:anywhere; transform-origin:left center;
    }
    .diagnosis.uncertain { color:#68746d; }
    .diagnosis.error { color:var(--bacteria); }
    .diagnosis.result-pop { animation:result-in .22s cubic-bezier(.22,.61,.36,1) both; }
    .metrics { min-height:22px; margin:7px 0 19px; color:var(--muted); }
    .bar-row { margin:14px 0; }
    .bar-label {
      display:flex; justify-content:space-between; gap:10px;
      margin-bottom:6px; color:#26372e; font-weight:680;
    }
    .bar-label span:last-child { color:var(--ink); font-variant-numeric:tabular-nums; }
    .track { height:9px; background:#e5ebe6; border-radius:4px; overflow:hidden; }
    .fill {
      width:0; height:100%; background:var(--green); border-radius:4px;
      transition:width .42s cubic-bezier(.22,.61,.36,1);
    }
    .fill.c0 { background:var(--bacteria); }
    .fill.c1 { background:var(--mildiu); }
    .fill.c2 { background:var(--oidio); }
    .fill.c3 { background:var(--green); }
    .fill.c4 { background:var(--muted); }
    .notice {
      margin:0 20px 18px; padding:12px 13px; color:#405248;
      background:#edf4ef; border-left:3px solid var(--green); border-radius:0 6px 6px 0;
    }
    .technical {
      padding:13px 20px; color:var(--muted); background:#f8faf8;
      border-top:1px solid var(--line); font-size:12px;
    }
    .spinner {
      display:none; width:19px; height:19px; border:2px solid rgba(255,255,255,.36);
      border-top-color:#fff; border-radius:50%; animation:spin .75s linear infinite;
    }
    .busy .spinner { display:block; }
    .busy .button-text { display:none; }
    @keyframes spin { to { transform:rotate(360deg); } }
    @keyframes image-in {
      from { opacity:0; transform:scale(.985); }
      to { opacity:1; transform:scale(1); }
    }
    @keyframes result-in {
      from { opacity:.35; transform:translateY(4px); }
      to { opacity:1; transform:translateY(0); }
    }
    @media (max-width:760px) {
      .appbar { padding-top:calc(11px + env(safe-area-inset-top)); }
      .subtitle { display:none; }
      h1 { font-size:18px; }
      .device-status { max-width:122px; text-align:right; line-height:1.2; }
      main { padding-top:12px; }
      .workspace { grid-template-columns:1fr; gap:12px; }
      .surface { box-shadow:0 7px 20px rgba(18,59,44,.07); }
      .toolbar { gap:8px; padding:10px; }
      button,.file-button { min-height:50px; padding:9px 8px; }
      .result { padding:18px 17px 15px; }
      .diagnosis { font-size:29px; }
      .notice { margin:0 17px 16px; }
      .technical { padding:12px 17px; }
    }
    @media (max-width:380px) {
      .brand-mark { width:36px; height:36px; flex-basis:36px; }
      h1 { font-size:17px; }
      .device-status { font-size:10px; max-width:105px; }
      button,.file-button { font-size:14px; }
    }
    @media (prefers-reduced-motion:reduce) {
      *,*::before,*::after {
        scroll-behavior:auto!important; animation-duration:.01ms!important;
        animation-iteration-count:1!important; transition-duration:.01ms!important;
      }
    }
  </style>
</head>
<body>
  <header class="appbar">
    <div class="brand">
      <span class="brand-mark" aria-hidden="true">
        <svg width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 2 17 2c1 2 1.4 4.1 1 6.1A7 7 0 0 1 11 20Z"/>
          <path d="M2 21c0-3 1.85-5.36 5.08-6.94C9.5 12.88 12 11 13 8"/>
        </svg>
      </span>
      <div class="brand-copy">
        <h1>VID | Diagnostico movil</h1>
        <p class="subtitle">Analisis inteligente de hojas de vid</p>
      </div>
    </div>
    <div class="device-status" id="deviceStatus">
      <span class="status-dot"></span><span id="deviceState">ESP32 listo</span>
    </div>
  </header>

  <main>
    <div class="workspace">
      <section class="surface capture-panel">
        <div class="preview-shell">
          <div class="empty" id="emptyState">
            <span class="empty-icon" aria-hidden="true">
              <svg width="31" height="31" viewBox="0 0 24 24" fill="none"
                   stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                   stroke-linejoin="round">
                <path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2"/>
                <path d="M11 18a5 5 0 0 1-.86-9.93C14.21 7.29 15.29 5.14 15.29 5.14c.72 1.43 1 2.93.72 4.36A5 5 0 0 1 11 18Z"/>
              </svg>
            </span>
            <strong>Enfoque una hoja completa</strong>
            <p>Use luz uniforme y evite sombras o reflejos intensos.</p>
          </div>
          <canvas id="preview" width="160" height="160"></canvas>
        </div>
        <div class="toolbar">
          <label class="file-button primary" for="cameraInput">
            <svg class="button-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M14.5 4 16 7h4a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h4l1.5-3Z"/>
              <circle cx="12" cy="13" r="3"/>
            </svg>
            <span>Camara</span>
          </label>
          <label class="file-button" for="galleryInput">
            <svg class="button-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <rect width="18" height="18" x="3" y="3" rx="2"/>
              <circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>
            </svg>
            <span>Fototeca</span>
          </label>
          <input id="cameraInput" type="file" accept="image/*" capture="environment">
          <input id="galleryInput" type="file" accept="image/*">
          <button class="primary" id="analyzeButton" disabled>
            <svg class="button-icon button-text" viewBox="0 0 24 24" fill="none"
                 stroke="currentColor" stroke-width="2" stroke-linecap="round"
                 stroke-linejoin="round">
              <path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2"/>
              <circle cx="12" cy="12" r="3"/>
            </svg>
            <span class="button-text">Analizar hoja</span><span class="spinner"></span>
          </button>
          <button id="newButton" disabled>
            <svg class="button-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M20 11a8.1 8.1 0 0 0-15.5-2M4 4v5h5"/>
              <path d="M4 13a8.1 8.1 0 0 0 15.5 2M20 20v-5h-5"/>
            </svg>
            <span>Nueva imagen</span>
          </button>
        </div>
      </section>

      <section class="surface result-panel">
        <div class="result-accent"></div>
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
    let labels = ["Bacteriana","Mildiu","Oidio","Saludables"];
    const preview = document.getElementById("preview");
    const ctx = preview.getContext("2d", {willReadFrequently:true});
    const emptyState = document.getElementById("emptyState");
    const analyzeButton = document.getElementById("analyzeButton");
    const newButton = document.getElementById("newButton");
    const diagnosis = document.getElementById("diagnosis");
    const metrics = document.getElementById("metrics");
    const technical = document.getElementById("technical");
    const notice = document.getElementById("notice");
    const deviceStatus = document.getElementById("deviceStatus");
    let rgbPayload = null;

    function renderBars() {
      document.getElementById("bars").innerHTML = labels.map((label,index) =>
        `<div class="bar-row"><div class="bar-label"><span>${label}</span><span id="p${index}">0.00%</span></div><div class="track"><div class="fill c${index % 5}" id="b${index}"></div></div></div>`
      ).join("");
    }
    renderBars();

    function animateDiagnosis() {
      diagnosis.classList.remove("result-pop");
      void diagnosis.offsetWidth;
      diagnosis.classList.add("result-pop");
    }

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
      preview.classList.add("visible");
      analyzeButton.disabled=false;
      newButton.disabled=false;
      diagnosis.textContent="Lista para analizar";
      diagnosis.className="diagnosis uncertain";
      metrics.textContent=`Original: ${width} x ${height} | Entrada IA: 160 x 160`;
      resetBars();
      animateDiagnosis();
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
      diagnosis.className="diagnosis uncertain";
      metrics.textContent="El ESP32-S3 esta ejecutando el modelo...";
      animateDiagnosis();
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
        diagnosis.className=data.conclusive ? "diagnosis" : "diagnosis uncertain";
        metrics.textContent=`Confianza ${(data.confidence*100).toFixed(2)}% | Margen ${(data.margin*100).toFixed(2)}%`;
        technical.textContent=`ESP32-S3: ${data.latency_ms} ms | Modelo int8: ${(data.model_bytes/1048576).toFixed(2)} MB`;
        notice.textContent=data.conclusive
          ? "Resultado obtenido. Para una evaluacion valida, registre tambien la etiqueta confirmada por el equipo."
          : "La confianza o la separacion entre clases es insuficiente. Repita la fotografia con mejor luz y encuadre.";
        animateDiagnosis();
      } catch (error) {
        diagnosis.textContent="Error de conexion";
        diagnosis.className="diagnosis error";
        metrics.textContent=error.message;
        technical.textContent="Compruebe que el iPhone siga conectado a VID-IPHONE-AI.";
        animateDiagnosis();
      } finally {
        analyzeButton.disabled=false;
        analyzeButton.classList.remove("busy");
      }
    }

    function clearImage() {
      rgbPayload=null;
      preview.classList.remove("visible");
      emptyState.style.display="block";
      analyzeButton.disabled=true;
      newButton.disabled=true;
      diagnosis.textContent="Pendiente";
      diagnosis.className="diagnosis uncertain";
      metrics.textContent="Seleccione o tome una fotografia.";
      technical.textContent="Entrada: recorte central 160 x 160 RGB";
      notice.textContent="La inferencia se ejecuta dentro del ESP32-S3. El telefono solamente captura y prepara la imagen.";
      resetBars();
      animateDiagnosis();
      document.getElementById("cameraInput").value="";
      document.getElementById("galleryInput").value="";
    }

    for (const id of ["cameraInput","galleryInput"]) {
      document.getElementById(id).addEventListener("change",event => {
        const file=event.target.files && event.target.files[0];
        if (file) prepare(file).catch(error => {
          diagnosis.textContent="Imagen no compatible";
          diagnosis.className="diagnosis error";
          metrics.textContent=error.message;
          animateDiagnosis();
        });
      });
    }
    analyzeButton.addEventListener("click",analyze);
    newButton.addEventListener("click",clearImage);
    fetch("/api/v1/status").then(r=>r.json()).then(data => {
      if (Array.isArray(data.labels) && data.labels.length) {
        labels = data.labels.map(label =>
          label === "no_hoja"
            ? "No hoja"
            : label.charAt(0).toUpperCase() + label.slice(1)
        );
        renderBars();
      }
      document.getElementById("deviceState").textContent=data.ready ? "ESP32 listo" : "IA no disponible";
      deviceStatus.classList.toggle("error",!data.ready);
    }).catch(() => {
      document.getElementById("deviceState").textContent="Sin respuesta";
      deviceStatus.classList.add("error");
    });
  </script>
</body>
</html>
)VIDHTML";
