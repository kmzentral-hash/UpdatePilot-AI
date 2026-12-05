import { renderSettings } from "./settings_view.js";
import {
    api, login, logout, sessionStatus
} from "./api.js";

const $ = id => document.getElementById(id);
const content = $("content");

let view = "dashboard";
let busy = false;
let inventory = null;
let generation = 0;

function node(tag, value, className) {
    const element = document.createElement(tag);

    if (value !== undefined) {
        element.textContent = String(value);
    }

    if (className) {
        element.className = className;
    }

    return element;
}

function heading(title, description) {
    content.replaceChildren(
        node("h1", title),
        node("p", description)
    );
}

function panel(title) {
    const element = node("section", undefined, "glass panel");
    element.append(node("h2", title));
    content.append(element);
    return element;
}

function button(label, action, primary = false) {
    const element = node(
        "button", label, primary ? "primary" : ""
    );

    element.type = "button";
    element.addEventListener("click", () => run(action));
    return element;
}

function notice(message = "") {
    $("notice").textContent = message;
}

async function run(action) {
    if (busy) {
        notice("Eine andere Aktion läuft bereits.");
        return;
    }

    busy = true;
    notice("Daten werden verarbeitet ...");

    try {
        await action();
        notice("");
    } catch (error) {
        notice(error.message || "Anfrage fehlgeschlagen.");
    } finally {
        busy = false;
    }
}

function showLogin() {
    generation++;
    inventory = null;
    content.replaceChildren();
    $("shell").hidden = true;
    $("login").hidden = false;
    $("token").value = "";
}

function showApp() {
    $("login").hidden = true;
    $("shell").hidden = false;
}

function table(container, headers, rows) {
    const wrapper = node("div", undefined, "table-wrap");
    const element = node("table");
    const head = node("thead");
    const headRow = node("tr");

    for (const header of headers) {
        const th = node("th", header);
        th.scope = "col";
        headRow.append(th);
    }

    head.append(headRow);
    element.append(head);

    const body = node("tbody");

    for (const row of rows) {
        const tr = node("tr");

        for (const value of row) {
            const td = node("td");

            if (value instanceof Node) {
                td.append(value);
            } else {
                td.textContent = String(value ?? "—");
            }

            tr.append(td);
        }

        body.append(tr);
    }

    element.append(body);
    wrapper.append(element);
    container.append(wrapper);
}

function metric(container, label, value) {
    const card = node("div", undefined, "glass metric");
    card.append(node("small", label), node("strong", value));
    container.append(card);
}

async function dashboard() {
    heading(
        "Dein System. Unter Kontrolle.",
        "Lokales, intelligentes Softwaremanagement."
    );

    const [system, updates] = await Promise.all([
        api("system"), api("updates")
    ]);
    $("app-version").textContent = "LOCAL FIRST / V" + system.version;

    const metrics = node("div", undefined, "metrics");

    metric(
        metrics, "Installierte Software",
        inventory?.registry_count ?? "Nicht erfasst"
    );

    metric(
        metrics, "Update-Kandidaten",
        updates.scan_available ? updates.items.length : "—"
    );

    metric(
        metrics, "Lokale KI",
        system.settings.ai_enabled ? (system.ollama.available ? "Online" : "Offline") : "Deaktiviert"
    );

    metric(
        metrics, "Installation",
        system.installation_enabled ? "Aktiv" : "Gesperrt"
    );

    content.append(metrics);

    const actions = panel("System analysieren");

    actions.append(
        button("Update-Scan starten", async () => {
            await api("updates/scan", {});
            await render("updates");
        }, true),
        button("Softwareinventar erfassen", async () => {
            inventory = await api("inventory", {});
            await render("inventory");
        })
    );

    const info = panel("Letzter Update-Scan");

    info.append(node("p",
        updates.scanned_at
            ? new Date(updates.scanned_at).toLocaleString("de-DE")
            : "Noch kein Scan gespeichert."
    ));
}

async function software() {
    heading("Softwareinventar", "Erkannte Windows-Anwendungen.");

    const toolbar = node("div", undefined, "toolbar");

    const search = node("input");
    search.type = "search";
    search.placeholder = "Software suchen ...";
    search.setAttribute("aria-label", "Software suchen");

    toolbar.append(
        search,
        button("Inventar aktualisieren", async () => {
            inventory = await api("inventory", {});
            await render("inventory");
        }, true)
    );

    content.append(toolbar);

    const results = panel("Installierte Anwendungen");
    const list = node("div");
    results.append(list);

    function draw() {
        list.replaceChildren();

        if (!inventory) {
            list.append(node("p", "Bitte Inventar erfassen."));
            return;
        }

        const term = search.value.toLowerCase();

        const rows = inventory.registry_applications
            .filter(item => (
                `${item.name} ${item.publisher}`
                    .toLowerCase().includes(term)
            ))
            .map(item => [
                item.name,
                item.version,
                item.publisher,
                item.scope
            ]);

        table(list, [
            "Anwendung", "Version", "Hersteller", "Bereich"
        ], rows);

        list.append(node("p", `${rows.length} Einträge`));
    }

    search.addEventListener("input", draw);
    draw();
}

async function updatesView() {
    heading("Update Center",
        "Versionskandidaten prüfen und bewerten.");

    const data = await api("updates");

    const toolbar = node("div", undefined, "toolbar");

    toolbar.append(button("Neu scannen", async () => {
        await api("updates/scan", {});
        await render("updates");
    }, true));

    content.append(toolbar);

    const results = panel("Verfügbare Aktualisierungen");

    if (!data.scan_available) {
        results.append(node("p", "Noch kein Scan vorhanden."));
        return;
    }

    results.append(node("p",
        "Die angebotenen Versionen können ältere Versionen enthalten. "
        + "Es wurde noch keine Zielversion verbindlich geprüft."
    ));

    const rows = data.items.map(item => {
        const selector = node("select");

        selector.setAttribute(
            "aria-label", `Zielversion für ${item.name}`
        );

        const empty = node("option", "Version auswählen");
        empty.value = "";
        selector.append(empty);

        for (const version of item.candidate_versions) {
            const option = node("option", version);
            option.value = version;
            selector.append(option);
        }

        const actions = node("div", undefined, "actions");

        const review = button("KI prüfen", async () => {
            if (!selector.value) {
                throw new Error("Bitte Zielversion auswählen.");
            }

            const result = await api("ai/assessment", {
                package_id: item.package_id,
                source: item.source,
                target_version: selector.value,
                use_ai: true,
                refresh: false
            });

            showAssessment(result);
        });

        const exclude = button("Ausschließen", async () => {
            const reason = window.prompt(
                "Grund für den Ausschluss:"
            );

            if (!reason?.trim()) return;

            await api("exclusions", {
                package_id: item.package_id,
                source: item.source,
                reason
            });

            await render("updates");
        });

        if (item.status === "excluded") {
            review.disabled = true;
            exclude.disabled = true;
        }

        const simulation = button(
            "Simulation",
            async () => {
                if (!selector.value) {
                    throw new Error(
                        "Bitte Zielversion ausw?hlen."
                    );
                }

                const confirmed = window.confirm(
                    `Update-Simulation f?r ${item.name} `
                    + `auf ${selector.value} starten? `
                    + "Es wird nichts installiert."
                );

                if (!confirmed) return;

                const result = await api("updates/simulate", {
                    package_id: item.package_id,
                    source: item.source,
                    target_version: selector.value,
                    confirmed: true
                });

                if (!result.preflight_passed
                    || result.installation_started) {
                    throw new Error(
                        "Simulation konnte nicht best?tigt werden."
                    );
                }

                document.getElementById(
                    "simulation-result"
                )?.remove();

                const card = panel("Simulation erfolgreich");
                card.id = "simulation-result";

                card.append(
                    node("strong", item.name),
                    node("p",
                        `Gepr?fte Zielversion: ${result.target_version}`
                    ),
                    node("p",
                        "Live-Pr?fung bestanden. "
                        + "Keine Software installiert."
                    )
                );

                card.scrollIntoView({block: "nearest"});
            }
        );

        simulation.disabled =
            item.status === "excluded"
            || !item.candidate_versions.length;

        actions.append(review, simulation, exclude);

        return [
            item.name,
            item.installed_version,
            selector,
            item.status === "excluded"
                ? "Ausgeschlossen" : "Prüfung erforderlich",
            actions
        ];
    });

    table(results, [
        "Software", "Installiert", "Zielversion",
        "Status", "Aktionen"
    ], rows);
}

function showAssessment(result) {
    document.getElementById("assessment-result")?.remove();

    const card = panel("KI-Bewertung");
    card.id = "assessment-result";

    card.append(
        node("strong", result.package.package_id),
        node("p", result.summary),
        node("small", `Quelle: ${result.assessment_source}`)
    );

    const list = node("ul");

    for (const consideration of result.considerations) {
        list.append(node("li", consideration));
    }

    card.append(
        list,
        node("p",
            "Keine verifizierte Sicherheits- oder "
            + "Kompatibilitätsgarantie. Keine Installationsfreigabe."
        )
    );

    card.scrollIntoView({block: "nearest"});
}

async function assistant() {
    heading("KI-Assistent", "Lokale Softwareberatung.");

    const card = panel("Update-Bewertungen");
    const system = await api("system");

    card.append(
        node("p",
            system.ollama.model_ready
                ? `Konfiguriertes Modell: ${system.settings.model}`
                : "Ollama nicht bereit. Regelbasierter Fallback aktiv."
        ),
        node("p",
            "Wähle im Update Center ein Paket und eine "
            + "Zielversion für eine individuelle KI-Bewertung."
        ),
        button("Zum Update Center", () => render("updates"), true)
    );
}

async function exclusions() {
    heading("Ausschlüsse",
        "Software von der Update-Planung ausnehmen.");

    const data = await api("exclusions");
    const card = panel("Ausgeschlossene Pakete");

    table(card, ["Paket", "Quelle", "Grund", "Aktion"],
        data.map(item => [
            item.package_id,
            item.source,
            item.reason,
            button("Entfernen", async () => {
                await api("exclusions/remove", {
                    package_id: item.package_id,
                    source: item.source
                });

                await render("exclusions");
            })
        ])
    );

    if (!data.length) {
        card.append(node("p", "Keine Ausschlüsse vorhanden."));
    }
}

async function history() {
    heading("Historie", "Lokales Aktivitätsprotokoll.");

    const [events, executions] = await Promise.all([
        api("history"), api("executions")
    ]);

    const card = panel("Verwaltungsaktionen");

    table(card, ["Zeit", "Ereignis", "Details"],
        events.map(item => [
            item.created_at, item.event, item.details
        ])
    );

    const installs = panel("Installationsverlauf");

    table(installs, ["Paket", "Zielversion", "Status"],
        executions.map(item => [
            item.package_id, item.target_version, item.status
        ])
    );

    if (!executions.length) {
        installs.append(node("p", "Keine Installationen."));
    }
}

async function systemCenter() {
    heading("System Center", "Status und lokale Einstellungen.");

    const status = await api("system");
    const card = panel("Systemdiagnose");

    table(card, ["Komponente", "Status"], [
        ["Anwendung", status.application],
        ["Version", status.version],
        ["Server", "Lokal"],
        ["Ollama", status.ollama.available ? "Online" : "Offline"],
        ["KI-Modell", status.settings.model],
        ["Installationen", "Gesperrt"],
        ["Offene Ausführungen",
            status.execution.running_or_interrupted],
        ["Nicht verifiziert",
            status.execution.unverified_count]
    ]);

    card.append(button("Status aktualisieren",
        () => render("system")));

    await renderSettings(content);
}

const views = {
    dashboard,
    inventory: software,
    updates: updatesView,
    assistant,
    exclusions,
    history,
    system: systemCenter
};

async function render(next) {
    if (!Object.hasOwn(views, next)) next = "dashboard";

    view = next;

    const currentGeneration = generation;

    for (const element of document.querySelectorAll("[data-view]")) {
        if (element.dataset.view === view) {
            element.setAttribute("aria-current", "page");
        } else {
            element.removeAttribute("aria-current");
        }
    }

    await views[view]();

    if (currentGeneration !== generation) {
        content.replaceChildren();
    }
}

for (const element of document.querySelectorAll("[data-view]")) {
    element.addEventListener("click", () => {
        run(() => render(element.dataset.view));
    });
}


$("login-form").addEventListener("submit", async event => {
    event.preventDefault();

    if (busy) return;

    $("login-error").textContent = "";
    const token = $("token").value.trim();
    $("token").value = "";
    const submit = $("login-form").querySelector(
        'button[type="submit"]'
    );

    submit.disabled = true;
    busy = true;

    try {
        await login(token);
        showApp();
        await render("dashboard");
    } catch {
        showLogin();
        $("login-error").textContent =
            "Anmeldung fehlgeschlagen.";
    } finally {
        submit.disabled = false;
        busy = false;
    }
});

$("logout").addEventListener("click", async () => {
    try {
        await logout();
        showLogin();
    } catch {
        notice("Abmeldung fehlgeschlagen. Bitte erneut versuchen.");
    }
});

window.addEventListener("session-expired", showLogin);

async function checkSession() {
    try {
        const status = await sessionStatus();

        if (!status.authenticated) {
            showLogin();
            return false;
        }

        return true;
    } catch {
        return false;
    }
}

async function init() {
    // Remove credentials left by the former frontend.
    sessionStorage.removeItem("updatepilot.session");

    if (await checkSession()) {
        showApp();
        await run(() => render("dashboard"));
    } else {
        showLogin();
    }
}

setInterval(() => {
    if (!$("shell").hidden) {
        checkSession();
    }
}, 30000);

init();
