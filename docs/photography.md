# Photography and reuse terms

Atlas uses individually reviewed original JPEGs on Wikimedia Commons. Reproductions of paintings stay in Painting. Telescope observations stay in Space. The source of a file and its subject are independent.

## Supported terms for photographs

| Terms | What Atlas shows |
| --- | --- |
| [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | Photographer, source and link to the public domain dedication. |
| [CC BY](https://creativecommons.org/licenses/by/4.0/legalcode.en#s3) | Photographer, requested credit, source, applicable license and URL, notices and previous modifications. |
| [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en#s3) | The same attribution and guidance for sharing an adaptation. |

The supported BY and BY-SA versions are 1.0, 2.0 and 2.5 Generic, 3.0 Unported and 4.0 International. The linked examples refer to 4.0. Follow the specific terms on each card. For earlier versions Atlas requires a separately verified original title to preserve it across translations. A jurisdiction-specific license, a public domain label, NC, ND or free download alone does not qualify a photograph. Existing museum and NASA policies are unchanged.

## Viewing and sharing

Expand **Source and license** in the gallery or the wallpaper information window for the credit, notices, changes, original page and license. The gallery also provides selectable attribution text for the original. Check supplied names, pseudonyms, author links, notices and prior changes. Preserve them with any required attribution when sharing. Consider separate rights such as privacy and publicity. A photographer's license does not imply endorsement.

Atlas resizes previews and fits the full photo to the display, adding a background if needed. The client verifies the original against its reviewed SHA-256 before creating a wallpaper. Images stay with the provider. The catalog contains no original images.

Setting a personal wallpaper does not publish it. If you share a modified wallpaper, add a description of the actual changes and the appropriate terms for your contribution. For a public adaptation under BY-SA, the simplest choice is the same license and version with its URL. Only use an alternative if the original terms permit it. Technical resizing alone does not create an adaptation under [section 2(a)(4) of BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en#s2). Other edits can depend on applicable law. See the [Creative Commons FAQ](https://creativecommons.org/faq/) and [compatibility list](https://creativecommons.org/compatible-licenses/). Atlas does not publish wallpapers or assign a license to your work.

## One catalog

All clients use the same [manifest](https://barabanovv.github.io/atlas-of-images/catalog/v1/manifest.json), version and checksummed collection. Each work occurs once. The exporter places rows according to the licenses readers understand.

| Field in the catalog | Contents | Cumulative manifest count |
| --- | --- | --- |
| `records` | Paintings and space | `records` |
| `additional_sections.photography` | CC0 1.0 and CC BY 4.0, readable by 0.4.0 | `total_records` |
| `extended_photography` | Other supported photo licenses | `all_records` |

The extension and its count are omitted when empty. Domain counts cover the full catalog. Atlas 0.4.0 rejects new keys inside `additional_sections` but retains unknown fields at the catalog level. It can therefore keep receiving compatible photos and preserve the extension offline for an upgrade. Readers verify the file checksum and applicable counts before replacing the local copy. Editors and current clients operate on one flat list. Filters such as `photography/photo-landscape` work across all supported licenses.
