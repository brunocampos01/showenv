# Show Env
Report of Project Environment

```text
         __
   _____/ /_  ____ _      _____  ____ _   __
  / ___/ __ \/ __ \ | /| / / _ \/ __ \ | / /
 (__  ) / / / /_/ / |/ |/ /  __/ / / / |/ /
/____/_/ /_/\____/|__/|__/\___/_/ /_/|___/
```

`showenv` is a command-line tool that reports, for the project in the current folder:
- OS and machine
- Python version and interpreter
- pip version
- Installed packages, including the URL a package was installed from
- Disk usage of `data/`, every virtualenv in the project, and the whole project
- Folder structure

It works on Linux, macOS and Windows and needs no system tools (no `tree`, `du`, `bash` or `sudo`).

![showenv output](https://raw.githubusercontent.com/brunocampos01/showenv/main/docs/screenshot.svg)

## Install
```shell
pip install showenv
```
or, to keep it out of your project's environment:
```shell
pipx install showenv
```

Requires Python 3.10 or newer.

## Usage
```shell
cd <REPOSITORY_TO_ANALYSE>
showenv
```

This prints the report and saves two files in the project folder:
- `config_env.txt`: system, Python, pip, disk usage and packages
- `structure_project.txt`: folder structure

The terminal view looks like this (in color, with rounded boxes, in a real terminal; see the screenshot above):
```text
Project ~/projects/demo
+- System -------------------------------------------------------------+
| OS       Ubuntu 24.04.1 LTS                                          |
| Kernel   Linux 6.8.0-49-generic                                      |
| Machine  x86_64                                                      |
+----------------------------------------------------------------------+
+- Python -------------------------------------------------------------+
| Version     3.14.2 (CPython)                                         |
| Executable  ~/projects/demo/.venv/bin/python                         |
| pip         25.3                                                     |
+----------------------------------------------------------------------+
+- Disk usage ---------------------------------------------------------+
| data/                    3.7 MiB    #####################       88%  |
| .venv/  virtual env    510.6 KiB    ##                          12%  |
| total                    4.2 MiB                                     |
+----------------------------------------------------------------------+
+- Packages (6) -------------------------------------------------------+
| markdown-it-py 4.3.0   pip 25.3         Pygments 2.21.0              |
| mdurl 0.1.2            pyfiglet 1.0.4   rich 15.0.0                  |
+----------------------------------------------------------------------+
+- Project structure --------------------------------------------------+
| demo                                                                 |
| +-- data/                                                            |
| |   `-- raw/                                                         |
| |       +-- test.csv                                                 |
| |       `-- train.csv                                                |
| +-- notebooks/                                                       |
| |   `-- eda.ipynb                                                    |
| +-- README.md                                                        |
| `-- src/                                                             |
|     `-- pkg/                                                         |
|         `-- __init__.py                                              |
|                                                                      |
| 5 directories, 5 files                                               |
+----------------------------------------------------------------------+
Saved config_env.txt, structure_project.txt in ~/projects/demo
```

Running it again overwrites the files. Add them to your `.gitignore` if you don't want to commit them.

### Which Python is reported
showenv reports the packages of the first interpreter it finds:
1. the one given with `--python`
2. the active virtualenv (`$VIRTUAL_ENV`), if it is inside the project folder
3. a virtualenv inside the project folder (any folder with a `pyvenv.cfg`, such as `.venv/`)
4. the active virtualenv or conda environment (`$VIRTUAL_ENV`, `$CONDA_PREFIX`)
5. the interpreter running showenv

So `pipx install showenv` followed by `showenv` in a project with a `.venv/` reports that project's packages, and `showenv ~/projects/api` reports the packages of `api/.venv/` even while another virtualenv is active.

### Options
```
showenv [PATH] [options]

  PATH                  project folder to inspect (default: current folder)
  -o, --output-dir DIR  where to save the two files (default: the project folder)
  --stdout              only print the report; save no files
  --json                print the report as JSON
  --python PATH         interpreter to inspect
  -L, --max-depth N     folder levels to show in the structure (default: 3; 0 = no limit)
  -I, --exclude PATTERN leave matching names out of the structure; a leading /
                        matches from the project root (repeatable)
  --no-tree             skip the project structure
  -q, --quiet           hide the banner
  -V, --version         show the version
  -h, --help            show help
```

The structure always leaves out version-control folders, caches (`__pycache__`, `.pytest_cache`, ...), `node_modules`, `*.egg-info` and virtualenvs.

### Examples
```shell
showenv --stdout                       # just look, don't save anything
showenv ~/projects/api -o reports/     # inspect another folder, save elsewhere
showenv --json --stdout > env.json     # for CI logs or bug reports
showenv -L 0 -I "*.csv" -I /data       # full depth, without CSVs or the top-level data folder
```

## Privacy
The report is meant to be shared, so showenv:
- masks credentials in package URLs (`https://user:****@host/...`, `https://****@github.com/...`)
- shows your home folder as `~`

Check the files before publishing them anyway: package names and project folder names can still be private.

## Output: Report of Project Environment
`config_env.txt`
```
showenv 3.0.0 report
Generated: 2026-12-11T08:41:00-03:00
Project:   ~/projects/porto-seguro

System
  OS       Ubuntu 24.04.1 LTS
  Kernel   Linux 6.8.0-49-generic
  Machine  x86_64

Python
  Version     3.12.3 (CPython)
  Executable  ~/projects/porto-seguro/.venv/bin/python
  pip         24.3.1

Disk usage
  data   383.0 MiB
  .venv  736.0 MiB  (virtual env)
  total  1.3 GiB

Packages (3)
  numpy==2.1.3
  pandas==2.2.3
  internal-utils==0.4.0 @ https://****@github.com/acme/internal-utils.git
```

`structure_project.txt`
```
.
├── data
│   ├── kaggle_submission.csv
│   └── raw
│       ├── sample_submission.csv
│       ├── test.csv
│       └── train.csv
├── LICENSE
├── notebooks
│   └── porto_seguro_safe_driver.ipynb
├── README.md
└── src
    └── features.py

4 directories, 9 files
```

## Development
```shell
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

## Release
1. Update `version` in `pyproject.toml` and add an entry to [CHANGELOG.md](https://github.com/brunocampos01/showenv/blob/main/CHANGELOG.md).
2. Merge to `main`, then tag and push:
   ```shell
   git tag v3.1.0
   git push origin v3.1.0
   ```
3. The [Release workflow](https://github.com/brunocampos01/showenv/blob/main/.github/workflows/release.yml) builds the package and publishes it to PyPI.

Publishing uses PyPI trusted publishing, so no token is stored in the repo.
It needs a one-time setup on PyPI: *Manage project → Publishing → Add a trusted publisher* with
owner `brunocampos01`, repository `showenv`, workflow `release.yml` and environment `pypi`.

---

<p align="center">
<img src="https://raw.githubusercontent.com/brunocampos01/brunocampos01/main/images/email.png" width="30" alt="email: brunocampos01@gmail.com" title="brunocampos01@gmail.com">
<a href="https://stackoverflow.com/users/8329698/bruno-campos"><img src="https://raw.githubusercontent.com/brunocampos01/brunocampos01/main/images/stackoverflow.png" width="30" alt="stackoverflow"></a>
<a href="https://www.linkedin.com/in/brunocampos01"><img src="https://raw.githubusercontent.com/brunocampos01/brunocampos01/main/images/linkedin.png" width="30" alt="linkedin"></a>
<a href="https://github.com/brunocampos01"><img src="https://raw.githubusercontent.com/brunocampos01/brunocampos01/main/images/github.png" width="30" alt="github"></a>
<a href="https://medium.com/@brunocampos01"><img src="https://raw.githubusercontent.com/brunocampos01/brunocampos01/main/images/medium.png" width="30" alt="medium"></a>
</p>
