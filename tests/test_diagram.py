"""Tests for code-drawn diagrams: the helpers keep their facts exact, the measurers catch a
drawing that does not, and programs are logged, redrawn and approved by their hash."""

import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections.abc import Callable
from fractions import Fraction
from functools import partial
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import diagram  # noqa: E402
import diagram_shapes as shapes  # noqa: E402
import game_art  # noqa: E402
from clay import DiagramError, Picture, facts_of  # noqa: E402
from diagram_measure import measure  # noqa: E402


def problems(svg: str, answer: str | None = None) -> list[str]:
    with contextlib.redirect_stdout(io.StringIO()):
        return measure(svg, facts_of(svg), answer)


def all_problems(drawings: list[str]) -> list[list[str]]:
    """Each drawing's problems, measured side by side."""
    return list(diagram.in_processes(problems, [(svg,) for svg in drawings]))


def on(width: float, draw: Callable[[Picture], None]) -> str:
    picture = Picture(width)
    draw(picture)
    return picture.svg()


def edited(svg: str, attribute: str, value: str, change: Callable[[ET.Element], None]) -> str:
    """The SVG with `change` applied to the first element whose attribute has that value."""
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    root = ET.fromstring(svg)
    change(next(e for e in root.iter() if e.get(attribute) == value))
    return ET.tostring(root, "unicode")


def clock_at(hour: int, minute: int) -> str:
    return on(720, lambda p: shapes.clock(p, 360, 360, 300, hour, minute, shade=15))


def ruler() -> str:
    return on(
        1440,
        lambda p: shapes.ruler(p, 80, 1360, 260, 1, Fraction(1, 4), (0, 1), Fraction(1, 4)),
    )


class HelperTest(unittest.TestCase):
    """Every helper's drawing measures clean."""

    def test_cakes_have_equal_parts_and_exact_shading(self) -> None:
        cakes = [("round", n, 1) for n in (2, 3, 4, 8, 12)] + [("square", n, 1) for n in (2, 4, 8)]
        for cake in cakes:
            with self.subTest(cake=cake):
                self.assertEqual(problems(shapes.cakes(cake).svg()), [])
        self.assertEqual(problems(shapes.cakes(("round", 2, 1), ("square", 8, 3)).svg()), [])

    def test_angles_are_exact(self) -> None:
        for degrees, turn in ((1, 0), (45, 0), (90, 20), (135, 300), (179, 90)):
            with self.subTest(degrees=degrees, turn=turn):
                self.assertEqual(problems(shapes.angle(degrees, turn).svg()), [])

    def test_planets_sit_on_their_orbits_in_order_and_size(self) -> None:
        for planets in (shapes.PLANETS, ("neptune", "mercury", "jupiter")):
            with self.subTest(planets=planets):
                self.assertEqual(problems(shapes.solar_system(planets).svg()), [])
        for body in shapes.BODIES:
            with self.subTest(body=body):
                self.assertEqual(problems(shapes.planet(body).svg()), [])

    def test_clock_hands_point_at_the_time(self) -> None:
        for hour, minute in ((12, 0), (12, 15), (3, 30), (7, 45), (11, 59)):
            with self.subTest(hour=hour, minute=minute):
                self.assertEqual(problems(clock_at(hour, minute)), [])

    def test_rulers_strips_blocks_counters_and_polygons_measure_clean(self) -> None:
        drawings = [
            ruler(),
            on(1100, lambda p: shapes.strip(p, 550, 360, 8, 2)),
            on(640, lambda p: shapes.base_ten(p, 40, 680, 4, 6)),
            on(900, lambda p: shapes.counters(p, "beads", 3, 5, 450, 360)),
            on(shapes.plates_width(7), lambda p: shapes.plates(p, "plates", 7, 10, new=1)),
            on(720, lambda p: shapes.polygon(p, "hexagon", 360, 360, 250, 6)),
        ]
        self.assertEqual(all_problems(drawings), [[]] * len(drawings))

    def test_refuses_what_cannot_be_drawn_exactly(self) -> None:
        bad: list[Callable[[], object]] = [
            lambda: shapes.cakes(("square", 3, 1)),
            lambda: shapes.cakes(("round", 4, 5)),
            lambda: shapes.cakes(("round", 13, 1)),
            lambda: shapes.cakes(),
            lambda: shapes.angle(180),
            lambda: shapes.angle(True),
            lambda: shapes.solar_system(("pluto",)),
            lambda: shapes.planet("moon"),
            lambda: shapes.clock(Picture(720), 360, 360, 300, 13, 0),
            lambda: shapes.clock(Picture(720), 360, 360, 300, 3, 0, shade=7),
            lambda: shapes.ruler(Picture(900), 0, 900, 100, 1, Fraction(1, 3), (Fraction(1, 2),)),
            lambda: shapes.strip(Picture(900), 450, 360, 8, 9),
            lambda: shapes.base_ten(Picture(900), 0, 700, 10, 0),
            lambda: shapes.polygon(Picture(900), "p", 450, 360, 200, 2),
        ]
        for index, draw in enumerate(bad):
            with self.subTest(index=index), self.assertRaises(DiagramError):
                draw()


def moved(svg: str, attribute: str, value: str, dx: float) -> str:
    """The SVG with the first marked path's x coordinates shifted by dx."""

    def shift(element: ET.Element) -> None:
        pairs = re.sub(
            r"(-?[\d.]+),(-?[\d.]+)",
            lambda m: f"{float(m[1]) + dx},{m[2]}",
            element.get("d", ""),
        )
        element.set("d", pairs)

    return edited(svg, attribute, value, shift)


def fingers(numbers: int | tuple[int, ...], taken: int = 0, sign: str | None = None) -> str:
    count = 2 if isinstance(numbers, int) else len(numbers)
    width = shapes.hands_width(count, sign=sign is not None)
    return on(width, lambda p: shapes.hands(p, numbers, taken, sign))


def jumps(**options: Any) -> str:
    return on(1440, lambda p: shapes.number_line(p, 0, 10, **options))


def column(*args: Any, **options: Any) -> str:
    return on(640, lambda p: shapes.written_columns(p, *args, **options))


class ArithmeticTest(unittest.TestCase):
    """Hands, number lines, hundreds, exchanges and column calculations."""

    def test_hands_raise_fold_and_cross_the_asked_fingers(self) -> None:
        for numbers, taken, sign in ((0, 0, None), (7, 3, None), ((4, 3), 0, "+"), ((1,), 1, None)):
            with self.subTest(numbers=numbers, taken=taken):
                self.assertEqual(problems(fingers(numbers, taken, sign)), [])

    def test_a_wrong_hand_is_caught(self) -> None:
        svg = fingers((4, 3))
        self.assertIn(
            "4 fingers raised", " ".join(problems(svg.replace('"raised": 4', '"raised": 3')))
        )
        self.assertIn("thumb is on", " ".join(problems(svg.replace('"left"', '"right"'))))
        crossed = fingers((3,), 1)
        self.assertIn(
            "cross is not", " ".join(problems(moved(crossed, "data-cross", "hand-1", 300)))
        )
        folded = moved(crossed, "data-palm", "hand-1", 600)
        self.assertTrue(problems(folded))

    def test_a_wrong_sign_is_caught(self) -> None:
        svg = fingers((4, 3), sign="+")
        other = edited(svg, "data-sign", "hand", lambda e: setattr(e, "text", "−"))
        self.assertIn("the sign reads", " ".join(problems(other)))
        aside = edited(svg, "data-sign", "hand", lambda e: e.set("x", "10"))
        self.assertIn("not between", " ".join(problems(aside)))

    def test_a_jump_too_short_to_read_is_refused(self) -> None:
        def line(width: int, end: int) -> str:
            return on(width, lambda p: shapes.number_line(p, 0, end, jumps=((2, 3, "+1"),)))

        for end in (10, 11, 12):
            self.assertEqual(problems(line(900, end)), [])
        with self.assertRaisesRegex(DiagramError, "too short"):
            line(1440, 40)

    def test_number_lines_measure_clean_over_every_range(self) -> None:
        drawings = [
            jumps(jumps=((4, 7, "+3"),), mark=4),
            jumps(jumps=((9, 5, "−4"), (5, 3))),
            on(1600, lambda p: shapes.number_line(p, 0, 20, jumps=((14, 10, "?"),))),
            on(1600, lambda p: shapes.number_line(p, 0, 100, 10, 1, jumps=((35, 45, "+10"),))),
            on(1500, lambda p: shapes.number_line(p, 0, 1000, 100, jumps=((300, 400, "+100"),))),
            on(1600, lambda p: shapes.number_line(p, 40, 70, 10, 1, unknown=(60,))),
        ]
        for svg in drawings:
            self.assertEqual(problems(svg), [])

    def test_a_wrong_jump_or_label_is_caught(self) -> None:
        svg = jumps(jumps=((4, 7, "+3"),), mark=4, unknown=(7,))
        for change, found in (
            (('"to": "7"', '"to": "8"'), "does not start and land"),
            (
                ('"from": "4", "label": "+3", "to": "7"', '"from": "7", "label": "+3", "to": "4"'),
                "does not start and land",
            ),
            (('"label": "+3"', '"label": "+4"'), "reads '+3'"),
            (('"start": "4"', '"start": "5"'), "dot is not"),
            ((">?<", ">7<"), "label at 7"),
        ):
            with self.subTest(found=found):
                self.assertIn(found, " ".join(problems(svg.replace(*change))))
        self.assertIn("no arrow head", " ".join(problems(moved(svg, "data-head-of", "line:0", 90))))

    def test_a_jump_or_picked_label_never_gives_the_answer_away(self) -> None:
        svg = jumps(jumps=((4, 7, "+3"),))
        self.assertEqual(problems(svg, answer="7"), [])  # the whole scale lists 7
        self.assertIn("'+3' gives", " ".join(problems(svg, answer="3")))
        picked = jumps(labels=(0, 7, 10))
        self.assertIn("'7' gives", " ".join(problems(picked, answer="7")))

    @unittest.skipIf(
        os.environ.get("APPFORKIDS_FAST_TESTS") == "1",
        "skipped in fast test mode: renders hundreds of blocks to measure them",
    )
    def test_hundreds_colours_crosses_and_exchanges_measure_clean(self) -> None:
        def blocks(tens: int, ones: int, **options: Any) -> str:
            hundreds = options.get("hundreds", 0)
            added = options.get("added", (0, 0, 0))
            width = (
                shapes.base_ten_width(
                    tens, ones, hundreds=hundreds, added=added, row=options.get("row")
                )
                + 100
            )
            return on(width, lambda p: shapes.base_ten(p, 40, 640, tens, ones, **options))

        drawings = [
            blocks(1, 1, hundreds=9),
            blocks(2, 8, added=(1, 1, 5), hundreds=2),
            blocks(4, 7, hundreds=3, crossed=(1, 2, 3)),
            blocks(0, 18, row=10),
        ] + [
            on(1200, partial(shapes.exchange, cx=600, bottom=640, unit=unit, reverse=reverse))
            for unit in ("ten", "hundred")
            for reverse in (False, True)
        ]
        for index, found in enumerate(all_problems(drawings)):
            with self.subTest(drawing=index):
                self.assertEqual(found, [])

    def test_a_wrong_cross_or_exchange_is_caught(self) -> None:
        taken = on(900, lambda p: shapes.base_ten(p, 40, 640, 2, 5, crossed=(0, 1, 0)))
        self.assertIn(
            "not on one block", " ".join(problems(moved(taken, "data-cross", "tens", 200)))
        )
        svg = on(1200, lambda p: shapes.exchange(p, 600, 640))
        narrow = edited(svg, "data-ring", "exchange", lambda e: e.set("width", "80"))
        self.assertIn("ring does not hold", " ".join(problems(narrow)))
        turned = svg.replace('"reverse": false', '"reverse": true')
        self.assertIn("arrow does not run", " ".join(problems(turned)))

    def test_column_calculations_measure_clean_at_every_step(self) -> None:
        for svg in (
            column(47, 35, "+"),
            column(47, 35, "+", "?2", carries={"D": "1"}),
            column(52, 27, "−", struck={"D": ""}),
            column(52, 27, "−", " ?", struck={"D": "4"}, tens=("U",)),
            column(302, 145, "−", "157", struck={"C": "2", "D": "9"}, tens=("D", "U"), worked=True),
        ):
            self.assertEqual(problems(svg), [])

    def test_columns_refuse_compensation_and_a_shown_result(self) -> None:
        bad: list[Callable[[], object]] = [
            lambda: column(52, 27, "−", carries={"D": "1"}),  # compensation
            lambda: column(52, 27, "−", tens=("U",)),
            lambda: column(52, 27, "−", struck={"D": "3"}, tens=("U",)),
            lambda: column(47, 35, "+", "82"),
            lambda: column(27, 52, "−"),
            lambda: column(999, 1, "+"),
            lambda: shapes.hands(Picture(900), (6,)),
            lambda: shapes.number_line(Picture(900), 0, 10, unknown=(11,)),
            lambda: shapes.number_line(Picture(900), 0, 10, jumps=((4, 7, "+4"),)),
            lambda: shapes.number_line(Picture(900), 0, 10, jumps=((7, 4, "+3"),)),
            lambda: shapes.base_ten(Picture(900), 0, 300, 0, 0, hundreds=9),
        ]
        for index, draw in enumerate(bad):
            with self.subTest(index=index), self.assertRaises(DiagramError):
                draw()

    def test_a_wrong_column_is_caught(self) -> None:
        svg = column(52, 27, "−", " ?", struck={"D": "4"}, tens=("U",))
        self.assertIn("strike misses", " ".join(problems(moved(svg, "data-strike", "sum:0", 140))))
        shifted = edited(svg, "data-place", "1,1", lambda e: e.set("x", "100"))
        self.assertIn("not in its column", " ".join(problems(shifted)))
        other = edited(svg, "data-place", "0,1", lambda e: setattr(e, "text", "3"))
        self.assertIn("do not read", " ".join(problems(other)))

    def test_wrong_arithmetic_in_a_column_is_caught(self) -> None:
        borrowed = {"struck": {"D": "4"}, "tens": ("U",)}
        for svg, found in (
            (column(302, 145, "−", "?9"), "U result digit is 9, not 7"),
            (column(42, 35, "+", carries={"D": "1"}), "no carried 1 goes above D"),
            (column(47, 35, "+", "82", worked=True), "D digit is written without its carry"),
            (column(52, 27, "−", struck={"D": "4"}), "no ten is received"),
            (column(57, 23, "−", **borrowed), "has no ten to give"),
            (column(52, 17, "−", "3?"), "written without its reduced digit"),
            (column(52, 27, "−", " 5"), "written without its borrowed ten"),
        ):
            with self.subTest(found=found):
                self.assertIn(found, " ".join(problems(svg)))
        # A final carry into an empty column needs no small 1.
        self.assertEqual(problems(column(56, 67, "+", "1??")), [])

    def test_a_mistake_must_be_asked_for_and_be_wrong(self) -> None:
        svg = column(247, 135, "+", "372", mistake=True)
        self.assertEqual(problems(svg), [])
        unsaid = svg.replace('"mistake": true', '"mistake": false')
        self.assertIn("D result digit is 7, not 8", " ".join(problems(unsaid)))
        right = column(247, 135, "+", "382", carries={"D": "1"}, worked=True)
        claimed = right.replace('"mistake": false', '"mistake": true')
        self.assertIn("not a whole, wrong result", " ".join(problems(claimed)))
        for result in ("382", "3?2", " 7 "):
            with self.subTest(result=result), self.assertRaises(DiagramError):
                column(247, 135, "+", result, mistake=True)

    def test_a_column_step_never_spells_the_digit_hidden_by_a_question_mark(self) -> None:
        carried = column(47, 34, "+", " ?", carries={"D": "1"})
        self.assertIn("'1' gives", " ".join(problems(carried, answer="1")))
        borrowed = column(63, 18, "−", " ?", struck={"D": "5"}, tens=("U",))
        self.assertIn("'5' gives", " ".join(problems(borrowed, answer="5")))

    def test_a_column_never_gives_the_answer_but_its_givens_may_hold_it(self) -> None:
        self.assertEqual(problems(column(46, 23, "−", " ?"), answer="3"), [])
        carried = column(17, 14, "+", "?1", carries={"D": "1"})
        # The ? says where the answer goes, so the carried 1 may equal it; a result digit may not.
        self.assertEqual([p for p in problems(carried, answer="1") if "carr" in p], [])
        self.assertIn("gives the answer away", " ".join(problems(carried, answer="1")))
        self.assertEqual(problems(column(17, 14, "+", "? ", carries={"D": "1"}), answer="1"), [])
        bare = column(17, 14, "+", carries={"D": "1"})
        self.assertIn("gives the answer away", " ".join(problems(bare, answer="1")))
        worked = column(47, 35, "+", "82", carries={"D": "1"}, worked=True)
        self.assertIn("result row", " ".join(problems(worked, answer="82")))

    def test_a_place_value_table_holds_the_headings_and_no_other_letter(self) -> None:
        cells = (("C", "D", "U"), ("3", "", "5"))
        svg = on(620, lambda p: shapes.table(p, 40, 220, cells))
        self.assertEqual(problems(svg), [])
        self.assertIn("not C, D or U", " ".join(problems(svg.replace(">C<", ">A<"))))
        self.assertIn("more than digits", " ".join(problems(svg.replace(">3<", ">C<"))))


class MeasurementTest(unittest.TestCase):
    """The measurement reads what was drawn, so it catches a drawing that is wrong."""

    def test_unequal_parts_are_caught(self) -> None:
        svg = edited(
            shapes.cakes(("square", 4, 1)).svg(),
            "data-part",
            "cake-1",
            lambda e: e.set("d", e.get("d", "").replace("M", "M 10,10 L", 1)),
        )
        self.assertIn("not equal", " ".join(problems(svg)))

    def test_wrong_shading_is_caught(self) -> None:
        svg = shapes.cakes(("round", 8, 3)).svg().replace('data-shaded="0"', 'data-shaded="1"', 1)
        self.assertIn("4 parts shaded", " ".join(problems(svg)))

    def test_a_wrong_angle_is_caught(self) -> None:
        svg = shapes.angle(46).svg().replace('"degrees": 46', '"degrees": 45')
        self.assertIn("46.0000°", " ".join(problems(svg)))

    def test_planets_out_of_order_are_caught(self) -> None:
        svg = (
            shapes.solar_system(("earth", "mars"))
            .svg()
            .replace('data-planet="earth"', 'data-planet="x"')
            .replace('data-planet="mars"', 'data-planet="earth"')
            .replace('data-planet="x"', 'data-planet="mars"')
        )
        self.assertTrue(problems(svg))

    def test_a_clock_showing_another_time_is_caught(self) -> None:
        svg = clock_at(3, 30).replace('"minute": 30', '"minute": 35')
        self.assertIn("minute hand is 30.00° off", " ".join(problems(svg)))

    def test_clock_variants_measure_clean(self) -> None:
        full = tuple(range(1, 13))
        for minute in (0, 30, 45):
            with self.subTest(minute=minute):

                def draw(p: Picture, m: int = minute) -> None:
                    shapes.clock(p, 360, 360, 300, 3, m, full, minute_ticks=True, emphasis="hour")

                svg = on(720, draw)
                self.assertEqual(problems(svg), [])
        only = on(720, lambda p: shapes.clock(p, 360, 360, 300, 3, 30, full, hands="hour"))
        self.assertEqual(problems(only), [])
        self.assertNotIn('data-hand="clock:minute"', only)

    def test_the_default_clock_is_unchanged_by_the_options(self) -> None:
        svg = clock_at(3, 30)
        self.assertNotIn("data-face", svg)
        self.assertNotIn("data-minute-tick", svg)
        self.assertEqual([f["kind"] for f in facts_of(svg)], ["parts", "clock"])

    def test_the_hour_hand_stands_halfway_between_numbers_at_half_past(self) -> None:
        svg = on(720, lambda p: shapes.clock(p, 360, 360, 300, 3, 30, tuple(range(1, 13))))
        self.assertEqual(problems(svg), [])
        # On the 3 itself, as at 3:00, the hand is 15° out at half past.
        on_the_three = edited(
            svg, "data-hand", "clock:hour", lambda e: e.set("d", "M360,360 L496.5,360")
        )
        self.assertIn("hour hand is 15.00° off", " ".join(problems(on_the_three)))

    def test_an_hour_hand_only_clock_is_checked_and_refuses_a_minute_hand(self) -> None:
        only = on(720, lambda p: shapes.clock(p, 360, 360, 300, 4, 0, hands="hour"))
        wrong = only.replace('"hour": 4', '"hour": 5')
        self.assertIn("hour hand is 30.00° off", " ".join(problems(wrong)))
        both = on(720, lambda p: shapes.clock(p, 360, 360, 300, 4, 0))
        no_minute = both.replace('"group": "clock"', '"group": "clock", "hands": "hour"')
        self.assertIn("minute hand is drawn", " ".join(problems(no_minute)))
        with self.assertRaises(DiagramError):
            shapes.clock(Picture(720), 360, 360, 300, 4, 0, hands="hour", emphasis="minute")

    def test_sixty_minute_ticks_are_counted_and_evenly_turned(self) -> None:
        svg = on(720, lambda p: shapes.clock(p, 360, 360, 300, 3, 0, minute_ticks=True))
        self.assertEqual(problems(svg), [])
        self.assertEqual(svg.count("data-minute-tick"), 60)
        crooked = edited(
            svg, "data-minute-tick", "clock", lambda e: e.set("d", "M360,100 L400,150")
        )
        self.assertTrue(problems(crooked))

    def test_the_clay_look_measures_clean_for_every_option_and_hour(self) -> None:
        full = tuple(range(1, 13))
        for hour in range(1, 13):
            for minute in (0, 5, 15, 30, 33, 45, 55):
                with self.subTest(hour=hour, minute=minute):

                    def draw(p: Picture, h: int = hour, m: int = minute) -> None:
                        shapes.clay_clock(p, 360, 360, 300, h, m, full, minute_ticks=m % 2 == 1)

                    svg = on(720, draw)
                    self.assertEqual(problems(svg), [])
        for shade in (15, 30):

            def draw_shaded(p: Picture, s: int = shade) -> None:
                shapes.clay_clock(p, 360, 360, 300, 2, s, shade=s)

            shaded = on(720, draw_shaded)
            self.assertEqual(problems(shaded), [])
        only = on(720, lambda p: shapes.clay_clock(p, 360, 360, 300, 9, 0, hands="hour"))
        self.assertEqual(problems(only), [])
        wrong = on(720, lambda p: shapes.clay_clock(p, 360, 360, 300, 3, 30)).replace(
            '"minute": 30}', '"minute": 35}'
        )
        self.assertIn("minute hand is 30.00° off", " ".join(problems(wrong)))
        with self.assertRaises(DiagramError):
            shapes.clock(Picture(720), 360, 360, 300, 3, 0, look="shiny")

    def clocks(self) -> str:
        return on(
            shapes.clocks_width(3, 210), lambda p: shapes.clocks(p, [(3, 0), (3, 30), (6, 30)])
        )

    def test_side_by_side_clocks_each_have_their_own_fact_and_tag(self) -> None:
        svg = self.clocks()
        self.assertEqual(problems(svg, answer="2"), [])
        kinds = [f["kind"] for f in facts_of(svg)]
        self.assertEqual(kinds, ["clock", "clock", "clock", "tags"])
        wide = on(shapes.clocks_width(2, 210), lambda p: shapes.clocks(p, [(1, 0), (2, 0)]))
        self.assertEqual(problems(wide, answer="1"), [])
        with self.assertRaises(DiagramError):
            shapes.clocks(Picture(900), [(1, 0)])

    def test_a_swapped_or_misplaced_tag_is_caught(self) -> None:
        svg = self.clocks()
        swapped = svg.replace('data-tag="clock-1"', 'data-tag="clock-X"').replace(
            'data-tag="clock-2"', 'data-tag="clock-1"'
        )
        self.assertTrue(problems(swapped))
        moved = edited(svg, "data-tag", "clock-3", lambda e: e.set("x", "200"))
        self.assertIn("clock-3: the tag is", " ".join(problems(moved)))
        reworded = edited(svg, "data-tag", "clock-2", lambda e: setattr(e, "text", "3"))
        self.assertIn("the tag reads '3'", " ".join(problems(reworded)))

    def test_a_clock_in_a_multi_clock_picture_is_still_measured(self) -> None:
        svg = self.clocks().replace('"minute": 30}', '"minute": 40}', 1)
        self.assertIn("clock-2: the minute hand", " ".join(problems(svg)))

    def test_tags_and_full_dials_may_spell_the_answer_but_free_labels_never(self) -> None:
        svg = self.clocks()
        self.assertEqual(problems(svg, answer="12"), [])

        def free_label(p: Picture) -> None:
            p.label(360, 100, "2")
            shapes.clock(p, 360, 360, 300, 3, 0)

        free = on(720, free_label)
        self.assertIn("gives the answer away", " ".join(problems(free, answer="2")))
        sparse = on(720, lambda p: shapes.clock(p, 360, 360, 300, 3, 0))
        self.assertIn("gives the answer away", " ".join(problems(sparse, answer="3")))

    def digital(self, hour: int, minute: int) -> str:
        return on(720, lambda p: shapes.digital_clock(p, 360, 360, hour, minute, width=640))

    def test_a_digital_clock_reads_the_stated_time(self) -> None:
        for hour, minute in ((15, 30), (8, 5), (0, 0), (23, 59)):
            with self.subTest(hour=hour, minute=minute):
                self.assertEqual(problems(self.digital(hour, minute)), [])
        svg = self.digital(15, 30)
        self.assertEqual(problems(svg, answer="15:30"), [])
        self.assertEqual(problems(svg, answer="trois heures et demie"), [])
        self.assertIn(">8:05<", self.digital(8, 5))
        self.assertIn(">0:10<", self.digital(0, 10))
        zero = self.digital(8, 5).replace(">8:05<", ">08:05<")
        self.assertIn("display reads '08:05'", " ".join(problems(zero)))
        with self.assertRaises(DiagramError):
            shapes.digital_clock(Picture(720), 360, 360, 24, 0)

    def test_a_digital_clock_showing_another_time_or_overflowing_is_caught(self) -> None:
        wrong = self.digital(15, 30).replace("15:30</text>", "15:35</text>")
        self.assertIn("display reads '15:35'", " ".join(problems(wrong)))
        moved = edited(self.digital(15, 30), "data-reads", "digital", lambda e: e.set("x", "100"))
        self.assertIn("does not fit", " ".join(problems(moved)))
        huge = edited(
            self.digital(15, 30), "data-reads", "digital", lambda e: e.set("font-size", "400")
        )
        self.assertIn("does not fit", " ".join(problems(huge)))

    def test_an_uneven_ruler_and_a_misplaced_label_are_caught(self) -> None:
        moved = edited(ruler(), "data-value", "1/4", lambda e: e.set("d", "M420,260 L420,300"))
        self.assertIn("not evenly spaced", " ".join(problems(moved)))
        label = edited(ruler(), "data-at", "ruler", lambda e: e.set("x", "90"))
        self.assertIn("not under its tick", " ".join(problems(label)))

    def test_a_hidden_or_missing_counter_is_caught(self) -> None:
        svg = on(640, lambda p: shapes.base_ten(p, 40, 680, 4, 6))
        missing = svg.replace('"count": 6', '"count": 7')
        self.assertIn("6 drawn, 7 asked", " ".join(problems(missing)))
        # Move the second loose cube onto the first.
        root = ET.fromstring(svg)
        cubes = [e for e in root.iter() if e.get("data-count") == "ones"]
        cubes[1].set("x", cubes[0].get("x", ""))
        cubes[1].set("y", cubes[0].get("y", ""))
        self.assertIn("mostly hidden", " ".join(problems(ET.tostring(root, "unicode"))))

    def test_a_plate_with_another_number_of_chocolates_is_caught(self) -> None:
        svg = on(shapes.plates_width(3), lambda p: shapes.plates(p, "plates", 3, 4))
        self.assertEqual([], problems(svg))
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        root = ET.fromstring(svg)
        second = next(e for e in root.iter() if e.get("data-count") == "plates-2")
        second.set("data-count", "plates-1")  # one chocolate moves to the first plate's count
        found = " ".join(problems(ET.tostring(root, "unicode")))
        self.assertIn("plates-1: 5 drawn, 4 asked", found)
        self.assertIn("plates-2: 3 drawn, 4 asked", found)

    def test_a_polygon_with_unequal_sides_is_caught(self) -> None:
        svg = edited(
            on(720, lambda p: shapes.polygon(p, "square", 360, 360, 250, 4)),
            "data-polygon",
            "square",
            lambda e: e.set("d", "M110,110 L610,110 L610,610 L110,500 Z"),
        )
        self.assertIn("not equal", " ".join(problems(svg)))

    def test_labels_hold_only_numbers_in_the_bundled_font_never_the_answer(self) -> None:
        svg = clock_at(12, 15)
        self.assertEqual(problems(svg, answer="1/4"), [])
        self.assertIn("gives the answer away", " ".join(problems(svg, answer="3")))
        worded = svg.replace(">12<", ">midi<")
        self.assertIn("more than digits", " ".join(problems(worded)))
        other_font = svg.replace('font-family="Andika"', 'font-family="Arial"', 1)
        self.assertIn("bundled font", " ".join(problems(other_font)))

    def test_charts_and_tables_are_measured(self) -> None:
        chart = on(820, lambda p: shapes.bar_chart(p, 20, 660, (3, 5, 2, 4), 6, 1))
        # An axis lists every value, so its labels may include the answer; a free label may not.
        self.assertEqual(problems(chart, answer="5"), [])
        taller = edited(chart, "data-bar", "bars", lambda e: e.set("height", "400"))
        self.assertIn("off by", " ".join(problems(taller)))
        cells = (("+", "1"), ("10", "11"))
        grid = on(600, lambda p: shapes.table(p, 40, 200, cells))
        self.assertEqual(problems(grid), [])
        self.assertIn("reads '12'", " ".join(problems(grid.replace(">11<", ">12<"))))

    def test_a_picture_without_facts_is_caught(self) -> None:
        self.assertIn("no fact", " ".join(problems(Picture(100).svg())))


PROGRAM = """\
from clay import Picture
from diagram_shapes import strip

ASKS = "A strip of 4 equal cells, 1 dark."
YEAR = "P3"
ANSWER = "1/4"


def draw() -> Picture:
    picture = Picture(600)
    strip(picture, 300, 360, 4, {shaded})
    return picture
"""


class ProgramTest(unittest.TestCase):
    def write(self, folder: Path, name: str, text: str) -> Path:
        path = folder / name
        path.write_text(text)
        return path

    def test_a_program_declares_what_it_asks_and_draws_a_picture(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            program = diagram.load(self.write(Path(folder), "quart.py", PROGRAM.format(shaded=1)))
            self.assertEqual((program.year, program.answer), ("P3", "1/4"))
            self.assertEqual(problems(program.draw(), program.answer), [])

    def test_bad_programs_are_refused(self) -> None:
        bad = {
            "Quart.py": PROGRAM.format(shaded=1),
            "no-asks.py": PROGRAM.format(shaded=1).replace("ASKS", "TOLD"),
            "no-draw.py": "ASKS = 'x'\n",
        }
        with tempfile.TemporaryDirectory() as folder:
            for name, text in bad.items():
                with self.subTest(name=name), self.assertRaises(DiagramError):
                    diagram.load(self.write(Path(folder), name, text))
            wrong = diagram.load(self.write(Path(folder), "wrong.py", "ASKS='x'\ndraw=lambda: 1\n"))
            with self.assertRaises(DiagramError):
                wrong.draw()

    def test_draw_logs_each_program_and_verify_redraws_and_measures_it(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = self.write(Path(folder), "quart.py", PROGRAM.format(shaded=1))
            review = Path(folder) / "review"
            with contextlib.redirect_stdout(io.StringIO()):
                diagram.draw([source], review)
                diagram.verify(review)
            log = json.loads((review / "review.json").read_text())
            entry = log["diagrams/quart.webp"]
            self.assertEqual(entry["program"], "diagrams/quart.py")
            self.assertEqual(
                entry["programSha256"], hashlib.sha256(source.read_bytes()).hexdigest()
            )
            self.assertEqual((entry["year"], entry["answer"]), ("P3", "1/4"))
            self.assertTrue((review / "diagrams/quart.webp").read_bytes().startswith(b"RIFF"))

            copy = review / "diagrams/quart.py"
            copy.write_text(PROGRAM.format(shaded=2))
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(DiagramError):
                diagram.verify(review)
            self.assertIn("program differs", out.getvalue())

    def test_several_pictures_are_checked_in_processes_and_reported_in_order(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            sources = [
                self.write(Path(folder), f"{name}.py", PROGRAM.format(shaded=1))
                for name in ("un", "deux")
            ]
            review = Path(folder) / "review"
            with contextlib.redirect_stdout(io.StringIO()):
                diagram.draw(sources, review)
            (review / "diagrams/un.webp").unlink()
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(DiagramError):
                diagram.verify(review)
            report = out.getvalue()
            self.assertLess(report.index("diagrams/deux.webp"), report.index("diagrams/un.webp"))
            self.assertIn("  PROBLEM diagrams/un.webp: the WebP is missing", report)
            self.assertIn("2 drawn picture(s) checked", report)

    @unittest.skipIf(
        os.environ.get("APPFORKIDS_FAST_TESTS") == "1",
        "skipped in fast test mode: redraws and measures every example diagram",
    )
    def test_every_example_program_draws_and_measures_clean(self) -> None:
        examples = sorted((diagram.REPO / "scripts/diagram_examples").glob("*.py"))
        self.assertGreaterEqual(len(examples), 6)
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            diagram.draw(examples, Path(folder))
            diagram.verify(Path(folder))

    @unittest.skipIf(
        os.environ.get("APPFORKIDS_FAST_TESTS") == "1",
        "skipped in fast test mode: redraws and measures every bundled diagram",
    )
    def test_the_bundled_programs_redraw_their_approved_pictures(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            diagram.verify(None)


class ApprovalTest(unittest.TestCase):
    """Approval commits a code-drawn picture's program, and the build checks its hash."""

    def test_approve_commits_the_program_and_check_guards_it(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            art = root / "app/src/main/assets/art"
            for asset in game_art.ASSETS:
                (art / "argile").mkdir(parents=True, exist_ok=True)
                (art / f"argile/{asset}.webp").write_bytes(b"RIFF" + asset.encode())
            for name in (*game_art.CLAY_SPRITE_NAMES, *game_art.KEEPSAKE_ASSET_NAMES):
                (art / "argile").mkdir(parents=True, exist_ok=True)
                (art / f"argile/{name}.webp").write_bytes(b"RIFF" + name.encode())
            for avatar in game_art.AVATAR_PICTURES:
                (art / "avatars").mkdir(parents=True, exist_ok=True)
                (art / f"avatars/{avatar}.webp").write_bytes(b"RIFF" + avatar.encode())
            manifest_entries = {
                f"argile/{asset}.webp": {"sha256": game_art.digest(art / f"argile/{asset}.webp")}
                for asset in game_art.ASSETS
            }
            manifest_entries.update(
                {
                    f"argile/{name}.webp": {"sha256": game_art.digest(art / f"argile/{name}.webp")}
                    for name in (*game_art.CLAY_SPRITE_NAMES, *game_art.KEEPSAKE_ASSET_NAMES)
                }
            )
            manifest_entries.update(
                {
                    f"avatars/{avatar}.webp": {
                        "sha256": game_art.digest(art / f"avatars/{avatar}.webp")
                    }
                    for avatar in game_art.AVATAR_PICTURES
                }
            )
            (art / "manifest.json").write_text(json.dumps(manifest_entries))
            source = root / "quart.py"
            source.write_text(PROGRAM.format(shaded=1))
            review = root / "review"
            with contextlib.redirect_stdout(io.StringIO()):
                diagram.draw([source], review)
                with (
                    mock.patch.object(game_art, "ART", art),
                    mock.patch.object(game_art, "MANIFEST", art / "manifest.json"),
                ):
                    game_art.approve(review, ["diagrams/quart.webp"])
                game_art.check(art, root / "app/src/main")
            program = root / "app/src/main/diagrams/quart.py"
            self.assertEqual(program.read_text(), PROGRAM.format(shaded=1))

            program.write_text(PROGRAM.format(shaded=2))
            with self.assertRaisesRegex(game_art.ArtError, "Program changed"):
                game_art.check(art, root / "app/src/main")
            (root / "app/src/main/diagrams/extra.py").write_text("")
            with self.assertRaisesRegex(game_art.ArtError, "Program not approved"):
                game_art.check(art, root / "app/src/main")


class CommittedProgramsTest(unittest.TestCase):
    """The build's checkArt task runs only for a flavor not packaged from approvals, and the
    release staging checks pictures alone, so this is what catches a stray program."""

    def test_every_bundled_picture_and_program_is_approved(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            game_art.check(game_art.ART, game_art.programs_root(game_art.ART))


if __name__ == "__main__":
    unittest.main()
