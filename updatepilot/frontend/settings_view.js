import { api } from "./api.js";

function element(tag, value) {
    const item = document.createElement(tag);

    if (value !== undefined) {
        item.textContent = String(value);
    }

    return item;
}

export async function renderSettings(container) {
    const card = element("section");
    card.className = "glass panel";

    card.append(element("h2", "KI-Einstellungen"));

    const [settings, discovery] = await Promise.all([
        api("settings"),
        api("models")
    ]);

    const form = element("form");
    form.className = "settings-form";

    const label = element("label", "Lokales KI-Modell");
    label.htmlFor = "settings-model";

    const select = element("select");
    select.id = "settings-model";

    const models = [...new Set([
        settings.model,
        ...discovery.models
    ])];

    for (const model of models) {
        const option = element("option", model);
        option.value = model;
        select.append(option);
    }

    select.value = settings.model;

    const aiLabel = element(
        "label", "KI-Bewertungen aktivieren"
    );

    aiLabel.htmlFor = "settings-ai-enabled";

    const enabled = element("input");
    enabled.type = "checkbox";
    enabled.id = "settings-ai-enabled";
    enabled.checked = settings.ai_enabled;

    const save = element("button", "Einstellungen speichern");
    save.type = "submit";
    save.className = "primary";

    const status = element("p");
    status.setAttribute("role", "status");

    function validateSelection() {
        save.disabled = !discovery.available
            || !discovery.models.includes(select.value);
    }

    select.addEventListener("change", validateSelection);

    validateSelection();

    if (!discovery.available) {
        status.textContent =
            "Ollama ist nicht erreichbar. Einstellungen bleiben erhalten.";
    }

    form.append(
        label,
        select,
        aiLabel,
        enabled,
        save,
        status
    );

    form.addEventListener("submit", async event => {
        event.preventDefault();

        if (save.disabled) return;

        save.disabled = true;

        try {
            await api("settings", {
                model: select.value,
                ai_enabled: enabled.checked
            });

            status.textContent = "Einstellungen gespeichert.";
        } catch (error) {
            status.textContent = error.message;
        } finally {
            validateSelection();
        }
    });

    card.append(
        form,
        element("p",
            "Modelle werden nicht automatisch heruntergeladen. "
            + "Die KI besitzt keine Installationsberechtigung."
        )
    );

    container.append(card);
}
