const API = "";

// --- Storage ---
function getTokens() {
    return {
        access: localStorage.getItem("access_token"),
        refresh: localStorage.getItem("refresh_token"),
    };
}
function setTokens(access, refresh) {
    localStorage.setItem("access_token", access);
    if (refresh) localStorage.setItem("refresh_token", refresh);
}
function clearTokens() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
}

// --- HTTP with auto-refresh ---
async function api(path, options = {}) {
    const { access, refresh } = getTokens();
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (access) headers["Authorization"] = `Bearer ${access}`;

    let res = await fetch(API + path, { ...options, headers });

    if (res.status === 401 && refresh) {
        const refreshed = await tryRefresh(refresh);
        if (refreshed) {
            headers["Authorization"] = `Bearer ${refreshed.access_token}`;
            res = await fetch(API + path, { ...options, headers });
        } else {
            clearTokens();
            showAuth();
            throw new Error("Session expired");
        }
    }
    return res;
}

async function tryRefresh(refresh) {
    const res = await fetch(API + "/auth/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) return null;
    const data = await res.json();
    setTokens(data.access_token, data.refresh_token);
    return data;
}

// --- Views ---
function showAuth() {
    document.getElementById("auth-view").classList.remove("hidden");
    document.getElementById("dashboard-view").classList.add("hidden");
}

function showDashboard() {
    document.getElementById("auth-view").classList.add("hidden");
    document.getElementById("dashboard-view").classList.remove("hidden");
    loadDashboard();
}

function showError(msg) {
    const el = document.getElementById("auth-error");
    el.textContent = msg;
    el.classList.remove("hidden");
    setTimeout(() => el.classList.add("hidden"), 4000);
}

// --- Auth ---
async function doLogin() {
    const email = document.getElementById("login-email").value.trim();
    const password = document.getElementById("login-password").value;
    const res = await fetch(API + "/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Ошибка" }));
        showError(err.detail || "Ошибка входа");
        return;
    }
    const data = await res.json();
    setTokens(data.access_token, data.refresh_token);
    showDashboard();
}

async function doRegister() {
    const email = document.getElementById("reg-email").value.trim();
    const password = document.getElementById("reg-password").value;
    const display_name = document.getElementById("reg-name").value.trim();
    const res = await fetch(API + "/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password, display_name }),
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Ошибка" }));
        showError(err.detail || "Ошибка регистрации");
        return;
    }
    const data = await res.json();
    setTokens(data.access_token, data.refresh_token);
    showDashboard();
}

async function doLogout() {
    const { refresh } = getTokens();
    if (refresh) {
        try {
            await api("/auth/logout", {
                method: "POST",
                body: JSON.stringify({ refresh_token: refresh }),
            });
        } catch {}
    }
    clearTokens();
    showAuth();
}

function steamLogin() {
    window.location.href = "/auth/steam/login";
}

// --- Dashboard ---
async function loadDashboard() {
    await Promise.all([loadProfile(), loadPlatforms(), loadGameState()]);
}

async function loadProfile() {
    const res = await api("/auth/me");
    if (!res.ok) return;
    const p = await res.json();

    const el = document.getElementById("profile-info");
    el.innerHTML = `
        <span class="label">Имя:</span><span class="value">${escapeHtml(p.display_name)}</span>
        <span class="label">Email:</span><span class="value">${escapeHtml(p.email || "—")}</span>
        <span class="label">ID:</span><span class="value">${p.id}</span>
        <span class="label">Статус:</span><span class="value">${p.status}</span>
    `;

    const card = document.getElementById("password-setup-card");
    if (p.has_password) card.classList.add("hidden");
    else card.classList.remove("hidden");
}

async function doSetPassword() {
    const email = document.getElementById("set-email").value.trim();
    const password = document.getElementById("set-password").value;
    const password2 = document.getElementById("set-password2").value;

    if (password !== password2) {
        alert("Пароли не совпадают");
        return;
    }

    const res = await api("/auth/me/password", {
        method: "POST",
        body: JSON.stringify({ email, password }),
    });

    if (res.ok) {
        alert("Email и пароль добавлены. Теперь вы можете входить по email.");
        await loadProfile();
    } else {
        const err = await res.json().catch(() => ({}));
        if (res.status === 409) {
            alert(err.detail || "Email занят или пароль уже установлен");
        } else if (res.status === 422) {
            alert(err.detail || "Пароль не соответствует требованиям");
        } else {
            alert(err.detail || "Не удалось установить пароль");
        }
    }
}

async function loadPlatforms() {
    const res = await api("/auth/me/platforms");
    if (!res.ok) return;
    const links = await res.json();
    const el = document.getElementById("platforms-list");
    if (!links.length) {
        el.innerHTML = '<p class="empty">Платформы не привязаны</p>';
        return;
    }
    el.innerHTML = links.map(l => `
        <div class="platform-row">
            <div class="platform-info">
                <span class="platform-name">${escapeHtml(l.platform)}</span>
                <span class="platform-id">${escapeHtml(l.platform_user_id)}</span>
            </div>
            <button class="ghost small" onclick="unlinkPlatform('${escapeHtml(l.platform)}')">
                Отвязать
            </button>
        </div>
    `).join("");
}

async function unlinkPlatform(platform) {
    if (!confirm(`Отвязать ${platform}?`)) return;

    const res = await api(`/auth/me/platforms/${platform}`, { method: "DELETE" });

    if (res.ok) {
        await loadPlatforms();
    } else if (res.status === 409) {
        alert("Нельзя отвязать последний способ входа.\n" +
              "Сначала добавьте email/пароль или привяжите другую платформу.");
    } else if (res.status === 404) {
        alert("Эта платформа не привязана.");
        await loadPlatforms();
    } else {
        const err = await res.json().catch(() => ({}));
        alert(err.detail || "Не удалось отвязать платформу");
    }
}

async function deleteAccount() {
    const typed = prompt(
        "Это действие необратимо. Все данные будут удалены, все сессии — закрыты.\n\n" +
        "Для подтверждения введите DELETE:"
    );
    if (typed !== "DELETE") {
        if (typed !== null) alert("Отменено");
        return;
    }

    const res = await api("/auth/me", { method: "DELETE" });

    if (res.ok || res.status === 204) {
        clearTokens();
        alert("Аккаунт удалён");
        showAuth();
    } else {
        const err = await res.json().catch(() => ({}));
        alert(err.detail || "Не удалось удалить аккаунт");
    }
}

async function loadGameState() {
    const res = await api("/auth/me/game-state");
    if (!res.ok) return;
    const { data } = await res.json();
    document.getElementById("click-count").textContent = data.clicks || 0;
}

async function doClick() {
    const btn = document.getElementById("click-btn");
    btn.disabled = true;
    try {
        const res = await api("/auth/me/game-state/counters/clicks/increment", {
            method: "POST",
        });
        if (res.ok) {
            const { data } = await res.json();
            document.getElementById("click-count").textContent = data.clicks || 0;
        } else {
            const err = await res.json().catch(() => ({}));
            console.error("click failed:", res.status, err);
            alert(err.detail || `Не удалось сохранить клик (${res.status})`);
        }
    } catch (e) {
        console.error("click error:", e);
        alert("Сетевая ошибка при сохранении клика");
    } finally {
        btn.disabled = false;
    }
}

function escapeHtml(s) {
    const div = document.createElement("div");
    div.textContent = s;
    return div.innerHTML;
}

// --- Steam ---
async function linkSteam() {
    const res = await api("/auth/steam/link");
    if (!res.ok) {
        alert("Не удалось инициировать привязку");
        return;
    }
    const data = await res.json();
    window.location.href = data.redirect_url;
}

const STEAM_LINK_ERRORS = {
    already_linked: "Этот Steam-аккаунт уже привязан к вашему профилю.",
    linked_to_another: "Этот Steam-аккаунт привязан к другому игроку. " +
        "Отвяжите его там или войдите в нужный аккаунт.",
    player_not_found: "Аккаунт не найден. Войдите заново.",
    state_lost: "Сессия привязки истекла. Попробуйте ещё раз.",
    invalid_state: "Некорректный запрос привязки.",
    steam_auth_failed: "Не удалось подтвердить вход через Steam.",
};

function showSteamLinkError(code) {
    const msg = STEAM_LINK_ERRORS[code] || "Не удалось привязать Steam.";
    alert(msg);
}

// --- Yandex ---
function yandexLogin() {
    window.location.href = "/auth/yandex/login";
}

const YANDEX_LOGIN_ERRORS = {
    yandex_auth_failed: "Не удалось подтвердить вход через Яндекс.",
    yandex_no_user: "Яндекс не вернул данные пользователя.",
    player_inactive: "Аккаунт заблокирован или удалён.",
};

// --- Yandex link ---
async function linkYandex() {
    // Регистрируем намерение с Bearer-токеном
    const res = await api("/auth/yandex/link/prepare", { method: "POST" });
    if (!res.ok) {
        alert("Не удалось инициировать привязку");
        return;
    }
    window.location.href = "/auth/yandex/link";
}

const YANDEX_LINK_ERRORS = {
    already_linked: "Этот Яндекс-аккаунт уже привязан к вашему профилю.",
    linked_to_another: "Этот Яндекс-аккаунт привязан к другому игроку.",
    player_not_found: "Аккаунт не найден. Войдите заново.",
    state_lost: "Сессия привязки истекла. Попробуйте ещё раз.",
    invalid_state: "Некорректный запрос привязки.",
    yandex_auth_failed: "Не удалось подтвердить вход через Яндекс.",
    yandex_no_user: "Яндекс не вернул данные пользователя.",
};

function showYandexLinkError(code) {
    alert(YANDEX_LINK_ERRORS[code] || "Не удалось привязать Яндекс.");
}

// --- Callbacks handling ---
function handleRedirectFragment() {
    const hash = window.location.hash.substring(1);
    if (!hash) return;
    const params = new URLSearchParams(hash);
    const access = params.get("access_token");
    const refresh = params.get("refresh_token");
    const linked = params.get("steam_linked");
    const linkError = params.get("steam_link_error");
    const yandexLinked = params.get("yandex_linked");
    const yandexLinkError = params.get("yandex_link_error");
    const yandexLoginError = params.get("yandex_login_error");

    if (access && refresh) {
        setTokens(access, refresh);
        history.replaceState(null, "", "/");
        showDashboard();
    } else if (linked || yandexLinked) {
        history.replaceState(null, "", "/");
        showDashboard();
    } else if (linkError) {
        history.replaceState(null, "", "/");
        showSteamLinkError(linkError);
    } else if (yandexLinkError) {
        history.replaceState(null, "", "/");
        showYandexLinkError(yandexLinkError);
    } else if (yandexLoginError) {
        history.replaceState(null, "", "/");
        showAuth();
        showError(YANDEX_LOGIN_ERRORS[yandexLoginError] || "Не удалось войти через Яндекс.");
    }
}

// --- Bootstrap ---
window.addEventListener("DOMContentLoaded", () => {
    handleRedirectFragment();
    const { access } = getTokens();
    if (access) showDashboard();
    else showAuth();
});
