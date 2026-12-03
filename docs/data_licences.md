# Data licence and provenance record

Started: 2026-12-02 | Last updated: 2026-12-03
Project: Risk-Selective Edge Vision-Language Reasoning with Object Grounding and Conformal Abstention for Driving-Scene Assessment
Owner: Donald Johnson A (2024AB05326)

## 1. Licence and terms

| Asset | Source | Licence / terms | Checked by / date | Notes |
|---|---|---|---|---|
| DriveLM code and assets | github.com/OpenDriveLab/DriveLM | Apache 2.0 unless specified otherwise | Donald, 2026-12-02 | Code only. Does not cover images or language data. |
| DriveLM-nuScenes language data (QA annotations) | huggingface.co/datasets/OpenDriveLab/DriveLM | CC BY-NC-SA 4.0 (https://creativecommons.org/licenses/by-nc-sa/4.0/) | Donald, 2026-12-03 | HuggingFace "License and Citation" section states this. Attribution, non-commercial use and share-alike apply. Citation requested (Section 5). |
| nuScenes images (as packaged in the DriveLM zip) | nuscenes.org | Free to use strictly for non-commercial purposes (see Section 3) | Donald, 2026-12-03 | DriveLM README: other datasets, including nuScenes, inherit their own distribution licences. |
| Our risk labels and rubric | Created in this project | Derived from the above | Not yet assessed | Inherit the non-commercial and share-alike constraints of the source annotations until assessed. |

## 2. Files downloaded (provenance)

| Item | Detail |
|---|---|
| Source repository | OpenDriveLab/DriveLM (HuggingFace, dataset type) |
| Download date | 2026-12-02 |
| QA annotations | `v1_1_train_nus.json`, version 1.1, 185 MB on disk (listed as 193 MB on HuggingFace) |
| Images | `drivelm_nus_imgs_train.zip`, 3.3 GiB on disk (listed as 3.48 GB on HuggingFace) |
| Local path | `~/dissertation/data/drivelm_hf/` (outside the Git repository) |
| Zip integrity | `unzip -t` reported "No errors detected in compressed data" |
| Zip layout | `nuscenes/samples/<CAMERA>/<image>.jpg` |
| Images per camera | 4,072 in each of 6 cameras (CAM_FRONT, CAM_FRONT_LEFT, CAM_FRONT_RIGHT, CAM_BACK, CAM_BACK_LEFT, CAM_BACK_RIGHT), from the archive listing |
| JSON top level | dict with 696 entries; each has `scene_description` and `key_frames` (deeper structure not yet inspected) |

### Version note
The official DriveLM data-preparation page names `v1_0_train_nus.json`. The HuggingFace repository provides `v1_1_train_nus.json`, so v1.1 is what this project uses. Field names must be checked against the actual v1.1 file; do not assume they match v1.0.

### Files deliberately not downloaded
| File | Reason |
|---|---|
| `drivelm_nus_imgs_val.zip` | Not needed. Our evaluation uses our own scene-grouped partitions. |
| `v1_1_val_nus_q_only.json` | Questions only, no answers, so it cannot serve as a labelled test set. |
| `drivelm_carla_*` | CARLA data is outside the core scope. |

## 3. Terms as stated by the sources

### DriveLM language data (HuggingFace, "License and Citation")
This language dataset is licensed under CC BY-NC-SA 4.0. Users are asked to cite the DriveLM paper and repository (Section 5). The dataset is described as the paper dataset for ECCV 2024.

### DriveLM repository README
All assets and code in the repository are under Apache 2.0 unless specified otherwise. The language data is under CC BY-NC-SA 4.0. Other datasets, including nuScenes, inherit their own distribution licences.

### CC BY-NC-SA 4.0 (summary of the Creative Commons deed)
- **Attribution:** give appropriate credit, provide a link to the licence, and indicate if changes were made.
- **NonCommercial:** the material may not be used for commercial purposes.
- **ShareAlike:** if you remix, transform or build upon the material, you must distribute your contributions under the same licence.
- **No additional restrictions:** do not apply legal terms or technical measures that restrict what the licence permits.
- The deed is a summary, not the licence itself and not legal advice. The full licence text governs.

### nuScenes (nuscenes.org, as read by the student on 2026-12-03)
The nuScenes dataset is available free to use strictly for non-commercial purposes. Non-commercial means not primarily intended for or directed towards commercial advantage or monetary compensation. Examples of non-commercial use include, but are not limited to, personal use, educational use (such as in schools, academies and universities) and some research use.

Reading for this project: the M.Tech dissertation is an educational use at a university and is non-commercial. The phrase "some research use" means not every research use is automatically covered, so the full nuScenes terms of use should be read before submitting a manuscript (Section 6).

## 4. Confirmations

| Question | Answer | Recorded by / date |
|---|---|---|
| May the dissertation include example nuScenes images? | Yes, per the student | Donald, 2026-12-03. Add the name of the person who confirmed and how (email, meeting) if required. |

## 5. Citations required

Cite the DriveLM paper and repository wherever DriveLM data is used (dissertation, report, manuscript, presentations). Entries as given on the HuggingFace page:

```bibtex
@article{drivelm_paper2023,
  title={DriveLM: Driving with Graph Visual Question Answering},
  author={Sima, Chonghao and Renz, Katrin and Chitta, Kashyap and Chen, Li and Zhang, Hanxue and Xie, Chengen and Luo, Ping and Geiger, Andreas and Li, Hongyang},
  journal={arXiv preprint arXiv:2312.14150},
  year={2023}
}

@misc{drivelm_repo2023,
  title={DriveLM: Driving with Graph Visual Question Answering},
  author={DriveLM contributors},
  howpublished={\url{https://github.com/OpenDriveLab/DriveLM}},
  year={2023}
}
```

Notes:
- The DriveLM GitHub README uses the keys `sima2023drivelm` and `contributors2023drivelmrepo` for the same two entries. The content is the same; use either set of keys, consistently.
- The paper was published at ECCV 2024. The submitted outline cites the ECCV 2024 version. For the final dissertation, cite the ECCV version and add the arXiv identifier, and check the exact ECCV proceedings details before finalising.
- Also cite nuScenes using the citation requested on nuscenes.org. Add it here once copied from the site (Section 6).
- Credit the sources in figure captions wherever example images appear.

## 6. Handling rules for this project

1. Do not commit images, the QA JSON or model checkpoints to Git. Data stays under `~/dissertation/data/`.
2. Use only for non-commercial academic research and education.
3. Do not redistribute nuScenes images as a dataset or in bulk, including in a public repository. Example images in the dissertation and report are permitted (Section 4). Give credit in the caption.
4. Credit DriveLM and nuScenes in the dissertation and any manuscript (Section 5).
5. Our risk labels may derive from CC BY-NC-SA material. If they build on the DriveLM QA text, share-alike applies to what we release. Before any public release, confirm the position with the supervisor and decide the licence for released labels. Release only sample tokens and labels, never images.
6. Record the dataset version (v1.1) and download date in every experiment manifest.

## 7. Open items

| Item | Status |
|---|---|
| Read the full nuScenes terms of use (not only the summary on the website) and confirm that publishing a research manuscript is permitted | Open, before manuscript submission |
| Copy the citation requested by nuScenes into Section 5 | Open |
| Record who confirmed that the dissertation may include example nuScenes images | Open, minor |
| Decide the licence and release plan for our risk labels | Open, decide at release time |
| Check whether the HuggingFace dataset page lists any extra terms or form acknowledgement beyond the licence | Open |
