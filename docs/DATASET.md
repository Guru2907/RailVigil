# Dataset (encroachment)

Owner: Gurpreet. Images and labels are **not** committed (`datasets/` is git-ignored except the manifest and the intrusion labels); `datasets/manifest.csv` records every photograph.

## What it holds
561 openly licensed photographs:

| Source | Photographs | Licence notes |
|---|---|---|
| Wikimedia Commons | 295 | per-file licence; author and licence kept in the manifest |
| TACO (litter dataset) | 100 | training only, never in validation or test |
| Mapillary | 84 | CC BY-SA 4.0; chosen along railway lines in OpenStreetMap |
| Flickr | 59 | CC-licensed photographs added by hand with their credits |
| Pixabay | 16 | Pixabay licence |
| Other open sources | 7 | per-file licence |

By country: 247 from India, 198 from 13 other countries in Asia and Africa (Vietnam, Sri Lanka, Kenya, Indonesia, Bangladesh, Nigeria, Egypt, Ghana, Pakistan, Tanzania, the Philippines, Ethiopia, Nepal), 16 with no recorded country, and the 100 TACO photographs.

**Reddit is not used.** Browser scraping breaks Reddit's user agreement, the data API terms forbid training on user content without the rights-holders' permission, and Reddit strips GPS from images.

## Manifest
One row per photograph in `datasets/manifest.csv`:
`image_id, file, original_name, source, source_url, licence, author, lat, lon, captured_at, location_source, group, split, added_at, role, country, region, tier`.
`role=train_only` marks outside data such as TACO; `build_dataset.py` always puts it in training and fails if it ever appears in validation or test.

## Splits
By **location**, not by photograph: photographs within 300 m of each other, or of the same scene, share a split, so a model is never tested on a place it trained on. The 553 labelled photographs give **412 for training, 75 for validation and 66 for the test**. Results are reported for all test photographs and separately for India (42) and other countries (24).

## Labels
- Classes: `structure_permanent`, `structure_temporary`, `vegetation`, `material_dump`, `vehicle_parked` (`debris_waste` was folded into `material_dump`). Polygon masks, YOLO segmentation format.
- **Training and validation:** pre-labelled by the pretrained ensemble with MobileSAM masks (`training/prelabel.py`), then corrected by hand. Pre-labels are never ground truth; `import_labels.py` refuses uncorrected ones.
- **Blind test key:** the 66 test photographs were labelled from scratch with no model output shown (`datasets/labels_test/A`, 99 objects). A second labeller labelled a random 20 independently (`datasets/labels_test/B`) to measure agreement between people. See [EVALUATION.md](EVALUATION.md).
- Photographs with no encroachment (clean corridors, legitimate railway structures) are kept as hard negatives.

## Tools
Everything is in [`training/`](../training/README.md), run in order: `add_images.py` (copy in, read GPS, record source and licence), `prelabel.py`, correction in Roboflow or CVAT, `import_labels.py`, `build_dataset.py` (location-safe splits), `train.py`, `evaluate.py`, `promote.py`. The labelling guide is [training/LABELLING_GUIDE.md](../training/LABELLING_GUIDE.md).
