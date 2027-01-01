"""Public LFP calendar + table reconciliation; explicit dated slate required.

A single read of the official calendar reconciles the whole roster, current
points and nine cards. Only a rendered, explicitly dated and independently
matched full unstarted slate can supply context; the raw fallback remains diagnostic.
"""
from datetime import timedelta
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
from html import escape, unescape
import re
import os
from urllib.error import HTTPError, URLError
from .official_fixtures_v3 import _fetch_html
from .france_standings_crosscheck import LEAGUE, ALIASES, validate, require
from app.prospective_audit import timestamp

SOURCE = "https://ligue1.com/fr/calendar/ligue1"
CLUB = re.compile(r"/fr/club-sheet/l1_championship_club_(\d{4})_(\d+)/info")
MATCH = re.compile(r"/fr/match-sheet/(l1_championship_match_\d+)")
NEW_CLUB = re.compile(r"/fr/club/(\d+)/[a-z0-9-]+/info")
NEW_MATCH = re.compile(r"/fr/match/(\d+)/[a-z0-9-]+")
CALENDAR_TITLE = re.compile(r"Calendrier des matchs officiels (\d{4})/(\d{4}) de la Ligue 1 McDonald['’]s")


def club_path(path):
    return CLUB.fullmatch(path) or NEW_CLUB.fullmatch(path)


def match_path(path):
    return MATCH.fullmatch(path) or NEW_MATCH.fullmatch(path)


def calendar_season(html):
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    match = CALENDAR_TITLE.fullmatch(unescape(title[1]).strip()) if title else None
    if match and int(match[2]) == int(match[1]) + 1:
        return f"{match[1]}/{match[2]}"
    return None


LABEL = re.compile(r"(.+?) contre (.+?), à (\d{1,2}H(?:\d{2})?)(?: sur .+)?")
RESULT = re.compile(r"(.+?) contre (.+?), (\d+) - (\d+)")
STANDING = re.compile(r"(\d+) (.+?) (\d+) (\d+) (\d+)-(\d+)-(\d+)")


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.anchor = None

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        attrs = dict(attrs)
        href = attrs.get("href", "")
        if club_path(href) or match_path(href):
            self.anchor = (href, attrs.get("aria-label", ""), [], attrs)

    def handle_data(self, data):
        if self.anchor is not None and data.strip():
            self.anchor[2].append(data.strip())

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            self.links.append(self.anchor)
            self.anchor = None


def parse(html, local, *, rank_only=False):
    archive = validate(local["standings"])
    by_name = {}
    for tid, row in archive.items():
        for name in ALIASES.get(row["team_name"], (row["team_name"],)):
            require(name not in by_name, "ambiguous_club_alias")
            by_name[name] = tid
    parser = Links()
    parser.feed(html)
    table, cards = [], []
    seen_club_ids = set()
    for path, label, words, attrs in parser.links:
        club = club_path(path)
        modern_club = NEW_CLUB.fullmatch(path)
        modern_match = NEW_MATCH.fullmatch(path)
        if modern_club or (modern_match and not rank_only):
            require(calendar_season(html) == local["season"], "wrong_season")
        if club:
            if modern_club:
                require(club[1] not in seen_club_ids, "incomplete_or_duplicate_table")
                seen_club_ids.add(club[1])
            else:
                require(local["season"] == f"{club[1]}/{int(club[1])+1}", "wrong_season")
            row = STANDING.fullmatch(" ".join(words))
            require(row is not None, "invalid_calendar_table")
            rank, name, pts, played, wins, draws, losses = row.groups()
            require(name in by_name, "unknown_club")
            table.append(dict(team_id=by_name[name], rank=int(rank), points=int(pts),
                              played=int(played), wins=int(wins), draws=int(draws), losses=int(losses)))
        elif not rank_only:
            match = LABEL.fullmatch(label)
            result = RESULT.fullmatch(label)
            require(match is not None or result is not None, "non_prematch_or_unknown_card")
            home, away = (match or result).groups()[:2]
            require(home in by_name and away in by_name and home != away, "unknown_card_club")
            cards.append(dict(official_fixture_id=match_path(path)[1],
                              home_team_id=by_name[home], away_team_id=by_name[away],
                              source_url="https://ligue1.com"+path))
            if match:
                cards[-1]["displayed_time"]=match[3]
            else:
                # A score label is NOT a final status. Verify against the
                # finished provider archive before admitting a partial round.
                cards[-1]["displayed_score"]=[int(result[3]),int(result[4])]
            if attrs.get("data-academy-day") and attrs.get("data-academy-round"):
                cards[-1].update(displayed_day=attrs["data-academy-day"],
                                 displayed_round=attrs["data-academy-round"])
    require(len(table)==18 and {r["team_id"] for r in table}==set(archive)
            and [r["rank"] for r in table]==list(range(1,19)), "incomplete_or_duplicate_table")
    if not rank_only:
        require(len(cards)==9 and len({c["official_fixture_id"] for c in cards})==9
                and {c[k] for c in cards for k in ("home_team_id","away_team_id")}==set(archive),
                "incomplete_or_duplicate_round")
    differences = []
    for row in table:
        prior=archive[row["team_id"]]
        fields=[k for k in ("points","played","wins","draws","losses") if row[k]!=prior[k]]
        if not prior["rank_min"]<=row["rank"]<=prior["rank_max"]:
            fields.append("rank")
        if fields:
            differences.append(dict(team_id=row["team_id"], fields=fields))
    return table, cards, differences


def fetch():
    return _fetch_html(SOURCE)


def expected_public_page(html):
    title=re.search(r"<title[^>]*>(.*?)</title>",html,re.I|re.S)
    # A missing/different title or access challenge is not a rendering problem.
    return bool(title and re.search(r"ligue\s*1",title[1],re.I)
                and not re.search(r"captcha|access denied|just a moment|attention required|forbidden|accès refusé",title[1],re.I))


def normalize_rendered_links(clubs, cards, title=None):
    """Collapse identical visible presentation copies, never conflicting facts.
    The original parser still requires 18 unique clubs and nine unique matches.
    """
    distinct = {}
    total_bytes = 0
    kinds=(("club", clubs, 18),) if cards is None else (("club", clubs, 18), ("match", cards, 9))
    for kind, anchors, expected in kinds:
        if not isinstance(anchors, list) or not expected <= len(anchors) <= expected * 4:
            raise ValueError("browser_extract_unavailable")
        for html in anchors:
            if not isinstance(html, str):
                raise ValueError("browser_extract_unavailable")
            total_bytes += len(html.encode("utf-8"))
            if total_bytes > 2_000_000:
                raise ValueError("oversized_official_response")
            parser = Links()
            parser.feed(html)
            if len(parser.links) != 1:
                raise ValueError("browser_extract_unavailable")
            path, label, words, attrs = parser.links[0]
            if not (club_path if kind == "club" else match_path)(path):
                raise ValueError("browser_extract_unavailable")
            # All semantically relevant displayed fields must match. Never
            # choose between differing dates, scores, clubs or rank values.
            value = (label, tuple(words), attrs.get("data-academy-day"), attrs.get("data-academy-round"))
            if path in distinct:
                if distinct[path][0] != value:
                    raise ValueError("browser_conflicting_visible_links")
            else:
                distinct[path] = (value, html)
        pattern = club_path if kind == "club" else match_path
        if sum(bool(pattern(path)) for path in distinct) != expected:
            raise ValueError("browser_extract_unavailable")
    prefix = f"<title>{escape(title)}</title>" if isinstance(title, str) else ""
    if any(NEW_CLUB.fullmatch(path) or NEW_MATCH.fullmatch(path) for path in distinct):
        if calendar_season(prefix) is None:
            raise ValueError("wrong_season")
    return prefix + "".join(html for _, html in distinct.values())


def render_public_calendar():
    """One bounded ordinary render of the public, unauthenticated page.

    Use the runner's installed Chrome, no new browser download, no cookie
    consent or challenge interaction. Do not pass service tokens to Chrome.
    Extract only visible, public club/match links from the main content.
    """
    stage="import"
    try:
        from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout
        stage="driver"
        with sync_playwright() as pw:
            env={k:os.environ[k] for k in ("PATH","HOME","TMPDIR","LANG","LC_ALL","XDG_RUNTIME_DIR") if k in os.environ}
            stage="launch"
            browser=pw.chromium.launch(channel="chrome",headless=True,chromium_sandbox=True,timeout=10000,env=env)
            try:
                stage="navigation"
                page=browser.new_page(locale="fr-FR",timezone_id="Europe/Paris",accept_downloads=False)
                response=page.goto(SOURCE,wait_until="domcontentloaded",timeout=12000)
                if response is None or response.status!=200 or page.url!=SOURCE:
                    raise ValueError("browser_response_unavailable")
                if not re.search(r"ligue\s*1",page.title(),re.I):
                    raise ValueError("browser_unexpected_page")
                clubs='main a[href^="/fr/club-sheet/l1_championship_club_"]:visible, main a[href^="/fr/club/"][href$="/info"]:visible'
                cards='main a[href^="/fr/match-sheet/l1_championship_match_"]:visible, main a[href^="/fr/match/"]:visible'
                stage="visible_content"
                try:
                    page.wait_for_function(
                    """() => {
                        const visible = e => {
                            const style=window.getComputedStyle(e);
                            return style.visibility === "visible" &&
                                   style.display !== "none" &&
                                   e.getClientRects().length > 0 &&
                                   e.getBoundingClientRect().width > 0 &&
                                   e.getBoundingClientRect().height > 0;
                        };
                        const links = selector => new Set([...document.querySelectorAll(selector)].filter(visible).map(e => e.getAttribute('href')));
                        return links('main a[href^="/fr/club-sheet/l1_championship_club_"], main a[href^="/fr/club/"][href$="/info"]').size === 18 &&
                               links('main a[href^="/fr/match-sheet/l1_championship_match_"], main a[href^="/fr/match/"]').size === 9;
                    }""",
                        timeout=15000)
                except BrowserTimeout:
                    # The same public page may expose a complete table but an
                    # incomplete matchweek. Extract only that table; no retry
                    # or additional browser request and no calendar proof.
                    if page.url!=SOURCE:
                        raise ValueError("browser_response_unavailable")
                    club_anchors=page.locator(clubs).evaluate_all("(els) => els.map(e => e.outerHTML)")
                    try:
                        return normalize_rendered_links(club_anchors,None,title=page.title())
                    except ValueError:
                        raise ValueError("browser_visible_content_timeout") from None
                if page.url!=SOURCE:
                    raise ValueError("browser_response_unavailable")
                stage="extract"
                club_anchors=page.locator(clubs).evaluate_all("(els) => els.map(e => e.outerHTML)")
                card_anchors=page.locator(cards).evaluate_all("""(els) => els.map(e => {
                    // Date heading is the preceding nonempty sibling of the
                    // card group, not a global day or a guessed calendar day.
                    const group=e.parentElement?.parentElement;
                    let previous=group?.previousElementSibling;
                    while (previous && !previous.innerText.trim())
                        previous=previous.previousElementSibling;
                    const day=previous?.innerText.trim() || "";
                    const rounds=document.querySelectorAll('main button[aria-label="Sélectionner une journée"]');
                    const round=rounds.length===1 ? rounds[0].innerText.trim() : "";
                    const copy=e.cloneNode(true);
                    if (day && round) {
                        copy.setAttribute("data-academy-day",day);
                        copy.setAttribute("data-academy-round",round);
                    }
                    return copy.outerHTML;
                })""")
                try:
                    return normalize_rendered_links(club_anchors, card_anchors,title=page.title())
                except ValueError:
                    # Do not let conflicting fixture cards suppress a wholly
                    # consistent table. There is still no calendar proof.
                    return normalize_rendered_links(club_anchors,None,title=page.title())
            finally:
                browser.close()
    except ValueError:
        raise
    except Exception as exc:
        # Emit a bounded diagnostic, never an exception message or URL.
        # Driver startup, launch, navigation and hydration failures need
        # different repairs. An unavailable renderer never certifies a slate.
        reason = {
            "import":"browser_driver_missing",
            "driver":"browser_driver_unavailable",
            "launch":"browser_launch_unavailable",
            "navigation":"browser_navigation_unavailable",
            "visible_content":"browser_visible_content_unavailable",
            "extract":"browser_extract_unavailable",
        }.get(stage,"browser_render_unavailable")
        if stage=="launch":
            # Classify only fixed indicators. Never expose the launch command,
            # local paths, stderr or arbitrary error text in the report.
            detail=str(exc).lower()
            if isinstance(exc,BrowserTimeout):
                reason="browser_launch_timeout"
            elif "no usable sandbox" in detail or "failed to move to new namespace" in detail:
                reason="browser_sandbox_unavailable"
            elif "executable doesn't exist" in detail or ("chromium distribution" in detail and "not found" in detail):
                reason="browser_executable_missing"
        if stage in ("navigation","visible_content") and isinstance(exc,BrowserTimeout):
            reason = "browser_navigation_timeout" if stage=="navigation" else "browser_visible_content_timeout"
        raise ValueError(reason) from None



# Near kickoff, obtain fresh official evidence instead of reusing a daily slate.
PREMATCH_RECHECK_HOURS = 2
PREMATCH_FAILURE_RETRY_MINUTES = 60

FAILURE_CACHE_POLICY = "lfp_daily_failure_v1"
FAILURE_CACHE_STAGES = frozenset({"fetch","parse","render","rendered_parse"})
FAILURE_CACHE_REASONS=frozenset({"http_error","network_or_timeout","invalid_input_or_format",
    "incomplete_or_duplicate_table","incomplete_or_duplicate_round","unexpected_official_response",
    "browser_response_unavailable","browser_unexpected_page","browser_render_unavailable",
    "browser_driver_missing","browser_driver_unavailable","browser_launch_unavailable",
    "browser_launch_timeout","browser_sandbox_unavailable","browser_executable_missing",
    "browser_navigation_unavailable","browser_visible_content_unavailable","browser_extract_unavailable",
    "browser_navigation_timeout","browser_visible_content_timeout","browser_conflicting_visible_links"})


def failure_attempt(previous, now, season, rows):
    """One regular failed collection per Paris day, plus one pre-match attempt
    per structurally eligible fixture in the final hour. A cached failure never supplies admission evidence.
    """
    day=now.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()
    near=set()
    for row in rows:
        try:
            ident=row["research_identity"]
            kick=timestamp(row["kickoff_datetime_utc"])
            mid=row["match_id"]
            if (ident.get("season")==season and isinstance(mid,str) and mid and
                    row.get("structural_admission") is True and not row.get("fixture_hold")
                    and not row.get("negative_top_evidence") and not row.get("history_refresh_required")
                    and kick and timedelta(minutes=10)<kick-now<=timedelta(minutes=PREMATCH_FAILURE_RETRY_MINUTES)):
                near.add(mid)
        except (KeyError,TypeError,AttributeError,ValueError):
            continue
    old=(previous or {}).get("france_official_calendar") if isinstance(previous,dict) else None
    prior=old.get("failure_attempt") if isinstance(old,dict) else None
    if isinstance(prior,dict):
        try:
            observed=timestamp(prior.get("observed_at"))
            ids=prior.get("prematch_match_ids")
            if (old.get("status")=="unavailable" and old.get("admission_use") is False
                    and old.get("source")==SOURCE and old.get("failure_stage") in FAILURE_CACHE_STAGES
                    and prior.get("policy")==FAILURE_CACHE_POLICY and prior.get("day")==day
                    and prior.get("season")==season and observed and observed<=now
                    and observed.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()==day
                    and isinstance(ids,list) and all(isinstance(v,str) and v for v in ids)
                    and len(ids)==len(set(ids)) and len(ids)<=100):
                if not near-set(ids):
                    return dict(policy=FAILURE_CACHE_POLICY,day=day,season=season,
                                observed_at=observed.isoformat(),prematch_match_ids=sorted(ids)),True
                near.update(ids)
        except (TypeError,ValueError,AttributeError):
            pass
    return dict(policy=FAILURE_CACHE_POLICY,day=day,season=season,
                observed_at=now.isoformat(),prematch_match_ids=sorted(near)),False



def reuse_verified_slate(checkpoint, previous, local, stamp, now, scan_matches, registry):
    """Reuse the original observation within its 24-hour validity, only if
    fresh archive standings and every current provider fixture still agree."""
    try:
        if not checkpoint or registry is None:
            return None
        prior_diag=(previous or {}).get("france_official_calendar") or {}
        if prior_diag.get("status")=="table_disagrees":
            return None
        old=checkpoint["snapshot"]
        original_stamp=timestamp(old["as_of"])
        observed=timestamp(checkpoint["observed_at"])
        starts=[timestamp(f["kickoff_datetime_utc"]) for f in old["fixtures"]]
        if (not original_stamp or not observed or not all(starts)
                or not original_stamp<=stamp<=now
                or now-original_stamp>timedelta(hours=24)
                or observed.date()!=now.date()
                or min(starts)<=now+timedelta(hours=PREMATCH_RECHECK_HOURS)
                or old["season"]!=local["season"]):
            return None
        current=validate(local["standings"])
        table=old["standings"]
        if (len(table)!=len(current) or {v["team_id"] for v in table}!=set(current)
                or any(any(v[k]!=current[v["team_id"]][k]
                           for k in ("points","played","wins","draws","losses"))
                       or not current[v["team_id"]]["rank_min"]<=v["rank"]<=current[v["team_id"]]["rank_max"]
                       for v in table)):
            return None
        from .france_slate_v3 import assemble
        candidate,why=assemble(table,old["fixtures"],local,original_stamp,now,scan_matches,registry)
        if why!="verified" or candidate!=old:
            return None
        return candidate
    except (ValueError,TypeError,KeyError,AttributeError):
        return None


def rank_only_checkpoint(report, rows, local, stamp, now, registry, *, html=None, previous=None):
    """Reuse a complete official table without certifying a matchweek.

    The same-source observation must reconcile all 18 clubs to the current
    completed-match archive. Only candidates with an independently verified
    exact official fixture can use this narrower rank-only evidence.
    """
    from .context_v3 import verified_fixture
    from .france_rank_evidence_v3 import freeze
    try:
        if registry is None:
            return False
        if html is not None:
            table,_,diff=parse(html,local,rank_only=True)
            if diff:
                return False
            observed=now
        else:
            prior=(previous or {}).get("france_rank_only_checkpoint")
            if not isinstance(prior,dict) or prior.get("source")!=SOURCE or prior.get("season")!=local["season"]:
                return False
            observed=timestamp(prior.get("observed_at"))
            if (not observed or not stamp<=observed<=now or observed.date()!=now.date()
                    or timestamp(prior.get("archive_as_of"))!=stamp or now-stamp>timedelta(hours=24)):
                return False
            table=prior["standings"]
        current=validate(local["standings"])
        if (len(table)!=18 or len({v["team_id"] for v in table})!=18
                or {v["team_id"] for v in table}!=set(current)
                or [v["rank"] for v in table]!=list(range(1,19))
                or any(any(type(v[k]) is not int or v[k]!=current[v["team_id"]][k]
                           for k in ("points","played","wins","draws","losses"))
                       or not current[v["team_id"]]["rank_min"]<=v["rank"]<=current[v["team_id"]]["rank_max"]
                       for v in table)):
            return False
        report["france_rank_only_checkpoint"]=dict(source=SOURCE,season=local["season"],
            archive_as_of=stamp.isoformat(),observed_at=observed.isoformat(),standings=table)
        count=0
        for row in rows:
            ident=row["research_identity"]
            if ident.get("season")!=local["season"]:
                continue
            hits=[c for c in registry.get("fixture_checks",[]) if c.get("match_id")==row.get("match_id")]
            if len(hits)!=1 or not verified_fixture(row,hits[0],now):
                continue
            evidence=freeze(row,table,local,stamp,observed)
            if evidence:
                row["france_opponent_rank_evidence"]=evidence
                count+=1
        report["france_rank_only_research"]=dict(source=SOURCE,scope="opponent_rank_only",official_calendar_verified=False,
            stake_verified=False,observed_at=observed.isoformat(),verified_rows=count,cache_hit=html is None)
        return True
    except (ValueError,TypeError,KeyError,AttributeError):
        return False


def enrich(report, now, fetch_html=fetch, render_html=None, *, scan_matches=None, registry=None, archive=None, previous=None):
    rows=[r for r in report.get("rows",[]) if (r.get("research_identity") or {}).get("league_id")==LEAGUE]
    from .france_partial_slate_v3 import retained_checkpoint
    checkpoint=retained_checkpoint(previous,now)
    if checkpoint:
        report["france_full_slate_evidence"]=checkpoint
    if report.get("status")!="fresh" or not rows:
        return report
    diag=dict(status="unavailable", source=SOURCE, admission_use=False,
              observed_at=now.isoformat(), source_updated_at=None, kickoff_verified=False)
    report["france_official_calendar"]=diag
    stage="archive"
    attempt=None
    try:
        current=report["current_standings"]
        stamp=timestamp(current["as_of"])
        require(stamp and stamp<=now and now-stamp<=timedelta(hours=24),"stale_archive")
        local=current["leagues"][LEAGUE]
        from .france_stake_rules_v3 import approved_rules
        rules=approved_rules(LEAGUE,local["season"],1,now)
        if rules:
            diag["approved_rules"]=rules
        stage="cache"
        cached=reuse_verified_slate(checkpoint,previous,local,stamp,now,scan_matches,registry)
        if cached:
            diag.update(status="table_agrees",collection_mode="verified_daily_cache",
                        cache_hit=True,source_observed_at=checkpoint["observed_at"],
                        slate_status="verified_cached_full_slate",matching_clubs=18,differences=[],
                        official_cards=9,kickoff_verified=True,admission_use=True,matched_fixtures=9)
            registry.setdefault("snapshots",[]).append(cached)
            # Preserve the rank-only proof when its exact archive timestamp
            # still matches. Never re-date the official observation.
            original_stamp=timestamp(cached["as_of"])
            observed=timestamp(checkpoint["observed_at"])
            if stamp==original_stamp:
                from .france_rank_evidence_v3 import freeze
                for row in rows:
                    ident=row["research_identity"]
                    if ident.get("season")==cached["season"] and any(
                            f["match_id"]==row.get("match_id") and all(f[k]==ident.get(k) for k in ("home_team_id","away_team_id"))
                            for f in cached["fixtures"]):
                        evidence=freeze(row,cached["standings"],local,original_stamp,observed)
                        if evidence:
                            row["france_opponent_rank_evidence"]=evidence
            # The standard context verifier independently checks freshness.
            return report
        attempt,skip=failure_attempt(previous,now,local["season"],rows)
        if skip:
            # Keep the original failure timestamp and safe enumerated reason;
            # do not publish a new source observation or retry the renderer.
            prior=previous["france_official_calendar"]
            diag.update(collection_mode="failed_daily_cache",cache_hit=True,
                        source_observed_at=attempt["observed_at"],failure_attempt=attempt,
                        failure_stage=prior["failure_stage"],reason="daily_failure_attempt_consumed")
            # Only copy fixed known enum values, never arbitrary previous text.
            for key in ("reason","previous_failure_reason"):
                value=prior.get(key)
                if isinstance(value,str) and value in FAILURE_CACHE_REASONS:
                    diag["previous_failure_reason"]=value
                    break
            rank_only_checkpoint(report,rows,local,stamp,now,registry,previous=previous)
            return report
        stage="fetch"
        html=fetch_html()
        stage="parse"
        try:
            table, cards, differences=parse(html, local)
            # The current public routes can appear in raw HTML without the
            # date headings. Obtain one ordinary render if configured, but
            # do not render on a genuine table disagreement.
            if (not differences and (render_html is not None or os.environ.get("ACADEMY_LFP_RENDERED")=="1")
                    and any(c["official_fixture_id"].isdigit() and
                            not (c.get("displayed_day") and c.get("displayed_round")) for c in cards)):
                raise ValueError("incomplete_or_duplicate_round")
        except ValueError as exc:
            if (str(exc) not in ("incomplete_or_duplicate_table","incomplete_or_duplicate_round")
                    or not expected_public_page(html)):
                raise
            if render_html is None and os.environ.get("ACADEMY_LFP_RENDERED")=="1":
                render_html=render_public_calendar
            if render_html is None:
                rank_only_checkpoint(report,rows,local,stamp,now,registry,html=html)
                raise
            diag["raw_parse_reason"]=str(exc)
            diag["collection_mode"]="rendered_public_page"
            stage="render"
            try:
                rendered=render_html()
            except (ValueError,URLError,OSError,TimeoutError):
                rank_only_checkpoint(report,rows,local,stamp,now,registry,html=html)
                raise
            stage="rendered_parse"
            try:
                table, cards, differences=parse(rendered,local)
            except ValueError:
                rank_only_checkpoint(report,rows,local,stamp,now,registry,html=rendered)
                raise
        else:
            diag["collection_mode"]="raw_html"
        stage="diagnostic"
        diag.update(status="table_disagrees" if differences else "table_agrees",
                    matching_clubs=18-len(differences), differences=differences,
                    official_cards=len(cards))
        if differences:
            return report
        if diag["collection_mode"]=="rendered_public_page" and registry is not None:
            from .france_slate_v3 import assemble
            if any("displayed_score" in c for c in cards):
                from .france_partial_slate_v3 import assemble_partial
                snapshot,why=assemble_partial(table,cards,local,stamp,now,scan_matches,registry,archive,checkpoint)
            else:
                snapshot,why=assemble(table,cards,local,stamp,now,scan_matches,registry)
                if not snapshot and why in ('missing_or_invalid_card_date','provider_identity_or_time_mismatch'):
                    from .france_reviewed_round import reconcile_rendered_clock
                    resolved=reconcile_rendered_clock(cards,local['season'],now)
                    if resolved:
                        normalized,clock_evidence=resolved
                        snapshot,why=assemble(table,normalized,local,stamp,now,scan_matches,registry)
                        if snapshot:
                            diag['reviewed_clock_reconciliation']=clock_evidence
                if snapshot:
                    report["france_full_slate_evidence"]={"schema":"lfp-full-slate-v1","observed_at":now.isoformat(),"snapshot":snapshot}
            diag["slate_status"]=why
            if snapshot:
                diag.update(kickoff_verified=True,admission_use=True,matched_fixtures=len(snapshot["fixtures"]))
                registry.setdefault("snapshots",[]).append(snapshot)
        by_id={r["team_id"]:r for r in table}
        for row in rows:
            ident=row["research_identity"]
            if ident.get("season")!=local["season"] or row.get("side") not in ("home","away"):
                continue
            hits=[c for c in cards if all(c[k]==ident.get(k) for k in ("home_team_id","away_team_id"))]
            if len(hits)!=1 or "displayed_score" in hits[0]:
                continue
            from .france_rank_evidence_v3 import freeze
            evidence=freeze(row,table,local,stamp,now)
            if evidence:
                row["france_opponent_rank_evidence"]=evidence
            target=by_id[ident[row["side"]+"_team_id"]]
            nearby={r["team_id"] for r in table if r["team_id"]!=target["team_id"] and
                    abs(r["points"]-target["points"])<=3}
            row["france_calendar_diagnostic"]=dict(admission_use=diag["admission_use"],kickoff_verified=diag["kickoff_verified"],
                source=SOURCE, target_rank=target["rank"], target_points=target["points"],
                target_card=hits[0], nearby_clubs=[r for r in table if r["team_id"] in nearby],
                nearby_cards=[c for c in cards if nearby.intersection((c["home_team_id"],c["away_team_id"]))])
    except HTTPError as exc:
        diag.update(failure_stage=stage, reason="http_error", http_status=exc.code)
    except (URLError, OSError, TimeoutError):
        diag.update(failure_stage=stage, reason="network_or_timeout")
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        # Publish only known machine-readable reasons, never remote HTML,
        # response headers or raw exception strings.
        reasons={"stale_archive","ambiguous_club_alias","wrong_season","invalid_calendar_table",
                 "unknown_club","non_prematch_or_unknown_card","unknown_card_club",
                 "incomplete_or_duplicate_table","incomplete_or_duplicate_round",
                 "unexpected_official_response","oversized_official_response","incomplete_table",
                 "duplicate_club","invalid_stat","invalid_wdl","invalid_goal_difference",
                 "invalid_points","inconsistent_table_totals","non_integer_stat",
                 "browser_response_unavailable","browser_unexpected_page","browser_render_unavailable",
                 "browser_driver_missing","browser_driver_unavailable","browser_launch_unavailable",
                 "browser_launch_timeout","browser_sandbox_unavailable","browser_executable_missing",
                 "browser_navigation_unavailable","browser_visible_content_unavailable","browser_extract_unavailable",
                 "browser_navigation_timeout","browser_visible_content_timeout","browser_conflicting_visible_links"}
        reason=str(exc) if isinstance(exc,ValueError) and str(exc) in reasons else "invalid_input_or_format"
        diag.update(failure_stage=stage, reason=reason)
    if attempt is not None and diag.get("status")=="unavailable" and stage in FAILURE_CACHE_STAGES:
        diag["failure_attempt"]=attempt
    return report

