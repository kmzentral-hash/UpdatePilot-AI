export async function api(path, body) {
    const headers = {
        "X-UpdatePilot-Request": "1"
    };

    const options = {
        method: body === undefined ? "GET" : "POST",
        headers,
        cache: "no-store",
        credentials: "same-origin"
    };

    if (body !== undefined) {
        headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(body);
    }

    const response = await fetch(`/api/${path}`, options);

    if (response.status === 401) {
        window.dispatchEvent(new Event("session-expired"));
        throw new Error("Sitzung abgelaufen oder ungueltig.");
    }

    if (!response.ok) {
        throw new Error(
            `Anfrage fehlgeschlagen: ${response.status}`
        );
    }

    return response.json();
}

export function login(token) {
    return api("session/login", {token});
}

export function logout() {
    return api("session/logout", {});
}

export function sessionStatus() {
    return api("session");
}
