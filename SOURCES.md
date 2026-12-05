# Image sources

Wallpaper Atlas uses the sources and topics enabled under **Sources** for both browsing and automatic rotation. The image card displays available metadata and links to the source record. Image rights vary by file.

## Supported

| Source | What Atlas shows | Access and rights |
|---|---|---|
| Cleveland Museum of Art | CC0 paintings from the full painting feed or selected themes including landscapes, seascapes, still lifes, portraits, and Impressionism. | The [Cleveland Open Access API](https://www.clevelandart.org/open-access-api) supplies catalog metadata and image links. Atlas filters for CC0 records with images. |
| Museu Nacional d’Art de Catalunya (MNAC) | A curated selection of high-resolution reproductions from the museum's collection, including landscapes, seascapes, and portraits. | Images come from [Wikimedia Commons records for the MNAC collection](https://commons.wikimedia.org/wiki/Paintings_in_the_Museu_Nacional_d%27Art_de_Catalunya). Atlas accepts files marked public domain or CC0 that meet its eligibility checks. **Open source** leads to the Commons file page. |
| NASA Astronomy Picture of the Day (APOD) | Still images from the archive, with optional title-based filters for galaxies and nebulae, the Solar System, and the Milky Way. | The [NASA Science APOD feed](https://science.nasa.gov/wp-json/wp/v2/apod-basic?per_page=1) provides descriptions and high-resolution URLs when available. APOD includes third-party material. Check the original credit and usage terms before redistributing an image. [About APOD](https://science.nasa.gov/apod/apod-about/) |

## Planned additions

These are candidates for future integrations. Each needs sample downloads, a check of file-level rights, and enough metadata to show a useful card.

- **Museo del Prado via Wikimedia Commons.** Start with a curated selection of eligible reproductions of works by Goya, Velázquez, and other Spanish painters. Verify each file's rights and full-size download. [Prado collection on Wikimedia Commons](https://commons.wikimedia.org/wiki/Museo_del_Prado)
- **The Metropolitan Museum of Art.** Evaluate public-domain paintings and high-resolution images available through the museum's open-access program. [The Met Open Access](https://www.metmuseum.org/hubs/open-access)
- **Rijksmuseum.** Evaluate Dutch and European paintings with a public-domain or CC0 status and an available image. [Rijksmuseum Data Services](https://data.rijksmuseum.nl/docs/) · [Rights policy](https://data.rijksmuseum.nl/policy/)
- **ESA/Webb.** Evaluate the published space-image archive and how to keep the required credit visible alongside each image. [Image gallery](https://esawebb.org/images/) · [Reuse terms](https://esawebb.org/copyright/)

## Integration checklist

- Verify the original or high-resolution image URL with an actual download.
- Check the rights on the individual image and preserve its credit in Atlas.
- Keep a stable source ID, a link to the original record, and any supplied title, creator, date, and description.
- Select images large enough for desktop use and preserve their proportions.
