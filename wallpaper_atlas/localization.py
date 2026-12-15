from . import APP_NAME


LANGUAGES = {"en": "English", "ru": "Русский", "es": "Español", "ca": "Català"}

CATALOG_TEXT = {
    "en": ("Sources", "Saving switches from curated collections to live sources.",
           "Save selection", "Cancel", "Choose at least one source and topic.",
           "Could not save your source selection.", "All APOD images", "Galaxies and nebulae",
           "Solar System", "APOD themes match words in the image title.",
           "Selected paintings via Wikimedia Commons."),
    "ru": ("Источники", "Сохранение переключит показ с подборок на источники.",
           "Сохранить выбор", "Отмена", "Выбери хотя бы один источник и тему.",
           "Не удалось сохранить выбор источников.", "Весь архив APOD", "Галактики и туманности",
           "Солнечная система", "Темы NASA определяются по словам в названиях снимков.",
           "Подборка живописи через Wikimedia Commons."),
    "es": ("Fuentes", "Al guardar se activarán las fuentes en lugar de las colecciones.",
           "Guardar selección", "Cancelar", "Elige al menos una fuente y un tema.",
           "No se pudo guardar la selección.", "Todo el archivo APOD", "Galaxias y nebulosas",
           "Sistema solar", "Los temas de APOD se basan en palabras del título.",
           "Selección de pinturas vía Wikimedia Commons."),
    "ca": ("Fonts", "En desar, s’activaran les fonts en lloc de les col·leccions.",
           "Desa la selecció", "Cancel·la", "Tria com a mínim una font i un tema.",
           "No s’ha pogut desar la selecció.", "Tot l’arxiu APOD", "Galàxies i nebuloses",
           "Sistema solar", "Els temes d’APOD es basen en paraules del títol.",
           "Selecció de pintures via Wikimedia Commons."),
}
CATALOG_KEYS = ("sources", "catalog_hint", "save_selection", "cancel", "empty_selection",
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
    "en": ("Settings", f"About {APP_NAME}", "Close", "Pause", "Start",
           "Auto rotation is on", "Auto rotation is paused",
           "Version {version}\nAuthor: {author}\nLicense: MIT",
           f"{APP_NAME} changes your wallpaper and tells you what you’re looking at. "
           "Choose categories and a rotation interval in Settings. "
           "Open the image card from the tray or assign a shortcut in Settings. "
           "The card follows wallpaper changes. Press the shortcut again to close it."),
    "ru": ("Настройки", "О программе", "Закрыть", "Пауза", "Включить",
           "Автосмена включена", "Автосмена на паузе",
           "Версия {version}\nАвтор: {author}\nЛицензия: MIT",
           f"{APP_NAME} меняет обои и рассказывает, что на них изображено. "
           "Выберите категории и интервал автосмены в настройках. "
           "Откройте карточку из трея или назначьте сочетание клавиш в настройках. "
           "Карточка обновляется вместе с обоями. Повторное нажатие закрывает её."),
    "es": ("Ajustes", f"Acerca de {APP_NAME}", "Cerrar", "Pausar", "Activar",
           "Cambio automático activo", "Cambio automático en pausa",
           "Versión {version}\nAutor: {author}\nLicencia: MIT",
           f"{APP_NAME} cambia el fondo de escritorio y te cuenta qué aparece en él. "
           "Elige las categorías y el intervalo de cambio en Ajustes. "
           "Abre la ficha desde la bandeja del sistema o asigna un atajo en Ajustes. "
           "La ficha se actualiza al cambiar el fondo. Usa de nuevo el atajo para cerrarla."),
    "ca": ("Configuració", f"Quant a {APP_NAME}", "Tanca", "Pausa", "Activa",
           "Canvi automàtic actiu", "Canvi automàtic en pausa",
           "Versió {version}\nAutor: {author}\nLlicència: MIT",
           f"{APP_NAME} canvia el fons d’escriptori i t’explica què hi veus. "
           "Tria les categories i l’interval de canvi a Configuració. "
           "Obre la fitxa des de l’àrea de notificació o assigna una drecera a Configuració. "
           "La fitxa s’actualitza quan canvia el fons. Torna a prémer la drecera per tancar-la."),
}.items():
    STRINGS[code].update(zip(("settings", "about_app", "close", "pause", "resume",
                              "rotation_on", "rotation_off", "about_details", "about_description"), labels, strict=True))

for code, labels in {
    "en": ("Next wallpaper", "About this image", f"{APP_NAME} has not set a wallpaper yet."),
    "ru": ("Следующие обои", "Об этом изображении", f"{APP_NAME} ещё не устанавливал обои."),
    "es": ("Siguiente fondo", "Sobre esta imagen", f"{APP_NAME} todavía no ha aplicado ningún fondo."),
    "ca": ("Fons següent", "Sobre aquesta imatge", f"{APP_NAME} encara no ha aplicat cap fons."),
}.items():
    STRINGS[code].update(zip(("tray_next", "tray_about", "no_applied_wallpaper"), labels, strict=True))

for code, labels in {
    "en": (f"Open {APP_NAME}", "Quit", "Start at Windows sign-in", "Windows startup settings…",
           "Could not save this setting."),
    "ru": (f"Открыть {APP_NAME}", "Выход", "Запускать при входе в Windows", "Автозагрузка Windows…",
           "Не удалось сохранить настройку."),
    "es": (f"Abrir {APP_NAME}", "Salir", "Iniciar al entrar en Windows", "Inicio de Windows…",
           "No se pudo guardar el ajuste."),
    "ca": (f"Obre {APP_NAME}", "Surt", "Inicia en entrar al Windows", "Inici del Windows…",
           "No s’ha pogut desar la configuració."),
}.items():
    STRINGS[code].update(zip(("tray_open", "tray_quit", "startup", "startup_settings",
                              "preference_error"), labels, strict=True))

for code, labels in {
    "en": ("Shortcut for About this image", "Off", "Save shortcut",
           "Choose a key for the shortcut.", "Windows could not register this shortcut. Try another combination."),
    "ru": ("Хоткей для «Об этом изображении»", "Выключен", "Сохранить хоткей",
           "Выберите клавишу для хоткея.", "Windows не смогла назначить хоткей. Попробуйте другую комбинацию."),
    "es": ("Atajo para Sobre esta imagen", "Desactivado", "Guardar atajo",
           "Elige una tecla para el atajo.", "Windows no pudo registrar este atajo. Prueba otra combinación."),
    "ca": ("Drecera per a Sobre aquesta imatge", "Desactivada", "Desa la drecera",
           "Tria una tecla per a la drecera.", "Windows no ha pogut registrar la drecera. Prova una altra combinació."),
}.items():
    STRINGS[code].update(zip(("hotkey_label", "hotkey_off", "hotkey_save", "hotkey_choose_key",
                              "hotkey_conflict"), labels, strict=True))

for code, labels in {
    "en": ("Entire catalog", "Selected topics", "Portraits", "Impressionism", "Milky Way"),
    "ru": ("Весь каталог", "Выбранные темы", "Портреты", "Импрессионизм", "Млечный Путь"),
    "es": ("Todo el catálogo", "Temas seleccionados", "Retratos", "Impresionismo", "Vía Láctea"),
    "ca": ("Tot el catàleg", "Temes seleccionats", "Retrats", "Impressionisme", "Via Làctia"),
}.items():
    STRINGS[code].update(zip(("entire_catalog", "selected_topics", "portrait", "impressionism",
                              "milky_way"), labels, strict=True))

for code, labels in {
    "en": ("All paintings", "All space images", "Collection unavailable"),
    "ru": ("Вся живопись", "Весь космос", "Подборка недоступна"),
    "es": ("Toda la pintura", "Todo el espacio", "Colección no disponible"),
    "ca": ("Tota la pintura", "Tot l’espai", "Col·lecció no disponible"),
}.items():
    STRINGS[code]["all_paintings"], STRINGS[code]["all_space"], STRINGS[code]["unavailable_collection"] = labels

for code, labels in {
    "en": ("Categories", "Choose categories to replace your previous source settings.",
           "The catalog is unavailable. Try again later.", "Choose at least one category.",
           "Don’t show again", "Excluded images", "Restore", "Undo", "Image excluded.",
           "All matching images are excluded.", "Selected", "Retry"),
    "ru": ("Категории", "Выберите категории вместо прежних источников.",
           "Каталог недоступен. Попробуйте позже.", "Выберите хотя бы одну категорию.",
           "Больше не показывать", "Исключённые изображения", "Вернуть", "Отменить", "Изображение исключено.",
           "Все подходящие изображения исключены.", "Выбрано", "Повторить"),
    "es": ("Categorías", "Elige categorías para sustituir las fuentes anteriores.",
           "Catálogo no disponible. Inténtalo más tarde.", "Elige al menos una categoría.",
           "No volver a mostrar", "Imágenes excluidas", "Restaurar", "Deshacer", "Imagen excluida.",
           "Todas las imágenes coincidentes están excluidas.", "Selección", "Reintentar"),
    "ca": ("Categories", "Tria categories per substituir les fonts anteriors.",
           "Catàleg no disponible. Torna-ho a provar més tard.", "Tria almenys una categoria.",
           "No ho tornis a mostrar", "Imatges excloses", "Restaura", "Desfés", "Imatge exclosa.",
           "Totes les imatges coincidents estan excloses.", "Selecció", "Torna-ho a provar"),
}.items():
    STRINGS[code].update(zip(("categories", "choose_categories", "no_catalog", "empty_categories",
                              "exclude", "excluded", "restore", "undo", "excluded_notice",
                              "all_excluded", "selected", "retry"), labels, strict=True))

for code, labels in {
    "en": ("Start at Ubuntu sign-in", "GNOME could not save the shortcut. Check Keyboard settings."),
    "ru": ("Запускать при входе в Ubuntu", "GNOME не смог сохранить сочетание. Проверьте настройки клавиатуры."),
    "es": ("Iniciar al entrar en Ubuntu", "GNOME no pudo guardar el atajo. Revisa los ajustes del teclado."),
    "ca": ("Inicia en entrar a Ubuntu", "El GNOME no ha pogut desar la drecera. Revisa els paràmetres del teclat."),
}.items():
    STRINGS[code].update(zip(("ubuntu_startup", "ubuntu_hotkey_error"), labels, strict=True))

for code, label in {
    "en": "Thematic collections",
    "ru": "Тематические подборки",
    "es": "Colecciones temáticas",
    "ca": "Col·leccions temàtiques",
}.items():
    STRINGS[code]["thematic_collections"] = label

for code, labels in {
    "en": ("Entire collection", "Save", "Favorites", "Add to favorites", "Remove from favorites",
           "Show favorites more often", "Remove", "No favorites yet"),
    "ru": ("Вся коллекция", "Сохранить", "Избранное", "В избранное", "Убрать из избранного",
           "Чаще показывать избранное", "Убрать", "В избранном пока пусто"),
    "es": ("Toda la colección", "Guardar", "Favoritos", "Añadir a favoritos", "Quitar de favoritos",
           "Mostrar favoritos más a menudo", "Quitar", "Aún no hay favoritos"),
    "ca": ("Tota la col·lecció", "Desa", "Preferits", "Afegeix als preferits", "Treu dels preferits",
           "Mostra els preferits més sovint", "Treu", "Encara no hi ha preferits"),
}.items():
    STRINGS[code].update(zip(("whole_collection", "save_categories", "favorites", "favorite_add",
                              "favorite_remove", "favorite_weight", "remove", "no_favorites"), labels, strict=True))

for code, labels in {
    "en": ("Next change in {}", "On your desktop", "Show current wallpaper", "Except {}", "Changing wallpaper…"),
    "ru": ("Смена через {}", "Сейчас на рабочем столе", "Показать текущие обои", "Исключено — {}", "Меняем обои…"),
    "es": ("Próximo cambio en {}", "En el escritorio", "Ver fondo actual", "Excepto {}", "Cambiando el fondo…"),
    "ca": ("Canvi d’aquí a {}", "A l’escriptori", "Mostra el fons actual", "Excepte {}", "Canviant el fons…"),
}.items():
    STRINGS[code].update(zip(("next_change", "on_desktop", "show_current", "except", "changing"), labels, strict=True))

for code, label in {
    "en": "Open on the display under the pointer",
    "ru": "Открывать окна на мониторе с указателем мыши",
    "es": "Abrir en la pantalla del puntero",
    "ca": "Obre a la pantalla del punter",
}.items():
    STRINGS[code]["follow_pointer"] = label

for code, label in {
    "en": "Open the image card on the display under the pointer",
    "ru": "Открывать карточку на мониторе под курсором",
    "es": "Abrir la ficha en la pantalla donde está el cursor",
    "ca": "Obre la fitxa a la pantalla on hi ha el cursor",
}.items():
    STRINGS[code]["card_pointer"] = label

for code, text in {
    "en": "Confirm the shortcut in GNOME.",
    "ru": "Подтвердите сочетание клавиш в GNOME.",
    "es": "Confirma el atajo en GNOME.",
    "ca": "Confirma la drecera al GNOME.",
}.items():
    STRINGS[code]["portal_wait"] = text

for code, labels in {
    "en": ("Background around the image", "Glow", "Gallery", "Blur",
           "The full image stays visible. Applies the next time the wallpaper changes."),
    "ru": ("Фон вокруг изображения", "Свечение", "Галерея", "Размытие",
           "Изображение видно целиком. Новый фон появится при следующей смене обоев."),
    "es": ("Fondo alrededor de la imagen", "Resplandor", "Galería", "Desenfoque",
           "La imagen se verá completa. Se aplicará la próxima vez que cambie el fondo de escritorio."),
    "ca": ("Fons al voltant de la imatge", "Resplendor", "Galeria", "Desenfocament",
           "La imatge es veurà sencera. S’aplicarà el proper cop que canviï el fons d’escriptori."),
}.items():
    STRINGS[code].update(zip(("background", "glow", "gallery", "blur", "background_hint"), labels, strict=True))
