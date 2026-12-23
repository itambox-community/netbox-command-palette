/**
 * NetBox Command Palette (Ctrl/Cmd+K)
 * Extracted from ITAMBox — zero external JS dependencies.
 */
(function () {
    "use strict";

    var SCRIPT_ID = "nb-command-palette-script";
    var OVERLAY_ID = "nb-command-palette-overlay";
    var INPUT_ID = "nb-command-palette-input";
    var RESULTS_ID = "nb-command-palette-results";
    var DEBOUNCE_MS = 150;

    var activeIndex = -1;
    var optionElements = [];
    var paletteItems = [];
    var requestController = null;
    var debounceTimer = null;
    var lastFocusedElement = null;

    function getScriptConfig() {
        var el = document.getElementById(SCRIPT_ID);
        if (!el) {
            return { url: "", showCredit: true };
        }
        return {
            url: el.getAttribute("data-palette-url") || "",
            showCredit: el.getAttribute("data-show-credit") !== "false",
        };
    }

    function ensureOverlay() {
        var existing = document.getElementById(OVERLAY_ID);
        if (existing) {
            return existing;
        }
        var cfg = getScriptConfig();
        var overlay = document.createElement("div");
        overlay.id = OVERLAY_ID;
        overlay.className = "nb-cp-overlay";
        overlay.setAttribute("role", "dialog");
        overlay.setAttribute("aria-modal", "true");
        overlay.setAttribute("aria-label", "Command Palette");

        var creditHtml = cfg.showCredit
            ? '<span class="nb-cp-credit">by <a href="https://github.com/itambox-community" target="_blank" rel="noopener noreferrer">ITAMBox</a></span>'
            : "";

        overlay.innerHTML =
            '<div class="nb-cp-dialog">' +
            '  <div class="nb-cp-search">' +
            '    <i class="mdi mdi-magnify nb-cp-search-icon" aria-hidden="true"></i>' +
            '    <input type="text" id="' + INPUT_ID + '" class="nb-cp-input"' +
            '      placeholder="Type a command or search NetBox..."' +
            '      autocomplete="off" spellcheck="false" role="combobox"' +
            '      aria-expanded="true" aria-controls="' + RESULTS_ID + '" aria-autocomplete="list">' +
            '    <button type="button" class="btn-close nb-cp-close" aria-label="Close"></button>' +
            "  </div>" +
            '  <div class="nb-cp-results" id="' + RESULTS_ID + '" role="listbox" aria-label="Command palette results"></div>' +
            '  <div class="nb-cp-footer">' +
            "    <span><kbd>&uarr;</kbd><kbd>&darr;</kbd> Navigate</span>" +
            "    <span><kbd>&crarr;</kbd> Open</span>" +
            "    <span><kbd>Esc</kbd> Close</span>" +
            creditHtml +
            "  </div>" +
            "</div>";

        overlay.addEventListener("click", function (event) {
            if (event.target === overlay) {
                closePalette();
            }
        });
        var closeBtn = overlay.querySelector(".nb-cp-close");
        if (closeBtn) {
            closeBtn.addEventListener("click", closePalette);
        }
        var input = overlay.querySelector("#" + INPUT_ID);
        if (input) {
            input.addEventListener("input", handleInput);
            input.addEventListener("keydown", handleInputKeydown);
        }

        document.body.appendChild(overlay);
        return overlay;
    }

    function getInput() {
        return document.getElementById(INPUT_ID);
    }

    function getResults() {
        return document.getElementById(RESULTS_ID);
    }

    function setActiveOption(index, scroll) {
        if (optionElements.length === 0) {
            activeIndex = -1;
            return;
        }
        activeIndex = ((index % optionElements.length) + optionElements.length) % optionElements.length;
        optionElements.forEach(function (option, i) {
            option.setAttribute("aria-selected", i === activeIndex ? "true" : "false");
        });
        var activeOption = optionElements[activeIndex];
        var input = getInput();
        if (input) {
            input.setAttribute("aria-activedescendant", activeOption.id);
        }
        if (scroll) {
            activeOption.scrollIntoView({ block: "nearest" });
        }
    }

    function moveActiveOption(delta) {
        if (paletteItems.length === 0) {
            return;
        }
        if (activeIndex < 0) {
            setActiveOption(0, true);
            return;
        }
        setActiveOption(activeIndex + delta, true);
    }

    function clearResults(container) {
        while (container.firstChild) {
            container.removeChild(container.firstChild);
        }
    }

    function renderEmptyState(container, message) {
        var empty = document.createElement("div");
        empty.className = "nb-cp-empty";
        empty.textContent = message;
        container.appendChild(empty);
    }

    function createOptionElement(item, index) {
        var option = document.createElement("div");
        option.id = "nb-cp-option-" + index;
        option.className = "nb-cp-item";
        option.setAttribute("role", "option");
        option.setAttribute("aria-selected", "false");

        if (item.icon) {
            var icon = document.createElement("i");
            var iconName = String(item.icon).replace(/[^a-z0-9-]/gi, "");
            icon.className = "mdi " + (iconName || "mdi-command");
            icon.setAttribute("aria-hidden", "true");
            option.appendChild(icon);
        }

        var text = document.createElement("span");
        text.className = "nb-cp-item-text";

        var title = document.createElement("span");
        title.className = "nb-cp-item-title";
        title.textContent = item.title;
        text.appendChild(title);

        if (item.subtitle) {
            var subtitle = document.createElement("span");
            subtitle.className = "nb-cp-item-subtitle";
            subtitle.textContent = item.subtitle;
            text.appendChild(subtitle);
        }

        option.appendChild(text);
        option.addEventListener("mousedown", function (event) {
            event.preventDefault();
        });
        option.addEventListener("click", function () {
            activateItem(item);
        });
        return option;
    }

    function renderGroups(groups) {
        var results = getResults();
        if (!results) {
            return;
        }
        clearResults(results);
        paletteItems = [];
        optionElements = [];
        activeIndex = -1;

        var input = getInput();
        if (input) {
            input.removeAttribute("aria-activedescendant");
        }

        var optionIndex = 0;
        groups.forEach(function (group, groupIndex) {
            if (!Array.isArray(group.items) || group.items.length === 0) {
                return;
            }
            var groupEl = document.createElement("div");
            groupEl.className = "nb-cp-group";
            groupEl.setAttribute("role", "group");
            var labelId = "nb-cp-group-" + groupIndex;
            groupEl.setAttribute("aria-labelledby", labelId);

            var label = document.createElement("div");
            label.id = labelId;
            label.className = "nb-cp-group-label";
            label.textContent = group.label;
            groupEl.appendChild(label);

            group.items.forEach(function (item) {
                var option = createOptionElement(item, optionIndex);
                groupEl.appendChild(option);
                paletteItems.push(item);
                optionElements.push(option);
                optionIndex += 1;
            });
            results.appendChild(groupEl);
        });

        if (paletteItems.length > 0) {
            setActiveOption(0, false);
        } else {
            renderEmptyState(results, "No commands or results found");
        }
    }

    function activateItem(item) {
        if (item.action === "toggle-theme") {
            closePalette();
            var themeBtn = document.querySelector(".color-mode-toggle, [data-bs-theme-value]");
            if (themeBtn) {
                themeBtn.click();
            } else {
                var current = document.documentElement.getAttribute("data-bs-theme") || "light";
                document.documentElement.setAttribute("data-bs-theme", current === "dark" ? "light" : "dark");
            }
            return;
        }
        if (item.url) {
            closePalette();
            window.location.assign(item.url);
        }
    }

    function fetchCommands(query) {
        var cfg = getScriptConfig();
        if (!cfg.url) {
            return;
        }
        if (requestController) {
            requestController.abort();
        }
        var controller = new AbortController();
        requestController = controller;

        var url = new URL(cfg.url, window.location.origin);
        url.searchParams.set("q", query);

        fetch(url.toString(), {
            credentials: "same-origin",
            headers: {
                Accept: "application/json",
                "X-Requested-With": "XMLHttpRequest",
            },
            signal: controller.signal,
        })
            .then(function (response) {
                if (!response.ok) {
                    throw new Error("HTTP " + response.status);
                }
                return response.json();
            })
            .then(function (data) {
                if (controller.signal.aborted) {
                    return;
                }
                renderGroups(Array.isArray(data.groups) ? data.groups : []);
            })
            .catch(function (err) {
                if (controller.signal.aborted || (err && err.name === "AbortError")) {
                    return;
                }
                var results = getResults();
                if (results) {
                    clearResults(results);
                    renderEmptyState(results, "Unable to load commands");
                }
            })
            .finally(function () {
                if (requestController === controller) {
                    requestController = null;
                }
            });
    }

    function handleInput() {
        var input = getInput();
        if (!input) {
            return;
        }
        var query = input.value.trim();
        if (debounceTimer !== null) {
            window.clearTimeout(debounceTimer);
        }
        debounceTimer = window.setTimeout(function () {
            debounceTimer = null;
            fetchCommands(query);
        }, DEBOUNCE_MS);
    }

    function handleInputKeydown(event) {
        if (event.key === "ArrowDown") {
            event.preventDefault();
            moveActiveOption(1);
        } else if (event.key === "ArrowUp") {
            event.preventDefault();
            moveActiveOption(-1);
        } else if (event.key === "Enter") {
            if (activeIndex >= 0 && activeIndex < paletteItems.length) {
                event.preventDefault();
                activateItem(paletteItems[activeIndex]);
            }
        } else if (event.key === "Escape") {
            event.preventDefault();
            closePalette();
        }
    }

    function openPalette() {
        var overlay = ensureOverlay();
        lastFocusedElement = document.activeElement instanceof HTMLElement ? document.activeElement : null;
        overlay.classList.add("is-open");
        var input = getInput();
        if (input) {
            input.focus();
            input.select();
            fetchCommands(input.value.trim());
        }
    }

    function closePalette() {
        var overlay = document.getElementById(OVERLAY_ID);
        if (!overlay) {
            return;
        }
        overlay.classList.remove("is-open");
        if (requestController) {
            requestController.abort();
            requestController = null;
        }
        if (debounceTimer !== null) {
            window.clearTimeout(debounceTimer);
            debounceTimer = null;
        }
        if (lastFocusedElement && lastFocusedElement.isConnected) {
            lastFocusedElement.focus();
        }
        lastFocusedElement = null;
    }

    function togglePalette() {
        var overlay = document.getElementById(OVERLAY_ID);
        if (overlay && overlay.classList.contains("is-open")) {
            closePalette();
        } else {
            openPalette();
        }
    }

    window.addEventListener(
        "keydown",
        function (event) {
            var isK = event.key && event.key.toLowerCase() === "k";
            var isKeyK = event.code === "KeyK";
            if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey || (!isK && !isKeyK)) {
                return;
            }
            event.preventDefault();
            event.stopImmediatePropagation();
            togglePalette();
        },
        true
    );

    function enhanceGlobalSearch() {
        var searchForms = document.querySelectorAll('form[action="/search/"]');
        var isMac = /Mac|iPhone|iPad|iPod/i.test(navigator.platform || navigator.userAgent || "");
        var shortcutText = isMac ? "\u2318K" : "Ctrl K";

        searchForms.forEach(function (searchForm) {
            var searchInput = searchForm.querySelector('input[name="q"]');
            if (!searchInput) {
                return;
            }
            var container =
                searchInput.closest(".input-icon") ||
                searchInput.closest(".input-group") ||
                searchInput.parentElement;
            if (!container || container.classList.contains("nb-cp-search-attached")) {
                return;
            }
            container.classList.add("nb-cp-search-attached");

            var kbd = document.createElement("kbd");
            kbd.className = "nb-cp-kbd nb-cp-search-kbd";
            kbd.setAttribute("role", "button");
            kbd.setAttribute("tabindex", "-1");
            kbd.setAttribute("title", "Open Command Palette (" + shortcutText + ")");
            kbd.setAttribute("aria-label", "Open Command Palette");
            kbd.textContent = shortcutText;
            kbd.addEventListener("mousedown", function (event) {
                event.preventDefault();
            });
            kbd.addEventListener("click", function (event) {
                event.preventDefault();
                event.stopPropagation();
                openPalette();
            });
            container.appendChild(kbd);
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", enhanceGlobalSearch);
    } else {
        enhanceGlobalSearch();
    }

    document.addEventListener("click", function (event) {
        var target = event.target instanceof Element ? event.target : null;
        var trigger = target ? target.closest("[data-nb-command-palette-trigger]") : null;
        if (!trigger) {
            return;
        }
        event.preventDefault();
        openPalette();
    });
})();
