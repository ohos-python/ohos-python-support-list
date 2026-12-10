# OpenHarmony Python Package Support List

**English** · [简体中文](README.zh-CN.md)

[Browse the support list in English](https://ohos-python.github.io/ohos-python-support-list/index.en.html)

Find Python packages and versions supported on OpenHarmony/HarmonyOS. Search by exact name or keyword, browse by first character, or filter by category and HarmonyOS artifact repository status.

## Repository status

**Yes** means the [CNB package registry](https://cnb.cool/OpenHarmonyPCDeveloper/pypi) contains that exact package version. Names are case-insensitive, and runs of hyphens, underscores and periods are equivalent. Each version is checked separately. The website shows when the registry was last verified.

The source column `是否需要迁移`, the JSON field `adapted`, and the website column **HarmonyOS artifact repository** all record registry membership. Installation compatibility requires a separate assessment. The last successful build date comes from the source list. A dash means the date is unknown.

## Categories

Each package gets one category based on its name. The Chinese labels below are used in the generated data.

| Category | Data label | Scope and examples |
| --- | --- | --- |
| AI and machine learning | AI 与机器学习 | Training, inference, NLP and agents, including torch, onnx and transformers |
| Databases and storage | 数据库与存储 | Databases, ORMs, caches and search clients, including sqlalchemy and redis |
| Data science and computing | 数据科学与计算 | Scientific computing, ETL, notebooks and geospatial data, including numpy, pandas and pyproj |
| Web and networking | Web 与网络 | Web frameworks, clients, protocols and crawlers, including django, grpc and scrapy |
| Development and testing | 开发工具与测试 | Testing, linting, type stubs, builds and debugging, including pytest, ruff and setuptools |
| Infrastructure and cloud | 基础设施与云服务 | Cloud, containers, hardware, media, GUIs and security, including docker, mqtt and opencv |
| Office productivity | 通用办公 | Browser automation and document processing, including selenium and openpyxl |
| Other | 其他 | Names without a clear match |

The generator matches words or distinctive name fragments after normalization. When categories overlap, precedence runs from development, databases, data science, infrastructure, office productivity and AI to web. A CLI takes its category from its domain. These labels are inferred from names without package descriptions or PyPI classifiers. See `CATEGORIES` and `CATEGORY_PRIORITY` in [the generator](gen_packages.py) for the rules and [category statistics](data/stats.md) for the distribution.

## Repository layout

| Path | Purpose |
| --- | --- |
| [support_list.md](support_list.md) | Maintained source list |
| [English page](index.en.html) · [Chinese page](index.html) | Search interfaces using shared data |
| [import_excel.py](import_excel.py) · [requirements.txt](requirements.txt) | Spreadsheet import and Excel dependencies |
| [sync_cnb.py](sync_cnb.py) · [cnb_verification.json](cnb_verification.json) | Snapshot reconciliation and verification metadata |
| [gen_packages.py](gen_packages.py) | Static data generator |
| [data/](data/) | Index, aggregate search data, paginated results, exact-search shards, categories, JSONL groups, Markdown tables and statistics |
| [.agents/skills/](.agents/skills/) | Repository classification skill |
| [.nojekyll](.nojekyll) | Disables Jekyll processing for GitHub Pages |

## Updating the list

Run commands from the project root with Python 3.10 or later. For Excel input, install the dependencies first. CSV imports use the standard library.

```bash
python -m pip install -r requirements.txt
python import_excel.py "packages.xlsx"
```

You can also pass a CSV, several files, or a quoted absolute path. By default the importer applies the update locally. Use `--dry-run` to check CNB and save a preview report. To rebuild the website data from the existing Markdown list alone, run `python gen_packages.py`.

### Input format

The optional Python版本 (python_version) column records one supported Python major.minor version per input row. Imports combine runtime evidence for the same package release. For CNB releases, audit_cnb_wheels.py requires the exact interpreter tag (cp312, cp313, cp314 or cp315) for each reported version and checks the wheel interpreter, ABI and platform tags and any Python requirement published in the index. A release absent from CNB with no recorded Python version, or a CNB release with no matching wheel for any of the four target versions, is assigned 3.12 by convention. These results describe wheel compatibility, without runtime testing.

For XLSX and XLSM files, the importer scans the first 30 rows of each data sheet for name and version headers. The successful build date is optional. **Store versions as text** so Excel preserves values such as `1.10`. By default, numeric Excel versions, formulas and incomplete rows cause an error with the source file, sheet and row number.

Comma-separated CSV files support UTF-8 (with or without BOM) and GB18030/GBK. This example uses recognized headers:

```csv
级别,包名,版本
L0,aes-gcm-rsa-oaep,0.1.0
L1,aiokafka,0.13.0
```

The importer derives repository status from CNB and category from the package name. The input level and any existing spreadsheet status do not affect these decisions. Missing dates retain the existing date or use a dash for new entries.

### Import options

| Option | Effect |
| --- | --- |
| `--dry-run` | Verify online and save a report without applying changes |
| `--sheet "Sheet name"` | Select an Excel sheet. Repeat to select more. All recognized data sheets are read by default |
| `--name-column`, `--version-column`, `--date-column` | Specify input headers. An explicitly named date column must exist |
| `--skip-invalid` | Skip invalid rows and record them in the report |
| `--allow-missing-version` | Resolve by name against existing and CNB versions. If neither has the name, add an unknown version (`-`) without an exact registry match. See `name_only_rows` in the report |
| `--workers`, `--timeout`, `--retries` | Set concurrency (1–12, default 6), positive request timeout in seconds (default 30), and attempts per request (1–5, default 3) |
| `--repo-root` | Select the target repository. Defaults to the script directory |

```bash
python import_excel.py "packages.csv" --dry-run
python import_excel.py "first.xlsx" "second.xlsx"
python import_excel.py "packages.xlsx" --sheet "Packages" --name-column "Component" --version-column "Release"
```

### Verification and reports

An import reconciles the entire support list with CNB. It deduplicates by normalized name and exact version, retains the latest known successful build date, and adds versions present only in CNB. It checks registry pagination, totals, uniqueness and consistency before and after retrieval. It then generates and validates the category, pagination and search data in a staging directory before replacing the local files.

Each run that passes startup checks writes `report.json` under `outputs/excel_import/<timestamp>/`. Successful registry retrieval also saves `cnb_snapshot.json`. Applied updates back up the previous list, verification metadata and data directory under `backup/`. Preview runs do not create this backup.

Report status is `updated`, `previewed` or `failed`. The same summary fields apply to Excel and CSV:

| Fields | Meaning |
| --- | --- |
| `excel_rows`, `excel_unique_versions`, `excel_duplicate_rows` | Valid input rows, distinct versions and duplicate input rows |
| `excel_added_versions`, `cnb_added_versions` | Versions newly added from the input and then from the registry |
| `existing_status_changes` | Existing records whose registry status changed |
| `total`, `yes`, `no` | Final version count, versions listed in CNB and versions absent from CNB |

Add the two added-version counts for the additions in this run. Merging existing duplicates can affect net growth. To measure growth since a historical date, compare normalized names and exact versions with that historical list.

Use the report to locate invalid input rows. Network errors, incomplete pages or an inconsistent registry stop the update. If file replacement fails, the importer attempts to restore the backup. If recovery fails, retain the run directory and inspect the backup before retrying. Refresh the local page after a successful update. Commit and push the changes to publish through GitHub Pages.

### Using a verified CNB snapshot

```bash
python sync_cnb.py "cnb_snapshot.json"
python sync_cnb.py "cnb_snapshot.json" --apply
python gen_packages.py
```

The first command previews the reconciliation. Applying it validates the snapshot and backs up the original list. Duplicate name/version pairs retain the first spelling and latest known successful date. Entries absent from CNB stay in the list with status **No**. The website displays the verification time only while the source list matches its verification record. After manual edits, reconcile again and regenerate the data before publishing.
