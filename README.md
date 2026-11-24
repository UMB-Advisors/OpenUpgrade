
[![Support the OCA](https://odoo-community.org/readme-banner-image)](https://odoo-community.org/get-involved?utm_source=repo-readme)

# OpenUpgrade
[![Runboat](https://img.shields.io/badge/runboat-Try%20me-875A7B.png)](https://runboat.odoo-community.org/builds?repo=OCA/OpenUpgrade&target_branch=20.0)
[![Pre-commit Status](https://github.com/OCA/OpenUpgrade/actions/workflows/pre-commit.yml/badge.svg?branch=20.0)](https://github.com/OCA/OpenUpgrade/actions/workflows/pre-commit.yml?query=branch%3A20.0)
[![Build Status](https://github.com/OCA/OpenUpgrade/actions/workflows/test.yml/badge.svg?branch=20.0)](https://github.com/OCA/OpenUpgrade/actions/workflows/test.yml?query=branch%3A20.0)
[![codecov](https://codecov.io/gh/OCA/OpenUpgrade/branch/20.0/graph/badge.svg)](https://codecov.io/gh/OCA/OpenUpgrade)
[![Translation Status](https://translation.odoo-community.org/widgets/OpenUpgrade-20-0/-/svg-badge.svg)](https://translation.odoo-community.org/engage/OpenUpgrade-20-0/?utm_source=widget)

<!-- /!\ do not modify above this line -->

OpenUpgrade

## Preview branch: not upstream-reviewed

This is `20.0-preview`, a preview of OpenUpgrade 19.0 to 20.0 migration scripts that the OCA
has not reviewed or merged. It combines open pull requests, other contributors' branches and
scripts of our own. See [PREVIEW.md](PREVIEW.md) for the per-module coverage table (scripts,
author and provenance, test basis), the known gaps and how to report problems.

Always rehearse on a copy first: never migrate a production database with this branch directly.
The standalone tool odoo-upgrade-rehearse automates a rehearsal on a neutralised copy.

<!-- /!\ do not modify below this line -->

<!-- prettier-ignore-start -->

[//]: # (addons)

Available addons
----------------
addon | version | maintainers | summary
--- | --- | --- | ---
[openupgrade_scripts](openupgrade_scripts/) | 20.0.1.0.0 |  | Module that contains all the migration analysis files and scripts to migrate Odoo SA modules.

[//]: # (end addons)

<!-- prettier-ignore-end -->

## Licenses

This repository is licensed under [AGPL-3.0](LICENSE).

However, each module can have a totally different license, as long as they adhere to Odoo Community Association (OCA)
policy. Consult each module's `__manifest__.py` file, which contains a `license` key
that explains its license.

----
OCA, or the [Odoo Community Association](http://odoo-community.org/), is a nonprofit
organization whose mission is to support the collaborative development of Odoo features
and promote its widespread use.
