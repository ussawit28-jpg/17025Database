from scraper.mandatory import parse_csv, tis_number


def test_tis_number():
    assert tis_number("11") == "11"
    assert tis_number("มอก. 11 เล่ม 1-2553") == "11"
    assert tis_number("มอก.๒๔๓๓-๒๕๕๕") == "2433"
    assert tis_number("TIS 11 Part 1-2553 (2010)") == "11"
    assert tis_number("มอก. 60335 เล่ม 2(40)-2565") == "60335"
    assert tis_number("011") == "11"
    assert tis_number("มอก. 11 และ 12") is None
    assert tis_number("ISO 9001") is None
    assert tis_number("") is None


def test_parse_csv():
    text = ("﻿เลข มอก.,ชื่อมาตรฐาน,หมายเหตุ\n"
            "มอก. 11-2553,สายไฟฟ้า,\n"
            ",ไม่มีเลข,\n"
            "abc,,\n"
            ",,\n"
            "11 เล่ม 2,สายไฟฟ้า เล่ม 2,ซ้ำ\n"
            "2433,,\n")
    r = parse_csv(text)
    assert [i["number"] for i in r["items"]] == ["11", "11", "2433"]
    assert [(p["row"], p["problem"]) for p in r["problems"]] == [
        (3, "ไม่มีเลข มอก."),
        (4, "รูปแบบเลข มอก. ไม่ถูกต้อง"),
        (6, "เลข มอก. 11 ซ้ำกับแถว 2"),
    ]
