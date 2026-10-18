# Approved empty Excel workbook for AutoPost Beta

The developer's original project-root `danh_sach_video.xlsx` is **not** a distribution asset.

The Beta spec accepts only `packaging/danh_sach_video.xlsx`, with SHA-256:
`578b6d39b4c50b14f5f65b5e8da8570c73fadc7d16f143ea9fe562f5e03a6733`

It was generated as a blank workbook with one sheet named `Videos` containing only
the header row **File Video**, **Kịch bản**. It contains no test account, video,
real script, API credentials, cookie, profile or product data.

Owner must download the assistant-generated `AutoPost_Beta_Empty_Template.xlsx`,
verify its SHA-256 locally, and save it under this directory with the exact name
`danh_sach_video.xlsx` (not in the project root).

The read-only guard `python -m tools.beta_release_guard --version 0.1.0-beta.1`
will block build when this file is absent or differs. Never bypass this check.

GitHub Actions is manual only and requires further owner authorization to
register its workflow on the default branch `master`. No build is run by merely
adding this README/spec.
