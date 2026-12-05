LANGUAGES = {"en": "English", "ru": "Русский", "es": "Español", "ca": "Català"}

CATALOG_TEXT = {
    "en": ("Sources", "Choose the catalogs and topics to include.", "On", "Off",
           "Save selection", "Cancel", "Choose at least one source and topic.",
           "Could not save your source selection.", "All APOD images", "Galaxies and nebulae",
           "Solar System", "APOD themes match words in the image title.",
           "Selected paintings via Wikimedia Commons."),
    "ru": ("Источники", "Выбери каталоги и темы для подборки.", "Вкл.", "Выкл.",
           "Сохранить выбор", "Отмена", "Выбери хотя бы один источник и тему.",
           "Не удалось сохранить выбор источников.", "Весь архив APOD", "Галактики и туманности",
           "Солнечная система", "Темы NASA определяются по словам в названиях снимков.",
           "Подборка живописи через Wikimedia Commons."),
    "es": ("Fuentes", "Elige los catálogos y los temas que quieras incluir.", "Sí", "No",
           "Guardar selección", "Cancelar", "Elige al menos una fuente y un tema.",
           "No se pudo guardar la selección.", "Todo el archivo APOD", "Galaxias y nebulosas",
           "Sistema solar", "Los temas de APOD se basan en palabras del título.",
           "Selección de pinturas vía Wikimedia Commons."),
    "ca": ("Fonts", "Tria els catàlegs i els temes que vols incloure.", "Sí", "No",
           "Desa la selecció", "Cancel·la", "Tria com a mínim una font i un tema.",
           "No s’ha pogut desar la selecció.", "Tot l’arxiu APOD", "Galàxies i nebuloses",
           "Sistema solar", "Els temes d’APOD es basen en paraules del títol.",
           "Selecció de pintures via Wikimedia Commons."),
}
CATALOG_KEYS = ("sources", "catalog_hint", "source_on", "source_off", "save_selection", "cancel", "empty_selection",
                "selection_error", "all_apod", "deep_space", "solar_system", "nasa_hint",
                "mnac_hint")

STRINGS = {
    "en": {
        "landscape": "Landscapes",
        "seascape": "Seascapes", "still_life": "Still lifes",
        "interval": "Interval (min)", "auto_start": "Start auto rotation",
        "auto_stop": "Pause auto rotation", "auto_on": "Auto rotation is on.",
        "auto_off": "Auto rotation paused.", "auto_error": "Auto rotation paused: could not set the wallpaper.",
        "language": "Language", "selection_saved": "Sources saved.",
        "previous": "Previous", "next": "Next", "apply": "Set wallpaper",
        "source": "Open source", "preview": "Preview", "information": "Image information",
        "outline": "Outline shows the screen proportions",
        "loading": "Loading image and information…", "ready": "Preview ready.",
        "applied": "Wallpaper set.", "load_error": "Could not load the image.",
        "apply_error": "Could not set the wallpaper.",
        "language_error": "Could not save your language preference.",
    },
    "ru": {
        "landscape": "Пейзажи",
        "seascape": "Море", "still_life": "Натюрморты",
        "interval": "Интервал (мин)", "auto_start": "Включить автосмену",
        "auto_stop": "Пауза автосмены", "auto_on": "Автосмена включена.",
        "auto_off": "Автосмена на паузе.", "auto_error": "Автосмена на паузе: не удалось установить обои.",
        "language": "Язык", "selection_saved": "Источники сохранены.",
        "previous": "Назад", "next": "Вперёд", "apply": "Установить обои",
        "source": "Открыть источник", "preview": "Предпросмотр", "information": "Об изображении",
        "outline": "Контур показывает пропорции экрана",
        "loading": "Загружаю изображение и описание…", "ready": "Предпросмотр готов.",
        "applied": "Обои установлены.", "load_error": "Не удалось загрузить изображение.",
        "apply_error": "Не удалось установить обои.",
        "language_error": "Не удалось сохранить выбранный язык.",
    },
    "es": {
        "landscape": "Paisajes",
        "seascape": "Marinas", "still_life": "Bodegones",
        "interval": "Intervalo (min)", "auto_start": "Activar cambio automático",
        "auto_stop": "Pausar cambio automático", "auto_on": "Cambio automático activo.",
        "auto_off": "Cambio automático en pausa.", "auto_error": "Cambio en pausa: no se pudo aplicar el fondo.",
        "language": "Idioma", "selection_saved": "Fuentes guardadas.",
        "previous": "Anterior", "next": "Siguiente", "apply": "Poner como fondo",
        "source": "Abrir fuente", "preview": "Vista previa", "information": "Sobre la imagen",
        "outline": "El contorno muestra las proporciones de la pantalla",
        "loading": "Cargando la imagen y su descripción…", "ready": "Vista previa lista.",
        "applied": "Fondo aplicado.", "load_error": "No se pudo cargar la imagen.",
        "apply_error": "No se pudo aplicar el fondo.",
        "language_error": "No se pudo guardar el idioma elegido.",
    },
    "ca": {
        "landscape": "Paisatges",
        "seascape": "Marines", "still_life": "Natures mortes",
        "interval": "Interval (min)", "auto_start": "Activa el canvi automàtic",
        "auto_stop": "Atura el canvi automàtic", "auto_on": "Canvi automàtic actiu.",
        "auto_off": "Canvi automàtic en pausa.", "auto_error": "Canvi en pausa: no s’ha pogut aplicar el fons.",
        "language": "Idioma", "selection_saved": "Fonts desades.",
        "previous": "Anterior", "next": "Següent", "apply": "Posa com a fons",
        "source": "Obre la font", "preview": "Vista prèvia", "information": "Sobre la imatge",
        "outline": "El contorn mostra les proporcions de la pantalla",
        "loading": "S’estan carregant la imatge i la descripció…", "ready": "Vista prèvia a punt.",
        "applied": "S’ha aplicat el fons.", "load_error": "No s’ha pogut carregar la imatge.",
        "apply_error": "No s’ha pogut aplicar el fons.",
        "language_error": "No s’ha pogut desar l’idioma triat.",
    },
}

for code, labels in CATALOG_TEXT.items():
    STRINGS[code].update(zip(CATALOG_KEYS, labels, strict=True))

for code, labels in {
    "en": ("Next wallpaper", "About this image", "Wallpaper Atlas has not set a wallpaper yet."),
    "ru": ("Следующие обои", "Об этом изображении", "Wallpaper Atlas ещё не устанавливал обои."),
    "es": ("Siguiente fondo", "Sobre esta imagen", "Wallpaper Atlas todavía no ha aplicado ningún fondo."),
    "ca": ("Fons següent", "Sobre aquesta imatge", "Wallpaper Atlas encara no ha aplicat cap fons."),
}.items():
    STRINGS[code].update(zip(("tray_next", "tray_about", "no_applied_wallpaper"), labels, strict=True))

for code, labels in {
    "en": ("Open Wallpaper Atlas", "Quit", "Start at Windows sign-in", "Windows startup settings…",
           "Could not save this setting."),
    "ru": ("Открыть Wallpaper Atlas", "Выход", "Запускать при входе в Windows", "Автозагрузка Windows…",
           "Не удалось сохранить настройку."),
    "es": ("Abrir Wallpaper Atlas", "Salir", "Iniciar al entrar en Windows", "Inicio de Windows…",
           "No se pudo guardar el ajuste."),
    "ca": ("Obre Wallpaper Atlas", "Surt", "Inicia en entrar al Windows", "Inici del Windows…",
           "No s’ha pogut desar la configuració."),
}.items():
    STRINGS[code].update(zip(("tray_open", "tray_quit", "startup", "startup_settings",
                              "preference_error"), labels, strict=True))

for code, labels in {
    "en": ("Entire catalog", "Selected topics", "Portraits", "Impressionism", "Milky Way"),
    "ru": ("Весь каталог", "Выбранные темы", "Портреты", "Импрессионизм", "Млечный Путь"),
    "es": ("Todo el catálogo", "Temas seleccionados", "Retratos", "Impresionismo", "Vía Láctea"),
    "ca": ("Tot el catàleg", "Temes seleccionats", "Retrats", "Impressionisme", "Via Làctia"),
}.items():
    STRINGS[code].update(zip(("entire_catalog", "selected_topics", "portrait", "impressionism",
                              "milky_way"), labels, strict=True))
