# Changelog 📔

## [RDMO 3.0.0 RC1](https://github.com/rdmorganiser/rdmo/releases/tag/3.0.0rc1) (December 23, 2026)

### Main changes ⭐

#### General

- Determine the tasks and views of a project automatically from their catalogs, sites, groups
  and availability. A separate synchronisation is not needed anymore (#1879, #1934)
- Keep projects usable when their catalog is unavailable or was deleted (#1708, #1823)
- Use descriptive page titles in the browser (#528)
- Revise all English and German texts and complete the French, Italian and Spanish translations (#1929).
  The new French, Italian and Spanish translations were created with the help of AI, and we
  are happy about feedback from the community.

#### Home page

- Add a new, modular home page, which can be customised in a theme using `core/home_en.html`
  and `core/home_de.html` (#1388)
- Include the login form, the Shibboleth login and the buttons for social accounts directly in the header
- Configure the header images and their attribution using `HOME_IMAGES` and `HOME_IMAGES_TIMEOUT`
- Add a new navigation bar and restyle all account pages (login, signup, profile, terms of use)

#### Projects page

- Rework the projects table, the filters and the pending invitations (#1522)
- Create, update, copy and delete projects in modals without leaving the page (#1537)
- Optionally import values from the parent project when creating a project (#1915)
- Search while typing, without a separate search button (#1881)

#### Project page

The project page was rewritten as an interactive dashboard with a sidebar and separate areas (#1136):

- **Dashboard**
  - Show the tasks of the project as steps, tasks, recommendations and further actions (#1584, #1593)
  - Mark tasks as done directly in the dashboard and show or hide closed tasks
  - Show the dates of a task and the questions and answers which triggered it (#1618, #1651)
  - Send tasks by email or using an integration, including attachments (#1667, #1789)
- **Documents**
  - Show and download the views, the answers and (new) the empty questionnaire in one place, for
    the current data or for a snapshot (#1476)
  - Optionally include the help texts in the answers and questions (#403, #1728)
  - Show only the questions which are relevant according to the conditions, include the titles of
    question sets, and preserve line breaks (#1680, #1681, #1722, #1779)
- **Snapshots**
  - Create, update, roll back, export and (new) delete snapshots (#1530, #1876)
- **Project information**
  - Edit title, description, catalog and parent project in one form, which is saved automatically
  - Add custom fields to the project form using `PROJECT_FIELDS`, which are connected to questions
    like in the questionnaire (#497, #1908)
  - Show the full project hierarchy, including siblings (#919, #1890)
  - Copy or delete the project and set its visibility (#1611, #1612)
- **Project members**
  - Manage members and invites in one place, with explanations for the different roles (#1414)
  - Rename "Memberships" to "Members" (#782)
- **Export and import**
  - Add a new area for all export and import plugins (#584, #1869)
  - Compare the imported values with the current values and select which of them should be imported
  - Import values from the parent project or any other ancestor
- **Integrations**
  - Manage integrations, which now have a title, and show their webhook URL (#1713, #1806)

#### Questionnaire (formerly interview)

- Rename the interview to questionnaire and integrate it into the project page (#781, #1821)
- Add an overview page with all sections, their pages, the number of answered questions, and a marker
  where to continue (#1793, #1826)
- Group questions into cards (#1845)
- Hide the help texts of questions by default and show them using a "Help" button (#1844)
- Keep the tabs visible when scrolling and switch to a dropdown if there are too many of them (#1818, #1858)
- Add an input field to the range slider and validate the minimum and maximum (#1423)
- Allow plugins to disable the input for certain values, e.g. if they are filled automatically (#830, #1866)
- Prevent the loss of input which is entered while a value is being saved, and warn before leaving
  the page with unsaved changes (#1861)
- Show a modal instead of a separate page when the questionnaire is completed
- Show helpful messages for catalogs without sections or pages (#1832)

#### Management

- Rework the management interface using Bootstrap 5.3, add icons, and improve the display on small
  screens (#1433, #1525, #1836)
- Redesign the import of elements and show it in the main area, without a separate sidebar (#1905)
- Keep the headers with the buttons visible when scrolling (#842, #1905)
- Add a type (task, recommendation, step, guidance) and an area to tasks, which determine how they
  are displayed in the dashboard (#1593)
- Add buttons to copy the URI of selected elements
- Keep the parent element when copying elements in the nested view (#1385)

### Breaking changes ⚠️

#### Requirements

- Drop support for Python 3.10. Python 3.11 or higher is required (#1648)

#### Tasks and views

- `PROJECT_TASKS_SYNC`, `PROJECT_VIEWS_SYNC` and the management command `sync_projects` were removed (#1934).
- **Tasks and views which were manually selected for a project are lost.** The status of existing tasks is kept.
- Existing tasks get the type "task". The other types are always displayed and ignore the conditions of the task.

#### Settings

| Setting | Change |
|---|---|
| `PROJECT_EXPORTS`, `PROJECT_IMPORTS`, `PROJECT_ISSUE_PROVIDERS`, `OPTIONSET_PROVIDERS` | now a dictionary, see below |
| `PROJECT_SNAPSHOT_EXPORTS` | removed, use `snapshots = True` in the export plugin |
| `PROJECT_IMPORTS_LIST` | removed |
| `PROJECT_TASKS_SYNC`, `PROJECT_VIEWS_SYNC` | removed |
| `EXPORT_CONTENT_DISPOSITION` | removed, use `EXPORT_DISPLAY` |
| `OVERLAYS` | removed |
| `COMPRESS_*` | removed, `django-compressor` is not used anymore |

The settings for plugins are now dictionaries with the key and the class of the plugin. The
label is set in the plugin itself:

```python
# before
PROJECT_EXPORTS += [
    ('example', _('Example'), 'rdmo_example.exports.ExampleExport'),
]

# now
PROJECT_EXPORTS.update(
    {
        'example': 'rdmo_example.exports.ExampleExport',
    }
)
```

The default exports are now `xml`, `csv` and `json`. The CSV export with semicolons can be added again using:

```python
PROJECT_EXPORTS.update(
    {
        'csvsemicolon': 'rdmo.projects.exports.CSVSemicolonExport',
    }
)
```

The following settings are new:

| Setting | Default | Description |
|---|---|---|
| `HOME_IMAGES` | 3 images | Images for the header of the home page |
| `HOME_IMAGES_TIMEOUT` | `6000` | Time in ms after which the image changes |
| `PROJECT_FIELDS` | `{}` | Additional fields for the project form, e.g. `{'identifier': '<URI of a question>'}` |
| `PROJECT_SELECT_CATALOG` | `'radio'` | Use radio buttons or a dropdown (`'select'`) for the catalog |
| `PROJECT_HIERARCHY_FULL` | `True` | Show the full project hierarchy or only the ancestors and descendants of the project |
| `PROJECT_IMPORT_MAX_SIZE` | `'100Mb'` | Maximum size for imported files |
| `EXPORT_DISPLAY` | `['pdf']` | Formats which are opened in the browser instead of being downloaded |

#### Plugins

All export, import, issue provider and option set provider plugins need to be checked, and
most of them need to be updated (#1869):

- `label` (and optionally `description`) are attributes of the plugin class.
- **Exports** implement `download()` to return a file, or `render()` and `submit()` to
  show a form.
- **Imports** implement `upload()` and `check()` for uploaded files, and `render()` and
  `submit()` for a form or the preview. `process()` was removed.
- **Issue providers** use `send_issue(self, issue, subject, message, attachments)` and
  `webhook(self)`. The request and the integration are available as `self.request` and
  `self.integration`. `add_label` and `send_label` should be set.
- `render()` and `submit()` do not return a rendered page anymore, but a response created
  with `rdmo.core.plugins.PluginResponse`. Data can be stored in the session using `PluginSession`.
- `rdmo.services.providers.OauthProviderMixin` was replaced by `rdmo.services.client.OauthClient`.
- `RDMOXMLExport` and `RDMOXMLImport` were renamed to `XMLExport` and `XMLImport`. `URLImport`,
  `OauthIssueProvider`, `SimpleIssueProvider` and `SimpleProvider` were removed from the package.
   Example plugins can be found in [`testing/plugins`](https://github.com/rdmorganiser/rdmo/tree/3.0.0rc1/testing/plugins).

`python manage.py check` reports many of the common problems with plugins.

#### Themes

**Existing themes do not work with RDMO 3.0.0 and need to be created again:**

- The interface uses Bootstrap 5.3 instead of Bootstrap 3, and Bootstrap Icons instead of
  Font Awesome. jQuery is not included anymore.
- SCSS files are not compiled by RDMO anymore. Colors, fonts and sizes can be adjusted using
  CSS variables (`--rdmo-*`) in `static/core/css/app.css`, which is empty by default.
- `{% load compress %}` and `{% compress %}` need to be removed from all templates.
- Most templates were changed, renamed or removed (#1927), in particular:
  - `core/home_text_*.html` → `core/home_*.html`
  - `core/base_footer.html` and `core/footer_text_*.html` were removed, the footer is part
    of `core/home_*.html`
  - `projects/project_interview_*.html` → `projects/project_questionnaire_*.html`
  - `projects/project_detail_*.html` and `projects/overlays/*` were removed
- The `make_theme` script was not updated for RDMO 3.0.0, yet (#1935).

#### URLs and API

- Most URLs below `/projects/<id>/` have changed, e.g. `/projects/<id>/interview/` is now
  `/projects/<id>/questionnaire/`.
- `/api/v1/projects/projects/<id>/answers/` now returns the rendered answers. The previous response
  is available at `/api/v1/projects/projects/<id>/answers-tree/`.
- `snapshots` and `views` were removed from the response of `/api/v1/projects/projects/`.
- The issues of a project are created when the dashboard is opened, or with a `POST` request
  to `/api/v1/projects/projects/<id>/issues/`.
- `/api/v1/overlays/` was removed.

### Bug fixes 🐛

- Fix copying or deleting a tab, which could affect answers in other tabs if a page had more than 11 tabs (#1839)
- Fix file names of exported PDF files (#1899)
- Fix the order of new child elements in the management interface (#1880)
- Fix empty links in the management interface (#1430)
- Remove files when newer snapshots are removed during a rollback (#1455)
- Use the cookie settings of Django for the language and CSRF cookies (#937, #1824)
- Clear the local storage of the browser on logout and remove the `storeid` cookie (#1900)
- Escape user input consistently in the user interface and the admin interface

### Maintenance and dependencies 🔧

- Migrate the front end to React 19 and Redux Toolkit (#1825, #1918)
- Use Node.js 26 and npm 11 to build the front end (#1556)
- Remove `django-compressor`, `django-libsass`, jQuery and Font Awesome (#1757)
- Build all static files of the front end with webpack and remove them from the repository (#1757)
- Remove the `overlays` app and its database table (#1757, #1857)
- Add API endpoints for documents, exports, imports, integrations, roles and the project hierarchy
- Optimize the database queries for projects, tasks and integrations (#1531, #1891)
- Add the `rebuild_mptt` management command to rebuild the trees of attributes and projects
- Use `uv` in the `build` management command if it is available, and refactor the `messages` command (#1928)
- Use `ruff format` for the Python code and stricter `eslint` rules (#1572, #1924)
- Refactor the tests and update the fixtures (#1029, #1827, #1930)

## [RDMO 2.5.2](https://github.com/rdmorganiser/rdmo/releases/tag/2.5.2) (October 6, 2026)

### Important ⚠️

- The logout in `core/base_navigation.html` now always uses the `account/logout_form.html` POST form, also for
Shibboleth setups (#1723). Instances which override `base_navigation.html` in their theme need to apply this change.

### Main improvements ⭐

- Handle errors when sending mails for tasks and show them in the form (#1670)
- Improve drag and drop and the select dropdown in the management interface (#1678)
- Make the projects table sort by "last changed" (descending) by default (#1706)
- Allow optionset provider plugins to set a default via `external_id` (#1637)
- Validate checkbox conflicts against `external_id` when no option is set (#1674)
- Add `site` and `catalog` to the `ProjectAdmin` display and filters (#1720)
- Optimize `AnswerTree` value and condition lookups to improve the interview performance for projects with many values (#1751)
- Optimize the prefetching of questions, question sets, option sets and conditions (#1762)

### Bug fixes 🐛

- Fix the Shibboleth logout for Django 5 (#1723)
- Fix copying values in the interview (#1791)
- Fix copying sets in the interview (#1803)
- Fix HTML rendering of element titles in the interview (#1692)
- Fix the search for "Free Autocomplete" widgets and free text values when reusing answers (#1781)
- Fix wrong tab labels in the "Reuse answer" dropdown for merged collection values (#1682)
- Fix the "refresh" case when fetching values in the interview (#1702, #1754)
- Fix consent acceptance button and session cache when the terms of use consent needs to be renewed (#1735)
- Fix missing parent URI of root attributes in the attribute detail export (#1724)
- Hide empty pages in "View answers" and exports (#1799)
- Fix drop zones in the nested management views (#1685)
- Fix availability, lock and toggle site actions in management interface (#1689)

### Maintenance and dependencies 🔧

- Use `rdmorganiser/mirrors-typos` in pre-commit and apply `pre-commit autoupdate --freeze` (#1733)

**Milestones**: [2.5.2](https://github.com/rdmorganiser/rdmo/milestone/34?closed=1)

**Commit history**: [2.5.1...2.5.2](https://github.com/rdmorganiser/rdmo/compare/2.5.1...2.5.2)

## [RDMO 2.5.1](https://github.com/rdmorganiser/rdmo/releases/tag/2.5.1) (July 3, 2026)

### Bug fixes 🐛

* Fix attribute URIs questions export (#1650)
* Fix `STORAGES` settings

**Milestones**:
[2.5.1](https://github.com/rdmorganiser/rdmo/milestone/33?closed=1)

**Commit history**: [2.5.0...2.5.1](https://github.com/rdmorganiser/rdmo/compare/2.5.0...2.5.1)

## [RDMO 2.5.0](https://github.com/rdmorganiser/rdmo/releases/tag/2.5.0) (June 16, 2026)

### Breaking changes ⚠️

* Use [Django 5.2](https://docs.djangoproject.com/en/stable/releases/5.2/).
  * Supports PostgreSQL 14 and higher. Drops support for PostgreSQL 13.
  * Supports MySQL 8.0.11 and higher.
  * Supports MariaDB 10.5 and higher.
* Drop support for Python 3.9. Add support for Python 3.14.
* Automatically include `openapi` urls, when the dependency is installed.
  * `rdmo.core.urls.v1.openapi` needs to be removed from `rdmo-app/config/urls.py`.

### Main improvements ⭐

* Handle empty sections in AnswerTree (#1563)
* Improve condition handling (#1579)
* Improve email invitation (#1596)
* Improve Django admin for `Site`
* Remove unwanted spaces in view tag templates (#556)
* Add nh3 to (optionally) clean markdown content (#453)
* Remove unused `messages` cookie (#1189)
* Add git hash to static files to invalidate browser cache
* Optimize database access

### Bug fixes 🐛

* Fix image handling in Pandoc and deprecate Pandoc 1
* Fix missing short title from navigation (#1586)
* Fix `QuestionSetQuestionSetValidator` (#1610)
* Fix Elements Sidebar export params (#1467)
* Check for ancestor editor permissions in management (#1628)

### Maintenance and dependencies 🔧

* Add pypi-release to GitHub workflow
* Update `react-diff-viewer-continued` and improve styling
* Apply `pre-commit autoupdate --frozen` and update it manually in future
* Make the e2e tests more robust
* Switch to ubuntu-slim runner image

**Milestones**:
[2.4.5](https://github.com/rdmorganiser/rdmo/milestone/31?closed=1),
[2.5.0](https://github.com/rdmorganiser/rdmo/milestone/26?closed=1)

**Commit history**: [2.4.4...2.5.0](https://github.com/rdmorganiser/rdmo/compare/2.4.4...2.5.0)

## [RDMO 2.4.4](https://github.com/rdmorganiser/rdmo/releases/tag/2.4.4) (March 26, 2026)

### Bug fixes 🐛

Due to a breaking change in
[Django Rest Framework 3.17.0](https://github.com/encode/django-rest-framework/releases/tag/3.17.0)
several bugs needed to be fixed (#1567):

* Refactor `REST_FRAMEWORK` settings
* Fix page serializers
* Pin Django Rest Framework minor version

**Milestones**:
[2.4.4](https://github.com/rdmorganiser/rdmo/milestone/30?closed=1)

**Commit history**: [2.4.3...2.4.4](https://github.com/rdmorganiser/rdmo/compare/2.4.3...2.4.4)

## [RDMO 2.4.3](https://github.com/rdmorganiser/rdmo/releases/tag/2.4.3) (March 16, 2026)

### Important ⚠️

Due to an errors in our release process, RDMO 2.4.1 and RDMO 2.4.2 used an outdated Node.js
version to build the front-end assets.

### Maintenance and Dependencies 🔧

* Fix `npm` management script and build with correct node version.
* Upgrade `node` from `22.16` to `22.22`
* Upgrade copy-webpack-plugin upgrade.

**Milestones**:
[2.4.3](https://github.com/rdmorganiser/rdmo/milestone/29?closed=1)

**Commit history**: [2.4.2...2.4.3](https://github.com/rdmorganiser/rdmo/compare/2.4.2...2.4.3)

## [RDMO 2.4.2](https://github.com/rdmorganiser/rdmo/releases/tag/2.4.2) (March 13, 2026)

### Maintenance and Dependencies 🔧

* Revert copy-webpack-plugin upgrade, which caused missing static files in RDMO 2.4.1.
* Add additional checks to `build` management script.

**Milestones**:
[2.4.2](https://github.com/rdmorganiser/rdmo/milestone/28?closed=1)

**Commit history**: [2.4.1...2.4.2](https://github.com/rdmorganiser/rdmo/compare/2.4.1...2.4.2)

## [RDMO 2.4.1](https://github.com/rdmorganiser/rdmo/releases/tag/2.4.1) (March 9, 2026)

### Breaking changes ⚠️

* Plugins should now use the signals in `rdmo/projects/signals.py` instead of `post_save` of the `Value` model, since
  the latter will trigger when copying projects or creating snapshots, which leads to unintended creation of
  `Value` instances (see https://github.com/rdmorganiser/rdmo-plugins-orcid/issues/2).

### Bug fixes 🐛

* Fix filtering of tasks and views when creating new projects and refactor sync functionality (#1518).
* Fix removal of blank inputs in the interview (#1532).
* Fix manual input of dates in the date picker widget in the interview and the filter in the projects table (#1539).
* Fix catalog export template.
* Fix timestamps of snapshots in copied projects: Snapshots and values will keep their original
  `created` timestamp, but will update their `updated` timestamp.

**Milestones**:
[2.4.1](https://github.com/rdmorganiser/rdmo/milestone/27?closed=1)

**Commit history**: [2.4.0...2.4.1](https://github.com/rdmorganiser/rdmo/compare/2.4.0...2.4.1)

## [RDMO 2.4.0](https://github.com/rdmorganiser/rdmo/releases/tag/2.4.0) (December 15, 2025)

### Main improvements ⭐

* Rewrite progress bar and navigation using a new `AnswerTree` class (#1346)
* Allow links in select dropdown by optionset provider plugins (#1408)

### Breaking changes ⚠️

* The filtering behaviour of sites in a multisite setup for catalogs, tasks and views was changed (#1488).
  From now on, but only when `settings.MULTISITE = True`, a catalog that does not have any sites associated
  with it will not be available to **any site**. Before those catalogs were available to all sites. For non-multisite
  instances, this behaviour will not change. A data migration for catalogs is included in this release, so that
  no extra action is required when updating.
* The rules `is_editor_for_current_site` and `is_reviewer_for_current_site` (which might be used in templates) were
  removed and the equivalent `is_editor` and `is_reviewer` can be used instead (#1431).

### Bug fixes 🐛

* Fix a bug with the autosave of checkboxes, radio buttons and additional input (#1406)
* Fix a bug where text and icons overlap in the interview (#1398)
* Fix datepicker date conversion in interview (#1465)
* Fix a bug with legacy management permissions and disable the latter in a multisite setup (#1425)
* Fix a bug with verbose name that contain a space (#1453)
* Fix a bug with site availability of catalogs in a multisite setup (#1481)

### Translations 🌍

* Consistent naming of "Tabs" in every language (#1459)
* Language improvements in the French localisation (#1397)
* Several minor fixes (#1411, #1424)

### Maintenance and Dependencies 🔧

* Drop support for Python 3.9
* Add `all` and `recommended` dependency groups
* Ignore fewer `ruff` rules (`B007`, `B006`, `B018`)
* Use [zizmor](https://github.com/zizmorcore/zizmor) to harden CI setup
* Update `poedit` management script to work on macOS
* Add checks for shibboleth setup (#1407)
* Add cookies to window (#1473)
* Use dynamic versioning (#1486)

**Milestones**:
[2.3.3](https://github.com/rdmorganiser/rdmo/milestone/24?closed=1),
[2.4.0](https://github.com/rdmorganiser/rdmo/milestone/21?closed=1)

**Commit history**: [2.3.2...2.4.0](https://github.com/rdmorganiser/rdmo/compare/2.3.2...2.4.0)


## [RDMO 2.3.2](https://github.com/rdmorganiser/rdmo/compare/2.3.1...2.3.2) (July 4, 2025)

* Improve ORCID branding display and social connections page (#1376)
* Hide management panels by default (#1377)
* Fix sets in the interview (#1367)
* Fix copy value and apply only to empty sets (#1384)
* Fix compute progress for non-empty values (#1374)
* Fix bugs in sync of project tasks and views (#1362)
  * Added management command `./manage.py sync_projects`, with flags `--tasks`, `--views` or `--show`
* Fix scroll focus (#1372)
* Fix options in project export (use `uri_path`)
* Fix historical typo in naming of `QuerySet` classes
* [Add a PNG version of the logo](https://github.com/rdmorganiser/rdmo/pull/1361/commits/c21b7bafcf284ec7ac3b40b5c425fee207ddf461)

### Maintenance and Dependencies 🔧

* Removed dependency on `pytz` from management commands (#1382)
* Refactor export tests and include tests code in coverage (#1319)
* Update NodeJS version to 22 LTS (#1371)

## [RDMO 2.3.1](https://github.com/rdmorganiser/rdmo/compare/2.3.0...2.3.1) (May 16, 2025)

* Allow / in the URI path of conditions, tasks, and views (#1316)
* Add /api/v1/projects/projects/user/ endpoint and refactor/fix projects table (#1318)
* Add options endpoint to API list (#1313)
* Use ACCOUNT_SIGNUP_FIELDS instead of ACCOUNT_EMAIL_REQUIRED (#1322)
* Use SESSION_COOKIE_* settings for store_id cookie (#1321)
* Fix translations (#1317)
* Fix badge-optional and move interview-block-options
* Improve styling for empty question sets (without questions)
* Clean tags and special html characters in contact message
* Fix interview management panels by fixing `configureStore` (#1314)
* Fix copy of elements in management interface for multisite (#1339)
* Fix bug when reference documents are configured as strings (#1341)
* Fix bug in display of warnings at import of catalog elements (#1340)
* Fix bug in display of value and unit in range slider (#1353)
* Fix the resolving of multiple conditional questions in interview
* Fix bug with the back button and conditions
* Fix jumping of cursor when values are stored in the interview
* Fix `{more}` functionality (#1351)
* Fix focus in interview and scroll to top when changing pages
* Update dependencies

## [RDMO 2.3.0](https://github.com/rdmorganiser/rdmo/compare/2.2.2...2.3.0) (Apr 11, 2025)

* Add new interview interface based on React and Redux (#518)
  * Text and Textarea widgets are now saved automatically
  * Select dropdown widgets are now always searchable
  * Show the unit of a question next to the answer field (#499)
  * Tabs (e.g. Datasets) and single values can be reused in different projects.
  * An "Apply to all" button can be used to paste information into all the tabs.
  * Fix several issues regarding the interview (#501, #224, #1191)
  * Display attributes in interview to admins, editors, reviewers (#224)
  * Improve accessibility (#514, #1199)
  * Remove custom widgets feature (remove `QUESTIONS_WIDGETS` from settings)
  * Remove `PROJECT_QUESTIONS_AUTOSAVE` and `PROJECT_QUESTIONS_CYCLE_SETS` from settings.
* Add the possibility to copy a project including all its values.
* Add the option to make a project "visible" to all users (#152).
  * Users interact with visible projects as if they would have the Guest role.
  * With the new review feature, this can be used for templates for projects and datasets.
  * Sites and groups can be used to restrict this behaviour.
  * This feature is enabled by default via the `PROJECT_VISIBILITY` setting
* Add a contact form modal to each question to contact support (#502)
  * `PROJECT_CONTACT = True` and `PROJECT_CONTACT_RECIPIENTS = [list of email strings]`
    enable this feature
* Add signal handlers to automatically sync of project views and tasks (#345, #966, #1198)
  * When `PROJECT_VIEWS_SYNC = True` or `PROJECT_TASKS_SYNC = True` is set, the views or
    tasks for a project are automatically synchronized, depending on the
    catalogs configured for them.
* Add snapshot export plugins (which work like project export plugins)
  * Add `PROJECT_SNAPSHOT_EXPORTS` to settings to register snapshot export plugins
* Refactor the `accept` field for project import plugins
  * The field is now a dict of the form `{'content_type': ['suffix']}`
  * The old form should still work
* Add `rdmo.accounts.middleware.TermsAndConditionsRedirectMiddleware'` (#141, #161)
  * The (optional) middleware checks if a user has already confirmed the Terms of use.
  * If not, users need to confirm to proceed.
  * Optionally, when a confirmation renewal is required, the `ACCOUNT_TERMS_OF_USE_DATE = '2025-02-25'`
    can be set to invalidate previous confirmations.
* Add `rdmo-admin` script
  * `rdmo-admin npm run [build:prod|build|watch]` can be used to build the front end
  * `rdmo-admin build` can be used to build the python package
  * `rdmo-admin messages [make|compile]` can be used create and compile the translations
  * `rdmo-admin clean` can be used remove most files which are not version controlled
* Add the support for custom markdown templates injected into help texts
  * The code `{{ code }}` is replaced by a template specified in the `MARKDOWN_TEMPLATES` setting
  * The `TEMPLATES_EXECUTE_SCRIPT_TAGS' setting controls whether Java script code can be executed.
* Add minimum required version to RDMO XML exports (#1205).
* Use the `uri` instead of `path` for attributes in the Django admin interface.
* Fix a set of bugs where the maximum length of a field was not correctly validated by the API.
* Use `lualatex` when using `Pandoc >= 3.0`.
* Remove the `download_vendor_files` step of the setup
  * Remove `VENDOR` and `VENDOR_CDN` from settings.
* Remove `django-rest-swagger` dependency and add `drf-spectacular` as an optional dependency.
  * Can be installed with `pip install rdmo[openapi]`.
* Update Python and JavaScript dependencies.
* Drop support for Python 3.8.

## [RDMO 2.2.2](https://github.com/rdmorganiser/rdmo/compare/2.2.1...2.2.2) (Oct 24, 2024)

* Fix projects interface when using RDMO with a path (#1152)
* Fix missing (unavailable) catalogs projects interface

## [RDMO 2.2.1](https://github.com/rdmorganiser/rdmo/compare/2.2.0...2.2.1) (Sep 13, 2024)

* Fix import error when allauth is not used (#1145)
* Fix a bug with collection pages when optionset refresh is true (#1147)
* Prevent the page to change when a validation error occurs on project_questions (#1134)
* Pin importlib_metadata to 0.8.4 due to an upstream problem

## [RDMO 2.2.0](https://github.com/rdmorganiser/rdmo/compare/2.1.3...2.2.0) (Sep 05, 2024)

* Add new projects overview (#865, #355)
  * Projects are now displayed in an interactive table which can be filtered and ordered
  * The projects API is now paginated (new setting PROJECT_TABLE_PAGE_SIZE)
* Add new import interface to management (#469, #468, #465, )
  * Show detailed information what is new and what changed
  * Show a summary of warnings and errors at the top of the page
* Add validation depending on the `value_type` configured for the question
  * Validation needs to be enabled using `PROJECT_VALUES_VALIDATION = True`
  * Configuration can be adjusted using settings for each value_type
* Enable markdown rendering for titles and texts of elements
* All parent attributes are now added to the full XML export
* Use only available catalogs for project import by users (#455)
* Add workaround for conflict validation for checkboxes (#903)
* Add `merge_attributes` management script to move related items from one attribute to another (#990)
* Add `join_values_inline` tag for views (#964)
* Add `user` and `site` to optionset provider plugins (#430)
* Add short title field for sections and pages for the navigation (#346, #363)
* Add section progress to the navigation
* Add button to add/remove the current site to an element in the management interface for multi site instances (#825)
* Fix a bug with conditions with non-consecutive set_index (when datasets are created and deleted)
* Fix a bug with the progress bar when a section has no pages
* Fix progress action if progress did not change
* Fix bugs with element copy in management (#995, #980)
* Fix typos and missing translations on buttons in management interface (#1020, #944)
* Fix link target for links in management interface (#1007)
* Fix textarea resizing (#1021)
* Fix export links in management (#915)
* Fix typos (#1001)
* Use ACCOUNT_FORMS instead of ACCOUNT_SIGNUP_FORM_CLASS in settings
* Remove local hosts from ALLOWED_HOSTS settings
* Improve admin interface (#942, #918)
* Update default home page

## [RDMO 2.1.3](https://github.com/rdmorganiser/rdmo/compare/2.1.2...2.1.3) (Feb 13, 2024)

* Fix the migration of options with additional_input (#912)
* Fix export urls in management when using BASE_PATH (#915)

## [RDMO 2.1.2](https://github.com/rdmorganiser/rdmo/compare/2.1.1...2.1.2) (Jan 15, 2024)

* Fix a bug with webpack font paths
* Fix a bug with option set provider plugins
* Fix a bug with the autocomplete widget
* Add invite.email to send_invite_email context

## [RDMO 2.1.1](https://github.com/rdmorganiser/rdmo/compare/2.1.0...2.1.1) (Dec 21, 2023)

* Fix translations
* Fix bugs with the new progress bar
* Fix issues with option set provider plugins
* Fix issues with import and export in management
* Fix management when BASE_URL is set

## [RDMO 2.1.0](https://github.com/rdmorganiser/rdmo/compare/2.0.2...2.1.0) (Dec 11, 2023)

* Refactor progress bar and overview
  * Fix the progress bar to consider tabs and conditions correctly
  * Show the project progress in the projects overview and the project hierarchy
  * Show which pages are fully or partially answered in the overview
* Refactor options
  * Allow `textarea` as additional input for options
  * Add `view_text` to options to be used in the interview instead of `text`
  * Add `help` to options to be shown next to the option in the interview
* Fix grammar issues in automatically generated help text in the interview
  * Use generic formulations and a "+" sign
  * Remove `verbose_name_plural` field
* Refactor autocomplete widget
  * Add `freeautocomplete` which can also store arbitrary inputs
  * Fix various issues with autocomplete
* Improve help texts
  * Add a custom {more} markdown tag to create a show more/less interaction
  * Adjust the styling of details/summary html tags
* Add restricted accounts
  * Add `PROJECT_CREATE_RESTRICTED` and `PROJECT_CREATE_GROUPS` to restrict project creation to certain groups
  * Add `ACCOUNT_GROUPS` and `SOCIALACCOUNT_GROUPS` to put new user automatically into groups
* Improve new management interface
  * Initialize filters with current site
  * Show order parameter for ordered many to many fields
  * Add current site to new elements
  * Fix translation bugs in the new management interface
* Prevent conflicts when users edit the same values simultaneously
* Add order parameter to tasks/issues and views and order accordingly in the project overview
* Add `option_text` and `option_additional_input` to values to be used in templates
* `Value.value` now always returns a string (and not `None`)
* Move GitHub and GitLab to separate repositories
* Fix option set refresh in the interview
* Fix `allauth` issues
* Add front-end tests using playwright
* Improve continuous integration

## [RDMO 2.0.2](https://github.com/rdmorganiser/rdmo/compare/2.0.1...2.0.2) (Nov 2, 2023)

* Fix migration to RDMO 2.0 for PostgreSQL
* Fix Shibboleth urls
* Fix issue view
* Fix margins in management interface

## [RDMO 2.0.1](https://github.com/rdmorganiser/rdmo/compare/2.0.0...2.0.1) (Oct 9, 2023)

* Fix question set and questions ordering on page
* Fix removal of question sets in interview
* Add official support for Python 3.12

## [RDMO 2.0.0](https://github.com/rdmorganiser/rdmo/compare/1.11.0...2.0.0) (Sep 22, 2023)

* Refactor data model of questions app:
  * Introduce Pages model, replacing question sets which are not nested
  * Use m2m relations instead of foreign keys, e.g. one catalog has now many sections, but one section can be also part of many catalogs
  * Refactor import and update elements import format, but keep old format working
  * Rename key to uri_path in all element models, but Attribute
* Add new React/Redux-based management interface, which replaces the 6 old interfaces:
  * Add table-like views for all elements, with locking, availability and export buttons
  * Add nested views for catalogs, sections, pages and question sets
  * Improve edit views for elements, remove modals
* Add Site-based permissions for all elements and new editor and reviewer roles
* Add set_collection to Value model to store if this value was part of a set
* Add JSON project export and refactor CSV exports
* Add refresh to option set providers
* Don't open XML exports in browser, except when EXPORT_CONTENT_DISPOSITION = None
* Fix new Shibboleth setup
* Refactor packaging, add pyproject.toml
* Add pre-commit-config
* Overhaul testing and CI
* Update Python dependencies, drop support for EOL Python 3.6 and 3.7
* Update CITATION.cff file

## [RDMO 1.11.0](https://github.com/rdmorganiser/rdmo/compare/1.10.0...1.11.0) (Aug 1, 2023)

* Refactor Shibboleth setup, add LOGIN_FORM, SHIBBOLETH_LOGIN_URL
* Add filter for catalogs to site_projects view
* Add API for project Invites
* Add catalog, site, and rdmo version to views
* Enable PROJECT_QUESTIONS_AUTOSAVE by default
* Remove skip button when PROJECT_QUESTIONS_AUTOSAVE is True, move back button
* Remove automatic replacement of missing translations, unless REPLACE_MISSING_TRANSLATION is True
* Hide html metadata tag in views
* Update django-allauth requirement

## [RDMO 1.10.0](https://github.com/rdmorganiser/rdmo/compare/1.9.2...1.10.0) (Apr 27, 2023)

* Allow users to create API access tokens (if ACCOUNT_ALLOW_USER_TOKEN is set)
* Allow users to remove their account when using Shibboleth
* Fix missing views when creating a project via API
* Fix pagination when filtering projects
* Add counter to projects filtering
* Add an error message if save fails in the interview
* Adjust interview buttons if PROJECT_QUESTIONS_AUTOSAVE is True
* Adjust style for \<summary> tag

## [RDMO 1.9.2](https://github.com/rdmorganiser/rdmo/compare/1.9.1...1.9.2) (Feb 23, 2023)

* Fix URL in invite emails in the multi site setup (#576)
* Check permissions for parent project on project page (#576)
* Fix project invite timeout (#580)
* Restore missing commits from last release

## [RDMO 1.9.1](https://github.com/rdmorganiser/rdmo/compare/1.9.0...1.9.1) (Feb 03, 2023)

* Fix overlays if tasks/views are not available for a project
* Add a last overlay with the invitation to contact local support
* Add find_inactive_users and find_inactive_projects management scripts
* Add delete_projects management script
* Fix cancel button on project import
* Add A4 as default paper size to pandoc args
* Improve continuous integration

## [RDMO 1.9.0](https://github.com/rdmorganiser/rdmo/compare/1.8.2...1.9.0) (Nov 28, 2022)

* Automatically update existing projects on saving of views
  * Remove views from projects if they are not available for this site and group anymore
  * PROJECT_REMOVE_VIEWS = False disables this new behavior
* Improve interview interface
  * Add a "breadcrumb" element with the project and the section
  * Remove "Questionnaire" headline
* Change list separation in views from ","" to ";"
* Add filter for current site to catalog management
* Add checkboxes to hide/show URI in catalog management
* Add owners to Snapshot Admin
* Add additional fields to Api
* Add potential views to project context data
* Fix import with different URI prefixes
* Fix CSV export
* Fix delete profile form
* Fix non-deletable questionsets-in-questionsets
* Fix missing redirect after login when allauth is not used

## [RDMO 1.8.2](https://github.com/rdmorganiser/rdmo/compare/1.8.1...1.8.2) (Aug 01, 2022)

* Add Spanish translation
* Add URI to projects and values API
* Add missing (meta-)migrations (which do not alter the database)
* Fix typos in code and translations
* Update requirements

## [RDMO 1.8.1](https://github.com/rdmorganiser/rdmo/compare/1.8.0...1.8.1) (May 25, 2022)

* Fix a bug on the "show all projects on site" view
* Fix a bug with the slider in the interview
* Fix a when selecting and deselecting a checkbox in the interview
* Fix exception when no user matched filter criteria
* Add keycloak logo to be used with allauth
* Add email and phone to VALUE_TYPE_CHOICES
* Various minor fixes

## [RDMO 1.8.0](https://github.com/rdmorganiser/rdmo/compare/1.7.0...1.8.0) (Mar 07, 2022)

* Add Project Export Provider to perform import and export from and to webservices
* Move GitHub and GitLab providers and rename SERVICE_PROVIDERS -> PROJECT_ISSUE_PROVIDERS
* Add `find_users`, `find_spam_users`, `delete_users` management scripts
* Add `export_projects` management script
* Add search_fields and list_filter to RoleAdmin
* Add a cancel button to the import screen
* Use simpler queryset for index actions
* Fix typos in overlays
* Fix template validation
* Improve performance
* Various fixes

## [RDMO 1.7.0](https://github.com/rdmorganiser/rdmo/compare/1.6.2...1.7.0) (Dec 01, 2021)

* Show questionsets with conditions in navigation
* Change Save and proceed behavior
* Add PROJECT_QUESTIONS_CYCLE_SETS settings to keep old behavior
* Add account deletion for LDAP users
* Fix attribute export
* Fix condition resolution when going backwards
* Prevent overlay errors if custom list is used
* Various fixes

## [RDMO 1.6.2](https://github.com/rdmorganiser/rdmo/compare/1.6.1...1.6.2) (Nov 03, 2021)

* Fix bug with overlays
* Fix bug with set deletion
* Fix problem with conditions
* Replaced Travis-CI automation by GitHub Actions
* Add prune projects management command

## [RDMO 1.6.1](https://github.com/rdmorganiser/rdmo/compare/1.6...1.6.1) (Oct 08, 2021)

* Fix additional values in project_questions

## [RDMO 1.6](https://github.com/rdmorganiser/rdmo/compare/1.5.5...1.6) (Sep 28, 2021)

* Improve management interface, refactor filters and fetch lists on model opening
* Improve interview and save only changed values
* Improve error output for imports
* Add nested questionsets to catalogs and set_prefix to values
* Add default values for questions (as part of the catalog)
* Add optional flag to questions (which excludes them from progress computation)
* Add width to questions to enable table-like input
* Add autocomplete widget incl. server-side search for optionset plugins
* Add conditions for single questions and refactor condition handling
* Add PROJECT_QUESTIONS_AUTOSAVE settings to automatically save on user interaction
* Add tooltips to markdown help texts using the special `[text]{tooltip}` syntax
* Add issues/views block to projects even when empty and add PROJECT_ISSUES and PROJECT_VIEWS settings
* Add autofocus to project title in the create project form
* Add overlay tutorials to projects and project pages
* Add check_condition tag to check conditions in project_answers and views
* Add checkboxed to hide questions, questionsets and options in the management interface
* Add export form to questions sidebar in order to save vertical space
* Add snapshot information to view
* Add is_empty to values and view_tags
* Add manage.py upgrade script to combine migrate, download_vendor_files and collectstatic
* Add GitLab provider and refactor GitHub provider
* Make questionset id attribute explicit and migrate existing questionsets accordingly
* Refactor theme creation
* Remove caching for project questionsets, since the api is now project specific
* Replace package csv by defusedcsv to prevent csv vulnerabilities
* Fix title warning for questions modal
* Fix continuation for catalog switch
* Split project_detail_header template and add catalogs to project page
* Allow for custom user models (in fresh instances)
* Optimize database access and increase overall performance

## [RDMO 1.5.5](https://github.com/rdmorganiser/rdmo/compare/1.5.4...1.5.5) (Mar 25, 2021)

* Fix signup url on home page
* Fix continuation to end of interview
* Fix shibboleth logout
* Fix checkboxes in new set

## [RDMO 1.5.4](https://github.com/rdmorganiser/rdmo/compare/1.5.3...1.5.4) (Mar 17, 2021)

* Fix xml mimetype check for centos
* Fix project_answers_tree.html for sets

## [RDMO 1.5.3](https://github.com/rdmorganiser/rdmo/compare/1.5.2...1.5.3) (Mar 4, 2021)

* Fix migrations

## [RDMO 1.5.2](https://github.com/rdmorganiser/rdmo/compare/1.5.1...1.5.2) ( Mar 4, 2021)

* Fix catalog display in interview

## [RDMO 1.5.1](https://github.com/rdmorganiser/rdmo/compare/1.5...1.5.1) (Feb 25, 2021)

* Update versions and fix requirements pinning

## [RDMO 1.5](https://github.com/rdmorganiser/rdmo/compare/1.4...1.5) (Feb 23, 2021)

* Improve user interface:
  * Add functionality to continue interview at the last edited questionset
  * Change order of options in projects and project sidebars to improve usability
  * Remove user credentials from projects page
  * Add additional help text to project page
  * Add additional interaction elements (e.g. invite user) to project page
* Add file upload fields to questionnaire:
  * Add uploaded files to views (images are displayed inline, other files can be downloaded)
  * Add uploaded files to issues/tasks to be send as attachments
* Add project hierarchy:
  * Add parent field to projects, resulting in a tree structure
  * Add child projects to views
  * Add function to import values from parent project to child projects
  * Inherit memberships of superior projects to child projects
* Refactor project memberships:
  * Add invitation by mail (to existing or external users)
  * Add silent creation of memberships for site managers and admins
  * Add separate "Leave project" function
* Add "Locked" flag to elements to prevent unintended changes
* Add PROJECT_FILE_QUOTA to settings to control file quota of projects
* Add NESTED_PROJECTS to settings to disable nested projects
* Add PROJECT_SEND_INVITE to settings to disable invite mails to external users
* Add PROJECT_INVITE_TIMEOUT to set a timeout on invites
* Refactor view rendering and add ProjectWrapper
* Refactor project import
* Refactor validation
* Refactor test for projects
* Optimize database access and increase overall performance

## [RDMO 1.4](https://github.com/rdmorganiser/rdmo/compare/1.3...1.4) (Dec 9, 2020)

* Validate URI instead of path/key and allow for non-unique path/key
* Add the selection of the parent Attribute when cloning Sections, QuestionSets, Questions, Options or Attributes
* Add an assertion and a new Validator to prevent users from cloning Attributes in a bad way.
* Add reference counts to management interface and references to delete modals
* Add order of a Section, QuestionSet, Question or Option to the management views
* Add function to restrict tasks to catalogs
* Add users to API
* Add specific colors to management interface
* Refactor progress bar to show real progress
* Refactor management export templates
* Use parent uri prefix as default when adding new elements
* Use markdown for catalog, task, and view description
* Fix a bug with the import of option sets
* Fix a bug with RDF exports
* Allow anonymous users to see the terms of use
* Allow project export for managers
* Update Italian translation

## [RDMO 1.3](https://github.com/rdmorganiser/rdmo/compare/1.2...1.3) (Oct 6, 2020)

* Refactor tasks in projects (using a new model `Issue`) to store the status of the task for this project
* Add integrations to projects, the `services` app, and service provider plugins to connect RDMO to external services, such as issue trackers
* Add functionality to send issues via mail or integration including attached answers or views
* Add optionset provider plugins to create dynamic optionsets, e.g. to fetch repositories from re3data.org
* Add possibility to set distinct reference documents for a single view
* Enable footer language by template
* Allow empty questionsets
* Fix order of optionsets in interview
* Fix an issue where weeks in the datepicker start on Sundays
* Fix a bug where catalogs and tasks where not copied correctly

## [RDMO 1.2](https://github.com/rdmorganiser/rdmo/compare/1.1...1.2) (Sep 2, 2020)

* Add functionality to import and export single elements (e.g. optionsets, views)
* Add functionality to copy elements directly through the management interface
* Add "project/title", "project/description", "project/created" and "project/upgraded" to be available in views using "render_value"
* Add Italian language files
* Add visual improvements to the interview (buttons, navigation)
* Make the sidebar "sticky" on all pages
* Fix a path related bug on Windows
* Fix missing project or view title when selected language did provide one
* Fix translations

## [RDMO 1.1](https://github.com/rdmorganiser/rdmo/compare/1.0.8...1.1) (Aug 4, 2020)

* Add plugins to implement custom project export and import
* Refactor project import workflow and include overview pages before and after import

## [RDMO 1.0.8](https://github.com/rdmorganiser/rdmo/compare/1.0.7...1.0.8) (Jul 2, 2020)

* Fix a bug with project pagination.

## [RDMO 1.0.7](https://github.com/rdmorganiser/rdmo/compare/1.0.6...1.0.7) (Jun 30, 2020)

* Add Multi-Site-Feature which allows to run multiple different RDMO frontpages in a single instance
* Add projects overview page for admins and site managers
* Add functionality to restrict catalogs and views to sites or groups
* Add terms of use page
* Add French language files
* Improve and simplify handling of templates that exist in multiple translations

## [RDMO 1.0.6](https://github.com/rdmorganiser/rdmo/compare/1.0.5...1.0.6) (Mar 04, 2020)

* Add possibility to do calculations in views using [mathfilters](https://pypi.org/project/django-mathfilters/)

## [RDMO 1.0.5](https://github.com/rdmorganiser/rdmo/compare/1.0.4...1.0.5) (Mar 30, 2020)

* Fix a bug which prevented the installation of version 1.0.4
* Fix vendor file download

## [RDMO 1.0.4](https://github.com/rdmorganiser/rdmo/compare/1.0.3...1.0.4) (Mar 30, 2020)

* Fix some issued with ORCID login. New entries were added to local.py to allow for more flexible authentication workflows:
  * `SOCIALACCOUNT_SIGNUP` is set to False by default. Change into True to enable users to create an account via social accounts, e.g. ORCID
  * `SOCIALACCOUNT_AUTO_SIGNUP` is set to False by default. Set it to True to enable automatic creation of an account when using a social account for the first time Otherwise new users need to fill out a signup form even if the provider does provide the email address. This should be False when using the public ORCID API, but can be set to True when you are sure that an email is provided by the OAuth provider.
* Add styled ORCID login button
* Sort question catalogs alphabetically in right side menu
* Fix vendor files update process
* Fix order of sets in views
* Fix minor issues regarding colours and wording

## [RDMO 1.0.3](https://github.com/rdmorganiser/rdmo/compare/1.0.2...1.0.3) (Jan 30, 2020)

* Refactor all tests to use pytest
* Fix a bug where exported options had wrong tags
* Update vendor files
* Improve API by adding additional filter options

## [RDMO 1.0.2](https://github.com/rdmorganiser/rdmo/compare/1.0.1...1.0.2) (Dec 6, 2019)

* Pin requirement to compatible versions

## [RDMO 1.0.1](https://github.com/rdmorganiser/rdmo/compare/1.0.0...1.0.1) (Oct 30, 2019)

* Fix installation procedure

## RDMO 1.0.0 (Oct 30, 2019)

* First major release
