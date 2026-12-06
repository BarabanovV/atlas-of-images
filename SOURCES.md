# Image sources

The development build offers reviewed collections alongside the live feeds available in **Settings → Sources**. Both browsing and automatic rotation use the selected mode. The image card displays available metadata and links to the source record. Image rights vary by file.

## Supported

| Source | What Atlas shows | Access and rights |
|---|---|---|
| Reviewed collections | The 0.2.0 snapshot includes 260 Cleveland paintings, 11 MNAC paintings, 3 Met paintings and 26 NASA images. | See [Earthrise](https://science.nasa.gov/resource/apollo-8s-iconic-earthrise/), [The Blue Marble](https://science.nasa.gov/resource/the-blue-marble/) and [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/). |
| Cleveland Museum of Art | CC0 paintings from the full painting feed or selected themes including landscapes, seascapes, still lifes, portraits, and Impressionism. | The [Cleveland Open Access API](https://www.clevelandart.org/open-access-api) supplies catalog metadata and image links. Atlas filters for CC0 records with images. |
| Museu Nacional d’Art de Catalunya (MNAC) | A curated selection of high-resolution reproductions from the museum's collection, including landscapes, seascapes, and portraits. | Images come from [Wikimedia Commons records for the MNAC collection](https://commons.wikimedia.org/wiki/Paintings_in_the_Museu_Nacional_d%27Art_de_Catalunya). Atlas accepts files marked public domain or CC0 that meet its eligibility checks. **Open source** leads to the Commons file page. |
| NASA Astronomy Picture of the Day (APOD) | Still images from the archive, with optional title-based filters for galaxies and nebulae, the Solar System, and the Milky Way. | The [NASA Science APOD feed](https://science.nasa.gov/wp-json/wp/v2/apod-basic?per_page=1) provides descriptions and high-resolution URLs when available. APOD includes third-party material. Check the original credit and usage terms before redistributing an image. [About APOD](https://science.nasa.gov/apod/apod-about/) |

The reviewed painting collection includes works from [The Met Open Access](https://www.metmuseum.org/hubs/open-access) with public-domain status and a verified museum image. MNAC files retain their Commons public-domain designation.

## Space collection

Select **Space → All space images** or choose Earth from space, the Moon, the Sun and eclipses, planets, Martian landscapes, nebulae or galaxies. A photograph may illustrate several topics and appears only once in the full collection. Examples include [Martian dunes](https://science.nasa.gov/photojournal/ingenuity-spots-dune-fields-during-ninth-flight/), [the Tarantula Nebula](https://science.nasa.gov/photojournal/tarantula-nebula-spitzer-3-color-image/) and [Andromeda](https://science.nasa.gov/photojournal/amazing-andromeda-galaxy/).

The editorial registry records the selected asset, its credit, original page and SHA-256 digest. Review the [NASA guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/) and [JPL image policy](https://www.jpl.nasa.gov/jpl-image-use-policy/) for usage and attribution. The reviewed set is independent of the optional APOD feed. Dates refer to observations when known. Captions are concise Atlas summaries, and translations are machine-generated.

## Planned additions

These are candidates for future integrations. Each needs sample downloads, a check of file-level rights, and enough metadata to show a useful card.

- **Museo del Prado via Wikimedia Commons.** Start with a curated selection of eligible reproductions of works by Goya, Velázquez, and other Spanish painters. Verify each file's rights and full-size download. [Prado collection on Wikimedia Commons](https://commons.wikimedia.org/wiki/Museo_del_Prado)
- **Rijksmuseum.** Evaluate Dutch and European paintings with a public-domain or CC0 status and an available image. [Rijksmuseum Data Services](https://data.rijksmuseum.nl/docs/) · [Rights policy](https://data.rijksmuseum.nl/policy/)
- **ESA/Webb.** Evaluate the published space-image archive and how to keep the required credit visible alongside each image. [Image gallery](https://esawebb.org/images/) · [Reuse terms](https://esawebb.org/copyright/)

## Integration checklist

- Verify the original or high-resolution image URL with an actual download.
- Check the rights on the individual image and preserve its credit in Atlas.
- Keep a stable source ID, a link to the original record, and any supplied title, creator, date, and description.
- Select images large enough for desktop use and preserve their proportions.
