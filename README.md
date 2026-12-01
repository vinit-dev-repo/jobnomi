# JobNomi

JobNomi is a job portal for remote, hybrid and on-site roles. Candidates want to know whether a
role is still open, where it came from and what location it allows. Employers, and companies
verified on the site, publish their own roles. A few rules are enforced in code rather than left to
convention: every listing has a source, a listing that is not verified waits for a person, and
nothing is shown once its date is 90 days old.

> **This is the public showcase.** It holds the three diagrams and their sources, the tools that
> draw them, one sample module with its tests, the licence and this page. The full source is in a
> private repository. This showcase was built from private commit `3193f4b`.

## What a client gets

| Need | How the product meets it |
|---|---|
| Listings that are current | Employer boards are read again every six hours by default, and a role the employer removes from a complete board is closed. No role is listed once the date shown on it is 90 days old, for every source and for every approval. |
| Listings that show where they came from | A role from an employer's own board, or a post from a verified company, publishes with that employer's page as its evidence. A role from an aggregator feed is a relayed claim and waits for a reviewer, whose decision keeps the evidence it relied on. |
| A location that is not stretched | Each role is labelled remote, hybrid or on-site. The location is kept in the source's own words. A feed's "Anywhere" stays unknown until someone checks it against the employer. |
| Candidates keep control of their data | Accounts can export their data and delete the account. Saved jobs, saved searches and the application record belong to one account. |
| Alerts only when asked | An alert goes only to a verified address, only for a saved search that asks for it, and only for roles found since the previous one. Each search is daily, weekly or off. |
| Sign-in that resists guessing | Sign-in attempts are limited per address and per account, and report submissions per address. Recovery links expire and can be used once. |
| Production that will not start unsafely | The production profile refuses to start on a database other than PostgreSQL, on insecure session cookies, without SMTP mail, with a missing database or mail password, or with a reviewer password shorter than 16 characters. |

## How a candidate finds a role and is alerted

![From a search to an alert, with the places it stops](docs/workflow-candidate.svg)

Search and the role page use one rule: a role appears only if its listing is still valid and its
date is within 90 days. Searching needs no account. Saving a job or a search needs a verified
account, and the alerts are sent to that account's verified address. The service checks saved
searches every 15 minutes and sends the ones that are due: daily searches after 24 hours, weekly
searches after seven days. An alert lists up to ten roles found since the previous send, each with
its link. The search window moves on at every send, even when nothing new was found, so a quiet
week does not turn into a backlog. Applying leaves JobNomi for the employer's or the source's
site. Applications are not made inside JobNomi.

## How a listing gets onto the site

![From three kinds of source to a listing, with the reviewer step](docs/workflow-listing.svg)

Three kinds of source feed one collector. A reviewer registers an employer board, one of Greenhouse,
Lever, Ashby or Workday, with a link to the employer's own careers page as evidence. A company
account writes its own posts. Aggregator feeds (Jobicy, Remote OK, Himalayas and Arbeitnow) relay
claims made by other sites.

The collector stores every listing with its link, its dates and its workplace type. A board
registered to publish automatically, and a post from a verified company, publish at once, because
the employer's own page is the evidence. Everything else, including every aggregator feed, waits
for a reviewer. The reviewer confirms the employer, the workplace, the location, that the role is
open, and that the source may be reused. Links to the employer's page, to the workplace evidence and
to the reuse terms are required. An approval lasts 48 hours by default. The window is a setting,
and a reviewer cannot extend it.

A board that is read in full closes the roles it no longer lists. A read that fails closes nothing.
When Jobicy reports a role as closed, the listing closes. A feed that reports a role as active does
not prove that its location or terms are unchanged.

## The parts

![The application, the database, background work and the outside services](docs/architecture.svg)

The application is one Spring Boot process. It serves the pages and the JSON API from the same
origin, so a browser talks to one host. It reads and writes PostgreSQL in production and an H2 file
on a local machine, and Flyway applies the schema. Background work in the same process reads the
employer boards and the feeds, and sends mail. Mail is written to an outbox first and retried after
a failed attempt. Secrets are read from the environment only: the database and mail passwords, the
reviewer password, and the key that keeps "keep me signed in" cookies valid across restarts. The
compose template keeps the API on the loopback address behind an HTTPS proxy, and runs the
container with a read-only file system.

## Stack

| Part | Choice |
|---|---|
| Application | Java 25, Spring Boot 4.0 with Web MVC, Security, Data JPA, Session JDBC, Mail and Actuator |
| Database | PostgreSQL 17 in Docker Compose; H2 for local runs |
| Schema | Flyway migrations, shared by both databases, with one PostgreSQL-only index |
| Provider HTML | jsoup, which turns a provider's HTML into plain text in memory |
| Interface | Static HTML, CSS and JavaScript with no front-end framework; D3 draws the map |
| Scripts | Python 3 for the source screening sample and the board discovery and registration tools |
| Tests | JUnit and Spring Boot tests for the application; `node:test` for the interface; `unittest` for the Python scripts |

## What is built and what is not yet

Built: candidate and company accounts with email verification, password recovery, optional
"keep me signed in", saved jobs, application tracking, saved searches with email alerts, data export
and account deletion. Search by keyword and filters, with counts beside each option. Employer boards
for Greenhouse, Lever, Ashby and Workday, company posts with view and apply-click counts, the
Jobicy collector, the opt-in aggregator feeds, the reviewer queue, reports on listings, and company
profiles that go back to review when their name or website changes.

Not yet:

- No payments or checkout. Plans (`FREE` and `PLUS`) are assigned by a reviewer.
- No terms of service, final privacy notice or contact page.
- No external deployment, domain or mail setup has been made, and the staging run on PostgreSQL is pending.
- One reviewer identity, and no multi-factor sign-in for reviewers.
- No résumé upload, no employer search of candidates, and no applications inside JobNomi.
- No adapter for We Work Remotely.
- Employer evidence is not checked again automatically after publication; that is a separate stage.
- Each alert lists at most ten roles. Roles beyond that in the same send are not sent later.
- Source permissions for each registered board and feed, and the licensing of the reference code and
  layout assets, need review before a public launch.

## What is in this repository

| Path | Contents |
|---|---|
| `docs/` | The three diagrams on this page |
| `docs/src/` | The source script of each diagram |
| `tools/diagrams/` | The renderer and the house style that draw every diagram from its script |
| `scripts/pilot.py`, `scripts/test_pilot.py` | Sample module: the screening rules of the Python pilot for source records, with its unit tests |
| `LICENSE` | The licence |

The Python pilot was the first screening of feed records, written before the collector moved into
the application. It is kept with its tests because it states the rules in the smallest form. The
collector itself is not published here.

To run the sample tests:

```
cd scripts
python -m unittest test_pilot
```

To redraw the diagrams from their sources:

```
python tools/diagrams/render.py
python tools/diagrams/render.py --check
```

## Licence

All rights reserved. This repository is published for evaluation only; see [LICENSE](LICENSE).
