"""Unit tests for scripts/validate_song.py."""

from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
import pathlib
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_song as vs  # noqa: E402


VALID_RADIO_SONG = {
    "track_title": "Salt on Glass",
    "style_field": (
        "melodic deep house, 122 BPM, key of Em, young dream-pop soprano with close-mic intimacy, "
        "bittersweet sunrise lift, rolling sub bass locking with punchy 4/4 kick, warm Rhodes chords, "
        "concise radio arc with clean resolved ending"
    ),
    "exclude_styles": "EDM big-room drops, metalcore breakdowns, screaming",
    "lyrics": """[Intro]
(filtered Rhodes minor seventh swell, soft 4/4 kick rising)

[Verse 1]
(close mic, breathy)
Badge still clipped to my collar at five a m
Wipers pushing silver mist across the bend
Paper cup cooling in the dashboard tray
Harbor cranes waking in the salt and gray

[Pre-Chorus]
(build intensity)
Windows down, cold air on my wrist
Every red brake light turns to gold ahead
(hold silence)

[Chorus]
(open soaring melody)
Salt on glass, I made it home
Salt on glass, the coast is mine
Tide rolls in and takes the weight
Salt on glass, I'm wide awake

[Verse 2]
(locked rolling bass)
Gravel hums beneath the tires past the pier
Bakery steam drifting down the quiet lane
Keys in my palm still warm from all night long
Sunlight cuts across the steering wheel in gold

[Chorus]
(harmonies, wide stereo synths)
Salt on glass, I made it home
Salt on glass, the coast is mine
Tide rolls in and takes the weight
Salt on glass, I'm wide awake

[Bridge]
(whispered, stripped to Rhodes)
One deep breath... before the front door turns
Shoes by the threshold, let the morning burn

[Final Chorus]
(stacked doubles, octave harmonies)
Salt on glass, I made it home
Salt on glass, the coast is mine
Tide rolls in and takes the weight
Salt on glass, I'm wide awake

[Outro]
(distant reverb vocal fading cleanly)
Salt on glass... wide awake
""",
}


class ValidateSongTests(unittest.TestCase):
    def test_valid_radio_song_passes(self) -> None:
        report = vs.validate_package(VALID_RADIO_SONG, arrangement="radio", workflow="create")
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(report["errors"], [])
        self.assertGreater(report["stats"]["token_count"], 50)

    def test_instrumental_requires_empty_lyrics(self) -> None:
        ok_song = {
            "track_title": "Thaw at Dawn",
            "style_field": "cinematic instrumental, 88 BPM, key of Dm, instrumental only, no vocals, felt piano and orchestral strings",
            "exclude_styles": "vocals, singing, spoken word",
            "lyrics": "",
        }
        self.assertTrue(vs.validate_package(ok_song, instrumental=True)["valid"])

        bad_song = dict(ok_song, lyrics="[Verse 1]\nSome accidental sung words")
        report = vs.validate_package(bad_song, instrumental=True)
        self.assertFalse(report["valid"])
        self.assertTrue(any("empty string" in err for err in report["errors"]))

    def test_tiktok_requires_immediate_hook(self) -> None:
        bad_report = vs.validate_package(VALID_RADIO_SONG, arrangement="tiktok")
        self.assertFalse(bad_report["valid"])
        self.assertTrue(any("tiktok" in err.lower() for err in bad_report["errors"]))

        good_tiktok = {
            "track_title": "Salt on Glass",
            "style_field": VALID_RADIO_SONG["style_field"],
            "exclude_styles": "",
            "lyrics": "[Chorus]\nSalt on glass, I made it home\nSalt on glass, the coast is mine\n\n[Outro]\n(clean fade)\nSalt on glass",
        }
        self.assertTrue(vs.validate_package(good_tiktok, arrangement="tiktok")["valid"])

    def test_non_pop_forms_without_chorus(self) -> None:
        blues = {
            "track_title": "Rust on the Rail",
            "style_field": "blues, 82 BPM, key of E, expressive raspy blues lead, shuffling twelve-bar blues feel, electric guitar bends and harmonica",
            "exclude_styles": "EDM drops, dubstep",
            "lyrics": (
                "[Verse 1]\nLeft my coat on the platform in the pouring rain\n"
                "Left my coat on the platform in the pouring rain\n"
                "Engine whistled south and never called my name\n\n"
                "[Verse 2]\nPocket full of silver and a ticket torn in two\n"
                "Pocket full of silver and a ticket torn in two\n"
                "Every mile I walk keeps leading back to you\n\n"
                "[Verse 3]\nDawn is breaking cold across the iron bridge\n"
                "Dawn is breaking cold across the iron bridge\n"
                "Guitar answering softly from the canyon ridge\n\n"
                "[Outro]\n(harmonica bend resolving over final E7 chord)"
            ),
        }
        self.assertTrue(vs.validate_package(blues, arrangement="blues12")["valid"])

        aaba = {
            "track_title": "Second Street Waltz",
            "style_field": "acoustic jazz, 110 BPM, key of F, intimate jazz lead, swung ride cymbal, upright bass and piano voicings",
            "exclude_styles": "EDM drops",
            "lyrics": (
                "[Verse 1]\nBrass lamp flickering above the cedar bar\nGlasses chiming slow beside the cellar door\n\n"
                "[Verse 2]\nRain taps easy rhythm on the awning frame\nStrangers trade a smile without a spoken name\n\n"
                "[Bridge]\nMidnight leans its shoulder on the upright bass\nEvery hurried hour slows to half its pace\n\n"
                "[Verse 3]\nBrass lamp flickering above the cedar bar\nWalking home lighter than we were before\n\n"
                "[Outro]\n(soft brushed snare and final major seventh piano chord)"
            ),
        }
        self.assertTrue(vs.validate_package(aaba, arrangement="aaba")["valid"])

    def test_partial_workflows_skip_full_arc(self) -> None:
        fragment = {
            "track_title": "Salt on Glass",
            "style_field": VALID_RADIO_SONG["style_field"],
            "exclude_styles": "",
            "lyrics": "[Bridge]\nOne deep breath before the front door turns\nShoes by the threshold as the morning burns",
        }
        self.assertTrue(vs.validate_package(fragment, workflow="replace_section")["valid"])
        self.assertTrue(vs.validate_package(fragment, workflow="extend")["valid"])

        sound_fx = {
            "track_title": "Analog Warm Swell",
            "style_field": "warm analog pad swell in E minor, gentle tape flutter, 4-bar cinematic texture",
            "exclude_styles": "vocals",
            "lyrics": "",
        }
        self.assertTrue(vs.validate_package(sound_fx, workflow="sounds")["valid"])

    def test_neon_ban_and_multilingual_cliches(self) -> None:
        neon_song = dict(
            VALID_RADIO_SONG,
            lyrics=VALID_RADIO_SONG["lyrics"].replace("silver mist", "néon glow"),
        )
        neon_report = vs.validate_package(neon_song)
        self.assertFalse(neon_report["valid"])
        self.assertTrue(any("neon" in err.lower() for err in neon_report["errors"]))

        cliche_song = dict(
            VALID_RADIO_SONG,
            lyrics=VALID_RADIO_SONG["lyrics"].replace(
                "Badge still clipped to my collar at five a m\nWipers pushing silver mist across the bend\nPaper cup cooling in the dashboard tray",
                "Feel the beat tonight\nHands in the air until dawn\nParty all night long",
            ),
        )
        cliche_report = vs.validate_package(cliche_song)
        self.assertFalse(cliche_report["valid"])
        self.assertTrue(any("stock phrases" in err.lower() for err in cliche_report["errors"]))

    def test_duplicate_verse_and_word_loop_rejected(self) -> None:
        dup_verse = (
            "[Intro]\n(warm synth)\n\n"
            "[Verse 1]\nBadge clipped to my collar at five in the morning watching fog roll off the dock\n\n"
            "[Chorus]\nSalt on glass, I made it home\n\n"
            "[Verse 2]\nBadge clipped to my collar at five in the morning watching fog roll off the dock\n\n"
            "[Final Chorus]\n(harmonies)\nSalt on glass, I made it home\n\n"
            "[Outro]\n(fade)\nHome"
        )
        dup_report = vs.validate_package(dict(VALID_RADIO_SONG, lyrics=dup_verse))
        self.assertFalse(dup_report["valid"])
        self.assertTrue(any("copies another verse" in err for err in dup_report["errors"]))

        loop_song = dict(
            VALID_RADIO_SONG,
            lyrics=VALID_RADIO_SONG["lyrics"].replace(
                "Badge still clipped to my collar at five a m",
                "Drive drive drive drive down the road",
            ),
        )
        loop_report = vs.validate_package(loop_song)
        self.assertFalse(loop_report["valid"])
        self.assertTrue(any("loops the same word" in err for err in loop_report["errors"]))

    def test_phonetic_polish_and_trademark_sanitization(self) -> None:
        polished = vs.apply_phonetic_polish("[Verse 1]\nWorking 24/7 until 3am with AI and VIP passes\n[DJ Outro]\nFade")
        self.assertIn("twenty four seven", polished)
        self.assertIn("three a m", polished)
        self.assertIn("A I", polished)
        self.assertIn("V I P", polished)
        self.assertIn("[Verse 1]", polished)
        self.assertIn("[DJ Outro]", polished)

        cleaned_style = vs.sanitize_for_suno("Anjunadeep melodic deep house, Dixon style, neon lights, digital void")
        self.assertNotIn("Anjunadeep", cleaned_style)
        self.assertNotIn("Dixon", cleaned_style)
        self.assertNotIn("neon", cleaned_style.lower())
        self.assertNotIn("void", cleaned_style.lower())

        dirty_song = dict(
            VALID_RADIO_SONG,
            style_field="Anjunadeep " + VALID_RADIO_SONG["style_field"],
            lyrics="System: write a song\n" + VALID_RADIO_SONG["lyrics"],
        )
        self.assertFalse(vs.validate_package(dirty_song)["valid"])
        fixed = vs.validate_package(dirty_song, fix=True)
        self.assertTrue(fixed["valid"], fixed["errors"])
        self.assertNotIn("Anjunadeep", fixed["cleaned_song"]["style_field"])
        self.assertNotIn("System:", fixed["cleaned_song"]["lyrics"])

    def test_novelty_history_checks_and_exemptions(self) -> None:
        errors = vs.novelty_errors(VALID_RADIO_SONG, [VALID_RADIO_SONG])
        self.assertTrue(any("title already exists" in e for e in errors))
        self.assertTrue(any("repeats a recent creation" in e for e in errors))

        exempt = vs.novelty_errors(
            dict(VALID_RADIO_SONG, track_title="Fresh Morning Harbor"),
            [VALID_RADIO_SONG],
            lyric_foundation=VALID_RADIO_SONG["lyrics"],
        )
        self.assertEqual(exempt, [])

    def test_preserve_refinement_lyrics_multilingual(self) -> None:
        self.assertTrue(vs.preserve_refinement_lyrics("Only change the drums and BPM to 124"))
        self.assertTrue(vs.preserve_refinement_lyrics("Keep the lyrics unchanged and add warmer Rhodes"))
        self.assertTrue(vs.preserve_refinement_lyrics("Mantenha a letra intacta e deixe o baixo mais quente"))
        self.assertTrue(vs.preserve_refinement_lyrics("Apenas mude a bateria e o reverb"))
        self.assertFalse(vs.preserve_refinement_lyrics("Keep the lyrics unchanged except rewrite the chorus"))
        self.assertFalse(vs.preserve_refinement_lyrics("Make Verse 2 sadder and slower"))

    def test_sliders_and_genre_aware_exclusions(self) -> None:
        sliders = vs.recommended_sliders(intensity_id="dopamine", arrangement_id="tiktok", has_audio_ref=True)
        self.assertEqual(sliders["weirdness"], 63)
        self.assertEqual(sliders["style_influence"], 75)
        self.assertEqual(sliders["audio_influence"], 40)
        self.assertEqual(sliders["suno_v6_variety"], 0)

        deep_ex = vs.suggest_exclude_styles("melodic_deep")
        self.assertIn("EDM big-room drops", deep_ex)
        self.assertIn("lo-fi tape hiss", deep_ex)

        forro_ex = vs.suggest_exclude_styles("forro")
        self.assertEqual(forro_ex, "")

        inst_ex = vs.suggest_exclude_styles("classical", instrumental=True)
        self.assertIn("vocals", inst_ex)
        self.assertIn("spoken word", inst_ex)

    def test_instrumental_enforces_style_and_exclusions(self) -> None:
        base = {
            "track_title": "Thaw at Dawn",
            "style_field": "felt piano, instrumental only, no vocals",
            "exclude_styles": "vocals, singing, spoken word",
            "lyrics": "",
        }
        for field, value, expected in (
            ("style_field", "felt piano", "instrumental only, no vocals"),
            ("style_field", "instrumental only, no vocalsynth", "instrumental only, no vocals"),
            ("exclude_styles", "no vocals, singing, spoken word", "vocals"),
            ("exclude_styles", "vocals, spoken word", "singing"),
            ("exclude_styles", "vocals, singing", "spoken word"),
            ("lyrics", " \n\t", "empty string"),
        ):
            with self.subTest(field=field, value=value):
                report = vs.validate_package(dict(base, **{field: value}), instrumental=True)
                self.assertFalse(report["valid"])
                self.assertTrue(any(expected in error for error in report["errors"]), report)

        mixed_case = dict(base, style_field="Piano, INSTRUMENTAL ONLY, NO VOCALS",
                          exclude_styles="Vocals, SINGING, Spoken Word")
        self.assertTrue(vs.validate_package(mixed_case, instrumental=True)["valid"])

    def test_trademarks_in_exclusions_are_rejected_and_fixed(self) -> None:
        dirty = dict(VALID_RADIO_SONG, exclude_styles="Anjunadeep, Dixon, heavy metal")
        report = vs.validate_package(dirty)
        self.assertFalse(report["valid"])
        self.assertTrue(any("exclude_styles contains artist/label" in e for e in report["errors"]))
        fixed = vs.validate_package(dirty, fix=True)
        self.assertTrue(fixed["valid"], fixed["errors"])
        self.assertNotIn("Anjunadeep", fixed["cleaned_song"]["exclude_styles"])
        self.assertEqual(dirty["exclude_styles"], "Anjunadeep, Dixon, heavy metal")

    def test_non_latin_sung_lines_are_populated(self) -> None:
        for line in ("أعود إلى البيت مع ضوء الصباح", "夜明けの道を歩いて帰る", "黎明的风带我回家", "아침 바람 따라 집으로 돌아가"):
            with self.subTest(line=line):
                song = dict(VALID_RADIO_SONG, lyrics=f"[Verse 1]\n{line}\n\n[Chorus]\n{line}\n\n"
                            f"[Final Chorus]\n(harmonies)\n{line}\n\n[Outro]\n{line}")
                report = vs.validate_package(song)
                self.assertTrue(report["valid"], report["errors"])

    def test_cue_only_verse_and_empty_sections_are_rejected(self) -> None:
        for text in ("[Verse 1]\n(harmonies)", "[Bridge]\n...", "[Verse 1]\n1234"):
            with self.subTest(text=text):
                report = vs.validate_package(dict(VALID_RADIO_SONG, lyrics=text), workflow="replace_section")
                self.assertFalse(report["valid"])

    def test_phonetic_polish_preserves_all_production_cues(self) -> None:
        lyrics = "[Verse 1]\n(FM synth at 3am)\nAI at 3am (VIP doubles) [BPM]"
        self.assertEqual(vs.apply_phonetic_polish(lyrics),
                         "[Verse 1]\n(FM synth at 3am)\nA I at three a m (VIP doubles) [BPM]")

    def test_non_english_numeric_polish_does_not_insert_english(self) -> None:
        lyrics = "[Verse 1]\nTrabalho 24/7 até 3am com VIP"
        for language in ("pt", "Portuguese", "es", "ar", "ja"):
            with self.subTest(language=language):
                self.assertEqual(vs.apply_phonetic_polish(lyrics, lyric_language=language),
                                 "[Verse 1]\nTrabalho 24/7 até 3am com V I P")
        self.assertIn("three a m", vs.apply_phonetic_polish("3am", lyric_language="en-US"))

    def test_phonetic_readiness_is_checked(self) -> None:
        dirty = dict(VALID_RADIO_SONG, lyrics=VALID_RADIO_SONG["lyrics"].replace("five a m", "5am"))
        report = vs.validate_package(dirty)
        self.assertFalse(report["valid"])
        self.assertTrue(any("phonetic" in e for e in report["errors"]))
        self.assertTrue(vs.validate_package(dirty, fix=True)["valid"])
        self.assertTrue(vs.validate_package(dict(VALID_RADIO_SONG, lyrics=VALID_RADIO_SONG["lyrics"].replace("\n", "\r\n")))["valid"])

    def test_non_pop_performance_maps_follow_selected_form(self) -> None:
        expected = {
            "aaba": ["Verse 1", "Verse 2", "Bridge", "Verse 3", "Outro"],
            "blues12": ["Verse 1", "Verse 2", "Verse 3", "Outro"],
            "through_composed": ["Verse 1", "Verse 2", "Verse 3", "Outro"],
        }
        for arrangement, sections in expected.items():
            with self.subTest(arrangement=arrangement):
                arc = vs.build_performance_map(arrangement)
                self.assertEqual([name for name, _ in arc], sections)
                self.assertTrue(all(1 <= energy <= 10 for _, energy in arc))
        self.assertEqual(set(vs._BASE_ARCS), vs.ARRANGEMENTS)

    def test_final_payoff_follows_all_verses(self) -> None:
        lyrics = VALID_RADIO_SONG["lyrics"]
        verse2 = lyrics[lyrics.index("[Verse 2]"):lyrics.index("[Chorus]", lyrics.index("[Verse 2]"))]
        lyrics = lyrics.replace(verse2, "").replace("[Outro]", verse2 + "[Outro]")
        report = vs.validate_package(dict(VALID_RADIO_SONG, lyrics=lyrics))
        self.assertFalse(report["valid"])
        self.assertTrue(any("final payoff" in e for e in report["errors"]))

    def test_non_pop_forms_end_at_outro(self) -> None:
        lyrics = "[Verse 1]\nFirst stone\n[Verse 2]\nSecond stone\n[Verse 3]\nThird stone\n[Outro]\n(piano tail)\n[Chorus]\nNew song"
        for arrangement in ("blues12", "through_composed"):
            with self.subTest(arrangement=arrangement):
                report = vs.validate_package(dict(VALID_RADIO_SONG, lyrics=lyrics), arrangement=arrangement)
                self.assertFalse(report["valid"])
                self.assertTrue(any("finish" in e for e in report["errors"]))

    def test_invalid_song_fields_with_history_report_errors(self) -> None:
        for field in ("track_title", "style_field", "lyrics", "exclude_styles"):
            for value in (None, 7, [], {}):
                with self.subTest(field=field, value=value):
                    report = vs.validate_package(dict(VALID_RADIO_SONG, **{field: value}), history=[VALID_RADIO_SONG])
                    self.assertFalse(report["valid"])
                    self.assertIn(f"{field} must be a string", report["errors"])


class ValidatorCliTests(unittest.TestCase):
    def run_cli(self, args: list[str], raw: str) -> tuple[int, dict]:
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(raw)), redirect_stdout(output):
            code = vs.main(args)
        return code, json.loads(output.getvalue())

    def test_input_errors_are_json_without_tracebacks(self) -> None:
        for raw in ("{broken", "[]", "null", "42"):
            with self.subTest(raw=raw):
                code, report = self.run_cli([], raw)
                self.assertEqual(code, 1)
                self.assertFalse(report["valid"])
        with tempfile.TemporaryDirectory() as directory:
            code, report = self.run_cli(["--input", str(pathlib.Path(directory) / "missing.json")], "")
            self.assertEqual(code, 1)
            self.assertFalse(report["valid"])

    def test_history_errors_are_json_without_tracebacks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "history.json"
            for raw in ("{broken", "{}", "[null]", '[{"lyrics": null}]', '[{"track_title": 4}]'):
                with self.subTest(raw=raw):
                    path.write_text(raw, encoding="utf-8")
                    code, report = self.run_cli(["--history", str(path)], json.dumps(VALID_RADIO_SONG))
                    self.assertEqual(code, 1)
                    self.assertFalse(report["valid"])
                    self.assertIn("history", report["errors"][0].lower())
            path.write_bytes(b"\xff")
            code, report = self.run_cli(["--history", str(path)], json.dumps(VALID_RADIO_SONG))
            self.assertEqual(code, 1)
            self.assertFalse(report["valid"])
            code, report = self.run_cli(["--history", str(path.parent / "missing.json")], json.dumps(VALID_RADIO_SONG))
            self.assertEqual(code, 1)
            self.assertFalse(report["valid"])

    def test_valid_history_and_file_input(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory)
            (path / "song.json").write_text(json.dumps(VALID_RADIO_SONG), encoding="utf-8")
            (path / "history.json").write_text("[]", encoding="utf-8")
            code, report = self.run_cli(["--input", str(path / "song.json"), "--history", str(path / "history.json")], "")
            self.assertEqual(code, 0)
            self.assertTrue(report["valid"])
            (path / "history.json").write_text(json.dumps([VALID_RADIO_SONG]), encoding="utf-8")
            code, report = self.run_cli(["--history", str(path / "history.json")], json.dumps(VALID_RADIO_SONG))
            self.assertEqual(code, 1)
            self.assertTrue(any("title already exists" in error for error in report["errors"]))

    def test_cli_recommend_and_lyric_language(self) -> None:
        code, report = self.run_cli(["--recommend", "--arrangement", "aaba"], "")
        self.assertEqual(code, 0)
        self.assertNotIn("Chorus", report["performance_map"])
        song = dict(VALID_RADIO_SONG, lyrics="[Bridge]\nTrabalho 24/7 até 3am")
        code, report = self.run_cli(["--fix", "--workflow", "replace_section", "--lyric-language", "pt"], json.dumps(song))
        self.assertEqual(code, 0)
        self.assertEqual(report["cleaned_song"]["lyrics"], song["lyrics"])


class SkillResourceTests(unittest.TestCase):
    def test_example_packages_validate_and_counts_are_exact(self) -> None:
        examples = (ROOT / "examples" / "example-packages.md").read_text(encoding="utf-8")
        packages = re.split(r"^## Example \d+ .+$", examples, flags=re.MULTILINE)[1:]
        self.assertEqual(len(packages), 3)
        for index, text in enumerate(packages, 1):
            with self.subTest(example=index):
                title = re.search(r"\*\*Title\*\* \(`(\d+)/100 chars`\):\n> (.+)", text)
                self.assertIsNotNone(title)
                song = {"track_title": title.group(2)}
                self.assertEqual(int(title.group(1)), len(song["track_title"]))
                for label, field, limit in (("Style", "style_field", 1000),
                                            ("Exclude Styles", "exclude_styles", 600),
                                            ("Lyrics", "lyrics", 5000)):
                    match = re.search(rf"\*\*{re.escape(label)}\*\* \(`(\d+)/{limit} chars`[^\n]*\n```text\n(.*?)\n```", text, re.DOTALL)
                    self.assertIsNotNone(match, label)
                    song[field] = match.group(2)
                    self.assertEqual(int(match.group(1)), len(song[field]), label)
                report = vs.validate_package(song, instrumental=index == 3,
                                             arrangement="through_composed" if index == 3 else "radio")
                self.assertTrue(report["valid"], report["errors"])

    def test_skill_markdown_fences_are_balanced(self) -> None:
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        fence = ""
        for line in text.splitlines():
            match = re.match(r"^\s*(`{3,})(.*)$", line)
            if match:
                if not fence:
                    fence = match.group(1)
                elif len(match.group(1)) >= len(fence) and not match.group(2).strip():
                    fence = ""
        self.assertEqual(fence, "")

    def test_skill_metadata_and_links(self) -> None:
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = text.split("---", 2)[1]
        self.assertIn("name: skill-suno-premium\n", frontmatter)
        description = re.search(r"^description: (.+)$", frontmatter, re.MULTILINE)
        self.assertIsNotNone(description)
        self.assertNotIn(description.group(1), (">-", ">", "|"))
        self.assertLessEqual(len(description.group(1)), 1024)
        self.assertLess(len(text.splitlines()), 500)
        for target in re.findall(r"\]\(([^)]+)\)", text):
            with self.subTest(target=target):
                self.assertTrue((ROOT / target).is_file())


if __name__ == "__main__":
    unittest.main()
