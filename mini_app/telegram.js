(() => {
    const webApp = window.Telegram && window.Telegram.WebApp;

    if (!webApp) {
        console.log("Gold Chart: Running in normal browser mode.");
        return;
    }

    webApp.ready();
    webApp.expand();

    function applyTelegramTheme() {
        const theme = webApp.themeParams || {};
        const root = document.documentElement;

        const variables = {
            "--tg-theme-bg-color": theme.bg_color,
            "--tg-theme-text-color": theme.text_color,
            "--tg-theme-hint-color": theme.hint_color,
            "--tg-theme-link-color": theme.link_color,
            "--tg-theme-button-color": theme.button_color,
            "--tg-theme-button-text-color": theme.button_text_color,
            "--tg-theme-secondary-bg-color": theme.secondary_bg_color
        };

        Object.entries(variables).forEach(([name, value]) => {
            if (value) root.style.setProperty(name, value);
        });

        root.dataset.telegramColorScheme = webApp.colorScheme || "dark";

        let meta = document.querySelector('meta[name="theme-color"]');
        if (!meta) {
            meta = document.createElement("meta");
            meta.name = "theme-color";
            document.head.appendChild(meta);
        }

        meta.content = theme.bg_color || "#0b1220";
    }

    applyTelegramTheme();
    webApp.onEvent("themeChanged", applyTelegramTheme);

    console.log("Gold Chart: Telegram Mini App initialized.");
})();
