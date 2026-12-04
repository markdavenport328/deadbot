import { describe, expect, it } from "vitest";
import type { ExperienceBlock } from "../types";
import type { RenderGroup } from "../core/page-draft";
import { foldIntoNights } from "./fold-nights";

const SHOW = "gd-1970-05-02";
const RELEASE = "release-dicks-picks-volume-8-1970-05-02";

const track = (id: string, title: string) => ({ performance_id: id, title, audio_url: `https://archive.org/download/x/${id}.mp3`, duration_seconds: 600 });

const hero = {
  type: "listening_hero",
  show_id: SHOW,
  venue_name: "West Gym, Harpur College",
  show_date: "1970-05-02",
  queue: [track("dew", "Morning Dew"), track("viola", "Viola Lee Blues")],
  start_index: 0,
  moments: [{ performance_id: "dew", title: "Morning Dew", note: "Opens the last set.", queue_index: 0, duration_seconds: 771 }],
  sets: [],
  line: null,
  record: { release_id: RELEASE, title: "Dick’s Picks, Volume 8", release_date: "1997-06-14", night_songs: 23, whole_night: true, spotify_url: null }
} as unknown as ExperienceBlock;

const row = (performance_id: string, show_id: string, song_title: string, note: string) => ({
  performance_id, show_id, show_date: "1970-05-02", venue_name: "West Gym", song_title, note, length_seconds: 1017, judgments: []
});

const sameNightList = {
  type: "song_versions",
  title: "The finale",
  criteria: [],
  song: { song_id: "song-viola-lee-blues", title: "Viola Lee Blues" },
  rows: [row("dew", SHOW, "Morning Dew", "Searching."), row("viola", SHOW, "Viola Lee Blues", "A 17-minute charge.")]
} as unknown as ExperienceBlock;

const otherNights = {
  ...(sameNightList as object),
  rows: [row("viola", SHOW, "Viola Lee Blues", "Harpur."), row("viola-69", "gd-1969-02-27", "Viola Lee Blues", "Fillmore West.")]
} as unknown as ExperienceBlock;

const albumCard = { type: "album_unit", release_id: RELEASE, title: "Dick’s Picks, Volume 8", note: "The 1997 release preserves the night." } as unknown as ExperienceBlock;
const sameNightShow = { type: "show_unit", show_id: SHOW, title: null, note: "For the night’s other big arc, open the third set." } as unknown as ExperienceBlock;
const otherShow = { type: "show_unit", show_id: "gd-1977-06-09", title: null, note: "A Spring ’77 counterpoint." } as unknown as ExperienceBlock;
const otherAlbum = { type: "album_unit", release_id: "release-workingmans-dead", title: "Workingman’s Dead", note: "The studio record." } as unknown as ExperienceBlock;

const group = (title: string | null, blocks: ExperienceBlock[], lead: string | null = null): RenderGroup => ({ title, lead, presentation: "collection", criteria: [], blocks });

describe("one card per night", () => {
  it("folds the night's own album card, show card and a list of its songs into the player", () => {
    const groups = foldIntoNights([group("Hear the night", [hero, sameNightList, sameNightShow]), group("The official document", [albumCard])]);
    expect(groups.map((entry) => entry.title)).toEqual(["Hear the night"]);
    const player = groups[0].blocks[0] as Extract<ExperienceBlock, { type: "listening_hero" }>;
    expect(groups[0].blocks).toHaveLength(1);
    // The show card's words become the player's line; the list's new song joins the moments, on the player's tape.
    expect(player.line).toBe("For the night’s other big arc, open the third set.");
    expect(player.moments?.map((moment) => [moment.title, moment.note, moment.queue_index])).toEqual([
      ["Morning Dew", "Opens the last set.", 0],
      ["Viola Lee Blues", "A 17-minute charge.", 1]
    ]);
  });

  it("leaves cards about other nights and other records, and keeps a section's words", () => {
    const groups = foldIntoNights([group(null, [hero]), group("Compare", [otherNights, otherAlbum, otherShow]), group("The record", [albumCard], "Why the 1997 release matters.")]);
    expect(groups[1].blocks).toEqual([otherNights, otherAlbum, otherShow]);
    expect(groups[2]).toMatchObject({ title: "The record", lead: "Why the 1997 release matters.", blocks: [] });
  });

  it("changes nothing on a page without a night's player", () => {
    const groups = [group("Records", [albumCard, sameNightList])];
    expect(foldIntoNights(groups)).toBe(groups);
  });
});
