// REST client for the classroom phone detection API.
const Api = (() => {
  const base = window.APP_CONFIG.API_BASE_URL;

  async function request(path, options = {}) {
    const res = await fetch(base + path, options);
    if (!res.ok) {
      let detail = res.statusText;
      try {
        const body = await res.json();
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      } catch (_) { /* response wasn't JSON */ }
      const error = new Error(detail);
      error.status = res.status;
      throw error;
    }
    return res.status === 204 ? null : res.json();
  }

  return {
    health: () => fetch(window.APP_CONFIG.HEALTH_URL).then((res) => {
      if (!res.ok) throw new Error(res.statusText);
      return res.json();
    }),
    createSession: () => request("/sessions", { method: "POST" }),
    listSessions: () => request("/sessions"),
    endSession: (id) => request(`/sessions/${id}/end`, { method: "POST" }),
    analyze: (id, blob, signal) => {
      const form = new FormData();
      form.append("file", blob, "frame.jpg");
      return request(`/sessions/${id}/analyze`, { method: "POST", body: form, signal });
    },
  };
})();
