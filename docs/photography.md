# Photography and reuse terms

Atlas 0.4 adds a Photography section for individually reviewed original JPEGs on Wikimedia Commons. A digital reproduction of a painting remains in Painting. A telescope observation stays in Space. The source of a file and its subject are independent.

## What readers can use

| Image terms | Atlas support |
| --- | --- |
| [CC BY 4.0 International](https://creativecommons.org/licenses/by/4.0/legalcode.en#s3) | Reviewed photographs with the supplied author names, requested credit, source, license link, notices and modification history. |
| [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | Reviewed photographs with provenance and a link to the dedication. Atlas still credits the photographer. Existing museum checks are unchanged. |
| [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/legalcode.en) | Deferred. Earlier versions and jurisdiction-specific licenses need separate review, including the original title and credit requirements. |
| [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en) | Deferred until distribution of adaptations under compatible terms is handled. |
| [NC or ND variants](https://creativecommons.org/cc-licenses/) | Excluded. Atlas does not rely on noncommercial status or assume that every wallpaper composition can be shared unchanged. |

Review the license of the specific file, including requested attribution, copyright and warranty notices, previous changes and third-party rights. The license of a site's metadata does not establish permission to reuse a photograph. A Commons listing, price, or photographer's popularity alone does not determine eligibility. No endorsement is implied. Check the original before redistributing any work.

The detail view and the wallpaper information window show the photographer and license. Expand **Source and license** for the supplied notices, history, record and terms links. Atlas resizes previews and fits the full image to the display with a background when needed. The source file stays with the provider. The client checks the original against its reviewed SHA-256 before creating a wallpaper. The catalog contains no original images.

## One catalog

All clients use the same [manifest](https://barabanovv.github.io/atlas-of-images/catalog/v1/manifest.json), version and checksummed file. Each work occurs once. The existing `records` array keeps paintings and space images. The optional `additional_sections.photography` array holds photographs. The manifest's `records` counts the original array. When photographs are present `total_records` counts all works. The reader verifies both counts and the file checksum before replacing the local copy.

The app and editor use one flat list after decoding. Old clients can save the whole file even when they only display the original sections. A later upgrade can read the photographs offline. Selection keys for photo subjects are domain-specific, such as `photography/photo-landscape`. A saved selection of paintings stays limited to paintings.
