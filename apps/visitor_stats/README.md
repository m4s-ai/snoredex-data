<!-- doc: role=visitor totals: what is counted, server setup, start and stop (#1762); stage=task -->

# Visitor totals

The published site can count visits as totals: how often each page, card and function is used, and
which other website a visit came from. It recognises nobody. The count is **off** until both
addresses in [`scripts/counter.py`](../../scripts/counter.py) are set. The reasons and the legal
background are in [issue 1762](https://github.com/m4s-ai/snoredex-data/issues/1762).

## What is counted

| Counted | Sent by the browser |
|---|---|
| A page view of the homepage, a card page or a language page | its path, without search and filters |
| An entry: a visit that does not come from this site | `entry`, and the host name of the other website |
| A function, once per page load | `search`, `filter`, `row-details` or `view-` with the view's name |

A reload and going back are not counted. A reader who switches the count off in the footer, or whose
browser sends Global Privacy Control, is not counted. The wanted list is not counted.

Entries are not visitors: the same person coming twice counts twice, and nothing can tell.

## How the server stays blind

Two containers run on the owner's server:

- **The door** ([`Caddyfile`](Caddyfile)) is the only public part. It accepts count requests from the
  site, answers bots without counting them, and replaces the visitor's IP address and browser line
  with fixed values. It writes no access log.
- **GoatCounter** stores totals per hour and day in an SQLite file. [`settings.sql`](settings.sql)
  switches off sessions, single page views, browser, country, language and screen size, and deletes
  totals after 760 days.

A reverse proxy or tunnel in front of the door sees IP addresses. Switch its access log off for this
host name, or keep the address out of the log.

## Set up the server

Docker with Compose is needed. From this folder:

1. Copy `env.example` to `.env` and fill it in. Create the data folder and give it to user 1000.
2. Create the database and the login; the command asks for a passphrase:

   ```console
   docker compose run --rm goatcounter db create site -createdb -vhost stats.example.org -user.email YOUR_EMAIL
   ```

3. Apply the settings, then start both containers:

   ```console
   docker compose run --rm goatcounter db query "$(cat settings.sql)"
   docker compose up -d
   ```

4. Let the public host name point to `COUNT_BIND`, never to `DASHBOARD_BIND`.
5. Open the dashboard in the home network. Under Settings, "Data collection" must show only
   "Referrer" as switched on.

## Start and stop the count

Start only when the server runs and the privacy notice is online:

1. Set `COUNTER_URL` and `PRIVACY_URL` in `scripts/counter.py` in one pull request. The footer
   changes with them; a build with only one of the two fails.
2. After the merge, run `Publish site`.

To stop, empty both values and publish again.

## Check

After a change to this folder, run the check against the real programs. It sends page views, bots and
foreign requests through the door and then searches the database and the logs for the visitor's
address and browser:

```console
python apps/visitor_stats/test_stack.py --goatcounter path/to/goatcounter --caddy path/to/caddy
```

`tests/test_publish_assets.py` covers the switch and `tests/test_site.py` what the browser sends.
