from urllib.parse import urlsplit

from .sources import ImageRecord, fetch_json, https_url, plain_text


# Commons page IDs for complete paintings from the MNAC collection.
# Review images and their rights individually before adding them to the selection.
PAINTINGS = {
    98900915: "seascape",    # Cala Encantada (Majorca), Joaquim Mir
    98900863: "landscape",   # Terraced Village, Joaquim Mir
    98900834: "landscape",   # The New Pond, Joaquim Mir
    98900822: "landscape",   # The Rector's Orchard, Joaquim Mir
    21976350: "landscape",   # Procession of Schoolgirls, Joaquim Vayreda
    21929959: "seascape",    # Blanes Beach, Joan Roig i Soler
    21958896: "seascape",    # African Beach, Marià Fortuny
    21975581: None,          # The Spanish Wedding, Marià Fortuny
    21952425: None,          # Interior of the Church of Sant Josep, Marià Fortuny
    21928541: "portrait",    # Self-portrait, Marià Fortuny
    21976354: None,          # The Battle of Tetouan, Marià Fortuny
    21926828: "portrait",    # Female Figure, Ramon Casas
    21976292: None,          # Interior, Ramon Casas
    21926576: "portrait",    # Portrait of Montserrat Carbó, Ramon Casas
    21957829: None,          # Ramon Casas and Pere Romeu in an Automobile, Ramon Casas
    21928772: None,          # Studio Interior, Ramon Casas
    21976675: None,          # Balcony with Flowers and Curtain, Santiago Rusiñol
    21976458: "landscape",   # Garden of Montmartre, Santiago Rusiñol
    21976668: "landscape",   # Grove, Santiago Rusiñol
    21975577: "portrait",    # Portrait of the Painter Joaquim Vayreda, Antoni Caba
    21975695: "portrait",    # Portrait of Marià Fortuny, Federico de Madrazo
}


def mnac_page(*, timeout: float = 15) -> list[ImageRecord]:
    data = fetch_json("https://commons.wikimedia.org/w/api.php", {
        "action": "query", "format": "json", "formatversion": 2,
        "pageids": "|".join(map(str, PAINTINGS)),
        "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime",
        "iiurlwidth": 3840, "iiurlheight": 3840,
        "iiextmetadatalanguage": "en",
        "iiextmetadatafilter": ("ObjectName|Artist|DateTimeOriginal|ImageDescription|LicenseShortName|"
                                "Copyrighted|Restrictions|AttributionRequired"),
    }, timeout=timeout)
    if "error" in data or "query" not in data:
        raise ValueError("Wikimedia Commons did not return MNAC catalog data.")

    records = []
    for row in data["query"].get("pages", []):
        if row.get("pageid") not in PAINTINGS or not row.get("imageinfo"):
            continue
        image = row["imageinfo"][0]
        meta = {key: value["value"] for key, value in image.get("extmetadata", {}).items()}
        if (meta.get("LicenseShortName") not in {"Public domain", "CC0"}
                or meta.get("Copyrighted", "").lower() != "false"
                or meta.get("AttributionRequired", "").lower() != "false"
                or meta.get("Restrictions")):
            continue
        if (image.get("mime") != "image/jpeg" or max(image["width"], image["height"]) < 3840
                or image["width"] * image["height"] > 64_000_000 or image["size"] > 48 * 1024 * 1024):
            continue
        image_url, page_url = image["url"], image["descriptionurl"]
        if image.get("thumburl") and max(image.get("thumbwidth", 0), image.get("thumbheight", 0)) >= 3840:
            image_url = image["thumburl"]
        if (not https_url(image_url) or urlsplit(image_url).hostname not in {"upload.wikimedia.org", "thumb.wikimedia.org"}
                or not https_url(page_url) or urlsplit(page_url).hostname != "commons.wikimedia.org"):
            continue
        title = (plain_text(meta.get("ObjectName")) or "").split(" title QS:", 1)[0]
        date = plain_text(meta.get("DateTimeOriginal", "").split("<div style=\"display: none;", 1)[0])
        creator = (plain_text(meta.get("Artist")) or "").removesuffix(" Details on Google Art Project")
        records.append(ImageRecord(
            "mnac", str(row["pageid"]), title or row["title"].removeprefix("File:").removesuffix(".jpg"),
            creator or None, date, plain_text(meta.get("ImageDescription")),
            page_url, image_url,
            f"{meta['LicenseShortName']} · Museu Nacional d’Art de Catalunya · Wikimedia Commons.",
        ))
    if not records:
        raise ValueError("Wikimedia Commons returned no eligible MNAC paintings.")
    return records
