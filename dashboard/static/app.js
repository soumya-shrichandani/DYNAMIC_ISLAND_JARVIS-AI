/*
JARVIS Dynamic Island Edition - Mobile Bridge Client
# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
*/

const MAX_LOG_ENTRIES = 150;
const loc = window.location;
let socket = null;
let reconnectDelay = 1500;
let pulseTimer = null;

function getAuthToken() {
    const params = new URLSearchParams(loc.search);
    const urlToken = params.get("token");
    if (urlToken) {
        sessionStorage.setItem("jarvis_dash_token", urlToken.trim());
        // Strip token from address bar after saving so screenshots/history stay clean.
        params.delete("token");
        const cleanQs = params.toString();
        window.history.replaceState({}, "", loc.pathname + (cleanQs ? "?" + cleanQs : ""));
        return urlToken.trim();
    }
    return sessionStorage.getItem("jarvis_dash_token") || "";
}

function ensureToken(forcePrompt = false) {
    let tok = getAuthToken();
    if (!tok || forcePrompt) {
        const entered = window.prompt("Enter your JARVIS dashboard token (printed in the JARVIS console):") || "";
        tok = entered.trim();
        if (tok) sessionStorage.setItem("jarvis_dash_token", tok);
    }
    return tok;
}

function setStatusPill(label, cls) {
    const pill = document.getElementById("status-pill");
    if (!pill) return;
    pill.textContent = label;
    pill.className = "status-pill " + cls;
}

function connectWebSocket() {
    const tok = getAuthToken();
    if (!tok) {
        setStatusPill("AUTH REQUIRED", "offline");
        document.getElementById("live-subtitle").textContent = "Open the URL with ?token=... shown in the JARVIS console.";
        return;
    }
    const proto = loc.protocol === "https:" ? "wss://" : "ws://";
    const wsUrl = `${proto}${loc.host}/ws?token=${encodeURIComponent(tok)}`;
    try {
        socket = new WebSocket(wsUrl);

        socket.onopen = () => {
            reconnectDelay = 1500;
            setStatusPill("ONLINE", "online");
            addLog("System", "Connected to JARVIS Dynamic Island.");
        };

        socket.onerror = () => {
            setStatusPill("ERROR", "offline");
        };

        socket.onclose = (ev) => {
            if (ev.code === 1008) {
                setStatusPill("UNAUTHORIZED", "offline");
                addLog("System", "Auth rejected. Reload with the current ?token=... from the JARVIS console.");
                return;
            }
            setStatusPill("RECONNECTING", "connecting");
            const delay = reconnectDelay;
            reconnectDelay = Math.min(15000, Math.round(reconnectDelay * 1.6));
            setTimeout(connectWebSocket, delay);
        };

        socket.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                if (data.type === "speech") {
                    document.getElementById("live-subtitle").textContent = data.message || data.text || "";
                    pulseCore(0.8);
                } else if (data.type === "user") {
                    addLog("You", data.message || "");
                } else if (data.type === "log") {
                    addLog(data.sender || data.level || "JARVIS", data.message || "");
                } else if (data.type === "system") {
                    document.getElementById("live-subtitle").textContent = data.message || "Connected.";
                    addLog("System", data.message || "");
                } else if (data.type === "status") {
                    setStatusPill((data.message || "ONLINE").slice(0, 18), "online");
                } else if (data.type === "error") {
                    addLog("Error", data.message || "Request rejected.");
                }
            } catch (_e) {
                // Ignore malformed frame
            }
        };
    } catch (e) {
        addLog("System", "WS connect error: " + e.message);
    }
}

function pulseCore(scale) {
    const core = document.getElementById("plasma-center");
    if (!core) return;
    if (pulseTimer) clearTimeout(pulseTimer);
    core.style.transform = `scale(${1.0 + scale * 0.4})`;
    pulseTimer = setTimeout(() => {
        core.style.transform = "scale(1.0)";
        pulseTimer = null;
    }, 300);
}

function addLog(sender, text) {
    const box = document.getElementById("log-box");
    if (!box) return;
    const div = document.createElement("div");
    const low = String(sender || "").toLowerCase();
    const isUser = low === "user" || low === "you";
    div.className = "log-entry " + (isUser ? "log-user" : "log-jarvis");
    div.textContent = `[${String(sender || "JARVIS").toUpperCase()}]: ${text}`;
    box.appendChild(div);
    while (box.children.length > MAX_LOG_ENTRIES) {
        box.removeChild(box.firstChild);
    }
    box.scrollTop = box.scrollHeight;
}

async function sendCommand(text) {
    const clean = String(text || "").trim();
    if (!clean) return;
    const tok = ensureToken();
    if (!tok) {
        addLog("System", "Missing auth token.");
        return;
    }
    addLog("You", clean);
    pulseCore(0.5);

    try {
        const resp = await fetch("/api/command", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-Jarvis-Token": tok,
            },
            body: JSON.stringify({ command: clean }),
        });
        if (!resp.ok) {
            const detail = await resp.text().catch(() => resp.statusText);
            addLog("Error", `HTTP ${resp.status}: ${detail}`);
            if (resp.status === 401) {
                sessionStorage.removeItem("jarvis_dash_token");
                setStatusPill("UNAUTHORIZED", "offline");
            }
        }
    } catch (e) {
        addLog("System", "Transmission failed: " + e.message);
    }
}

function submitInput() {
    const input = document.getElementById("cmd-input");
    const val = (input.value || "").trim();
    if (val) {
        sendCommand(val);
        input.value = "";
    }
}

document.getElementById("btn-send").addEventListener("click", submitInput);
document.getElementById("cmd-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") submitInput();
});
document.querySelectorAll(".action-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
        sendCommand(btn.getAttribute("data-cmd") || "");
    });
});

async function pollTelemetry() {
    const tok = getAuthToken();
    if (!tok) return;
    try {
        const resp = await fetch("/api/telemetry", {
            headers: { "X-Jarvis-Token": tok },
        });
        if (resp.status === 401) {
            setStatusPill("UNAUTHORIZED", "offline");
            return;
        }
        if (!resp.ok) return;
        const data = await resp.json();
        const cpu = data.cpu_percent ?? data.cpu?.total_percent ?? 0;
        const ram = data.ram_percent ?? data.memory?.percent ?? 0;
        const disk = data.disk_percent ?? data.disk?.percent ?? 0;
        const diskPath = data.disk?.path || "";
        const gpuLoad = data.gpu?.load;
        document.getElementById("val-cpu").textContent = `${cpu}%`;
        document.getElementById("val-ram").textContent = `${ram}%`;
        document.getElementById("val-disk").textContent = `${disk}%`;
        if (diskPath) {
            document.getElementById("lbl-disk").textContent = `DISK ${diskPath.replace(/\\$/, "")}`;
        }
        document.getElementById("val-gpu").textContent = gpuLoad != null ? `${gpuLoad}%` : "N/A";
    } catch (_e) {
        // Ignore transient network errors
    }
}

getAuthToken();
setInterval(pollTelemetry, 2500);
pollTelemetry();
connectWebSocket();
