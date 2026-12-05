import json

from langchain_core.messages import AIMessageChunk

from deadbot import composition, finish, listening
from deadbot.data import CanonicalStore
from deadbot.plan_stream import PlanStreamer
from deadbot.sqlite_store import SqliteCanonicalStore

CORNELL = "gd-1977-05-08"
CORNELL_TAPE = "gd1977-05-08.148737.SBD.Betty.Anon.Noel.t-flac2448"
CORNELL_SPOTIFY = "https://open.spotify.com/album/3T9UKU0jMIyrRD0PtKXqPJ"
TERRAPIN = "gd-1977-06-09-terrapin-station-2-10"


def _hero_plan(**hero):
    return finish.FinishPlan.model_validate(
        {
            "lead": "Cornell earns it.",
            "groups": [
                {
                    "presentation": "collection",
                    "items": [
                        {"type": "listening_hero", **hero},
                        {"type": "pull_quote", "text": "The case is that the [second set](https://example.com/x) never lets go."},  # a retired type
                    ],
                }
            ],
        }
    )


def test_listening_hero_hydrates_a_show_with_its_release_cover_and_the_whole_night_queue():
    store = CanonicalStore()
    payload = store.show_context(store.resolve_show("1977-05-08"))
    grounded = finish.grounded_context([payload])
    assert CORNELL_SPOTIFY in grounded.urls
    plan = _hero_plan(
        show_id=CORNELL,
        line="Betty Board soundboard",
        link={"url": CORNELL_SPOTIFY, "label": "Official 2017 release on Spotify"},
    )
    blocks, _ = finish.resolve_items(plan.groups[0].items, grounded, [payload], store)
    hero, quote = blocks
    assert hero.type == "listening_hero"
    # Identity comes from the library: the venue and date name the show.
    assert hero.venue_name == "Barton Hall, Cornell University" and hero.location == "Ithaca, NY" and hero.show_date == "1977-05-08"
    # The show maps to the single-show release, not the box set that also holds it.
    assert hero.release_id == "release-cornell-1977-05-08"
    assert hero.image_url == "https://coverartarchive.org/release/3e4aecfb-bfcc-49fb-abf6-7afae378c3a0/front-500"
    assert hero.image_alt and "Cornell 5/8/77" in hero.image_alt and "May 8, 1977" in hero.image_alt
    # The queue is one tape in show order; Play starts it from the top.
    assert hero.recording_identifier == CORNELL_TAPE
    assert all(CORNELL_TAPE in track.audio_url for track in hero.queue)
    assert hero.queue[0].set_label == "Set 1"
    assert hero.line == "Betty Board soundboard"
    assert hero.link and hero.link.url == CORNELL_SPOTIFY
    assert hero.play_url is None, "a playable queue plays in-page"
    # An item of a type the page no longer has keeps its words as prose, without the ungrounded link.
    assert quote.type == "editorial" and quote.paragraphs == ["The case is that the second set never lets go."]


def test_listening_hero_drops_an_ungrounded_link_and_an_ungrounded_show():
    store = CanonicalStore()
    payload = store.show_context(store.resolve_show("1977-05-08"))
    grounded = finish.grounded_context([payload])
    plan = _hero_plan(show_id=CORNELL, link={"url": "https://example.com/not-returned", "label": "Elsewhere"})
    blocks, _ = finish.resolve_items(plan.groups[0].items[:1], grounded, [payload], store)
    # The ungrounded link is gone; the night's own record is on the player.
    assert blocks[0].link is None
    assert blocks[0].record and blocks[0].record.spotify_url == CORNELL_SPOTIFY
    plan = _hero_plan(show_id="gd-1972-08-27")
    blocks, _ = finish.resolve_items(plan.groups[0].items[:1], grounded, [payload], store)
    assert blocks == []


def test_a_show_player_stars_the_songs_the_model_names_in_its_whole_setlist():
    store = CanonicalStore()
    payload = store.show_context(store.resolve_show("1977-05-08"))
    grounded = finish.grounded_context([payload])
    hero_tracks = listening.playable_show_tracks(CORNELL, store)[0]
    by_title = {track.title: track for track in hero_tracks}
    fire, scarlet = by_title["Fire On The Mountain"], by_title["Scarlet Begonias"]
    other_show = next(row["performance_id"] for row in store.filtered_rows("performances", show_id="gd-1977-05-09"))
    page = {"answer": "Cornell earns it.", "sections": [{"items": [{
        "type": "show", "show_id": CORNELL, "player": True, "note": "The second set never lets go.",
        "stars": [fire.performance_id, scarlet.performance_id, other_show],
    }]}]}
    plan = finish.FinishPlan.model_validate(page)
    blocks, _ = finish.resolve_items(plan.groups[0].items, grounded, [payload], store)
    hero = blocks[0]
    assert hero.type == "listening_hero" and hero.line == "The second set never lets go."
    # The night's record is a line in the player: the library's title, date, share of the night and Spotify.
    record = hero.record
    assert record and record.release_id == "release-cornell-1977-05-08" and record.title == "Cornell 5/8/77"
    assert record.release_date == "2017-05-05" and record.whole_night and record.spotify_url == CORNELL_SPOTIFY
    # The night's whole setlist rides along, from the library, on the player's own tape, with the named songs
    # starred; a song from another night is left out.
    assert [section.label for section in hero.sets] == ["Set 1", "Set 2", "Encore"]
    songs = [song for section in hero.sets for song in section.songs]
    assert {song.performance_id for song in songs if song.highlighted} == {fire.performance_id, scarlet.performance_id}
    queued = {track.performance_id: track.audio_url for track in hero.queue}
    assert all(song.audio_url == queued.get(song.performance_id) for song in songs)
    assert next(song for song in songs if song.performance_id == scarlet.performance_id).segue_into_next


def test_an_older_plan_still_makes_the_player_and_its_moments_become_stars():
    store = CanonicalStore()
    payload = store.show_context(store.resolve_show("1977-05-08"))
    grounded = finish.grounded_context([payload])
    fire = next(track for track in listening.playable_show_tracks(CORNELL, store)[0] if track.title == "Fire On The Mountain")
    page = {"answer": "Cornell.", "sections": [{"items": [{"type": "show", "show_id": CORNELL, "play": "Set 2", "moments": {fire.performance_id: "The climb."}}]}]}
    blocks, _ = finish.resolve_items(finish.FinishPlan.model_validate(page).groups[0].items, grounded, [payload], store)
    assert blocks[0].type == "listening_hero"
    assert [song.performance_id for section in blocks[0].sets for song in section.songs if song.highlighted] == [fire.performance_id]


def test_listening_hero_for_a_record_shows_its_cover_and_plays_it_on_spotify():
    store = CanonicalStore()
    release = store.resolve_release("release-cornell-1977-05-08")
    payload = {"release": release}
    plan = _hero_plan(release_id="release-cornell-1977-05-08")
    blocks, _ = finish.resolve_items(plan.groups[0].items[:1], finish.grounded_context([payload]), [payload], store)
    hero = blocks[0]
    assert hero.show_id is None and hero.release_title == "Cornell 5/8/77" and hero.release_date == "2017-05-05"
    assert hero.image_url and hero.image_url.startswith("https://coverartarchive.org/release/")
    assert hero.queue == [] and hero.play_url == CORNELL_SPOTIFY


def test_a_show_without_a_release_cover_falls_back_to_the_tape_image(built_sqlite, tmp_path):
    store = SqliteCanonicalStore(built_sqlite, response_cache_path=tmp_path / "cache.sqlite")
    tracks, tape = listening.playable_show_tracks("gd-1977-06-09", store)
    assert tape and tracks
    hero = listening.listening_hero(store, show_id="gd-1977-06-09", release_id=None)
    assert hero is not None and hero.venue_name == "Winterland"
    if not (hero.image_url or "").startswith("https://coverartarchive.org/"):
        assert hero.image_url == listening.archive_thumbnail(tape)
    # The SQLite store and the CSV store agree on the tape and its order.
    csv_tracks, csv_tape = listening.playable_show_tracks("gd-1977-06-09", CanonicalStore())
    assert csv_tape == tape and [track.audio_url for track in csv_tracks] == [track.audio_url for track in tracks]


def test_the_streamer_and_the_plan_read_the_same_hero_and_keep_a_retired_items_words():
    store = CanonicalStore()
    payload = store.show_context(store.resolve_show("1977-05-08"))
    grounded = finish.grounded_context([payload])
    raw = {
        "lead": "Cornell earns it.",
        "groups": [
            {
                "presentation": "collection",
                "items": [
                    {"type": "listening_hero", "show_id": CORNELL},
                    {"type": "pull_quote", "text": "The second set never lets go."},
                ],
            }
        ],
    }
    plan = finish.FinishPlan.model_validate(raw)
    delivered, _, _ = finish.resolve_groups(plan, grounded, [payload], store)

    streamer = PlanStreamer(lambda items: finish.resolve_items(items, grounded, [payload], store)[0], grounded.urls)
    events = streamer.feed(
        AIMessageChunk(
            content="",
            tool_call_chunks=[{"name": finish.FINISH_TOOL_NAME, "args": json.dumps(raw), "id": "f1", "index": 0, "type": "tool_call_chunk"}],
        )
    )
    streamed = [event.payload["block"] for event in events if event.type == "block"]
    assert [block["type"] for block in streamed] == ["listening_hero", "editorial"]
    assert streamed[1]["paragraphs"] == ["The second set never lets go."]
    assert streamed == [block.model_dump(mode="json") for block in delivered]
