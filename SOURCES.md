# Image sources

Atlas 0.3.0 uses a [reviewed catalog](https://barabanovv.github.io/atlas-of-images/) for browsing and rotation. A live query can discover new work immediately, but upstream filters, availability and labels vary. The normalized snapshot lets Atlas offer consistent categories and translations offline. Images stay with their hosts. Download links can change or fail, so Atlas identifies a work by source and record ID and keeps the original page separate from the file URL.

## Collection and update policy

The initial 0.3.0 snapshot contains 300 records. Atlas checks the public manifest at startup and every 15 minutes. New editions follow review, independently of application releases. A failed validation leaves the last usable catalog in place. The table describes Atlas intake, not a guaranteed schedule from each provider.

| Source | Coverage and key | Intake and image links | Rights checks |
|---|---|---|---|
| [Cleveland Museum of Art](https://www.clevelandart.org/open-access) | 260 paintings, museum object ID | Pinned [Open Access CSV](https://github.com/ClevelandMuseumArt/openaccess) revisions, museum-hosted images | Require an explicit CC0 image statement even for open data. |
| [The Met](https://www.metmuseum.org/hubs/open-access) | 3 paintings, object ID | Reviewed additions from museum records, direct museum files | Check Open Access eligibility and the specific public-domain work. |
| [MNAC via Wikimedia Commons](https://commons.wikimedia.org/wiki/Paintings_in_the_Museu_Nacional_d%27Art_de_Catalunya) | 11 paintings, Commons page ID | Weekly candidate checks, reviewed Commons file links | Retain the individual file’s public-domain designation and attribution. |
| [Photography via Wikimedia Commons](docs/photography.md) | Reviewed photographs, Commons page ID | Matching File page and original JPEG with a verified SHA-256 | Match exact license version, credit, notices, prior edits and source. Keep ShareAlike conditions with each affected photograph. |
| [NASA](https://www.nasa.gov/nasa-brand-center/images-and-media/) | 26 space images, asset ID | Individually selected files and credits, reviewed on addition or revision | Check agency and third-party credits per file. APOD is outside the reviewed set. |

Metadata and file rights are independent. Follow the linked provider terms for descriptive text. The snapshot makes no blanket grant for metadata where a record omits those terms. A genre can be unknown, and themes can overlap. The public export contains the selected tags. Review evidence and translation provenance stay in the editorial registry.

## Space collection

Select **Space** or choose Earth from space, the Moon, the Sun and eclipses, planets, Martian landscapes, nebulae or galaxies. A photograph may illustrate several topics and appears only once in the full collection. Examples include [Martian dunes](https://science.nasa.gov/photojournal/ingenuity-spots-dune-fields-during-ninth-flight/), [the Tarantula Nebula](https://science.nasa.gov/photojournal/tarantula-nebula-spitzer-3-color-image/) and [Andromeda](https://science.nasa.gov/photojournal/amazing-andromeda-galaxy/).

The editorial registry records the selected asset, its credit, original page and SHA-256 digest. Review the [NASA guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/) and [JPL image policy](https://www.jpl.nasa.gov/jpl-image-use-policy/) for usage and attribution. The reviewed set is independent of the APOD feed. Dates refer to observations when known. Captions are concise Atlas summaries, and translations are machine-generated.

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

[Photography, attribution and catalog compatibility](docs/photography.md)
