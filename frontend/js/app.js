(() => {
  const cfg = window.APP_CONFIG;
  const $ = (id) => document.getElementById(id);
  const state = {
    running: false, sessionId: null, stream: null, runToken: 0,
    controller: null, loopPromise: null, fpsEma: 0,
  };
  const grab = document.createElement("canvas");
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const fmtTime = (iso) => iso ? `${iso.replace("T", " ").slice(0, 19)} UTC` : "—";

  function setMsg(message, error = false) {
    $("setupMsg").textContent = message || "";
    $("setupMsg").className = "msg" + (error ? " error" : "");
  }
  function setCardColor(el, color) {
    el.classList.remove("green", "red", "orange", "blue");
    el.classList.add(color);
  }
  function clearOverlay() {
    const canvas = $("overlay");
    canvas.getContext("2d").clearRect(0, 0, canvas.width, canvas.height);
  }
  function resetDashboard() {
    $("vPhone").textContent = "None (0)";
    $("vPhoneCount").textContent = "0";
    $("vPhoneEvents").textContent = "0";
    $("vFps").textContent = "--";
    $("fpsBadge").textContent = "FPS: --";
    $("vCurrentTime").textContent = new Date().toLocaleTimeString("vi-VN");
    $("vRuntime").textContent = "0 sec";
    $("vStatus").textContent = "Idle";
    $("sFrames").textContent = "0";
    $("sAverageFps").textContent = "0";
    $("sPhoneEvents").textContent = "0";
    $("warningBanner").classList.add("hidden");
    setCardColor($("cardPhone"), "green");
    setCardColor($("cardStatus"), "green");
    state.fpsEma = 0;
    clearOverlay();
  }

  setInterval(() => {
    const now = new Date();
    $("clock").textContent = now.toLocaleString("sv-SE");
    $("vCurrentTime").textContent = now.toLocaleTimeString("vi-VN");
  }, 1000);

  async function checkApi() {
    const pill = $("apiStatus");
    try {
      const health = await Api.health();
      pill.textContent = `API: online • ${health.vision_enabled ? "AI sẵn sàng" : "AI tắt"}`;
      pill.className = "pill pill-on";
    } catch (_) {
      pill.textContent = "API: offline";
      pill.className = "pill pill-off";
    }
  }
  checkApi();
  setInterval(checkApi, 15000);

  document.querySelectorAll(".tab").forEach((button) => button.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((tab) => tab.classList.toggle("active", tab === button));
    document.querySelectorAll(".tabpane").forEach((pane) => pane.classList.toggle("active", pane.id === `tab-${button.dataset.tab}`));
    if (button.dataset.tab === "history") loadHistory();
  }));

  async function startCamera() {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false,
    });
    state.stream = stream;
    $("video").srcObject = stream;
    await $("video").play();
    $("videoPlaceholder").classList.add("hidden");
  }
  function stopCamera() {
    state.stream?.getTracks().forEach((track) => track.stop());
    state.stream = null;
    $("video").srcObject = null;
    $("videoPlaceholder").classList.remove("hidden");
    clearOverlay();
  }
  function captureFrame() {
    const video = $("video");
    if (!video.videoWidth || !video.videoHeight) return Promise.resolve(null);
    const width = cfg.FRAME_WIDTH;
    const height = Math.round((video.videoHeight / video.videoWidth) * width);
    grab.width = width;
    grab.height = height;
    grab.getContext("2d").drawImage(video, 0, 0, width, height);
    return new Promise((resolve) => grab.toBlob(resolve, "image/jpeg", cfg.JPEG_QUALITY));
  }

  async function loop(token, sessionId, signal) {
    const interval = 1000 / cfg.ANALYZE_FPS;
    try {
      while (state.running && token === state.runToken && !signal.aborted) {
        const started = performance.now();
        try {
          const blob = await captureFrame();
          if (!blob) { await sleep(100); continue; }
          const result = await Api.analyze(sessionId, blob, signal);
          if (!state.running || token !== state.runToken || signal.aborted) break;
          render(result);
          const elapsed = Math.max(1, performance.now() - started);
          state.fpsEma = state.fpsEma ? 0.8 * state.fpsEma + 0.2 * (1000 / elapsed) : 1000 / elapsed;
          $("fpsBadge").textContent = `FPS: ${state.fpsEma.toFixed(1)}`;
          $("vFps").textContent = state.fpsEma.toFixed(1);
        } catch (error) {
          if (signal.aborted || token !== state.runToken) break;
          $("vStatus").textContent = `Lỗi: ${error.message}`;
          setCardColor($("cardStatus"), "red");
          if (error.status === 409 || error.status === 404) break;
          await sleep(1000);
        }
        await sleep(Math.max(0, interval - (performance.now() - started)));
      }
    } finally {
      if (token === state.runToken && !state.running) {
        clearOverlay();
        $("warningBanner").classList.add("hidden");
        $("vStatus").textContent = "Idle";
        setCardColor($("cardStatus"), "green");
      }
    }
  }

  function drawPhones(result) {
    const video = $("video");
    const canvas = $("overlay");
    canvas.width = video.clientWidth;
    canvas.height = video.clientHeight;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const scale = Math.max(canvas.width / result.frame_width, canvas.height / result.frame_height);
    const offsetX = (canvas.width - result.frame_width * scale) / 2;
    const offsetY = (canvas.height - result.frame_height * scale) / 2;
    ctx.strokeStyle = "#ef4444";
    ctx.fillStyle = "#ef4444";
    ctx.lineWidth = 2;
    ctx.font = "13px sans-serif";
    result.phones.forEach((box) => {
      const x = box.x1 * scale + offsetX, y = box.y1 * scale + offsetY;
      const width = (box.x2 - box.x1) * scale, height = (box.y2 - box.y1) * scale;
      ctx.strokeRect(x, y, width, height);
      ctx.fillText(`PHONE ${box.confidence.toFixed(2)}`, x + 4, Math.max(14, y - 5));
    });
  }
  function render(result) {
    drawPhones(result);
    $("vPhone").textContent = `${result.phone_detected ? "Detected" : "None"} (${result.phone_count})`;
    $("vPhoneCount").textContent = result.phone_count;
    $("vPhoneEvents").textContent = result.phone_events;
    $("sFrames").textContent = result.frames_processed;
    $("sAverageFps").textContent = result.average_fps.toFixed(2);
    $("sPhoneEvents").textContent = result.phone_events;
    $("vRuntime").textContent = `${Math.floor(result.runtime_seconds)} sec`;
    $("vStatus").textContent = result.phone_detected ? "Phone Detected" : "Monitoring";
    setCardColor($("cardPhone"), result.phone_detected ? "red" : "green");
    setCardColor($("cardStatus"), result.phone_detected ? "red" : "green");
    $("warningBanner").classList.toggle("hidden", !result.phone_detected);
  }

  $("btnStart").addEventListener("click", async () => {
    const token = ++state.runToken;
    $("btnStart").disabled = true;
    setMsg("Đang tạo phiên và bật camera...");
    resetDashboard();
    try {
      const session = await Api.createSession();
      if (token !== state.runToken) return;
      state.sessionId = session.id;
      await startCamera();
      if (token !== state.runToken) { stopCamera(); return; }
      state.controller = new AbortController();
      state.running = true;
      $("btnStop").disabled = false;
      $("vStatus").textContent = "Monitoring";
      setMsg(`Đang nhận diện điện thoại trong phiên #${session.id}.`);
      state.loopPromise = loop(token, session.id, state.controller.signal);
    } catch (error) {
      stopCamera();
      $("btnStart").disabled = false;
      setMsg(error.name === "NotAllowedError" ? "Bạn chưa cho phép dùng camera." : `Lỗi: ${error.message}`, true);
    }
  });

  $("btnStop").addEventListener("click", async () => {
    const sessionId = state.sessionId;
    state.running = false;
    state.runToken += 1;
    state.controller?.abort();
    $("btnStop").disabled = true;
    stopCamera();
    await state.loopPromise;
    clearOverlay();
    $("warningBanner").classList.add("hidden");
    $("vStatus").textContent = "Idle";
    setCardColor($("cardStatus"), "green");
    try {
      await Api.endSession(sessionId);
      setMsg("Đã kết thúc phiên");
    } catch (error) {
      setMsg(`Lỗi khi kết thúc phiên: ${error.message}`, true);
    }
    state.sessionId = null;
    state.controller = null;
    state.loopPromise = null;
    $("btnStart").disabled = false;
  });

  async function loadHistory() {
    const body = $("historyBody");
    try {
      const sessions = await Api.listSessions();
      body.replaceChildren();
      if (!sessions.length) {
        const row = body.insertRow();
        const cell = row.insertCell();
        cell.colSpan = 2;
        cell.className = "muted";
        cell.textContent = "Chưa có phiên nào.";
        return;
      }
      sessions.forEach((session) => {
        const row = body.insertRow();
        row.insertCell().textContent = fmtTime(session.started_at);
        row.insertCell().textContent = fmtTime(session.ended_at);
      });
    } catch (error) {
      body.replaceChildren();
      const cell = body.insertRow().insertCell();
      cell.colSpan = 2;
      cell.className = "muted";
      cell.textContent = `Không tải được: ${error.message}`;
    }
  }
  $("btnRefresh").addEventListener("click", loadHistory);
})();
