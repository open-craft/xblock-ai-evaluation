/* Javascript for lock-aware Studio editor behavior on API key fields. */
function AIEvalStudioEditor(runtime, element, data) {
    "use strict";

    StudioEditableXBlockMixin(runtime, element);

    var rootElement = (element && element[0]) ? element[0] : element;
    if (!rootElement || typeof rootElement.querySelector !== "function") {
        return;
    }

    var judge0ApiKeyField = rootElement.querySelector("#xb-field-edit-judge0_api_key");
    var judge0ApiKeyLabel = rootElement.querySelector("label[for='xb-field-edit-judge0_api_key']");

    var lockBadgeClass = "ai-eval-lock-badge";
    var lockedEntryClass = "ai-eval-locked-entry";

    var setDisabled = function(field, disabled) {
        if (!field) {
            return;
        }

        field.disabled = Boolean(disabled);
        if (field.disabled) {
            field.setAttribute("aria-disabled", "true");
        } else {
            field.removeAttribute("aria-disabled");
        }

        var settingEntry = field.closest("li");
        if (!settingEntry) {
            return;
        }

        if (field.disabled) {
            settingEntry.classList.add(lockedEntryClass);
        } else {
            settingEntry.classList.remove(lockedEntryClass);
        }
    };

    var setLockBadge = function(label, locked) {
        if (!label) {
            return;
        }

        var badge = label.querySelector("." + lockBadgeClass);
        if (locked) {
            if (!badge) {
                badge = document.createElement("span");
                badge.className = lockBadgeClass;
                badge.textContent = " (Locked by admin)";
                label.appendChild(badge);
            }
            return;
        }

        if (badge) {
            badge.remove();
        }
    };

    var judge0Locked = Boolean(data && data.lock_judge0_api_key);
    setDisabled(judge0ApiKeyField, judge0Locked);
    setLockBadge(judge0ApiKeyLabel, judge0Locked);
}
