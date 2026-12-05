// One card per night. When a show's player is on the page, a card that only
// repeats that night folds into the player instead of standing as a second
// card. The album card for the night's own record goes: the player's record
// line already carries its title, year, share of the night and Spotify. A
// show card for the same night lends its note to the player's line, and a
// list of songs from that night stars those songs in the player's setlist,
// its notes joining the player's line as one sentence per song.
// Draft and finished pages both pass through here, so what streamed is what
// the visitor keeps.
import type { ExperienceBlock } from "../types";
import type { RenderGroup } from "../core/page-draft";

type Hero = Extract<ExperienceBlock, { type: "listening_hero" }>;

function isNightPlayer(block: ExperienceBlock): block is Hero {
  return block.type === "listening_hero" && Boolean(block.show_id);
}

export function foldIntoNights(groups: RenderGroup[]): RenderGroup[] {
  const heroes = groups.flatMap((group) => group.blocks.filter(isNightPlayer));
  if (heroes.length === 0) return groups;
  // The folded version of each player, filled as the page is read.
  const folded = new Map<Hero, Hero>(heroes.map((hero) => [hero, { ...hero }]));
  const byRelease = new Map<string, Hero>();
  const byShow = new Map<string, Hero>();
  for (const hero of heroes) {
    if (hero.record?.release_id && !byRelease.has(hero.record.release_id)) byRelease.set(hero.record.release_id, hero);
    if (hero.show_id && !byShow.has(hero.show_id)) byShow.set(hero.show_id, hero);
  }

  function absorbs(block: ExperienceBlock): boolean {
    if (block.type === "album_unit") return byRelease.has(block.release_id);
    if (block.type === "show_unit") {
      const hero = block.show_id ? byShow.get(block.show_id) : undefined;
      if (!hero) return false;
      const target = folded.get(hero)!;
      const words = [block.title, block.note].map((part) => part?.trim()).filter(Boolean).join(": ");
      if (words) target.line = target.line?.trim() ? `${target.line.trim()} ${words}` : words;
      return true;
    }
    if (block.type === "song_versions") {
      const shows = new Set(block.rows.map((row) => row.show_id));
      const hero = shows.size === 1 ? byShow.get(block.rows[0].show_id) : undefined;
      if (!hero) return false;
      const target = folded.get(hero)!;
      const starred = new Set(block.rows.map((row) => row.performance_id));
      target.sets = (target.sets ?? []).map((set) => ({
        ...set,
        songs: set.songs.map((song) => (starred.has(song.performance_id) ? { ...song, highlighted: true } : song))
      }));
      const words = block.rows
        .filter((row) => row.note?.trim())
        .map((row) => `${row.song_title ?? block.song.title}: ${row.note!.trim().replace(/([^.!?])$/, "$1.")}`)
        .join(" ");
      if (words) target.line = target.line?.trim() ? `${target.line.trim()} ${words}` : words;
      return true;
    }
    return false;
  }

  const result: RenderGroup[] = [];
  for (const group of groups) {
    const blocks = group.blocks.filter((block) => !absorbs(block)).map((block) => (isNightPlayer(block) ? folded.get(block) ?? block : block));
    // A group left with no cards keeps its words when it has any; a bare
    // heading over nothing goes.
    if (blocks.length === 0 && group.blocks.length > 0 && !group.lead) continue;
    result.push({ ...group, blocks });
  }
  return result;
}
